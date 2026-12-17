"""Subdivision ON/OFF, Remove, the cache file (move, copy, switch), select, Convert Headless."""
import time
import bpy
from bpy.props import EnumProperty, StringProperty
from . import rbcore as core
from . import common, convert, logfile, props, widgets


def toggle_steps(context):
    """Subdivision on/off as steps (fraction, text); returns (report text, level) or (warning, None). The copies are
    looked up in the copy index: without it every part searched all meshes of the file (Italian Riviera: 1.25 of
    1.7 s)."""
    common.object_mode(context)
    yield 0.0, "collecting the parts"
    began = core._COPY_INDEX[0] is None
    if began:
        core.copy_index_begin()
    try:
        groups = [(me, obs) for me, obs in common.by_mesh(common.targets(context)).items() if core.all_copies(me)]
        if not groups:
            return "No subdivided meshes in scope", None
        core.sync_logo_state([o for _me, obs in groups for o in obs])
        on = any(o.get("rb_off") for _, obs in groups for o in obs)      # something is off: switch all on
        total = sum(len(obs) for _, obs in groups)
        n = 0
        for me, obs in groups:
            for o in obs:
                if on:
                    o.pop("rb_off", None)
                    core.point_links([o], me, "view")
                    context.scene.mecsub.wt_compared = True
                else:
                    o["rb_off"] = True
                    o.data = me
                n += 1
                if n % 200 == 0:
                    yield n / total, f"subdivision {'on' if on else 'off'} {n} / {total}"
    finally:
        if began:
            core.copy_index_end()
    st = props.refresh_state(context)
    return (f"Renderbricker: subdivision {'on' if on else 'off'}"
            + (" (other objects outside the scope differ)" if st == "MIXED" else "")), 'INFO'


class MECSUB_OT_toggle(convert._Phased, bpy.types.Operator):
    bl_idname = "mecsub.toggle"
    bl_label = "Subdivision On/Off"
    bl_description = "Switch the links between the subdivided copy and the original mesh (viewport and render)"
    bl_options = {'REGISTER', 'UNDO'}
    label = "Subdivision"
    where = "toggle"

    def invoke(self, context, event):
        if bpy.app.background or context.window is None:
            return self.execute(context)
        return convert._Phased.invoke(self, context, event)

    def work(self, context):
        return toggle_steps(context)

    def phased_end(self, context, result, cancelled=False):
        if not result:
            return {'CANCELLED'}
        text, level = result
        if level is None:
            self.report({'WARNING'}, text)
            return {'CANCELLED'}
        self.report({'INFO'}, text)
        convert.redraw(context)
        return {'FINISHED'}


WORDS = ("with logo", "plain", "off")       # the summary's word for a stud state


def logos_text(name, rep, seconds):
    """The summary of a click on Studs."""
    def n_(n, one, many=None):
        return f"{n} {one if n == 1 else many or one + 's'}"
    st = int(rep.get("state", core.PLAIN if rep["off"] else core.LOGO))
    what = "studs" if st == core.OFF else "logos"
    if rep["objects"] or not rep["pending"]:
        text = f"{name}: studs {WORDS[st]} for {n_(rep['parts'], 'part')} ({n_(rep['objects'], 'object')})"
    else:
        text = f"{name}: studs {WORDS[st]}"
    if rep["none"]:
        text += f", {rep['none']} of them without {what}"
    if rep["cut"] and st == core.PLAIN:
        text += (f", {n_(rep['cut'], 'part keeps its logos', 'parts keep their logos')} (imported with Studs for Random "
                 f"Walk: no surface under the letters)")
    if rep.get("hollow"):
        text += (", 1 hollow stud stays" if rep["hollow"] == 1 else f", {rep['hollow']} hollow studs stay")
    if rep.get("open"):
        text += (", 1 stud stays (no closed surface under it)" if rep["open"] == 1 else
                 f", {rep['open']} studs stay (no closed surface under them)")
    more, less = rep.get("shared_more", 0), rep.get("shared_less", 0)
    if more and st > core.LOGO:
        text += (f", 1 object also lies in a collection with {what} and keeps them" if more == 1 else
                 f", {more} objects also lie in a collection with {what} and keep them")
    if less:
        text += (f", {n_(less, 'object stays', 'objects stay')} as {'it is' if less == 1 else 'they are'} "
                 f"(a collection around takes more away)")
    if rep["later"]:
        text += (f", {n_(rep['later'], f'part keeps its {what}', f'parts keep their {what}')} until the next Apply "
                 f"(bevelled by an older version)")
    if rep["linked"]:
        text += f", {n_(rep['linked'], 'copy', 'copies')} from the cache file"
    if rep["baked"]:
        text += f", {n_(rep['baked'], 'copy', 'copies')} baked"
    if rep["short"]:
        text += f", {n_(len(rep['short']), 'part')} skipped for memory ({', '.join(rep['short'][:3])})"
    if rep["pending"]:
        text += f", {n_(rep['pending'], 'part is', 'parts are')} not converted yet - Apply makes it so"
    return text + (f" ({seconds:.0f} s)" if seconds >= 1 else "")


STATES = {'LOGO': core.LOGO, 'PLAIN': core.PLAIN, 'OFF': core.OFF}


def logos_steps(context, index, state='NEXT'):
    """The stud state of one row of the collection list as steps (fraction, text): NEXT steps on Logo -> Plain -> Off
    -> Logo, LOGO / PLAIN / OFF set it - the state already set runs all the same (it finishes a stopped click).
    Returns (text, level) - level None: a warning, nothing was changed."""
    from . import edit
    s = context.scene.mecsub
    coll = s.collections[index].collection if 0 <= index < len(s.collections) else None
    if coll is None:
        return "Choose a collection first", None
    if coll.library is not None:
        return f"{coll.name} is linked from another file - make a library override of it first", None
    common.object_mode(context)
    edit._settings(context)                 # a missing copy with logos is baked with the panel's settings
    common.edge_settings(s)
    t0 = time.time()
    st = (core.stud_state(coll) + 1) % 3 if state == 'NEXT' else STATES[state]
    rep = yield from core.logo_steps(coll, st, keep_full=s.use_cache and bool(bpy.data.filepath))
    props.refresh_state(context)
    return logos_text(coll.name, rep, time.time() - t0), 'INFO'


