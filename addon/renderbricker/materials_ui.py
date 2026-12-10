"""Materials: Mecabricks, Physicalbricks or MMUA for every Mecabricks material of the file (UPDATES #59, #78).

The row below Import from Mecabricks, its options in mode Physicalbricks and the sub-panels Print and Parts Jitter.
The work is the vendored Physicalbricks library's (renderbricker.physicalbricks): this module calls only its registry
(acting, switch, settings_of), switch.has_import() and reads AVAILABLE and EFFECTS of its own copy. The material mode
changes only by the buttons. After an import into a file in Physicalbricks (import_watch) after_import brings the new
materials in line - the importer's duplicates merged, the new ones switched and named, with the bar (plan
material-names, task 7). MMUA - the user's installed MecaMatUpgrader Advanced on copies - is mmua.py; here are only
its button, bar and undo step. Physicalbricks Colors (mb_colors.py) runs with the same bar: MECSUB_OT_pb_colors,
started by the panel's tick box (colors_from_panel)."""
import json
import sys
import time

import bpy

from . import mb_colors, mmua

NO_MODEL = "No Mecabricks model in the file"
NEEDS_5 = "Physicalbricks needs Blender 5.0+"
MODES = (("MECABRICKS", "Mecabricks", "The original Mecabricks materials"),
         ("MMUA", "MMUA", mmua.TIP),            # the maintainer, 03.12.2026: „Mecabricks | MMUA | Physicalbricks.“
         ("PHYSICAL", "Physicalbricks", "Physically based LEGO materials: ABS with subsurface scattering, glass with "
                                        "absorption in the volume, rubber, pearl, metal, glitter, speckle, opal "
                                        "(Blender 5.0+)"))


def lib():
    """The vendored library, looked up at call time: enabling the add-on again imports it anew."""
    return sys.modules[__package__ + ".physicalbricks"]


def settings(scene):
    """The scene's settings object as the acting copy's host gives it (Dev's when Dev is enabled), or None."""
    try:
        return lib().registry.settings_of(scene)
    except (KeyError, AttributeError):
        return None


def burley_only(scene):
    """Physicalbricks in Renderbricker always uses Burley: the choice Burley | Random Walk is out of the panel for now
    (the maintainer, 15.11.2026: „Vorerst weg“ - Random Walk shows dark rings at the stud feet with Mecabricks' leaning
    custom normals, Renderbricks run 108, and Renderbricker cannot cut the stud feet). The library's setting stays and
    is only set here, so the choice can come back by drawing it again. A Random Walk the scene holds (a Dev file
    opened here) becomes Burley on the switch to Physicalbricks - with no choice shown it would be a hidden state
    with those rings. Only Renderbricker's own settings (scene.rb_phys): with Dev enabled the settings are Dev's
    mb_fx, whose panel offers the choice and which cuts the stud feet itself - left as they are."""
    s = settings(scene)
    own = getattr(scene, "rb_phys", None)
    if s is not None and own is not None and s == own and s.physical_subsurface != 'BURLEY':
        s.physical_subsurface = 'BURLEY'


# the maintainer, 26.11.2026: „2 mm ist unser Standardwert. SSS (mm) ist der Basiswert für alle.“
SSS_DEFAULT_MM = 2.0
SSS_DEFAULT_SET = "renderbricker_sss_default"


def sss_default(scene):
    """The first switch of a scene to Physicalbricks sets SSS (mm) to 2 mm (factor 2 / 3 with the records' 3 mm); the
    scene remembers it, so a value set afterwards - by the factor or the mm field - stays at every later switch."""
    if scene.get(SSS_DEFAULT_SET):
        return
    s = settings(scene)
    groups = sss_groups()
    if s is None or not groups or not hasattr(s, "sss_factor"):
        return
    s.sss_factor = SSS_DEFAULT_MM / groups[0][0]
    scene[SSS_DEFAULT_SET] = True


