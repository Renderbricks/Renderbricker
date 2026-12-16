"""Blender side of render_color_previews.py (UPDATES #82, plan 2026-12-16-color-shelf-categories, task 1): renders
Color Shelf previews in the look of the shipped ones.

    blender -b --factory-startup --python color_preview_scene.py -- <template copy> <addon folder> <materials.json>
            <out dir> <id> [<id> ...]

The template is a copy of the Editor's farm scene editor_colours.blend (one round 1 x 1 brick per LDraw colour, one
colour per frame through keyed hide_render, the Editor's camera, light and render settings) - the scene the 202
shipped previews were rendered from on 30.11.2026. Frame 1's brick is rendered once per colour with the material a
click on the shelf's tile gives a part (color_overrides._make_copies: a copy of a Physicalbricks material with the
colour on base #1, rebuilt by the vendored library); nothing else of the scene changes and the file is never saved.
Route T takes the brick's own material as the source, route B a material of a Mecabricks import (RB_PREVIEW_TREE,
RB_PREVIEW_CASE, RB_PREVIEW_MODEL as color_shelf_core.py has them) when T does not read right.
Prints ROUTE T|B, one LOOKSET line, PREVIEW <id> per picture; REFUSED <why> and exit 1 when a constraint is not met:
the working space must be ACEScg, the view ACES 2.0 with the look Reference Gamut Compression, and Cycles on an OptiX
GPU - the template's settings are never changed to make it pass."""
import os
import sys

import bpy

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
TEMPLATE, ADDON, MATERIALS, OUT = (ARGS + [""] * 4)[:4]
IDS = [int(a) for a in ARGS[4:]]


def say(text):
    print(text, flush=True)


def refuse(why):
    say(f"REFUSED {why}")
    sys.stdout.flush()
    os._exit(1)


ACES_VIEW, ACES_LOOK = "ACES 2.0", "ACES 2.0 - Reference Gamut Compression"


def look_set(scene):
    """The colour settings the 202 were rendered with, or a refusal. RB_PREVIEW_VIEW=ACES sets the view to ACES 2.0
    with Reference Gamut Compression for this render only (the template on disk stays as it is)."""
    if os.environ.get("RB_PREVIEW_VIEW") == "ACES":
        scene.display_settings.display_device = 'sRGB'
        scene.view_settings.view_transform = ACES_VIEW
        scene.view_settings.look = ACES_LOOK
    space = getattr(getattr(bpy.data, "colorspace", None), "working_space", "?")
    view, look = scene.view_settings.view_transform, scene.view_settings.look
    say(f"LOOKSET working_space={space} view={view} look={look} display={scene.display_settings.display_device} "
        f"samples={scene.cycles.samples} size={scene.render.resolution_x}x{scene.render.resolution_y}"
        f"@{scene.render.resolution_percentage}% device={scene.cycles.device} engine={scene.render.engine}")
    if space != 'ACEScg' or "ACES 2.0" not in view or "Reference Gamut Compression" not in look:
        if os.environ.get("RB_PREVIEW_PROBE"):          # a probe for the maintainer, never shipped
            say(f"PROBE not ACES 2.0 + Reference Gamut Compression: {space} / {view} / {look}")
            return
        refuse(f"the template is not ACEScg / ACES 2.0 / Reference Gamut Compression: {space} / {view} / {look}")


def gpu(scene):
    """Cycles on every OptiX device (--factory-startup would render on the CPU)."""
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.refresh_devices()
    on = 0
    for device in prefs.devices:
        device.use = device.type == 'OPTIX'
        on += device.use
    scene.cycles.device = 'GPU'
    if not on:
        refuse("no OptiX device")
    return [d.name for d in prefs.devices if d.use]