class MECSUB_OT_studs(convert._Phased, bpy.types.Operator):
    bl_idname = "mecsub.studs"
    bl_label = "Studs"
    bl_options = {'REGISTER', 'UNDO'}
    label = "Studs"
    esc = True
    where = "studs"     # the bar in place of the row Studs below the list (maintainer 17.12.2026)
    index: bpy.props.IntProperty(name="Row", default=-1, options={'SKIP_SAVE', 'HIDDEN'})
    state: bpy.props.EnumProperty(name="State", default='NEXT', options={'SKIP_SAVE', 'HIDDEN'},
                                  items=(('NEXT', "Next", "Step on: Logo, Plain, Off"),
                                         ('LOGO', "Logo", "Studs with their logo, as imported"),
                                         ('PLAIN', "Plain", "Studs without the logo"),
                                         ('OFF', "Off", "No studs and no logos")))

    TIPS = {
        'NEXT': "Show and render the studs of the parts in this collection and its child collections with their logo, "
                "plain, or not at all. Each click steps on: Logo, Plain, Off. Without logos or studs a large scene "
                "needs less memory. A part that also lies in a collection that shows more of its studs keeps them",
        'LOGO': "Studs with their logo, as imported",
        'PLAIN': "Studs without the logo. A large scene needs less memory",
        'OFF': "No studs and no logos, for collections in the background. A large scene needs the least memory. A "
               "stud that would leave a hole stays",
    }

    @classmethod
    def description(cls, context, properties):
        return cls.TIPS.get(properties.state, cls.TIPS['NEXT'])

    def invoke(self, context, event):
        if bpy.app.background or context.window is None:
            return self.execute(context)
        return convert._Phased.invoke(self, context, event)

    def work(self, context):
        return logos_steps(context, self.index, self.state)

    def phased_end(self, context, result, cancelled=False):
        s = context.scene.mecsub
        if cancelled:                       # the switch is written; one undo step takes back what was done
            s.summary = "Studs: stopped - Apply finishes it"
            props.refresh_state(context)
            self.report({'WARNING'}, s.summary)
            return {'FINISHED'}
        text, level = result
        if level is None:
            self.report({'WARNING'}, text)
            return {'CANCELLED'}
        s.summary = text
        self.report({'INFO'}, text)
        convert.redraw(context)
        return {'FINISHED'}


BATCH = 200         # copies deleted per call of batch_remove: one pass over the file's data-blocks each


def remove_steps(context, whole):
    """Remove (the parts in scope) or Remove All (whole: the file) as steps (fraction, text); returns the summary.
    Faster than the loop before (Italian Riviera, 810 parts: 26 s): the copies go with bpy.data.batch_remove - every
    single meshes.remove searched the whole file for users -, the objects and the copies are looked up once
    (copy index, a map of the objects) instead of once per part."""
    common.object_mode(context)
    yield 0.0, "collecting the parts"
    # the whole file (UPDATES #15, run 220): objects of every scene, and the copies of parts whose objects were
    # deleted - before, they stayed with a fake user and kept the cache file linked
    if whole:
        obs = [o for o in bpy.data.objects if o.type == 'MESH' and o.data is not None and o.library is None
               and not core.is_master(o) and o.name != core.WORK_NAME]
    else:
        obs = common.targets(context)
    obs = [o for o in obs if not core.is_foreign_copy(o.data)]     # a linked model converted in its own file
    groups = common.by_mesh(obs)
    n = 0
    for me, gobs in groups.items():
        for o in gobs:
            core.unlink_instance(o)
            o.pop("rb_off", None)
            o.pop("rb_on", None)
            o.pop(core.NOLOGO, None)        # the collection keeps its switch: the next Apply follows it again
            o.data = me
            n += 1
            if n % 100 == 0:
                yield 0.15 * n / len(obs), f"objects back to their import {n} / {len(obs)}"
    back = kept = 0                     # linked parts: from the stand-in back to the linked mesh (rbcore/linked.py)
    for me, gobs in groups.items():
        if core.is_stand_in(me):
            b, k = core.restore_linked(me, gobs)
            back, kept = back + b, kept + k
    originals = set(groups)
    if whole:
        for m in bpy.data.meshes:
            if m.library is not None:
                continue
            if m.get("rb_original"):
                o = bpy.data.meshes.get((m["rb_original"], None))
                if o is not None:
                    originals.add(o)
            elif any(k.startswith("rb_") for k in m.keys()):
                originals.add(m)
    yield 0.15, "finding the copies"
    users, used = {}, set()                 # original's name -> objects showing it or a copy; meshes objects show
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.data is not None and not core.is_foreign_copy(o.data):
            used.add(o.data)
            users.setdefault(o.data.get("rb_original") or o.data.name, []).append(o)
    began = core._COPY_INDEX[0] is None
    if began:
        core.copy_index_begin()
    try:
        todo = []
        for me in originals:
            copies = core.all_copies(me)
            copies = copies + core.level0s(me)  # the imports without logos or studs are meshes of the part, no copies
            if not whole and any(c in used for c in copies):
                continue            # still used by objects outside the scope
            todo.append((me, copies))
        doomed = []
        for k, (me, copies) in enumerate(todo, 1):
            core.drop_cache_links(me, [o for o in users.get(me.name, ())
                                       if o.data == me or o.data.get("rb_original") == me.name])
            doomed += copies
            core.remove_master(me)
            for a in ("crease_edge", "crease_vert"):
                if me.attributes.get(a):
                    me.attributes.remove(me.attributes[a])
            if k % 50 == 0:
                yield 0.15 + 0.25 * k / len(todo), f"parts back to their import {k} / {len(todo)}"
        core.restore_shader_radius_of([me for me, _c in todo])     # the importer's own Bevel value (UPDATES #43)
        gone = []                           # stand-ins no object uses any more
        for me, _c in todo:
            stand = core.is_stand_in(me)
            for key in [key for key in me.keys() if key.startswith("rb_")]:
                if not (stand and key in core.LINKED_KEYS):     # a stand-in that stays keeps what it stands for
                    me.pop(key, None)
            me.use_fake_user = False
            if stand and me.users == 0:
                gone.append(me)
        removed = 0
        for i in range(0, len(doomed), BATCH):
            yield 0.4 + 0.55 * i / len(doomed), f"deleting the copies {i} / {len(doomed)}"
            bpy.data.batch_remove(doomed[i:i + BATCH])
            removed += len(doomed[i:i + BATCH])
        if gone:
            bpy.data.batch_remove(gone)
    finally:
        if began:
            core.copy_index_end()
    yield 0.95, "cleaning up"
    if whole:                          # copies whose original is gone, and the work scene
        left_over = [m for m in bpy.data.meshes if m.library is None and m.get("rb_original")
                     and m.users <= int(m.use_fake_user)]
        if left_over:
            bpy.data.batch_remove(left_over)
            removed += len(left_over)
        ws = bpy.data.scenes.get(core.WORK_SCENE)
        if ws is not None and ws != context.scene:
            core.remove_scene(ws)
    core.drop_unused_maps()            # bevel maps baked for copies that are gone now (UPDATES #40)
    core.drop_unused_switches()        # ... and the switches of bevelled copies (UPDATES #43)
    core.cleanup_libraries()
    left = sum(1 for m in bpy.data.meshes if m.get("rb_original") and not core.is_foreign_copy(m))
    return (f"Removed from {len(obs)} objects" + (" in the whole file" if whole else "")
            + f", {removed} copies deleted" + (f"; {left} copies stay (used outside the scope)" if left else "")
            + (f"; {back} linked part{'' if back == 1 else 's'} back on their linked mesh" if back else "")
            + (f"; {kept} linked part{'' if kept == 1 else 's'} keep{'s' if kept == 1 else ''} their local mesh"
               " (the linked mesh was not found)" if kept else ""))