# The switch in slices with a bar in place of the two buttons (maintainer 26.11.2026: „Wir machen den Balken ...
# Stabilität hat Prio“; rule for all add-ons: a bar for every longer operation, redrawn at most every 0.1-0.2 s).
# The state is a module variable, never a scene property: not saved, not in the undo step.
SLICE = 1.0             # seconds of work per timer event: after every event Blender updates the viewport (about
                        # 0.23 s on Italian_Riviera, 709 materials) - 1 s keeps it near +10 % (0.12 s: +150 %,
                        # 0.5 s: +28 %; maintainer 26.11.2026: "Jede Sekunde")
TIMER = 0.01            # the window timer's interval
STALE = 2.0             # a run without a slice for this long counts as dead: the panel shows the buttons again
RUN = None              # the SwitchRun in progress
LAST = {}               # ticks, seconds and result of the last finished run (tests, measurements)
_LATER = []             # names of an import that came while a switch or Apply ran: reconciled with the next import


class SwitchRun:
    """One switch in progress: the library's generator of (done, total) and where it stands."""

    def __init__(self, mode, steps):
        self.mode, self.steps = mode, steps
        self.done = self.total = self.ticks = 0
        self.label = None                       # what the bar says when a step names it (MMUA)
        self.result = None
        self.aborted = False
        self.started = self.stamp = time.perf_counter()

    def advance(self, budget):
        """At least one step, more until `budget` seconds have passed; True when the switch ended (result set). An
        exception of the library passes through."""
        self.ticks += 1
        end = time.perf_counter() + budget
        try:
            while True:
                step = next(self.steps)
                self.done, self.total = step[:2]
                self.label = step[2] if len(step) > 2 else None
                if time.perf_counter() >= end:
                    return False
        except StopIteration as stop:
            self.result = stop.value
            return True
        finally:
            self.stamp = time.perf_counter()


def _guard(*_args):
    """undo_pre / redo_pre / load_pre: the generator holds materials that would be stale afterwards - the run stops."""
    if RUN is not None:
        RUN.aborted = True
        mmua.dead()


def begin(mode, steps=None):
    """A SwitchRun over `steps`, else through the acting copy's stepwise switch; None when there are none (an older
    copy without it: switch in one call)."""
    global RUN
    if steps is None:
        stepwise = getattr(lib().registry, "switch_steps", None)
        steps = stepwise(mode) if stepwise is not None else None
    if steps is None:
        return None
    RUN = SwitchRun(mode, steps)
    for handlers in (bpy.app.handlers.undo_pre, bpy.app.handlers.redo_pre, bpy.app.handlers.load_pre):
        if _guard not in handlers:
            handlers.append(_guard)
    return RUN


def end_run():
    """Close the run's generator, take the guards away, keep its numbers in LAST. Harmless when called twice."""
    global RUN
    for handlers in (bpy.app.handlers.undo_pre, bpy.app.handlers.redo_pre, bpy.app.handlers.load_pre):
        while _guard in handlers:
            handlers.remove(_guard)
    run, RUN = RUN, None
    # the panel's answer to "a model in the file?" may come from a redraw in the middle of the run, when the trees
    # were half rebuilt; the number of materials it is keyed on stays the same afterwards (MMUA: 1078 before and
    # after the last slice), so it is asked again (the maintainer, 04.12.2026: buttons greyed after MMUA)
    _MODEL.clear()
    if run is None:
        return
    try:
        run.steps.close()
    except Exception:  # noqa: BLE001 closing a generator that already failed - nothing left to do
        pass
    LAST.update(ticks=run.ticks, seconds=time.perf_counter() - run.started, result=run.result)


def running():
    return RUN is not None and time.perf_counter() - RUN.stamp < STALE


def progress_text(run):
    if run.label:
        return f"{run.label}  {run.done} / {run.total}"
    if run.mode in ('COLORS', 'MMUA'):              # before their first step (review 06.12.2026, B1)
        return mb_colors.LABEL if run.mode == 'COLORS' else "MMUA"
    if run.mode == 'PHYSICAL' and not run.total:
        return "Loading Physicalbricks"
    return f"{'Physicalbricks' if run.mode == 'PHYSICAL' else 'Mecabricks'}  {run.done} / {run.total}"


