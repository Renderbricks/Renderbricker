"""Real Dimensions: the size of the file as a switch under Import from Mecabricks (maintainer 28.11.2026: „Real
Dimensions?“ – „Wir dürfen nicht Maße mischen. Es muss alles einheitlich sein. Sobald wir neue Modelle importieren
müssen sie angeglichen werden.“; plan _CLAUDE_/plans/2026-11-28-real-dimensions.md).

The state is scene.mecsub.real_dimensions (on by default) in every scene of the file. The operator brings every
Mecabricks model to that size (rbcore.scale.set_size) and what follows the size in a session: Advanced's panel field
material_scale, the camera "Renderbricks", the EEVEE sizes, the 3D views and their stored clip values. after_import
brings a model that arrived in the other size to the file's (import_watch calls it after every import, whoever
imported). A file opened reads its size from its models - opening never rescales; the undo / redo handler brings a
model an undo restored in the other size back to the file's.

    offered()            the switch is shown and works (every importer: Lite, Advanced, Renderbricks Dev)
    apply(context, real) the state into every scene and every model to that size; set_size's result
    after_import(scene)  'none' | 'done' | 'later' (a switch or Apply runs: a timer tries again)
    on_load, on_undo     the handlers
    draw(layout, context)"""
import bpy
from bpy.app.handlers import persistent

from . import rbcore as core

_SHOWN = {}                       # scene name -> the size the 3D views show (True = real)
_LATER = [False]


def offered():
    return True


def _views_follow(factor):
    """Every 3D view of every screen: where it looks and how far, and its clip, times factor."""
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type != 'VIEW_3D':
                continue
            for space in area.spaces:
                if space.type != 'VIEW_3D':
                    continue
                space.clip_start = space.clip_start * factor
                space.clip_end = space.clip_end * factor
                regions = [space.region_3d] + list(getattr(space, "region_quadviews", []) or [])
                for r3d in regions:
                    if r3d is None:
                        continue
                    r3d.view_location = r3d.view_location * factor
                    r3d.view_distance = r3d.view_distance * factor


def _frame_views(root_names):
    """Every 3D view framed on the parts of the models just brought to the file's size (the importer framed them as
    they came in, a thousand times larger or smaller). Nothing in the background."""
    if bpy.app.background:
        return
    roots = [bpy.data.objects.get(n) for n in root_names]
    below, parts = core.scale.children_map(), [r for r in roots if r is not None]
    for ob in parts:                               # grows by the children of what is in it
        parts += below.get(ob, ())
    if not parts:
        return
    view_layer = bpy.context.view_layer
    for ob in view_layer.objects:                  # the arrival selected, as the importer leaves it
        ob.select_set(False)
    for ob in parts:
        if ob.name in view_layer.objects:
            ob.select_set(True)
    if roots[0] is not None and roots[0].name in view_layer.objects:
        view_layer.objects.active = roots[0]
    from mathutils import Vector
    view_layer.update()                            # matrix_world at the new size (it was the import's, 1000x)
    corners =[o.matrix_world @ Vector(c) for o in parts if o.type == 'MESH' for c in o.bound_box]
    size = max((max(c[i] for c in corners) - min(c[i] for c in corners) for i in range(3)), default=0.0)
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type != 'VIEW_3D':
                continue
            region = next((r for r in area.regions if r.type == 'WINDOW'), None)
            if region is None:
                continue
            if size > 0.0:
                _clip_hold(area.spaces.active, size)
            try:
                with bpy.context.temp_override(window=window, area=area, region=region):
                    bpy.ops.view3d.view_selected(use_all_regions=False)
            except (RuntimeError, TypeError) as exc:
                print(f"Renderbricker: the view not framed on the arrival - {type(exc).__name__}: {exc}")
    for ob in parts:                               # selected only for the framing (maintainer 30.11.2026)
        if ob.name in view_layer.objects:
            ob.select_set(False)


