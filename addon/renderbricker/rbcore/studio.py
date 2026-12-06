"""Render Camera: Sky | Studio (UPDATES #79, maintainer 03.12.2026: „Was wir analog zum Editor brauchen. Im Render
Camera on die Wahl zwischen Sky und Studio. Sobald wir auch Studio schalten, gibt es nur noch Rotation und Strength.“).

The world "Renderbricks Studio": the HDRI White Home Studio (Poly Haven, CC0; studio/ beside the package, the same file
Renderbricks Dev and its Editor use) lights the model, reflections and glass show it; camera rays see an even grey 0.6
(the Editor's neutral_background). Its two values, Rotation (degrees about Z) and Strength, live on the world; the
sky's are never touched. The picture is packed into the file, so it renders where the add-on is not (the farm); a file
that holds Dev's packed copy uses that one. Dev's own worlds are left alone.

    studio_world()            the world tagged rb_studio, or None
    studio_image()            the packed picture: one already in the file, else the add-on's loaded and packed; None
    make_studio()             the world, made once (fake user; no scene touched); None without the picture
    studio_values(world)      {"rotation": degrees, "strength": float}
    studio_step(key, v, dir)  the next value of the arrows (10 deg round the circle, 0.1 from 0.1 to 2)
    set_studio(key, value, scene)  on the world and its nodes, turned for `scene` (default: the context's)
    look_of(scene)            'SKY' or 'STUDIO' (scene.mecsub.look)
    studio_turn(scene)        how far the studio turns with the camera (radians; 0 while it is fixed)
    apply_studio(scene, view) the studio as the scene's world, mirrored for the view Bottom; a note or ''"""
import math
import os

import bpy

from . import camera

STUDIO_TAG, STUDIO_NAME, STUDIO_FILE = "rb_studio", "Renderbricks Studio", "white_home_studio_4k.exr"
STUDIO_KEY = "rb_studio_values"
# scene: the studio turns with the camera, as the sun (maintainer 06.12.2026: „Bitte noch eine Option für das Studio HDR
# einbauen, wie bei Sun: Studio fixed“); the Rotation stays the value set, the Mapping node gets it minus the camera's
# turn (Blender's point mapping rotates the direction: gpu_shader_material_mapping.bsl.hh, mapping_point)
STUDIO_FOLLOW = "rb_studio_follow"
STUDIO_STANDARD = {"rotation": 0.0, "strength": 1.0}       # Dev's STUDIO_STRENGTH, unturned as Dev's
STUDIO_GRID = {"rotation": [float(d) for d in range(0, 361, 10)], "strength": [round(0.1 * i, 1) for i in range(1, 21)]}
BACKDROP = 0.6                                              # the Editor's even grey for the camera
STUDIO_MAPPING, STUDIO_LIGHT, STUDIO_BACKDROP = "Studio Rotation", "Studio Strength", "Backdrop Grey"
STUDIO_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "studio", STUDIO_FILE)
MISSING = "studio picture not found - install the add-on again"


def studio_world():
    return next((w for w in bpy.data.worlds if w.get(STUDIO_TAG)), None)


def _ours(image):
    return image.name == STUDIO_FILE or os.path.basename(bpy.path.abspath(image.filepath)) == STUDIO_FILE


def studio_image():
    for image in bpy.data.images:                   # Dev's packed copy, or ours from before
        if _ours(image) and image.packed_file is not None:
            return image
    if not os.path.isfile(STUDIO_PATH):
        return None
    image = bpy.data.images.load(STUDIO_PATH, check_existing=False)    # an unpacked one of the user's stays as it is
    image.pack()
    return image