def report_text(mode, networks, skipped):
    if mode == 'MMUA':
        return mmua.report_text(networks, skipped)
    if mode != 'PHYSICAL':
        return "Mecabricks materials"
    text = f"Physicalbricks: {networks} materials"
    if skipped:
        text += f", {skipped} edited materials left as they are"
    return text


def reconcile_text(built, skipped, merged):
    text = f"Physicalbricks: {built} new materials"
    if merged:
        text += f", {merged} already in the file"
    if skipped:
        text += f", {skipped} edited materials left as they are"
    return text


def reconcile_names(names):
    """The names among `names` the acting copy would bring in line (switch.reconcilable); [] when it has no
    reconciliation (an older copy) or the file is in Mecabricks."""
    package = lib().registry.acting()
    reconcilable = getattr(getattr(package, "switch", None), "reconcilable", None)
    return reconcilable(names) if reconcilable is not None else []


def _reconcile_steps(names):
    stepwise = getattr(lib().registry, "reconcile_steps", None)
    return stepwise(names) if stepwise is not None else None


def _drain(steps, mode='PHYSICAL'):
    """A reconciliation in one go through begin / advance / end_run, so LAST holds its result."""
    run = begin(mode, steps)
    if run is None:
        return None
    try:
        while not run.advance(SLICE):
            pass
    finally:
        end_run()
    return run.result


def after_import(scene, names):
    """After an import (import_watch): in a file in Physicalbricks the new materials brought in line - 'none' (nothing
    to do, the file in Mecabricks, or a switch or Apply running: the names wait for the next import), 'bar' (the
    operator with the bar started) or 'direct' (in one go: background, no window, or the operator could not start)."""
    names = list(dict.fromkeys(_LATER + list(names)))
    _LATER.clear()
    s = settings(scene)
    if names and getattr(s, "material_system", None) != 'PHYSICAL' and mb_colors.is_on():
        wanted = set(names)
        mb_colors.apply([m for m in mb_colors.materials() if m.name in wanted])    # before MMUA copies them
    if mmua.mode(scene) and getattr(s, "material_system", None) != 'PHYSICAL':
        return _after_import_mmua(scene, names)
    if not names or s is None or getattr(s, "material_system", None) != 'PHYSICAL':
        return 'none'
    if running() or getattr(getattr(scene, "mecsub", None), "running", False):
        _LATER.extend(names)
        if not bpy.app.background and not bpy.app.timers.is_registered(_later):
            bpy.app.timers.register(_later, first_interval=1.0)   # once the switch or Apply has ended
        return 'none'
    todo = reconcile_names(names)
    if not todo:
        return 'none'
    windows = list(bpy.context.window_manager.windows) if not bpy.app.background else []
    if windows:
        try:
            with bpy.context.temp_override(window=windows[0]):
                bpy.ops.mecsub.materials_reconcile('INVOKE_DEFAULT', names=json.dumps(todo))
            return 'bar'
        except RuntimeError:
            pass
    steps = _reconcile_steps(todo)
    if steps is None:
        return 'none'
    _drain(steps)
    if windows:
        bpy.ops.ed.undo_push(message="Physicalbricks materials")
    return 'direct'


def _after_import_mmua(scene, names):
    """An import into a file in MMUA: known materials swapped, new ones to MMUA - with the bar, or in one go."""
    if running() or getattr(getattr(scene, "mecsub", None), "running", False):
        _LATER.extend(names)
        if not bpy.app.background and not bpy.app.timers.is_registered(_later):
            bpy.app.timers.register(_later, first_interval=1.0)
        return 'none'
    if not mmua.needs_sync(names):
        return 'none'
    windows = list(bpy.context.window_manager.windows) if not bpy.app.background else []
    if windows:
        try:
            with bpy.context.temp_override(window=windows[0]):
                bpy.ops.mecsub.mmua_reconcile('INVOKE_DEFAULT', names=json.dumps(names))
            return 'bar'
        except RuntimeError:
            pass
    _drain(mmua.to_steps(only=names), 'MMUA')
    if windows:
        bpy.ops.ed.undo_push(message="MMUA materials")
    return 'direct'


