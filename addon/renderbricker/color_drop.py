"""A colour dragged from Blender's Asset Browser onto a part (UPDATES #88; maintainer 17.12.2026: „Hinweis in 1.7.1, Abfangen
in 1.8.0“).

The Asset Browser lists the library "Renderbricker Colors" as well. A drag from there appends or links the asset, a placeholder
with only a viewport colour, and Blender's drop operator puts it in the slot of the part - in the mesh's slot, so every part
of that mesh shows it, and nothing tells any more what the slot held. So the drop is taken back with Blender's own undo: it
pushed exactly one step (OPTYPE_UNDO; the asset came before it, wm_dragdrop.cc WM_drag_asset_id_import, and goes with it). Then the
part gets the colour as if the tile had been dragged from the Color Shelf, in one undo step of its own.

    on_depsgraph    after every update: is the last operator a drop of one of our placeholders? Notes the part (both
                    operators tag it, ID_RECALC_TRANSFORM: object_relations.cc drop_named_material_invoke, interface_ops.cc
                    drop_material_exec) and leaves the rest to a timer - a handler must not undo
    take            the undo and what follows it

An undo goes back to the last step, so it also takes what changed since without a step of its own: the list entry and the marks
import_watch gave a model that has just arrived, and the frame. take puts those back. And it ends a running render
(ed_undo.cc WM_jobs_kill_all), so the timer waits for that.

Outside Physicalbricks the drop is only taken back, with a word why; an object that is no Mecabricks part keeps what was
dropped on it, and so does everything while Global Undo is off - there the panel's hint (color_shelf.draw_placeholders)
stays."""
import json

import bpy
from bpy.app.handlers import persistent

from . import color_overrides as co
from . import color_shelf as cs
from . import materials_ui, mmua, props
from . import rbcore as core

DROPS = ("OBJECT_OT_drop_named_material", "UI_OT_drop_material")     # onto a part in the 3D view, onto a material slot
WAIT = 0.2                      # seconds between two looks while Apply or a switch runs
WHY_NOT = "Color taken back: colors from the Asset Browser need Physicalbricks"
_PARTS = [None]                 # (scene name, names of the parts) of the drop the timer is about to take; None: nothing pending
job_running = bpy.app.is_job_running


def dropped(wm):
    """The placeholder the last operator dropped, or None. An undo empties the list of operators: no drop is found twice."""
    last = wm.operators[-1] if wm is not None and len(wm.operators) else None
    if last is None or last.bl_idname not in DROPS:
        return None
    uid = getattr(last.properties, "session_uid", 0)
    m = next((m for m in bpy.data.materials if m.session_uid == uid), None)
    return m if m is not None and cs.PLACEHOLDER in m else None


def _showing(scene, material):
    """The names of the scene's objects with the material in a slot."""
    return [ob.name for ob in scene.objects if any(s.material == material for s in ob.material_slots)]


@persistent
def on_depsgraph(scene, depsgraph=None):
    """Cheap unless the last operator is a drop: one look at the list of operators. scene: the updated one - with two windows
    not always the context's."""
    if _PARTS[0] is not None:
        return
    material = dropped(getattr(bpy.context, "window_manager", None))
    if material is None:
        return
    moved = {u.id.name for u in depsgraph.updates if isinstance(u.id, bpy.types.Object) and u.is_updated_transform} \
        if depsgraph is not None else set()
    parts = [name for name in _showing(scene, material) if name in moved]
    if parts:
        _PARTS[0] = (scene.name, parts)
        if not bpy.app.background:
            bpy.app.timers.register(_timer, first_interval=0.0)


@persistent
def forget(*_args):
    """Another file, or the add-on goes: nothing pending."""
    _PARTS[0] = None
    if bpy.app.timers.is_registered(_timer):
        bpy.app.timers.unregister(_timer)


def _busy():
    scene = bpy.data.scenes.get(_PARTS[0][0]) if _PARTS[0] is not None else None
    return (materials_ui.running() or getattr(getattr(scene, "mecsub", None), "running", False)
            or job_running('RENDER') or job_running('OBJECT_BAKE'))


def _timer():
    if _busy():
        return WAIT
    try:
        take()
    except Exception as exc:  # noqa: BLE001 - the hint in the panel stays, the session goes on
        print(f"Renderbricker: a color from the Asset Browser stays a placeholder - {type(exc).__name__}: {exc}")
    return None


def _sweep():
    """Placeholders without a user out of the file, and their library: an undo takes an appended material away, a linked one
    stays (linked data is no part of an undo step)."""
    unused = [m for m in bpy.data.materials if not m.users and cs.PLACEHOLDER in m]
    libraries = {m.library for m in unused if m.library is not None}
    for m in unused:
        bpy.data.materials.remove(m)
    for lib in libraries:
        if not any(m.library == lib for m in bpy.data.materials):      # colors.blend holds materials only
            bpy.data.libraries.remove(lib)