class MECSUB_OT_remove(convert._Phased, bpy.types.Operator):
    bl_idname = "mecsub.remove"
    bl_label = "Remove"
    bl_options = {'REGISTER', 'UNDO'}
    label = "Remove"
    where = "remove"
    # Remove All (UPDATES #33; up to 1.2.7 the scope All): the whole file, after a question - it reaches every
    # model in it
    whole: bpy.props.BoolProperty(default=False, options={'SKIP_SAVE'})

    @classmethod
    def description(cls, context, properties):
        if properties.whole:
            return ("Every converted part of the file back to its import - all models, in every scene; copies of "
                    "parts deleted meanwhile go too and the cache file is released")
        return ("The parts in scope back to their import: links on the original meshes, copies and crease "
                "attributes removed")

    def invoke(self, context, event):
        if self.whole:
            return context.window_manager.invoke_confirm(
                self, event, title="Remove All",
                message="Take every converted part of this file back to its import - all models, in every scene?",
                confirm_text="Remove All", icon='WARNING')
        return self.start(context)

    def execute(self, context):
        if context.window is not None and not bpy.app.background and self.whole:
            return self.start(context)          # Remove All after its question: with the bar
        return convert._Phased.execute(self, context)

    def start(self, context):
        if bpy.app.background or context.window is None:
            return convert._Phased.execute(self, context)
        self.label = "Remove All" if self.whole else "Remove"
        return convert._Phased.invoke(self, context, None)

    def work(self, context):
        return remove_steps(context, self.whole)

    def phased_end(self, context, result, cancelled=False):
        s = context.scene.mecsub
        if result is not None:
            s.summary = result
        s.problems.clear()
        props.refresh_state(context)
        return {'FINISHED'}


# Blender's start collection, as the factory start file has it: (object name, type, data name)
START_OBJECTS = {("Cube", 'MESH', "Cube"), ("Camera", 'CAMERA', "Camera"), ("Light", 'LIGHT', "Light")}


def start_collection(scene):
    """The collection "Collection" of Blender's factory start - exactly Cube (a mesh of 8 points and 6 faces, never
    converted), Camera and Light with their start data, directly under the Scene Collection, not in the add-on's
    collection list - or None. Anything changed and it is not recognised, so Clear Scene never deletes a model or the
    user's own things (maintainer 2026-11-30: „Clear Scene bezieht sich nur auf die Collection beim ersten Start von
    Blender.“ - „Oder kann man klar die Start-Kollektion filtern?“)."""
    col = scene.collection.children.get("Collection")
    if col is None or col.library is not None or len(col.children):
        return None
    obs = list(col.objects)
    if {(o.name, o.type, o.data.name if o.data else None) for o in obs} != START_OBJECTS or len(obs) != 3:
        return None
    cube = col.objects["Cube"].data
    if len(cube.vertices) != 8 or len(cube.polygons) != 6 or any(k.startswith("rb_") for k in cube.keys()):
        return None
    s = getattr(scene, "mecsub", None)
    if s is not None and (s.collection == col or any(it.collection == col for it in s.collections)):
        return None
    return col


class MECSUB_OT_clear_scene(bpy.types.Operator):
    bl_idname = "mecsub.clear_scene"
    bl_label = "Clear Scene"
    bl_options = {'REGISTER', 'UNDO'}
    bl_description = ("Deletes Blender's start collection - the cube, the camera and the light of a new file - so "
                      "that the scene is clean for the import. Only there while that collection is unchanged; "
                      "models and your own objects are never touched")

    @classmethod
    def poll(cls, context):
        s = getattr(context.scene, "mecsub", None)
        return s is not None and not s.running and start_collection(context.scene) is not None

    def execute(self, context):
        col = start_collection(context.scene)
        if col is None:
            return {'CANCELLED'}
        obs = list(col.objects)
        data = [o.data for o in obs]
        mats = [m for o in obs if o.type == 'MESH' for m in o.data.materials if m is not None]
        bpy.data.batch_remove(obs + [col])
        bpy.data.batch_remove([d for d in data + mats if d.users == 0])
        context.scene.mecsub.summary = "Scene cleared: Blender's start collection (cube, camera, light) deleted"
        for area in (context.screen.areas if context.screen else ()):
            area.tag_redraw()
        return {'FINISHED'}


def move_cache_steps(context):
    """Move cache: the file and the link (core.move_cache_steps), then the scene is saved. Returns the summary."""
    import os
    old, new = yield from core.move_cache_steps()
    yield 0.9, "saving the scene"
    bpy.ops.wm.save_mainfile()
    return f"Cache moved: {os.path.basename(old)} -> {os.path.basename(new)}, scene saved"