def _later():
    """Timer: names that waited for a switch or Apply are brought in line once neither runs (branch review,
    finding 8: not only at the next import)."""
    scene = bpy.context.scene
    if not _LATER or scene is None:
        return None
    if running() or getattr(getattr(scene, "mecsub", None), "running", False):
        return 1.0
    try:
        after_import(scene, [])
    except Exception as exc:  # noqa: BLE001 a timer must never raise
        print(f"Renderbricker: the waiting materials not brought in line - {type(exc).__name__}: {exc}")
    return None


def forget():
    """Another file: no names wait."""
    _LATER.clear()
    if bpy.app.timers.is_registered(_later):
        bpy.app.timers.unregister(_later)


def _redraw(context):
    for area in context.screen.areas if context.screen else ():
        if area.type == 'VIEW_3D':
            area.tag_redraw()


class _Stepwise:
    """The modal part the switch and the reconciliation share: a timer, a slice of work per event, the guard against
    Undo, the bar (the module's RUN). Each operator reports its own result (_report)."""

    def _stop(self, context):
        timer = getattr(self, "_timer", None)
        if timer is not None:
            context.window_manager.event_timer_remove(timer)
            self._timer = None
        _redraw(context)

    def modal(self, context, event):
        if event.type != 'TIMER':
            return {'RUNNING_MODAL'}                   # every other event is swallowed while the switch runs
        run = RUN
        if run is None:
            self._stop(context)
            return {'CANCELLED'}
        if run.aborted:
            self._stop(context)
            end_run()
            self.report({'WARNING'}, "The switch was stopped by Undo - press the button again")
            return {'CANCELLED'}
        try:
            finished = run.advance(SLICE)
        except Exception as exc:  # noqa: BLE001 the run ends; FINISHED so an undo step brings back the file
            self._stop(context)
            end_run()
            self.report({'ERROR'}, f"The switch stopped: {type(exc).__name__}: {exc}")
            return {'FINISHED'}
        if finished:
            self._stop(context)
            end_run()
            self._report(run.result)
            return {'FINISHED'}
        _redraw(context)
        return {'RUNNING_MODAL'}

    def cancel(self, context):
        self._stop(context)
        end_run()


def _colors_after(mode):
    """Back in Mecabricks or MMUA with Physicalbricks Colors on: the materials imported meanwhile get them too."""
    if mode != 'PHYSICAL' and mb_colors.is_on():
        mb_colors.apply()


class MECSUB_OT_material_system(_Stepwise, bpy.types.Operator):
    bl_idname = "mecsub.material_system"
    bl_label = "Materials"
    bl_options = {'REGISTER', 'UNDO'}

    mode: bpy.props.EnumProperty(name="Materials", items=MODES)

    @classmethod
    def poll(cls, context):
        return lib().registry.acting() is not None and settings(context.scene) is not None and not running()

    @classmethod
    def description(cls, context, properties):
        if properties.mode == 'MMUA' and not mmua.available():
            return mmua.TIP_MISSING
        return dict((m[0], m[2]) for m in MODES).get(properties.mode, "")

    def _mmua(self, context):
        """The steps of a switch into or out of MMUA, None for the library's own."""
        return mmua.chain(context.scene, self.mode)

    def _refused(self, context, steps):
        text = mmua.refusal(context.scene, self.mode)
        if not text and steps is None and not (lib().AVAILABLE and lib().switch.has_import()):
            text = NO_MODEL
        if text:
            self.report({'WARNING'}, text)
        return bool(text)

    def _prepare(self, context):
        if self.mode == 'PHYSICAL':
            burley_only(context.scene)
            sss_default(context.scene)

    def execute(self, context):
        """In one call: scripts, tests, the background."""
        L = lib()
        steps = self._mmua(context)
        if self._refused(context, steps):
            return {'CANCELLED'}
        self._prepare(context)
        if steps is not None:
            self._report(_drain(steps, self.mode))
            return {'FINISHED'}
        networks, skipped = L.registry.switch(self.mode)
        _colors_after(self.mode)
        self.report({'INFO'}, report_text(self.mode, networks, skipped))
        return {'FINISHED'}

    def invoke(self, context, event):
        """A click: in slices with the bar; one undo step for the whole switch (the modal operator pushes it when it
        returns FINISHED)."""
        L = lib()
        steps = self._mmua(context)
        if self._refused(context, steps):
            return {'CANCELLED'}
        if bpy.app.background or context.window is None:
            return self.execute(context)
        self._prepare(context)
        if begin(self.mode, steps) is None:
            networks, skipped = L.registry.switch(self.mode)
            _colors_after(self.mode)
            self.report({'INFO'}, report_text(self.mode, networks, skipped))
            return {'FINISHED'}
        self._timer = context.window_manager.event_timer_add(TIMER, window=context.window)
        context.window_manager.modal_handler_add(self)
        _redraw(context)
        return {'RUNNING_MODAL'}

    def _report(self, result):
        networks, skipped = result
        _colors_after(self.mode)
        self.report({'INFO'}, report_text(self.mode, networks, skipped))