def _is_part(ob):
    """A Mecabricks part, also one that shows MMUA's copies."""
    return ob is not None and (co._first_source(ob) is not None or any(
        s.material is not None and mmua.is_copy(s.material) for s in ob.material_slots))


def _undo(scene_name):
    """Blender's undo, and back what it took along (module text)."""
    scene = bpy.data.scenes[scene_name]
    listed = [i.collection.name for i in scene.mecsub.collections if i.collection is not None]
    frame, part = scene.frame_current, scene.frame_subframe
    bpy.ops.ed.undo()                                       # nothing of before is valid from here on
    scene = bpy.data.scenes[scene_name]
    if (scene.frame_current, scene.frame_subframe) != (frame, part):
        scene.frame_set(frame, subframe=part)
    props.list_collections(scene.mecsub, [bpy.data.collections[n] for n in listed if n in bpy.data.collections])
    core.settle_arrivals()


def take():
    """Take the last drop back and colour its part. 'COLOURED', 'BACK' (only taken back), 'KEPT' (no Mecabricks part: the
    drop is there again) or '' (nothing to take)."""
    noted, _PARTS[0] = _PARTS[0], None
    wm, edit = bpy.context.window_manager, bpy.context.preferences.edit
    material = dropped(wm)
    if noted is None or noted[0] not in bpy.data.scenes or material is None or not edit.use_global_undo or edit.undo_steps < 1:
        return ''
    scene_name, parts = noted
    colour, uid = int(material[cs.PLACEHOLDER]), material.session_uid
    window = next((w for w in wm.windows if w.scene.name == scene_name), None)      # a timer's context is the first window
    where = {"window": window} if window is not None else {"scene": bpy.data.scenes[scene_name]}
    with bpy.context.temp_override(**where):
        _undo(scene_name)
    scene = bpy.data.scenes[scene_name]
    where = {"window": window} if window is not None else {"scene": scene, "view_layer": scene.view_layers[0]}
    with bpy.context.temp_override(**where):
        ob = next((scene.objects[n] for n in parts if n in scene.objects), None)
        if not _is_part(ob) or any(s.material is not None and s.material.session_uid == uid for s in ob.material_slots):
            bpy.ops.ed.redo()
            return 'KEPT'
        _sweep()
        on = cs.row_state(scene)[0] == 'ON'
        target = getattr(wm, cs.TARGET, 'SELECTION') if getattr(wm, cs.SHELF, False) else 'SELECTION'
        names = [ob.name] if target == 'ALL' else [o.name for o in cs.targets(bpy.context, ob)]
        bpy.ops.mecsub.color_drop('EXEC_DEFAULT' if bpy.app.background or window is None else 'INVOKE_DEFAULT', True,
                                  colour=colour, target=target, parts=json.dumps(names))
    return 'COLOURED' if on else 'BACK'


class MECSUB_OT_color_drop(cs._Applies, bpy.types.Operator):
    """Give the part a color dragged from the Asset Browser"""
    bl_idname = "mecsub.color_drop"
    bl_label = "Apply Color"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}

    colour: bpy.props.IntProperty(name="Color", default=1, options={'HIDDEN', 'SKIP_SAVE'})
    target: bpy.props.EnumProperty(name="Apply to", items=cs.TARGETS, default='SELECTION', options={'HIDDEN', 'SKIP_SAVE'})
    parts: bpy.props.StringProperty(name="Parts", default="[]", options={'HIDDEN', 'SKIP_SAVE'})

    def execute(self, context):
        """Always FINISHED, also when nothing was coloured: its undo step puts an end to the drop Redo would bring back."""
        if cs._usable(context):
            objects = context.scene.objects
            self._apply(context, [objects[n] for n in json.loads(self.parts) if n in objects])
        else:
            self.report({'WARNING'}, WHY_NOT)
        return {'FINISHED'}

    def invoke(self, context, event):
        """One tick later from the event loop: only there a report reaches the status bar (bpy_operator_function.cc prints it)."""
        self._timer = context.window_manager.event_timer_add(0.01, window=context.window)
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        if event.type != 'TIMER':
            return {'PASS_THROUGH'}
        self.cancel(context)
        return self.execute(context)

    def cancel(self, context):
        context.window_manager.event_timer_remove(self._timer)


CLASSES = (MECSUB_OT_color_drop,)
HANDLERS = ((bpy.app.handlers.depsgraph_update_post, on_depsgraph), (bpy.app.handlers.load_post, forget))
