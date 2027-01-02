"""Night (UPDATES #95, maintainer 29.12.2026: „Night: passt.“): LEDs at their real strength are far weaker than any studio light.
Night gives the scene a world of its own - white at 0.02, which the camera itself sees as dark (02.01.2027: „Nimm den dunklen
Hintergrund“) -, raises the exposure by 4 and hides Renderbricker's sun lamp for EEVEE. Off: everything as before; what the
user changed meanwhile (exposure, another world) stays. Lamps of the user are left alone.

    is_on(scene)               Night is on
    set_night(scene, on)       on or off
    by_day                     decorator for what sets worlds and render settings (Render Camera, Sky | Studio): by day, then
                               night again

State on the scene: STATE_KEY {"day": exposure before, "night": exposure set}, WORLD_KEY the world before (missing: none)."""
import functools

import bpy

STATE_KEY, WORLD_KEY, TAG, NAME = "rb_night", "rb_night_world", "rb_night", "Renderbricks Night"
AMBIENT, EXPOSURE = 0.02, 4.0
SEEN = 0.001                                                # the surroundings in the picture


def is_on(scene):
    return STATE_KEY in scene


def _world():
    """The night world, one per file; a strength the user gave it stays."""
    world = next((w for w in bpy.data.worlds if w.get(TAG) and w.library is None), None)
    if world is None:
        world = bpy.data.worlds.new(NAME)
        world[TAG] = True
        if not world.node_tree:
            world.use_nodes = True
        _build(world.node_tree)
    return world


def _build(tree):
    """A weak white light for the model; the camera sees a dark Background instead, directly and straight through clear parts
    (Cycles: Transmission Depth without a bounce; EEVEE knows no depths there and shows the light in clear parts)."""
    tree.nodes.clear()
    link = tree.links.new

    def frame(label):
        node = tree.nodes.new("NodeFrame")
        node.label, node.label_size = label, 14
        return node

    def add(kind, label, parent, x, y, **values):
        node = tree.nodes.new(kind)
        node.label, node.width, node.parent, node.location = label, 160, parent, (x, y)
        for name, value in values.items():
            setattr(node, name, value)
        return node

    f1, f2 = frame("1 · The light on the model"), frame("2 · What the camera sees: dark")
    f3, f4 = frame("3 · Seen by the camera, also through clear parts"), frame("4 · Dark for the camera, light for the model")
    light = add("ShaderNodeBackground", "Night: a weak white light", f1, 0, 260)
    seen = add("ShaderNodeBackground", "Night: the surroundings", f2, 0, 60)
    for node, strength in ((light, AMBIENT), (seen, SEEN)):
        node.inputs["Color"].default_value, node.inputs["Strength"].default_value = (1.0, 1.0, 1.0, 1.0), strength
    path = add("ShaderNodeLightPath", "Light Path", f3, -920, -200)
    bounced = add("ShaderNodeMath", "Bounces off a surface", f3, -700, -420, operation='ADD')
    straight = add("ShaderNodeMath", "No bounce", f3, -480, -420, operation='LESS_THAN')
    through = add("ShaderNodeMath", "Through a clear part", f3, -260, -270, operation='MULTIPLY')
    camera = add("ShaderNodeMath", "Or seen directly", f3, 0, -120, operation='ADD', use_clamp=True)
    mix = add("ShaderNodeMixShader", "Light | Surroundings", f4, 260, 260)
    out = add("ShaderNodeOutputWorld", "World Output", f4, 480, 260)
    straight.inputs[1].default_value = 0.5
    link(path.outputs["Diffuse Depth"], bounced.inputs[0])
    link(path.outputs["Glossy Depth"], bounced.inputs[1])
    link(bounced.outputs[0], straight.inputs[0])
    link(straight.outputs[0], through.inputs[0])
    link(path.outputs["Transmission Depth"], through.inputs[1])
    link(path.outputs["Is Camera Ray"], camera.inputs[0])
    link(through.outputs[0], camera.inputs[1])
    link(camera.outputs[0], mix.inputs[0])
    link(light.outputs[0], mix.inputs[1])
    link(seen.outputs[0], mix.inputs[2])
    link(mix.outputs[0], out.inputs["Surface"])
    for socket in [*path.outputs, *out.inputs]:
        socket.hide = not socket.is_linked


def set_night(scene, on):
    if on == is_on(scene):
        return
    view = scene.view_settings
    if on:
        if scene.world is not None:
            scene[WORLD_KEY] = scene.world
        day = view.exposure
        view.exposure = day + EXPOSURE
        scene[STATE_KEY] = {"day": day, "night": view.exposure}
        scene.world = _world()
    else:
        kept = scene[STATE_KEY]
        view.exposure = kept["day"] if view.exposure == kept["night"] else view.exposure - EXPOSURE
        if scene.world is None or scene.world.get(TAG):          # another world is the user's choice
            scene.world = scene.get(WORLD_KEY)
        for key in (STATE_KEY, WORLD_KEY):
            if key in scene:
                del scene[key]
    from . import engine
    engine.sync(scene)


def by_day(function):
    @functools.wraps(function)
    def run(scene, *args, **kwargs):
        if not is_on(scene):
            return function(scene, *args, **kwargs)
        set_night(scene, False)
        try:
            return function(scene, *args, **kwargs)
        finally:
            set_night(scene, True)
    return run