class MECSUB_OT_materials_reconcile(_Stepwise, bpy.types.Operator):
    """After an import into a file in Physicalbricks: the new materials switched and named, the importer's duplicates
    merged (import_watch starts it; INTERNAL, not in the search)."""
    bl_idname = "mecsub.materials_reconcile"
    bl_label = "Physicalbricks Materials"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}

    names: bpy.props.StringProperty(default="[]")

    def _names(self):
        try:
            return list(json.loads(self.names))
        except ValueError:
            return []

    def execute(self, context):
        """In one call: scripts, tests, the background."""
        steps = _reconcile_steps(self._names())
        if steps is not None:
            result = _drain(steps)
            if result is not None:
                self._report(result)
        return {'FINISHED'}

    def invoke(self, context, event):
        if bpy.app.background or context.window is None or running():
            return self.execute(context)
        steps = _reconcile_steps(self._names())
        if steps is None or begin('PHYSICAL', steps) is None:
            return {'FINISHED'}
        self._timer = context.window_manager.event_timer_add(TIMER, window=context.window)
        context.window_manager.modal_handler_add(self)
        _redraw(context)
        return {'RUNNING_MODAL'}

    def _report(self, result):
        built, skipped, merged = result
        self.report({'INFO'}, reconcile_text(built, skipped, merged))


def colors_from_panel(on):
    """The panel's tick box Physicalbricks Colors: a property's setter cannot run a modal operator, so the operator
    with the bar starts right after the click, in the window of the click; without a window the switch runs at once."""
    if running():
        return
    window = getattr(bpy.context, "window", None)
    if bpy.app.background or window is None:
        mb_colors.set_on(on)
        return

    def start():
        wm = bpy.context.window_manager
        if window not in list(wm.windows) or running():
            return None
        try:
            with bpy.context.temp_override(window=window):
                bpy.ops.mecsub.pb_colors('INVOKE_DEFAULT', on=on)
        except RuntimeError as exc:
            print(f"Renderbricker: Physicalbricks Colors in one go - {exc}")
            mb_colors.set_on(on)
            bpy.ops.ed.undo_push(message=mb_colors.LABEL)  # as after_import's direct way (review R2)
        return None

    bpy.app.timers.register(start, first_interval=0.0)


