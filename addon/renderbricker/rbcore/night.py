"""Night (UPDATES #95, maintainer 29.12.2026: „Night: passt.“): LEDs at their real strength are far weaker than any studio light.
Night gives the scene a world of its own - white at 0.02 -, raises the exposure by 4 and hides Renderbricker's sun lamp for
EEVEE. Off: everything as before; what the user changed meanwhile (exposure, another world) stays. Lamps of the user are left alone.

    is_on(scene)               Night is on
    set_night(scene, on)       on or off
    by_day                     decorator for what sets worlds and render settings (Render Camera, Sky | Studio): by day, then
                               night again

State on the scene: STATE_KEY {"day": exposure before, "night": exposure set}, WORLD_KEY the world before (missing: none)."""
import functools

import bpy

STATE_KEY, WORLD_KEY, TAG, NAME = "rb_night", "rb_night_world", "rb_night", "Renderbricks Night"
AMBIENT, EXPOSURE = 0.02, 4.0


def is_on(scene):
    return STATE_KEY in scene


def _world():
    """The night world, one per file; a strength the user gave it stays."""
    world = next((w for w in bpy.data.worlds if w.get(TAG) and w.library is None), None)
    if world is not None:
        return world
    world = bpy.data.worlds.new(NAME)
    world[TAG] = True
    if not world.node_tree:
        world.use_nodes = True
    nodes = world.node_tree.nodes
    nodes.clear()
    light, out = nodes.new("ShaderNodeBackground"), nodes.new("ShaderNodeOutputWorld")
    light.location, out.location = (0, 0), (220, 0)
    light.label = "Night: a weak white light"
    light.inputs["Color"].default_value, light.inputs["Strength"].default_value = (1.0, 1.0, 1.0, 1.0), AMBIENT
    world.node_tree.links.new(light.outputs[0], out.inputs["Surface"])
    return world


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