def make_studio():
    """Texture Coordinate > Mapping > Environment Texture > Background, mixed by Is Camera Ray with a grey Background
    > World Output; one numbered frame per step, unused sockets hidden."""
    image = studio_image()
    if image is None:
        return None
    world = bpy.data.worlds.new(STUDIO_NAME)
    world[STUDIO_TAG] = True
    world.use_fake_user = True              # kept in the file while the sky is the world
    if hasattr(world, "use_nodes") and not world.node_tree:
        world.use_nodes = True
    tree = world.node_tree
    tree.nodes.clear()

    def frame(label):
        node = tree.nodes.new("NodeFrame")
        node.label, node.label_size = label, 14
        return node

    def add(kind, name, parent, x, y, width):
        node = tree.nodes.new(kind)
        node.name = node.label = name
        node.width = width
        node.location = (x, y)              # the frames sit at the origin: frame-relative = absolute
        node.parent = parent
        node.location = (x, y)
        return node

    f1, f2, f3 = frame("1 · Rotation (Bottom: mirrored)"), frame("2 · Studio: White Home Studio (Poly Haven, CC0)"), \
        frame("3 · Strength")
    f4, f5, f6 = frame("4 · What the camera sees: an even grey"), \
        frame("5 · Camera rays: the grey, all others: the studio"), frame("6 · Output")
    coords = add("ShaderNodeTexCoord", "Studio Coordinates", f1, -1560, 120, 140)
    mapping = add("ShaderNodeMapping", STUDIO_MAPPING, f1, -1360, 120, 140)
    mapping.vector_type = 'POINT'
    texture = add("ShaderNodeTexEnvironment", "White Home Studio 4K", f2, -1120, 120, 300)
    texture.image = image
    light = add("ShaderNodeBackground", STUDIO_LIGHT, f3, -720, 120, 200)
    light.inputs["Strength"].default_value = STUDIO_STANDARD["strength"]
    path = add("ShaderNodeLightPath", "Is it a camera ray?", f4, -720, -160, 200)
    grey = add("ShaderNodeBackground", STUDIO_BACKDROP, f4, -720, -280, 200)
    grey.inputs["Color"].default_value = (BACKDROP, BACKDROP, BACKDROP, 1.0)
    grey.inputs["Strength"].default_value = 1.0
    mix = add("ShaderNodeMixShader", "Studio | Backdrop", f5, -420, 120, 160)
    output = add("ShaderNodeOutputWorld", "World Output", f6, -160, 120, 140)
    links = tree.links
    links.new(coords.outputs["Generated"], mapping.inputs["Vector"])
    links.new(mapping.outputs["Vector"], texture.inputs["Vector"])
    links.new(texture.outputs["Color"], light.inputs["Color"])
    links.new(path.outputs["Is Camera Ray"], mix.inputs[0])
    links.new(light.outputs[0], mix.inputs[1])
    links.new(grey.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], output.inputs["Surface"])
    for node in (coords, path, texture):
        for socket in node.outputs:
            if not socket.is_linked:
                socket.hide = True
    for socket in mapping.inputs:
        if socket.name == "Location":
            socket.hide = True
    for socket in texture.inputs:
        if not socket.is_linked:
            socket.hide = True
    for socket in output.inputs:
        if not socket.is_linked:
            socket.hide = True
    world[STUDIO_KEY] = dict(STUDIO_STANDARD)
    from . import engine                    # EEVEE's sharp world probe, as on the sky
    engine._set_known(world, engine.eevee_table().get("world", {}))
    return world


def _node(world, name):
    return world.node_tree.nodes.get(name) if world is not None and world.node_tree else None


def studio_values(world):
    out = dict(STUDIO_STANDARD)
    if world is None:
        return out
    mapping, light = _node(world, STUDIO_MAPPING), _node(world, STUDIO_LIGHT)
    if mapping is not None:
        out["rotation"] = round(math.degrees(mapping.inputs["Rotation"].default_value[2]), 6) % 360.0
    if light is not None:
        out["strength"] = float(light.inputs["Strength"].default_value)
    stored = world.get(STUDIO_KEY)
    if stored is not None:
        for k in STUDIO_STANDARD:
            if k in stored:
                out[k] = float(stored[k])
    return out


def studio_step(key, value, direction):
    return camera.sun_step(key, value, direction, grid=STUDIO_GRID)


def set_studio(key, value, scene=None):
    world = studio_world()
    if world is None:
        return
    vals = studio_values(world)
    vals[key] = float(value)
    world[STUDIO_KEY] = vals
    mapping, light = _node(world, STUDIO_MAPPING), _node(world, STUDIO_LIGHT)
    if mapping is not None:
        rot = mapping.inputs["Rotation"].default_value
        rot[2] = math.radians(vals["rotation"]) - studio_turn(scene or bpy.context.scene)   # the scene that sets it
    if light is not None:
        light.inputs["Strength"].default_value = vals["strength"]


def look_of(scene):
    return getattr(getattr(scene, "mecsub", None), "look", 'SKY')


def studio_turn(scene):
    return camera.camera_turn(scene) if scene is not None and scene.get(STUDIO_FOLLOW) else 0.0


def apply_studio(scene, view):
    world = studio_world() or make_studio()
    if world is None:
        return MISSING
    mapping = _node(world, STUDIO_MAPPING)
    if mapping is not None:
        rot = mapping.inputs["Rotation"].default_value
        z = math.radians(studio_values(world)["rotation"]) - studio_turn(scene)
        if abs(rot[2] - z) > 1e-6:                  # float32 in the socket: no write when it is the same
            rot[2] = z
        scale = mapping.inputs["Scale"].default_value
        z = -1.0 if view == "BOTTOM" else 1.0
        if scale[2] != z:
            scale[2] = z
    if scene.world != world:
        scene.world = world
    return ""