class MECSUB_OT_move_cache(convert._Phased, bpy.types.Operator):
    bl_idname = "mecsub.move_cache"
    bl_label = "Move cache to this scene"
    bl_description = ("Move the cache file next to this scene and rename it <scene>_rbcache.blend, update the "
                      "link and save the scene (after Save As under another name or in another folder). The "
                      "scene file the cache belonged to before then shows its original meshes")
    label = "Move cache"
    where = "move_cache"

    @classmethod
    def poll(cls, context):
        st = core.cache_state()
        return bool(bpy.data.filepath) and st is not None and st[1] != st[2]

    def invoke(self, context, event):
        import os
        st = core.cache_state()
        if os.path.exists(st[2]):
            return context.window_manager.invoke_confirm(
                self, event, title="Move cache",
                message=f"{os.path.basename(st[2])} exists already and will be replaced. Continue?")
        return self.execute(context)

    def execute(self, context):
        if bpy.app.background or context.window is None:     # scripts: no timer, straight through
            try:
                return convert._Phased.execute(self, context)
            except Exception as e:
                return self.phased_end(context, None, error=str(e))
        return convert._Phased.invoke(self, context, None)

    def work(self, context):
        return move_cache_steps(context)

    def phased_end(self, context, result, cancelled=False, error=None):
        s = context.scene.mecsub
        if error is not None:
            s.summary = f"Moving the cache failed: {error}"
            self.report({'ERROR'}, "Renderbricker: " + s.summary)
            return {'CANCELLED'}
        s.summary = result
        self.report({'INFO'}, "Renderbricker: " + s.summary)
        return {'FINISHED'}


# ---------------------------------------------------------------- the cache after Save As (UPDATES #41)
# Save As under another name or in another folder leaves the cache file with the old scene. The panel has shown
# "Cache of another scene" with Move / Copy since run 63 - but only to those who look there. Now the add-on asks
# right after such a save (maintainer 2026-10-11: "Wenn der User selbst Save as über das offizielle Menü
# ausführt, kann man das auch abfangen, sobald er einen anderen Ort wählt?" - "so bauen, mit Frage nach Save As").
# It asks and does not choose: Move leaves the old scene without its cache, Copy takes the disk space twice.
# Save Copy does not change the open scene and asks nothing. Asked once per scene file and session; "Not now"
# leaves the box in the panel.
_CACHE_ASKED = set()        # (cache file, where it should lie) the question was shown for


def cache_question_due():
    """(cache file, where it should lie) when the scene links a cache file that exists and belongs to another
    scene file; None otherwise."""
    if not bpy.data.filepath:
        return None
    st = core.cache_state()
    if st is None or not st[3] or st[1] == st[2]:
        return None
    return st[1], st[2]


@bpy.app.handlers.persistent
def cache_after_save(*_args):
    """save_post: ask about the cache when the scene was saved somewhere else. A handler cannot open a dialog, a
    timer right after it can. Not while a run of the add-on saves, not in the background."""
    if bpy.app.background:
        return
    due = cache_question_due()
    if due is None or due in _CACHE_ASKED:
        return
    if any(getattr(sc, "mecsub", None) is not None and sc.mecsub.running for sc in bpy.data.scenes):
        return
    _CACHE_ASKED.add(due)
    bpy.app.timers.register(_ask_cache, first_interval=0.3)


def _ask_cache():
    from . import edit
    if cache_question_due() is not None:
        try:
            with bpy.context.temp_override(**edit._context_override()):
                bpy.ops.mecsub.cache_after_save('INVOKE_DEFAULT')
        except Exception:
            import traceback
            traceback.print_exc()
    return None