def _clip_hold(space, size):
    """The view's clip widened so that it holds a model of this size seen from its framing distance; only widened,
    and the far end no more than 1e5 times the near end (depth precision)."""
    start = min(space.clip_start, size / 100.0)
    end = max(space.clip_end, size * 100.0)
    end = max(size * 100.0, min(end, start * 1e5))
    if start != space.clip_start:
        space.clip_start = start
    if end != space.clip_end:
        space.clip_end = end


def _dev_real_size(panel):
    """Renderbricks Dev's REAL_SIZE when the panel group belongs to Dev (its package has scene_setup with it), else
    None - found from the module that defines the group, wherever the add-on is installed (an extension: bl_ext...;
    branch review, finding 6)."""
    import sys
    parts = type(panel).__module__.split(".")
    for n in range(len(parts), 0, -1):
        found = getattr(sys.modules.get(".".join(parts[:n]) + ".scene_setup"), "REAL_SIZE", None)
        if found:
            return found
    return None


def _panel_field(scene, value):
    """The importer's panel field material_scale shows the models' size - written as a value, never through its
    update (that would rescale the models again; set_size has set them and their Scale nodes). Nicolas' field holds
    the Empty's scale (0.001 / 1); Renderbricks Dev's shows 1 = real size (scene_setup.REAL_SIZE, settings/scale.py)."""
    panel = getattr(scene, "mb_settings", None)
    if panel is None or not hasattr(panel, "material_scale"):
        return
    dev = _dev_real_size(panel)
    shown = value / dev if dev else value
    if abs(panel.material_scale - shown) > shown * 1e-6:                # float32
        panel["material_scale"] = shown


def _units(scene, real):
    """The scene's length unit follows the size (maintainer 29.11.2026: „Real Dimension: ON = Units auf cm. OFF =
    Meter.“): on, centimetres; off, metres - metric, the unit scale untouched."""
    units = scene.unit_settings
    unit = 'CENTIMETERS' if real else 'METERS'
    if units.system != 'METRIC':
        units.system = 'METRIC'
    if units.length_unit != unit:
        units.length_unit = unit


def _follow(context, res, real, camera=True, views=True):
    from . import camera_ui
    value = core.scale.target(real)
    followed = set()                               # a camera of several scenes moves once (branch review, finding 3)
    for scene in bpy.data.scenes:
        _panel_field(scene, value)
        _units(scene, real)
        if camera and res["all"] and res["factor"] != 1.0:
            cam = bpy.data.objects.get(core.camera.CAMERA_NAME)
            if cam is not None and cam.type == 'CAMERA' and scene.camera == cam and cam.name not in followed:
                followed.add(cam.name)
                core.camera.follow_scale(scene, cam, factor=res["factor"])
        core.engine.sync(scene)
        if res["factor"] != 1.0:
            camera_ui.clip_follow(scene, res["factor"])
    if views and res["all"] and res["factor"] != 1.0:
        _views_follow(res["factor"])
    for scene in bpy.data.scenes:
        _SHOWN[scene.name] = real


def apply(context, real):
    """The state into every scene, every model to that size and what follows; set_size's result."""
    for scene in bpy.data.scenes:
        s = getattr(scene, "mecsub", None)
        if s is not None and s.real_dimensions != real:
            s.real_dimensions = real
    res = core.scale.set_size(real)
    _follow(context, res, real)
    return res


def _busy(scene):
    from . import materials_ui
    return bool(getattr(getattr(scene, "mecsub", None), "running", False)) or materials_ui.running()


def _later():
    scene = bpy.context.scene
    if not _LATER[0] or scene is None:
        return None
    if _busy(scene):
        return 1.0
    _LATER[0] = False
    after_import(scene)
    return None