def register():
    """Renderbricker from the working tree, nothing installed; returns its color_overrides."""
    sys.path.insert(0, ADDON)
    import renderbricker
    renderbricker.register()
    co = sys.modules["renderbricker.color_overrides"]
    if not co.available():
        refuse("the Color Shelf's hooks are not available")
    # The template's materials are Physicalbricks trees already, made with Renderbricks Dev: Renderbricker's own mode
    # setting of this file was never set, and setting it would run the switch over the template. The hook only asks
    # whether the mode is Physicalbricks - it is.
    co.physical = lambda scene=None: True
    return co


def brick(scene):
    scene.frame_set(1)
    shown = [o for o in scene.objects if o.type == 'MESH' and not o.hide_render]
    if len(shown) != 1:
        refuse(f"frame 1 shows {len(shown)} mesh objects, not one brick")
    return shown[0]


def reads(co, material, colour):
    """The material reads as the colour, with the record's group on base #1."""
    reading = co.acting().readers.read(material)
    record = co.acting().records.get(colour)
    label = f"Physical #1: {record['name']}" if record else None
    return (reading is not None and list(reading.colour_ids) == [colour]
            and any(n.label == label for n in material.node_tree.nodes))


def single(co, material):
    return co._understood(material) and len(co.raw_ids(material)) == 1


def trial(co, material):
    cp = co._make_copies([(material, 26)])[0]
    good = reads(co, cp, 26)
    bpy.data.materials.remove(cp)
    return good


def route_b(co):
    """A single-colour material without a Decoration node from a Mecabricks import; the imported objects go again."""
    tree, case, model = (os.environ.get(k, "") for k in ("RB_PREVIEW_TREE", "RB_PREVIEW_CASE", "RB_PREVIEW_MODEL"))
    if not (tree and case and model):
        refuse("route T does not read right and route B has no importer (RB_PREVIEW_TREE, _CASE, _MODEL)")
    sys.path.insert(0, os.environ.get("RB_PREVIEW_TESTS", ""))
    import _phys
    _phys.load_importer(tree, case)
    before = set(bpy.data.objects)
    bpy.ops.import_mecabricks.zmbx(filepath=model)
    bpy.ops.mecsub.material_system(mode='PHYSICAL')
    new = [o for o in bpy.data.objects if o not in before]
    src = next((m for m in bpy.data.materials if single(co, m) and m.node_tree
                and not any("Decoration" in (n.label or n.name) for n in m.node_tree.nodes)), None)
    if src is not None:
        src.use_fake_user = True
    for ob in new:
        bpy.data.objects.remove(ob)
    if src is None or not trial(co, src):
        refuse("route B found no single-colour material that reads right")
    return src


def main():
    if not (TEMPLATE and ADDON and OUT and IDS):
        refuse("usage: -- <template copy> <addon folder> <materials.json> <out dir> <id> [<id> ...]")
    bpy.ops.wm.open_mainfile(filepath=TEMPLATE, load_ui=False)
    scene = bpy.context.scene
    devices = gpu(scene)
    look_set(scene)
    say(f"DEVICES {devices}")
    co = register()
    ob = brick(scene)
    slots = [s for s in ob.material_slots if s.material is not None]
    own = slots[0].material if slots else None
    if own is not None and single(co, own) and trial(co, own):
        src, route = own, "T"
    else:
        src, route = route_b(co), "B"
    say(f"ROUTE {route} source={src.name} brick={ob.name} slots={len(slots)}")
    os.makedirs(OUT, exist_ok=True)
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    for colour in IDS:
        cp = co._make_copies([(src, colour)])[0]
        if not reads(co, cp, colour):
            refuse(f"the copy for {colour} does not read as {colour}: {cp.name}")
        before = [s.material for s in slots]
        for s in slots:
            if s.material == own:
                s.material = cp
        bpy.ops.render.render()
        bpy.data.images["Render Result"].save_render(os.path.join(OUT, f"{colour}.png"), scene=scene)
        for s, m in zip(slots, before, strict=True):
            s.material = m
        bpy.data.materials.remove(cp)
        say(f"PREVIEW {colour}")


main()