class MECSUB_OT_pb_colors(_Stepwise, bpy.types.Operator):
    """Physicalbricks Colors on or off with the bar above the switch (maintainer 06.12.2026: „Für den Wechsel auf
    Physicalbricks-Colors brauchen wir auch einen Fortschrittsbalken (darüber).“) - the bar in the row of the material
    buttons, as for a switch of the materials. Ctrl+Z once takes it back (a click on the tick box leaves an empty
    step of the property before the operator's own). The property pb_colors stays for scripts."""
    bl_idname = "mecsub.pb_colors"
    bl_label = "Physicalbricks Colors"
    bl_description = mb_colors.TIP
    bl_options = {'REGISTER', 'UNDO'}

    on: bpy.props.BoolProperty(name="On", default=True)

    @classmethod
    def poll(cls, context):
        return mb_colors.available() and settings(context.scene) is not None and not running()

    def execute(self, context):
        """In one call: scripts, tests, the background."""
        self._report(mb_colors.set_on(self.on))
        return {'FINISHED'}

    def invoke(self, context, event):
        if bpy.app.background or context.window is None:
            return self.execute(context)
        begin('COLORS', mb_colors.steps(self.on))
        self._timer = context.window_manager.event_timer_add(TIMER, window=context.window)
        context.window_manager.modal_handler_add(self)
        _redraw(context)
        return {'RUNNING_MODAL'}

    def _report(self, result):
        n = result or 0
        text = f"Physicalbricks Colors: {n} materials" if self.on else f"Mecabricks colours: {n} materials"
        self.report({'INFO'}, text)


class MECSUB_OT_mmua_reconcile(_Stepwise, bpy.types.Operator):
    """After an import into a file in MMUA (import_watch starts it; INTERNAL, not in the search)."""
    bl_idname = "mecsub.mmua_reconcile"
    bl_label = "MMUA Materials"
    bl_options = {'REGISTER', 'UNDO', 'INTERNAL'}

    names: bpy.props.StringProperty(default="[]")

    def invoke(self, context, event):
        steps = mmua.to_steps(only=json.loads(self.names))
        if running():
            return {'CANCELLED'}
        if bpy.app.background or context.window is None:
            self._report(_drain(steps, 'MMUA'))
            return {'FINISHED'}
        begin('MMUA', steps)
        self._timer = context.window_manager.event_timer_add(TIMER, window=context.window)
        context.window_manager.modal_handler_add(self)
        _redraw(context)
        return {'RUNNING_MODAL'}

    def _report(self, result):
        self.report({'INFO'}, report_text('MMUA', *result))


CLASS_NAMES = {"solid": "Solid", "rubber": "Rubber", "glitter": "Glitter", "speckle": "Speckle", "milky": "Milky",
               "transparent": "Transparent", "pearlescent": "Pearl", "opal": "Opal", "metal": "Metal",
               "chrome": "Chrome"}
_SSS_GROUPS = {}
_MODEL = {}


def model_present():
    """The file holds a Mecabricks model the library reads (switch.has_import). The panel asks on every redraw: the
    answer is kept while the number of materials stays the same (an import, a new file, an undo change it)."""
    _look()
    return _MODEL["value"]


def mmua_usable():
    """MMUA is installed, the file holds a Mecabricks material and is not a Physicalbricks file below 5.0."""
    _look()
    return _MODEL["mmua"] and mmua.available()


def _look():
    key = (len(bpy.data.materials), bpy.data.filepath)
    if _MODEL.get("key") != key:
        L = lib()
        _MODEL["value"] = bool(L.AVAILABLE and L.switch.has_import())
        _MODEL["mmua"] = mmua.has_candidate() and (bool(L.AVAILABLE) or L.switch.current_mode() != 'PHYSICAL')
        _MODEL["key"] = key


def sss_groups():
    """The subsurface distances of the acting library's colour records: [(depth mm, text)], the most common depth
    first, then by mm. A depth that many colours share names their material groups (Solid, Rubber ...), one of a few
    colours names the colours (Neon Orange, Neon Green). Colour 0, the stand-in for unknown colours, is left out.
    Read once per library."""
    package = lib().registry.acting()
    if package is None:
        return []
    key = (package.__name__, getattr(package, "VERSION", None))
    if key not in _SSS_GROUPS:
        by_depth = {}
        for colour_id, record in package.records.load().items():
            depth = (record.get("sss") or {}).get("depth_mm")
            if colour_id and depth:
                by_depth.setdefault(float(depth), []).append(record)
        groups = []
        main = max(by_depth, key=lambda d: len(by_depth[d])) if by_depth else None
        for depth, recs in sorted(by_depth.items(), key=lambda kv: (kv[0] != main, kv[0])):   # main, then by mm
            if len(recs) > 3:
                count = {}
                for r in recs:
                    name = CLASS_NAMES.get(r.get("class"), str(r.get("class", "")).title())
                    count[name] = count.get(name, 0) + 1
                text = ", ".join(sorted(count, key=lambda n: -count[n]))                # most colours first
            else:
                text = ", ".join(r.get("name", "").replace("_", " ") for r in recs)
            groups.append((depth, text))
        _SSS_GROUPS[key] = groups
    return _SSS_GROUPS[key]