def after_import(scene):
    """A model that arrived in the other size brought to the file's - 'none', 'done' or 'later'."""
    s = getattr(scene, "mecsub", None)
    if s is None or not offered():
        return 'none'
    if _busy(scene):
        _LATER[0] = True
        if not bpy.app.background and not bpy.app.timers.is_registered(_later):
            bpy.app.timers.register(_later, first_interval=1.0)
        return 'later'
    real = bool(s.real_dimensions)
    res = core.scale.set_size(real)
    if not res["changed"] and not res["materials"]:
        for sc in bpy.data.scenes:
            _panel_field(sc, core.scale.target(real))
        return 'none'
    # the file keeps its size: the views are framed on the arrival, never scaled - also when it is the file's only model
    # (finding 28.11.2026: an empty file with its view set for real size showed nothing, the clip scaled to 0.01)
    _follow(bpy.context, res, real, camera=False, views=False)
    if res["changed"]:
        _frame_views(res["roots"])                 # the view on the arrival at the file's size, as the importer framed it
    s.summary = (s.summary + " " if s.summary else "") + \
        f"Brought to the size of the file (Real Dimensions {'on' if real else 'off'})."
    if not bpy.app.background:
        try:
            bpy.ops.ed.undo_push(message="Real Dimensions")
        except RuntimeError:
            pass
    return 'done'


def forget():
    _LATER[0] = False
    if bpy.app.timers.is_registered(_later):
        bpy.app.timers.unregister(_later)
    _SHOWN.clear()


@persistent
def on_load(*_args):
    """A file opened: the state of every scene is read from its models; nothing is rescaled."""
    forget()
    real = core.scale.file_real()
    for scene in bpy.data.scenes:
        s = getattr(scene, "mecsub", None)
        if s is not None and real is not None and s.real_dimensions != real:
            s.real_dimensions = real
        if s is not None:
            _SHOWN[scene.name] = bool(s.real_dimensions)


@persistent
def on_undo(*_args):
    """After Undo / Redo: a model the undo brought back in the other size goes to the file's size again."""
    scene = bpy.context.scene
    s = getattr(scene, "mecsub", None) if scene is not None else None
    if s is None:
        return
    real = bool(s.real_dimensions)
    res = core.scale.set_size(real)
    if res["changed"] or res["materials"]:         # healed: the panel field, EEVEE sizes and clip too (finding 9)
        _follow(bpy.context, res, real, camera=False)
    shown = _SHOWN.get(scene.name, real)
    if shown != real:
        _views_follow(core.scale.target(real) / core.scale.target(shown))
    _SHOWN[scene.name] = real
    return res


class MECSUB_OT_real_dimensions(bpy.types.Operator):
    bl_idname = "mecsub.real_dimensions"
    bl_label = "Real Dimensions"
    bl_description = ("On (the standard): Mecabricks models have the size of the real LEGO parts - a 2 x 4 brick is "
                      "32 mm long. Off: the size Mecabricks imports them in, a thousand times larger - the same brick "
                      "is 32 m long. Switching changes every Mecabricks model of this file with its materials, the "
                      "Renderbricks camera and the view, and sets the scene's length unit to centimetres (on) or "
                      "metres (off); a model imported later is brought to the same size. Your own lights, cameras "
                      "and objects stay as they are")
    bl_options = {'REGISTER', 'UNDO'}

    state: bpy.props.EnumProperty(items=(('TOGGLE', "Toggle", ""), ('ON', "On", ""), ('OFF', "Off", "")),
                                  default='TOGGLE', options={'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return offered() and context.scene is not None and not _busy(context.scene)

    def execute(self, context):
        s = context.scene.mecsub
        real = (not s.real_dimensions) if self.state == 'TOGGLE' else self.state == 'ON'
        res = apply(context, real)
        n = res["changed"]
        word = "model" if n == 1 else "models"
        if n == 0 and not res["models"]:
            s.summary = (f"Real Dimensions {'on' if real else 'off'} - the next import comes in at this size")
        elif real:
            s.summary = f"Real Dimensions on: {n} {word} at the size of the real parts"
        else:
            s.summary = f"Real Dimensions off: {n} {word} at Mecabricks' size"
        self.report({'INFO'}, s.summary)
        return {'FINISHED'}


def draw(layout, context):
    """The switch directly under Import from Mecabricks."""
    if not offered():
        return
    s = context.scene.mecsub
    row = layout.row()
    row.operator(MECSUB_OT_real_dimensions.bl_idname, text=f"Real Dimensions: {'on' if s.real_dimensions else 'off'}",
                 icon='CON_SIZELIKE', depress=bool(s.real_dimensions))