class MECSUB_OT_cache_after_save(bpy.types.Operator):
    bl_idname = "mecsub.cache_after_save"
    bl_label = "Cache File"
    bl_description = ("The scene was saved under another name or in another folder: move or copy the cache file "
                      "to it, or decide later")
    bl_options = {'INTERNAL'}
    choice: EnumProperty(
        name="Cache",
        items=[('MOVE', "Move Cache Here", "The cache file goes to this scene; the scene file it belonged to "
                                           "before then shows its original meshes"),
               ('COPY', "Copy Cache Here", "Both scene files keep a cache of their own - needs the disk space "
                                           "of a second cache"),
               ('LATER', "Not now", "Nothing happens; the panel keeps offering Move Cache Here and Copy cache "
                                    "here")],
        default='LATER', options={'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return cache_question_due() is not None

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=440, title="Renderbricker: the cache file")

    def draw(self, context):
        import os
        due = cache_question_due()
        L = self.layout
        col = L.column(align=True)
        col.label(text=f"The scene was saved as {os.path.basename(bpy.data.filepath)}.")
        if due:                             # the names on lines of their own: long ones are not cut short
            col.label(text="Its smoothed parts are still in the cache file of the scene it was before:")
            col.label(text=os.path.basename(due[0]))
        L.column(align=True).prop(self, "choice", expand=True)
        col = L.column(align=True)
        col.scale_y = 0.8
        col.label(text="Move: the scene it was before then shows its original meshes.")
        col.label(text="Copy: both scenes keep a cache - twice the disk space.")

    def execute(self, context):
        if self.choice == 'MOVE':
            bpy.ops.mecsub.move_cache('INVOKE_DEFAULT')
        elif self.choice == 'COPY':         # its own question only when a file would be replaced
            import os
            due = cache_question_due()
            bpy.ops.mecsub.copy_cache('INVOKE_DEFAULT' if due and os.path.exists(due[1]) else 'EXEC_DEFAULT')
        else:
            context.scene.mecsub.summary = ("The cache file still belongs to the scene this one was saved from - "
                                            "the panel offers Move Cache Here and Copy Cache Here")
            convert.redraw(context)
        return {'FINISHED'}


class MECSUB_OT_cache_switch(bpy.types.Operator):
    bl_idname = "mecsub.cache_switch"
    bl_label = "Switch the cache"
    bl_description = ("Cache on: write the copies into <scene>_rbcache.blend and link them. Cache off: take the "
                      "copies from the cache into the scene file")
    target: bpy.props.BoolProperty()
    save_after: bpy.props.BoolProperty(default=False, options={'SKIP_SAVE'})    # automatic update after a save (#18)
    _timer = None

    def invoke(self, context, event):
        import os
        n = len([m for m in bpy.data.meshes if m.get("rb_original") and m.library is None and m.get("rb_level", 1)
                 and not core.is_foreign_copy(m)])
        if self.target:
            if not bpy.data.filepath:
                self.report({'INFO'}, "Save the scene first: the cache file lies next to it - continues after saving")
                widgets.continue_after_save(context, "mecsub.cache_switch", target=True)
                bpy.ops.wm.save_as_mainfile('INVOKE_DEFAULT', filepath=widgets.save_as_name(context))
                return {'CANCELLED'}
            from . import edit
            left = edit.uncached(context) if core.cache_state() is not None else []
            if left:                            # "Update Cache" after editing parts (UPDATES #18)
                msg = (f"Write the {len(left)} {edit.uncached_word()} part{'s' if len(left) != 1 else ''} into "
                       f"{os.path.basename(core.cache_path_for(bpy.data.filepath))}? The other copies are carried "
                       f"over unchanged, nothing is converted again")
            else:
                msg = (f"Write the {n} subdivided copies into {os.path.basename(core.cache_path_for(bpy.data.filepath))} "
                       f"and link them? The scene file gets about as small as the import")
        else:
            st = core.cache_state()
            if st is None:                     # no cache linked: only the setting
                return self.execute(context)
            size = os.path.getsize(st[1]) / 1e9 if st[3] else 0
            msg = (f"Take the subdivided copies from {os.path.basename(st[1])} into the scene file? "
                   f"The scene file grows by about {size:.1f} GB (compressed); the cache file stays on disk")
        return context.window_manager.invoke_confirm(self, event, title="Cache file", message=msg)

    def execute(self, context):
        s = context.scene.mecsub
        self.phase = 0
        s.running, s.progress, s.progress_text = True, 0.0, ("writing the cache file" if self.target
                                                             else "taking the copies into the scene")
        context.workspace.status_text_set(f"Renderbricker: {s.progress_text} ...")
        wm = context.window_manager
        self._timer = wm.event_timer_add(0.1, window=context.window)
        wm.modal_handler_add(self)
        convert.redraw(context)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        if event.type != 'TIMER':
            return {'RUNNING_MODAL'}
        if self.phase == 0:                    # the text is on screen now
            self.phase = 1
            return {'RUNNING_MODAL'}
        s = context.scene.mecsub
        if self.phase == 1:                    # stepped, with a progress bar (run 69)
            if not hasattr(self, "gen"):
                self.t0 = time.time()
                try:
                    if self.target:
                        props._SWITCHING[0] = True
                        try:
                            s.use_cache = True          # write_cache follows the setting
                        finally:
                            props._SWITCHING[0] = False
                        self.path = core.cache_path_for(bpy.data.filepath)
                        self.gen = core.write_cache_steps(self.path)
                    else:
                        self.gen = core.embed_cache_steps()
                except Exception as e:
                    self.gen, self.fail = None, e
            if getattr(self, "gen", None) is not None:
                try:
                    done, st = convert.step_gen(self.gen, convert.work_budget(self, 0.1))
                except Exception as e:
                    import traceback
                    traceback.print_exc()
                    done, st, self.fail = True, None, e
                if not done:
                    convert.show_step(context, "cache", st)
                    convert.tick_done(self)
                    return {'RUNNING_MODAL'}
                self.result = st
            self.phase = 2
        t0 = self.t0
        err = None
        def setting(value):
            props._SWITCHING[0] = True
            try:
                s.use_cache = value
            finally:
                props._SWITCHING[0] = False
        import os
        if getattr(self, "fail", None) is not None:
            err = f"{type(self.fail).__name__}: {self.fail}"
            text = f"Cache switch failed: {err}"
        elif self.target:
            text = f"Cache on, {self.result} copies in {os.path.basename(self.path)} ({time.time() - t0:.0f} s)"
        else:
            text = f"Cache off: {self.result} copies taken into the scene - save the scene to keep them"
        convert.phase("cache on" if self.target else "cache off", t0)
        context.window_manager.event_timer_remove(self._timer)
        setting(self.target if err is None else not self.target)
        s.running = False
        s.summary = text if self.target else text + f" ({time.time() - t0:.0f} s)"
        context.workspace.status_text_set(None)
        if self.save_after:                    # the automatic update after a save: save the linked state too
            from . import edit
            try:
                if err is None and bpy.data.filepath:
                    s.summary = "Edited parts written into the cache, scene saved - " + s.summary
                    bpy.ops.wm.save_mainfile()
            finally:
                edit._CACHING[0] = False
        self.report({'ERROR'} if err else {'INFO'}, "Renderbricker: " + s.summary)
        convert.redraw(context)
        return {'FINISHED'}


class MECSUB_OT_render_scene(bpy.types.Operator):
    bl_idname = "mecsub.render_scene"
    bl_label = "Save Render Scene"
    bl_description = ("Write <scene>_render.blend next to the scene, for rendering on a computer without Renderbricker "
                      "(a render farm): every converted part at the render level, the parts and their materials inside "
                      "the file - it needs neither the add-on nor the cache file. This scene stays as it is; click "
                      "again after changes. Esc cancels")
    _timer = None

    @classmethod
    def poll(cls, context):
        if not bpy.data.filepath:
            cls.poll_message_set("Save the scene first - the render scene is written next to it")
            return False
        return True

    def invoke(self, context, event):
        import os
        if not self._converted():
            return self.execute(context)
        out = core.render_scene_path(bpy.data.filepath)
        st = core.cache_state()
        size = os.path.getsize(st[1]) / 1e9 if st is not None and st[3] else 0
        msg = (f"Write {os.path.basename(out)} with all parts at the render level inside"
               + (f" (about {size:.1f} GB)" if size >= 0.1 else "") + "? It renders without Renderbricker; this "
               "scene stays as it is" + (". The existing file is replaced" if os.path.exists(out) else "")
               + (". Edges changed since the last Apply: the file would show the old edges - Apply first"
                  if widgets.edges_pending(context) == "convert" else ""))
        return context.window_manager.invoke_confirm(self, event, title="Render scene", message=msg)

    @staticmethod
    def _converted():
        return any(m.get("rb_original") and m.get("rb_level", 1) and not core.is_foreign_copy(m)
                   for m in bpy.data.meshes)

    def execute(self, context):
        from . import edit
        if not self._converted():
            self.report({'WARNING'}, "Nothing converted yet - Apply first")
            return {'CANCELLED'}
        common.object_mode(context)
        s = context.scene.mecsub
        self.t0, self.fail, self.result = time.time(), None, None
        edit._CACHING[0] = True                 # the copy written for the helper Blender is no save of the scene
        self.gen = core.render_scene_steps()
        if bpy.app.background or context.window is None:     # scripts: no timer, straight through
            try:
                self.result = core.run_steps(self.gen)
            except Exception as e:
                self.fail = e
            return self._end(context)
        s.running, s.progress, s.progress_text = True, 0.0, "preparing the render scene"
        context.workspace.status_text_set(f"Renderbricker: {s.progress_text} ...")
        wm = context.window_manager
        self._timer = wm.event_timer_add(0.1, window=context.window)
        wm.modal_handler_add(self)
        convert.redraw(context)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        if event.type == 'ESC':
            self.gen.close()                    # stops the helper Blender, removes its working files
            self.fail = "stopped"
            return self._end(context)
        if event.type != 'TIMER':
            return {'RUNNING_MODAL'}
        try:
            done, st = convert.step_gen(self.gen, convert.work_budget(self, 0.1))
        except Exception as e:
            import traceback
            traceback.print_exc()
            done, st, self.fail = True, None, e
        if not done:
            convert.show_step(context, "render scene", st)
            convert.tick_done(self)
            return {'RUNNING_MODAL'}
        self.result = st
        return self._end(context)

    def _end(self, context):
        import os
        from . import edit
        edit._CACHING[0] = False
        s = context.scene.mecsub
        if self._timer is not None:
            context.window_manager.event_timer_remove(self._timer)
        s.running = False
        if context.workspace is not None:
            context.workspace.status_text_set(None)
        if self.fail is not None:
            s.summary = ("Render scene stopped - nothing written" if self.fail == "stopped"
                         else f"Render scene failed: {self.fail}")
        else:
            r = self.result
            size = f"{r['size'] / 1e9:.2f} GB" if r['size'] >= 1e8 else f"{r['size'] / 1e6:.1f} MB"
            s.summary = (f"Render scene written: {os.path.basename(r['path'])} ({size}), {r['objects']} objects at the "
                         f"render level, parts and materials inside - renders without Renderbricker and without "
                         f"the cache file ({convert.fmt_time(time.time() - self.t0)})")
        convert.phase("render scene", self.t0)
        self.report({'ERROR'} if self.fail not in (None, "stopped") else {'INFO'}, "Renderbricker: " + s.summary)
        convert.redraw(context)
        return {'CANCELLED'} if self.fail is not None else {'FINISHED'}


class MECSUB_OT_copy_cache(bpy.types.Operator):
    bl_idname = "mecsub.copy_cache"
    bl_label = "Copy cache to this scene"
    bl_description = ("Copy the cache file next to this scene as <scene>_rbcache.blend, link the copy and save "
                      "the scene - both scene files keep a cache of their own (needs the disk space of a "
                      "second cache). Esc cancels")
    _timer = None

    @classmethod
    def poll(cls, context):
        st = core.cache_state()
        return bool(bpy.data.filepath) and st is not None and st[1] != st[2] and st[3]

    def invoke(self, context, event):
        import os
        st = core.cache_state()
        size = os.path.getsize(st[1]) / 1e9
        extra = (f" {os.path.basename(st[2])} exists already and will be replaced." if os.path.exists(st[2]) else "")
        return context.window_manager.invoke_confirm(
            self, event, title="Copy cache",
            message=f"Copy {os.path.basename(st[1])} ({size:.1f} GB) next to this scene?{extra}")

    def execute(self, context):
        import threading
        st = core.cache_state()
        self.lib, self.src, self.dst = st[0], st[1], st[2]
        self.tmp = self.dst + ".copying"
        self.total = max(1, __import__("os").path.getsize(self.src))
        self.done_bytes, self.failed, self.stop = 0, None, False

        def copy():                              # plain file copy in a thread, no Blender data
            try:
                with open(self.src, "rb") as fi, open(self.tmp, "wb") as fo:
                    while not self.stop:
                        b = fi.read(16 << 20)
                        if not b:
                            break
                        fo.write(b)
                        self.done_bytes += len(b)
            except Exception as e:
                self.failed = e

        self.thread = threading.Thread(target=copy, daemon=True)
        self.thread.start()
        s = context.scene.mecsub
        s.running, s.progress, s.progress_text = True, 0.0, "copying the cache file"
        wm = context.window_manager
        self._timer = wm.event_timer_add(0.25, window=context.window)
        wm.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        import os
        s = context.scene.mecsub
        if event.type == 'ESC':
            self.stop = True
            self.thread.join()
            if os.path.exists(self.tmp):
                os.remove(self.tmp)
            return self._end(context, "Copy of the cache cancelled")
        if event.type != 'TIMER':
            return {'RUNNING_MODAL'}
        if not getattr(self, "linking", False):      # the link text stays for its tick
            s.progress = self.done_bytes / self.total
            s.progress_text = f"copying the cache file {self.done_bytes / 1e9:.1f} / {self.total / 1e9:.1f} GB"
            context.workspace.status_text_set(f"Renderbricker: {s.progress_text}   (Esc: cancel)")
            convert.redraw(context)
        if self.thread.is_alive():
            return {'RUNNING_MODAL'}
        if self.failed is not None:
            if os.path.exists(self.tmp):
                os.remove(self.tmp)
            return self._end(context, f"Copy of the cache failed: {self.failed}", error=True)
        if not getattr(self, "linking", False):      # one tick with the text on screen first
            self.linking = True
            s.progress = 0.99
            s.progress_text = convert.link_text(self.tmp) + " ..."
            context.workspace.status_text_set(f"Renderbricker: {s.progress_text}")
            convert.redraw(context)
            return {'RUNNING_MODAL'}
        os.replace(self.tmp, self.dst)
        core.relink_cache(self.lib, self.dst)
        bpy.ops.wm.save_mainfile()
        return self._end(context, f"Cache copied: {os.path.basename(self.src)} -> {os.path.basename(self.dst)}, "
                                  f"scene saved (the other scene keeps {os.path.basename(self.src)})")

    def _end(self, context, text, error=False):
        s = context.scene.mecsub
        context.window_manager.event_timer_remove(self._timer)
        s.running = False
        context.workspace.status_text_set(None)
        s.summary = text
        self.report({'ERROR'} if error else {'INFO'}, "Renderbricker: " + text)
        convert.redraw(context)
        return {'CANCELLED'} if error else {'FINISHED'}


class MECSUB_OT_select(bpy.types.Operator):
    bl_idname = "mecsub.select"
    bl_label = "Select"
    bl_description = "Select and frame this object"
    obj: StringProperty()

    def execute(self, context):
        ob = context.scene.objects.get(self.obj)
        if not ob:
            return {'CANCELLED'}
        for o in context.selected_objects:
            o.select_set(False)
        ob.select_set(True); context.view_layer.objects.active = ob
        try:
            bpy.ops.view3d.view_selected()
        except RuntimeError:
            pass
        return {'FINISHED'}


class MECSUB_OT_headless(bpy.types.Operator):
    bl_idname = "mecsub.headless"
    bl_label = "Convert Headless"
    bl_description = (" ".join(common.HEADLESS_ABOUT) + " The scene is saved first; the new file is "
                      "<scene>_subdiv_<add-on version>.blend next to it. The start script written beside it (.bat on "
                      "Windows, .command on macOS, .sh on Linux) can be run again by hand")

    # UPDATES #68 (maintainer 2026-11-12, after the test on a 16 GB Mac): „Die headless Option sollte eine Abfrage
    # anbieten, ob man Blender schließen möchte." - „Blender schließen und nach Abschluss wieder öffnen und das
    # Ergebnis laden. Das wäre elegant." The open scene keeps its memory while the console converts; closed, the
    # conversion gets it. The start script waits until this Blender has ended, then converts, then opens the result.
    close_blender: bpy.props.BoolProperty(
        name=common.HEADLESS_CLOSE, default=False, description=common.HEADLESS_CLOSE_WHY)

    def invoke(self, context, event):
        if not bpy.data.filepath:
            self.report({'INFO'}, "Save the scene first - Convert Headless continues after saving")
            widgets.continue_after_save(context, "mecsub.headless")
            return bpy.ops.wm.save_as_mainfile('INVOKE_DEFAULT', filepath=widgets.save_as_name(context))
        # Close Blender on by default (maintainer 2026-11-30: „Headless "Close Blender ..." sollte aktiviert sein.“) -
        # the conversion gets the memory Blender holds, and the result opens when it is done
        self.close_blender = True
        # a dialog of its own: the question of invoke_confirm is one line, and with the sentence about what
        # Convert Headless does it grew wider than the Blender window (seen in the tutorial pictures, run 271)
        return context.window_manager.invoke_props_dialog(self, width=460, title="Convert Headless",
                                                          confirm_text="Continue")

    def draw(self, context):
        import textwrap
        col = self.layout.column(align=True)
        col.scale_y = 0.85
        for sentence in common.HEADLESS_ABOUT:
            for line in textwrap.wrap(sentence, 62):
                col.label(text=line)
        self.layout.prop(self, "close_blender")
        col = self.layout.column(align=True)
        col.scale_y = 0.85
        col.active = self.close_blender
        for line in textwrap.wrap(common.HEADLESS_CLOSE_WHY, 62):
            col.label(text=line)
        self.layout.label(text="The scene is saved now. Continue?")

    def execute(self, context):
        import os
        common.object_mode(context)
        if not common.targets(context):
            self.report({'WARNING'}, props.scope_empty_text(context))
            return {'CANCELLED'}
        if bpy.data.is_dirty:
            bpy.ops.wm.save_mainfile()
        blend = bpy.data.filepath
        folder, stem = os.path.dirname(blend), os.path.splitext(os.path.basename(blend))[0]
        tag = common.VERSION.replace(".", "-")
        name, k = f"{stem}_subdiv_{tag}", 1
        while os.path.exists(os.path.join(folder, name + ".blend")):   # never overwrite an earlier result
            k += 1
            name = f"{stem}_subdiv_{tag}_{k}"
        out = os.path.join(folder, name + ".blend")
        s = context.scene.mecsub
        args = headless_args(context, out)
        close = bool(self.close_blender)
        script = write_headless_script(os.path.join(folder, name), stem, blend, out, args,
                                       wait_pid=os.getpid() if close else None, reopen=close)
        how = start_script(script)
        s.summary = (f"Headless conversion started in a terminal: {os.path.basename(script)}, result: {os.path.basename(out)}"
                     if how else f"Start script written, run it in a terminal: {script}")
        self.report({'INFO'}, "Renderbricker: " + s.summary)
        if close and how:                    # only when a terminal runs it - else Blender stays open
            bpy.ops.wm.save_mainfile()       # the summary changed the scene: saved, so quitting asks nothing
            bpy.app.timers.register(quit_blender, first_interval=0.5)
        return {'FINISHED'}


def memory_is_short(context):
    """The tick *Close Blender* is preset when the free memory would not hold the largest part in scope at the
    render level together with the reserve for the rest of the computer (rbcore memory.py) - as on a 16 GB Mac with
    Italian Riviera's baseplate (UPDATES #65, #68: 9 GB needed, 6 GB free)."""
    try:
        free = core.free_memory_gb()
        if free is None:
            return False
        level = max(2, context.scene.mecsub.render_level)
        meshes = {core.original_of(o.data) for o in common.targets(context) if o.type == 'MESH'}
        largest = max((core.memory_need_gb(me, level) for me in meshes), default=0.0)
        return largest + core.reserve_gb() > free
    except Exception:   # noqa: BLE001 - only a preset: without a reading the tick stays off
        return False


def quit_blender():
    """Quit this Blender (Convert Headless with *Close Blender*); a function of its own so tests can replace it."""
    bpy.ops.wm.quit_blender()
    return None


def headless_args(context, out):
    """Blender's arguments for the headless conversion of the saved scene into `out`. The objects in scope go to
    <out>_objects.json (--objects): only they are converted, everything else stays as it is (UPDATES #24,
    maintainer 2026-10-10; always, since the scope All is gone - #33)."""
    import os, json
    s = context.scene.mecsub
    args = ["-b", "--factory-startup", bpy.data.filepath, "--python",
            os.path.join(os.path.dirname(__file__), "rbcore", "run.py"),
            "--", out, "--view-level", str(s.view_level), "--render-level", str(s.render_level),
            "--shading", "mecabricks" if s.variant == 'A' else "geometric", "--jobs", "auto",
            "--low-memory", s.low_memory.lower(),
            "--smooth-maps", "1" if props.maps_on(s) else "0",
            "--edges", "bevel" if s.edges == 'BEVEL' else "shader", "--edge-radius", f"{s.edge_radius:.3f}",
            "--bevel-segments", str(s.bevel_segments),
            "--bevel-shader", "1" if s.edges == 'BEVEL' and s.edge_shader_too else "0"]
    listing = os.path.splitext(out)[0] + "_objects.json"
    with open(listing, "w", encoding="utf-8") as fh:
        json.dump(sorted(o.name for o in common.targets(context)), fh, ensure_ascii=False)
    args += ["--objects", listing]
    if s.use_cache:
        args += ["--cache", core.cache_path_for(out)]
    if s.use_log:
        args += ["--log", logfile.log_path()]
    return args


# lines of the conversion worth showing in the terminal (the rest is Blender's own output)
HEADLESS_SHOW = ("PROGRESS", "SKIP", "SAVED", "Error", "Traceback", "MESHES", "JOBS", "MERGE", "CACHE", "CAMERA",
                 "RETIRE", "CLEAN", "PEAK", "MEMORY", "SEGMENT")


def write_headless_script(base, stem, blend, out, args, wait_pid=None, reopen=False):
    """Start script for the headless conversion: <base>.bat (Windows), .command (macOS), .sh (Linux).
    wait_pid: the script first waits until that process (the Blender that wrote it and quits, UPDATES #68) has
    ended, so the conversion's memory plan counts the memory it freed. reopen: after a written result the same
    Blender is started with it; after a failure nothing is opened and the console keeps the message."""
    import os, sys, shlex
    blender = bpy.app.binary_path
    head = f"Renderbricker {common.VERSION}: converting"
    wait_text = "Waiting until Blender has closed ..."
    if sys.platform.startswith("win"):
        q = lambda x: '"' + x.replace("%", "%%") + '"'
        lines = ["@echo off", "chcp 65001 >nul", f"title Renderbricker {common.VERSION} headless: {stem}"]
        lines += [f"echo {line}" for line in common.HEADLESS_ABOUT] + ["echo."]
        if wait_pid:
            # findstr, not find: with Git for Windows on the PATH "find" can be its Unix find, which matched
            # nothing and the loop did not wait (measured 12.11.2026); the process id stands between spaces
            lines += [f"echo {wait_text}", ":wait_blender",
                      f'tasklist /FI "PID eq {int(wait_pid)}" /NH 2>nul | findstr /C:" {int(wait_pid)} " >nul '
                      "&& (timeout /t 1 /nobreak >nul & goto wait_blender)", "echo."]
        done = f"echo Done: {q(out)}"
        if reopen:
            done += f" & echo Opening the result in Blender ... & start \"\" {q(blender)} {q(out)}"
        lines += [f"echo {head} {q(blend)}", f"echo Result: {q(out)}", "echo.",
                 " ".join([q(blender)] + [q(a) if (" " in a or os.sep in a) else a for a in args])
                 + " 2>&1 | findstr /B " + " ".join(f'/C:"{w}"' for w in HEADLESS_SHOW),
                 "echo.", f"if exist {q(out)} ({done}) else (echo FAILED - no result written)", "pause"]
        path = base + ".bat"
        with open(path, "w", encoding="utf-8", newline="\r\n") as fh:
            fh.write("\n".join(lines) + "\n")
        return path
    path = base + (".command" if sys.platform == "darwin" else ".sh")
    lines = ["#!/bin/sh", f"# Renderbricker {common.VERSION} headless conversion of {stem}"]
    lines += [f"echo {shlex.quote(line)}" for line in common.HEADLESS_ABOUT] + ["echo"]
    if wait_pid:
        lines += [f"echo {shlex.quote(wait_text)}",
                  f"while kill -0 {int(wait_pid)} 2>/dev/null; do sleep 1; done", "echo"]
    done = f"echo {shlex.quote('Done: ' + out)}"
    if reopen:
        done += "; echo 'Opening the result in Blender ...'; " + reopen_command(blender, out, sys.platform)
    lines += [f"echo {shlex.quote(head + ' ' + blend)}", f"echo {shlex.quote('Result: ' + out)}", "echo",
             " ".join(shlex.quote(a) for a in [blender] + args)
             + " 2>&1 | grep -E " + shlex.quote("^(" + "|".join(HEADLESS_SHOW) + ")"),
             "echo", f"if [ -f {shlex.quote(out)} ]; then {done}; "
             "else echo 'FAILED - no result written'; fi",
             "printf 'Press Enter to close. '", "read _"]
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    os.chmod(path, 0o755)
    return path


def reopen_command(blender, out, platform):
    """The shell line of a .command / .sh that opens the result in Blender after the conversion. macOS: through
    Launch Services (open -n -a <Blender.app> --args <file>) - a Blender started from the Terminal's shell, even with
    nohup, did not come up with the result (maintainer 2026-11-30, iMac: „Wenn der Headless beendet ist, dann startet
    auf dem Mac Blender nicht und lädt das Resultat“). Linux: nohup, the result stays open when the terminal closes."""
    import shlex
    if platform == "darwin":
        k = blender.find(".app/Contents/MacOS/")
        if k > 0:
            return f"open -n -a {shlex.quote(blender[:k + 4])} --args {shlex.quote(out)}"
    return f"nohup {shlex.quote(blender)} {shlex.quote(out)} >/dev/null 2>&1 &"


def start_script(path):
    """Run a start script in a terminal window. Windows: its own console; macOS: Terminal; Linux: the
    first terminal found. Returns how it was started, or None when no terminal was found (the user
    runs it by hand)."""
    import os, sys, shutil, subprocess
    if sys.platform.startswith("win"):
        os.startfile(path)
        return "console"
    if sys.platform == "darwin":
        subprocess.Popen(["open", "-a", "Terminal", path])
        return "Terminal"
    for term, pre in (("x-terminal-emulator", ["-e"]), ("gnome-terminal", ["--"]), ("konsole", ["-e"]),
                      ("xfce4-terminal", ["-x"]), ("kitty", []), ("alacritty", ["-e"]), ("xterm", ["-e"])):
        exe = shutil.which(term)
        if exe:
            subprocess.Popen([exe] + pre + [path], start_new_session=True)
            return term
    return None