def _mm(value):
    return f"{round(value, 2):g} mm"


def draw_sss_mm(col, scene, factor):
    """Below SSS Factor: the distance of the most common depth as a number to type in (it sets the factor), then
    every group's distance at the current factor (the maintainer, 26.11.2026: „unter dem SSS-Slider die verschiedenen
    SSS in mm angeben und dort kann man eine Zahl eintragen. Dann ändert sich der Slider.“ - „Dazu die Info welche
    Materialgruppen es betrifft. Solid/Rubber usw.“)."""
    groups = sss_groups()
    if not groups:
        return
    col.row().prop(scene.mecsub, "sss_mm")
    info = col.column(align=True)
    info.scale_y = 0.8
    for depth, text in groups:
        info.label(text=f"{_mm(depth * factor)}: {text}")


def _button_cells(row):
    """One cell per button of MODES, as wide as its label needs: three equal buttons cut off \"Physicalbricks\" in the
    sidebar's default width (1.5.0 documentation pictures, 04.12.2026). Each label's length plus room for the padding."""
    weights = [len(text) + 3 for _mode, text, _tip in MODES]
    cells, rest = [], row
    for k in range(len(weights) - 1):
        split = rest.split(factor=weights[k] / sum(weights[k:]), align=True)
        cells.append(split.row(align=True))
        rest = split.row(align=True)
    return cells + [rest]


def draw_materials(L, context):
    """The label Materials, below it Mecabricks | MMUA | Physicalbricks in a row of the full width (the maintainer,
    15.11.2026: „Eigene Zeile für die beiden Knöpfe“ - beside the label Physicalbricks was cut off), and the options
    of mode Physicalbricks below them."""
    s = settings(context.scene)
    if s is None:
        return
    available = lib().AVAILABLE
    col = L.column()
    head = col.row()
    head.label(text="Materials")
    buttons = col.row(align=True)
    if running():                       # the bar in place of the two buttons, the options below greyed out
        run = RUN
        text = progress_text(run)
        if hasattr(buttons, "progress"):
            buttons.progress(factor=run.done / run.total if run.total else 0.0, text=text)
        else:
            buttons.label(text=text)
        col = col.column()
        col.enabled = False
    else:
        in_mmua = mmua.mode(context.scene)
        shown = 'MMUA' if in_mmua else s.material_system
        usable = {'PHYSICAL': available and (s.material_system == 'PHYSICAL' or model_present()), 'MMUA': mmua_usable()}
        for (mode, text, _tip), where in zip(MODES, _button_cells(buttons), strict=True):
            # the maintainer, 27.11.2026 (recording 16:21): „bevor wir kein Modell mit Mecabricks geladen haben, ist
            # Physical Bricks deaktiviert“
            if not usable.get(mode, True):
                where.enabled = False
            where.operator(MECSUB_OT_material_system.bl_idname, text=text,
                           depress=shown == mode).mode = mode
        if not mmua.available():        # as the Mecabricks note under Import: what is missing and where to get it
            note = col.column(align=True)
            note.scale_y = 0.8
            note.label(text="MMUA needs MecaMatUpgrader", icon='INFO')
            note.label(text="Advanced, installed and enabled", icon='BLANK1')
            col.operator("wm.url_open", text=mmua.SHOP[0], icon='URL').url = mmua.SHOP[1]
    if not available:
        col.label(text=NEEDS_5, icon='INFO')
    if available and s.material_system != 'PHYSICAL' and model_present():
        # the maintainer, 04.12.2026: „Ein Schalter für den Switch der Physicalbrickswerte auf Mecabricks und MMUA.“
        col.row().prop(context.scene.mecsub, "pb_colors_ui")      # starts MECSUB_OT_pb_colors (colors_from_panel)
    from . import color_shelf           # the Color Shelf's switch (UPDATES #82); color_shelf imports this module
    color_shelf.draw_row(col, context)
    if mmua.mode(context.scene):
        col.row().prop(context.scene.mecsub, "mmua_sss_depth")
        left = context.scene.get(mmua.SKIPPED_KEY, 0)
        if left:
            col.label(text=f"{left} materials left as they are", icon='ERROR')
        return
    if not available:
        return
    if s.material_system != 'PHYSICAL':
        return
    # no Burley | Random Walk choice for now (burley_only)
    if hasattr(s, "dispersion"):        # the library's Dispersion setting; the sockets need Blender 5.3
        # the maintainer, 27.11.2026: „dann fehlt hier oben noch ein Switch, dass wir Dispersion ausschalten können“
        row = col.row()
        row.prop(s, "dispersion")
        row.enabled = bpy.app.version >= (5, 3, 0)
    if hasattr(s, "glass_mode"):        # the library's Glass Volume | Surface, in every Blender from 5.0
        # the maintainer, 27.11.2026: „Einen Schalter für Volumen möglich?“ - „Bauen wir von Dir empfohlen.“
        row = col.row(align=True)
        row.label(text="Glass")
        row.prop(s, "glass_mode", expand=True)
    glow = col.row(align=True)
    glow.prop(s, "glow_in_dark")
    strength = glow.row(align=True)
    strength.prop(s, "glow_strength", text="Strength")
    strength.enabled = s.glow_in_dark
    col.row().prop(s, "yellowing")
    if hasattr(s, "sss_factor"):        # the library's SSS Factor (Physicalbricks 1.4.4): its label, tooltip, range
        col.row().prop(s, "sss_factor")
        draw_sss_mm(col, context.scene, s.sss_factor)
    skipped = context.scene.get("rb_phys_skipped", 0)
    if skipped:
        col.label(text=f"{skipped} edited materials left as they are", icon='ERROR')


class _Sub:
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Renderbricker"
    bl_parent_id = "MECSUB_PT_panel"
    bl_options = {'DEFAULT_CLOSED'}


class MECSUB_PT_print(_Sub, bpy.types.Panel):
    """The print's ink in mode Physicalbricks (Ink Wear and Ink Rim Wear only with the library's EFFECTS)."""
    bl_label = "Print"
    bl_order = 1

    @classmethod
    def poll(cls, context):
        s = settings(context.scene)
        return bool(lib().AVAILABLE) and s is not None and s.material_system == 'PHYSICAL'

    def draw(self, context):
        s = settings(context.scene)
        col = self.layout.column()
        names = ["surface_ink_relief", "surface_ink_grain", "surface_ink_contour"]
        if lib().EFFECTS:
            names += ["surface_ink_wear", "surface_ink_wear_rims"]
        for name in names:
            col.prop(s, name)
        col.prop(context.scene.mecsub, "ink_seed")      # the library's own tooltip points to Dev's panel


class MECSUB_PT_parts_jitter(_Sub, bpy.types.Panel):
    """Every part a little moved and turned - in both modes and below Blender 5.0 too (it moves objects)."""
    bl_label = "Parts Jitter"
    bl_order = 2

    @classmethod
    def poll(cls, context):
        return settings(context.scene) is not None

    def draw(self, context):
        s = settings(context.scene)
        L = self.layout
        note = L.row()
        note.scale_y = 0.7
        note.label(text="Moves and turns every part a little")
        for value, seed in (("parts_translate", "parts_translate_seed"), ("parts_rotate", "parts_rotate_seed")):
            split = L.row().split(factor=0.72, align=True)
            split.row(align=True).prop(s, value)
            split.row(align=True).prop(s, seed, text="")
        L.row().prop(s, "parts_mute")
