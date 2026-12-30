"""Apply, Check and Levels: operators that work part by part with a progress bar (modal)."""
import time
import bpy
from . import rbcore as core
from . import common, logfile, props, widgets


# ---------------------------------------------------------------- operators
def fmt_time(sec):
    sec = int(round(sec))
    return f"{sec // 60} min {sec % 60:02d} s" if sec >= 90 else f"{sec} s"


def redraw(context):
    """Only the sidebar (the panel) and the status bar: a redraw of the whole 3D view on every
    progress update drew all 28,000 objects of Dungeon again (run 69)."""
    for area in (context.screen.areas if context.screen else []):
        if area.type == 'STATUSBAR':
            area.tag_redraw()
        elif area.type == 'VIEW_3D':
            for region in area.regions:
                if region.type == 'UI':
                    region.tag_redraw()


def work_budget(op, interval=0.0):
    """Seconds of work per timer tick (run 69): Blender spends a pause between two ticks on the
    whole scene (with new data-blocks it rebuilds the relations of all objects - Dungeon about
    1.1 s per tick, so 0.1 s pieces made 'cache off' take 227 s instead of 14 s). The pause is
    measured, and each tick works nine times as long: the progress display costs at most about
    10 %, small scenes still update several times a second."""
    now = time.time()
    last = getattr(op, "_tick_end", None)
    gap = max(0.0, now - last - interval) if last else 0.0       # minus the timer interval
    op._budget = min(15.0, max(0.1, 9.0 * gap, 0.7 * getattr(op, "_budget", 0.1)))
    return op._budget


def tick_done(op):
    op._tick_end = time.time()


def step_gen(gen, budget=0.1):
    """Advance a step generator of the core (yields (fraction, text[, waiting])) for about
    `budget` seconds, or until it only waits for a helper process. Returns (done, last step or
    result)."""
    t = time.time()
    last = None
    while True:
        try:
            last = next(gen)
        except StopIteration as e:
            return True, e.value
        if (len(last) > 2 and last[2]) or time.time() - t >= budget:
            return False, last


def link_text(path):
    """'linking the cache file (about N s)' from the size and the speed of the last link (run 70)."""
    import os
    try:
        est = os.path.getsize(path) / core.LINK_RATE[0]
    except OSError:
        return "linking the cache file"
    return f"linking the cache file (about {est:.0f} s)" if est >= 3 else "linking the cache file"


def show_step(context, label, st):
    s = context.scene.mecsub
    s.progress = max(0.0, min(1.0, st[0]))
    s.progress_text = f"{st[1]} ..."
    context.workspace.status_text_set(f"Renderbricker {label}: {st[1]} ... {100 * s.progress:.0f} %")
    redraw(context)


def phase(what, t0=None):
    """One line per phase in the console (run 66: the phases after the workers were invisible)."""
    print(f"RBPHASE {time.time():.1f} {what}" + (f" {time.time() - t0:.1f} s" if t0 else ""), flush=True)


def write_cache(context):
    """Copies into the cache file next to the scene (run 62). Returns a summary part."""
    import os
    s = context.scene.mecsub
    if not s.use_cache:
        n = core.uncache()                  # a scene converted with the cache before (1.9.0/1.9.1)
        core.release_unused(False)          # stud logos: without a cache file nothing unused stays (logos.py)
        return f", materials back on the meshes of {n} objects" if n else ""
    if not bpy.data.filepath:
        core.release_unused(False)
        return ", copies kept in the scene (save the scene to use the cache file)"
    core.release_unused(True)               # the imports without logos nobody shows any more (logos.py)
    path = core.cache_path_for(bpy.data.filepath)
    t = time.time()
    n = core.write_cache(path)
    return f", {n} copies in {os.path.basename(path)} ({time.time() - t:.0f} s)" if n else ""


FIRST_SLICE = 0.5   # seconds of work in the first tick of a _Phased operator
REDRAW = 0.15       # seconds between two redraws of the bar at most (maintainer 2026-11-15: „... einen Statusbalken,
#                     der aber nicht Performance klaut.“)


def drive(gen, budget, show, state):
    """Advance a step generator (yields (fraction, text)) for about `budget` seconds. show(step) is called at most every
    REDRAW seconds (state["shown"]: when it last was) and with the last step of the slice. Returns (finished, result
    or last step)."""
    t = time.time()
    last = None
    while True:
        try:
            last = next(gen)
        except StopIteration as e:
            return True, e.value
        now = time.time()
        if now - state.get("shown", 0.0) >= REDRAW:
            state["shown"] = now
            show(last)
        if now - t >= budget:
            return False, last


class _Phased:
    """An operator whose work is a step generator work(context) (yields (fraction, text), returns the summary or None,
    UPDATES of 15.11.2026: Remove, Remove All, Subdivision on/off). From the panel (invoke) it runs modal on a timer:
    the bar in the panel's box and the status bar, redrawn at most every REDRAW s, the first tick only draws it. From
    scripts (execute) straight through. Undo: one step, pushed when the operator finishes (bl_options UNDO). Esc stops
    it only where `esc` is set; otherwise other input waits until it is done."""
    label = ""
    esc = False
    where = ""          # the bar in the row of this button (panels.py), "" on top of the panel
    _timer = None

    def execute(self, context):
        gen = self.work(context)
        while True:
            try:
                next(gen)
            except StopIteration as e:
                return self.phased_end(context, e.value)

    def invoke(self, context, event):
        if bpy.app.background or context.window is None:
            return self.execute(context)
        s = context.scene.mecsub
        self._gen, self._ticks, self._state = None, 0, {"shown": time.time()}
        s.running, s.progress, s.progress_text = True, 0.0, f"{self.label} ..."
        s.progress_esc, s.progress_where = self.esc, self.where
        context.workspace.status_text_set(f"Renderbricker {self.label} ...")
        wm = context.window_manager
        self._timer = wm.event_timer_add(0.01, window=context.window)
        wm.modal_handler_add(self)
        redraw(context)
        return {'RUNNING_MODAL'}

    def _show(self, context, st):
        s = context.scene.mecsub
        s.progress = max(0.0, min(1.0, st[0]))
        s.progress_text = st[1]
        context.workspace.status_text_set(f"Renderbricker {self.label}: {st[1]}   {100 * s.progress:.0f} %"
                                          + ("   (Esc: cancel)" if self.esc else ""))
        redraw(context)

    def modal(self, context, event):
        if event.type == 'ESC' and self.esc and self._gen is not None:
            self._gen.close()
            return self._modal_end(context, None, cancelled=True)
        if event.type != 'TIMER':
            return {'RUNNING_MODAL'}
        self._ticks += 1
        if self._ticks < 2:                 # the bar is on screen before the work starts
            return {'RUNNING_MODAL'}
        try:
            if self._gen is None:           # the first slice is long enough for most runs to need no second:
                self._gen = self.work(context)      # every tick after a change costs a depsgraph update and
                budget = FIRST_SLICE                # a viewport redraw (Italian Riviera: about 0.3 s each)
            else:
                budget = work_budget(self)
            done, st = drive(self._gen, budget, lambda x: self._show(context, x), self._state)
        except Exception as e:              # never leave the panel locked (run 39)
            import traceback
            traceback.print_exc()
            return self._modal_end(context, None, error=f"{type(e).__name__}: {e}")
        tick_done(self)
        if done:
            return self._modal_end(context, st)
        return {'RUNNING_MODAL'}

    def _modal_end(self, context, result, cancelled=False, error=None):
        s = context.scene.mecsub
        try:
            context.window_manager.event_timer_remove(self._timer)
        finally:
            s.running, s.progress_esc, s.progress_where = False, True, ""
            context.workspace.status_text_set(None)
        if error:                           # what was done stays, one undo step takes it back
            s.summary = f"{self.label}: stopped by an error: {error}"
            self.report({'ERROR'}, "Renderbricker " + s.summary)
            props.refresh_state(context)
            r = {'FINISHED'}
        else:
            r = self.phased_end(context, result, cancelled)
        redraw(context)
        return r

    def phased_end(self, context, result, cancelled=False):
        return {'FINISHED'}


class _Stepped:
    """Work in small steps. From the panel (invoke) it runs modal on a timer so
    the progress bar can redraw and Esc cancels; from scripts (execute) it runs
    straight through. Subclasses: label, prepare(), item_name(), step(), finish()."""
    label = ""
    _timer = None

    def execute(self, context):
        self.cancelled = False
        if not self.prepare(context):
            return {'CANCELLED'}
        self.cache_part = None          # scripts: the cache is written in finish()
        for i in range(len(self.items)):
            try:
                r = self.step(context, i)
                if hasattr(r, "__next__"):          # a large part's own steps (#54): run them here too (#57)
                    for st in r:
                        if len(st) > 2 and st[2]:   # only waiting for a helper process
                            time.sleep(0.01)
            except core.MemoryShortage as e:        # stop cleanly, processed meshes stay (run 49)
                self.cancelled = True
                self.finish(context)
                s = context.scene.mecsub
                s.summary = f"Stopped: {e}, " + s.summary
                self.report({'ERROR'}, f"Renderbricker: stopped: {e}")
                return {'CANCELLED'}
        self.finish(context)
        props.refresh_state(context)                 # before saving: it sets a scene property
        logfile.save_after_cache(self, context)
        logfile.write_log(context, self.label)
        return {'FINISHED'}

    def invoke(self, context, event):
        """The bar at once (maintainer 2026-11-15, „Einbauen“): prepare() looks at every part in scope - 1.5 s on
        Italian Riviera when all are up to date - and runs on the second timer tick; the first draws the bar."""
        self.cancelled = False
        self._prepared, self._pticks = False, 0
        s = context.scene.mecsub
        s.running, s.progress, s.progress_text, s.progress_esc = True, 0.0, "looking at the parts in scope ...", True
        s.progress_where = ""
        context.workspace.status_text_set(f"Renderbricker {self.label}: looking at the parts in scope ...")
        wm = context.window_manager
        self._timer = wm.event_timer_add(0.01, window=context.window)
        wm.modal_handler_add(self)
        redraw(context)
        return {'RUNNING_MODAL'}

    def _abort(self, context):
        """prepare() found nothing to do (or Esc before it ran): as before the bar, no undo step."""
        try:
            context.window_manager.event_timer_remove(self._timer)
        finally:
            context.scene.mecsub.running = False
            context.workspace.status_text_set(None)
        redraw(context)
        return {'CANCELLED'}

    def _begin(self, context):
        """The second tick: prepare() and the weights of the bar. None: the steps follow; else what modal returns."""
        if not self.prepare(context):
            return self._abort(context)
        self._weights(context)
        return None

    def _weights(self, context):
        self.i = 0
        # time estimate weighted by mesh size (a large panel takes far longer than a plate)
        w = [len(it[0].polygons) + 50 if isinstance(it, tuple) and hasattr(it[0], "polygons") else 1
             for it in self.items]
        self.cum = [0]
        for x in w:
            self.cum.append(self.cum[-1] + x)
        self.t_start = time.time()
        s = context.scene.mecsub
        s.progress, s.progress_text = 0.0, f"0 / {len(self.items)}"
        redraw(context)

    def modal(self, context, event):
        if not getattr(self, "_prepared", True):
            if event.type == 'ESC':
                return self._abort(context)
            if event.type != 'TIMER':
                return {'RUNNING_MODAL'}
            self._pticks += 1
            if self._pticks < 2:                    # the bar is on screen first
                return {'RUNNING_MODAL'}
            self._prepared = True
            try:
                r = self._begin(context)
            except Exception as e:                  # noqa: BLE001 - as below: never a locked panel
                import traceback
                traceback.print_exc()
                s = context.scene.mecsub
                s.summary = f"Stopped by an error while looking at the parts: {type(e).__name__}: {e}"
                self.report({'ERROR'}, "Renderbricker: " + s.summary)
                return self._abort(context)
            return {'RUNNING_MODAL'} if r is None else r
        if event.type == 'ESC':
            self.cancelled = True
            self._close_part()
            return self._end(context)
        if event.type != 'TIMER':
            return {'RUNNING_MODAL'}                  # block other input while working
        n = len(self.items)
        t = time.time()
        try:
            budget = work_budget(self)       # adaptive: the pause between ticks stays <= ~10 % (run 69)
            while self.i < n and time.time() - t < budget:
                gen = getattr(self, "part_gen", None)
                if gen is None:
                    r = self.step(context, self.i)
                    if hasattr(r, "__next__"):        # a large part: steps of its own, over several ticks (#54)
                        self.part_gen, self.part_step = r, (0.0, "")
                        continue
                else:
                    finished, st = step_gen(gen, max(0.05, budget - (time.time() - t)))
                    if not finished:
                        self.part_step = st
                        break
                    self.part_gen = None
                self.part_step = None
                self.i += 1
        except Exception as e:
            # an exception inside modal() ends the operator but left the timer running and
            # the panel locked, Esc no longer reached it (run 39) - end cleanly instead
            import traceback
            traceback.print_exc()
            self._close_part()
            if isinstance(e, core.MemoryShortage):
                self.error = str(e)
            else:
                self.error = f"{self.item_name(self.i)}: {type(e).__name__}: {e}"
            return self._end(context)
        s = context.scene.mecsub
        done, total = self.cum[self.i], self.cum[-1]
        part = getattr(self, "part_step", None)
        if part is not None and self.i < n:           # within a large part: its share of the bar (#54)
            done += part[0] * (self.cum[self.i + 1] - self.cum[self.i])
        s.progress = done / total if total else 1.0
        name = self.item_name(self.i - 1) if self.i else ""
        if part is not None and self.i < n:
            name = f"{self.item_name(self.i)}: {part[1]}" if part[1] else self.item_name(self.i)
        elapsed = time.time() - self.t_start
        left = (elapsed / done * (total - done) if done and elapsed > 10.0 and done >= 0.03 * total
                else None)                   # no wild guesses from the first meshes (run 69)
        eta = "" if left is None else f"   about {fmt_time(left)} left"
        tick_done(self)
        piece = f"   {part[1]}" if part is not None and self.i < n and part[1] else ""
        s.progress_text = f"{self.i} / {n}{piece}{eta}"
        context.workspace.status_text_set(f"Renderbricker {self.label}: {self.i} / {n}   {name}{eta}   (Esc: cancel)")
        redraw(context)
        if self.i >= n:
            return self._tail(context)
        return {'RUNNING_MODAL'}

    def _close_part(self):
        """End the steps of a large part that is under way (its clean-up runs: batches.bake_steps)."""
        gen = getattr(self, "part_gen", None)
        if gen is not None:
            self.part_gen, self.part_step = None, None
            gen.close()

    def _tail(self, context):
        """Phases after the steps (cache file ...): each is announced in the panel and the status
        bar on one timer tick and run on the next, so the text is on screen while Blender works
        (run 66: minutes of a busy cursor without any message)."""
        tail = getattr(self, "tail", None) or []
        if getattr(self, "tail_pending", None) is not None:
            text, fn = self.tail_pending
            try:
                if getattr(self, "tail_gen", None) is None:
                    self.tail_t0 = time.time()
                    r = fn(context)
                    if hasattr(r, "__next__"):          # a step generator: progress bar
                        self.tail_gen = r
                if getattr(self, "tail_gen", None) is not None:
                    done, st = step_gen(self.tail_gen, work_budget(self))
                    if not done:
                        show_step(context, self.label, st)
                        tick_done(self)
                        return {'RUNNING_MODAL'}
                    self.tail_gen = None
                    if hasattr(self, "tail_done"):
                        self.tail_done(context, st)
            except Exception as e:
                import traceback
                traceback.print_exc()
                self.tail_gen = None
                self.error = getattr(self, "error", None) or f"{text}: {type(e).__name__}: {e}"
                tail.clear()
            phase(text, getattr(self, "tail_t0", None))
            self.tail_pending = None
        if not tail:
            return self._end(context)
        text, fn = self.tail_pending = tail.pop(0)
        s = context.scene.mecsub
        s.progress_text = f"{text} ..."
        context.workspace.status_text_set(f"Renderbricker {self.label}: {text} ...")
        redraw(context)
        return {'RUNNING_MODAL'}

    def _end(self, context):
        phase("operator end")
        gen = getattr(self, "tail_gen", None)
        if gen is not None:                 # Esc while the bevel maps are baked (#40) or the cache file is written:
            self.tail_gen = None            # its clean-up runs now (cache.write_cache_steps: the copies come back)
            try:
                gen.close()
            except Exception as e:          # noqa: BLE001 - the panel must be free again below
                import traceback
                traceback.print_exc()
                self.error = getattr(self, "error", None) or f"{type(e).__name__}: {e}"
        s = context.scene.mecsub
        try:
            context.window_manager.event_timer_remove(self._timer)
        finally:
            s.running = False
            context.workspace.status_text_set(None)
        err = getattr(self, "error", None)
        try:
            self.finish(context)
        except Exception as e:              # the summary must never lock the panel either
            err = err or f"{type(e).__name__}: {e}"
        if err:
            if "free memory" in err and not bpy.app.background and common.MEMORY_WAY_OUT not in err:
                err += common.MEMORY_WAY_OUT        # UPDATES #68: the way out on a computer with little memory
            what = "Stopped: " if "free memory" in err else "Stopped by an error at "
            s.summary = f"{what}{err}, " + s.summary
            self.report({'ERROR'}, "Renderbricker: " + what + err)
        props.refresh_state(context)                 # before saving: it sets a scene property
        if not err:
            logfile.save_after_cache(self, context)
        logfile.write_log(context, self.label)
        redraw(context)
        return {'FINISHED'}


def maps_on(s):
    """The bevel maps for EEVEE are baked: the option is on and the edges are rounded by the shader - a bevelled
    copy has its rounding in the mesh and needs no map (UPDATES #43)."""
    return props.maps_on(s)


def _deform_part(groups):
    """The summary's point about converted parts that deform and stand still (UPDATES #85), with its ", "."""
    text = core.deforming_text(core.deforming(groups))
    return ", " + text if text else ""


class MECSUB_OT_apply(_Stepped, bpy.types.Operator):
    bl_idname = "mecsub.apply"
    bl_label = "Apply"
    bl_description = ("Set creases on each mesh once and write the subdivision into a copy of it that all its "
                      "links use (the original mesh stays in the file, unchanged). Parts already converted with "
                      "these settings are skipped - Shift+click converts all again. Esc cancels")
    bl_options = {'REGISTER', 'UNDO'}
    label = "Apply"
    force: bpy.props.BoolProperty(name="Convert All Again", default=False, options={'SKIP_SAVE'})

    def collect(self, context):
        """(to do, up to date): meshes in scope, split by whether their copies already come from the
        current settings and rules. Sets the core's settings for the run."""
        s = context.scene.mecsub
        core.LEVELS = s.render_level                    # the checks run at the render level
        core.VIEW_LEVEL, core.RENDER_LEVEL = s.view_level, s.render_level
        core.SHADING = "mecabricks" if s.variant == 'A' else "geometric"
        core.SMOOTH_MAPS = maps_on(s)
        common.edge_settings(s)
        # parts on linked meshes (a linked rig with a library override) go through local stand-ins (rbcore/linked.py);
        # a second call for the same click finds them in place
        parts, finished = common.split_targets(context)
        items = list(core.stand_ins(common.by_mesh(parts)).items())
        core.LINKED_REPORT["finished"] = len(finished)
        if s.edges == 'SHADER' or core.SHADER_TOO:     # the Radius reaches the importer's Bevel value at once: no new copies
            core.set_shader_radius_of([core.original_of(me) for me, _obs in items], core.shader_radius())
        core.sync_stud_state([o for _me, obs in items for o in obs])
        common.shader_too(context)              # copies made before take the test switch Bevel shader too (#52)
        self.scope_items = items
        if self.force:
            return items, []
        core.copy_index_begin()
        try:
            core.link_parked([(core.original_of(me), obs) for me, obs in items], (s.view_level, s.render_level))
            todo, fresh = [], []
            for me, obs in items:
                ok = core.up_to_date(me, s.view_level, s.render_level, obs)
                if ok and maps_on(s):       # converted before the option was on: marked now, or converted again (#40)
                    ok = core.mark_existing(me, core.all_copies(me))
                (fresh if ok else todo).append((me, obs))
        finally:
            core.copy_index_end()
        return todo, fresh

    def map_pairs(self, context):
        """(import mesh, render copy, world matrix of one of its objects) of the parts in scope, for the bevel maps
        (UPDATES #40)."""
        return core.render_pairs(getattr(self, "scope_items", []))

    def prepare(self, context):
        common.object_mode(context)
        s = context.scene.mecsub
        core.settle_arrivals()                  # a model appended from another converted scene is no copy of this one
        parts, finished = common.split_targets(context)
        if not parts:
            n = len(finished)
            s.summary = (f"Nothing to convert: {common.plural(n, 'part')} already subdivided in another scene" if n else
                         props.scope_empty_text(context))   # in the panel too: the list starts empty (UPDATES #33)
            self.report({'WARNING'}, s.summary)
            return False
        self.items, fresh = self.collect(context)
        if not self.items and not fresh and core.LINKED_REPORT["skipped"] + core.LINKED_REPORT["copies"]:
            s.summary = ("Nothing to convert: " + core.linked_text()
                         + " - make a library override of the linked model first")
            self.report({'WARNING'}, s.summary)
            return False
        self.mem_short = []                    # (mesh, message): parts skipped for memory, named in the summary
        for me, obs in fresh:                  # up to date: only new or switched-off links join the copy
            for ob in obs:
                ob.pop("rb_off", None)
        core.make_versions([(core.original_of(me), st) for me, obs in fresh if (st := core.asked(obs))])
        core.sync_level0([(core.original_of(me), obs) for me, obs in fresh])
        for me, obs in fresh:
            core.point_links(obs, me, "view")
        # (with nothing to convert, write_cache below is never reached)
        core.release_unused(s.use_cache and bool(bpy.data.filepath))
        self.skipped = len(fresh)
        self.fresh = fresh
        self.maps_rep = None
        only_maps = not self.items and maps_on(s) and core.maps_pending(self.map_pairs(context))
        # a cache file of before: written once more, so that the materials come along with Link and Append (#94)
        self.refill = s.use_cache and bool(bpy.data.filepath) and core.slots_missing()
        if not self.items and not only_maps and not self.refill:
            s.summary = (f"All {self.skipped} parts are already converted with these settings, "
                         f"Shift+click on Apply converts all again" + _deform_part(fresh))
            props.refresh_state(context)
            context.scene[widgets.APPLIED_KEY] = widgets.apply_key(context)
            context.scene[widgets.APPLIED_MAPS] = props.maps_on(s)
            self.report({'INFO'}, "Renderbricker: " + s.summary)
            if not bpy.app.background:      # at the mouse - the summary line alone was overlooked (user, 2026-09-29)
                n = self.skipped

                def draw(menu, _context):
                    menu.layout.label(text=f"All {n} parts are already converted with these settings.")
                    menu.layout.label(text="Shift+click on Apply converts all again.")
                context.window_manager.popup_menu(draw, title="Nothing to do", icon='INFO')
            return False
        self.variant, self.levels = s.variant, (s.view_level, s.render_level)
        self.t0 = time.time()
        self.fans = self.unresolved = self.folds = self.done = 0
        s.problems.clear()
        s.wt_checked = False
        self.cache_part, self.tail_pending = None, None
        self.tail = [("writing the cache file" if s.use_cache and bpy.data.filepath else "finishing the copies",
                      self._cache_phase)]
        if maps_on(s):                          # before the cache file: the copies are still this file's own
            self.tail.insert(0, ("baking the bevel maps", self._maps_phase))
        return True

    def _maps_phase(self, context):
        """Tail phase (UPDATES #40): the bevel maps of the parts in scope are baked from their render copies.
        A generator - fit_maps_steps yields after every map; its report goes into the summary."""
        if self.cancelled:
            return None
        self.maps_rep = yield from core.fit_maps_steps(self.map_pairs(context))
        return None

    def _cache_phase(self, context):
        import os
        s = context.scene.mecsub
        self.cache_part = ""
        if not self.done and not self.refill:
            return None
        if s.use_cache and bpy.data.filepath:            # with a progress bar (run 69)
            self.cache_path = core.cache_path_for(bpy.data.filepath)
            return core.write_cache_steps(self.cache_path)
        try:
            self.cache_part = write_cache(context)
        except Exception as e:              # the copies stay in the scene then
            import traceback
            traceback.print_exc()
            self.cache_part = f", cache file not written: {type(e).__name__}: {e}"
        return None

    def tail_done(self, context, n):
        import os
        if n is not None and getattr(self, "cache_path", None):
            self.cache_part = f", {n} copies in {os.path.basename(self.cache_path)}"

    def item_name(self, i):
        return self.items[i][0].name

    # ---- several cores (run 60): background Blenders bake, this one loads the copies
    def invoke(self, context, event):
        s = context.scene.mecsub
        self.workers = None
        if event.shift:
            self.force = True
        if s.use_cores and not bpy.app.background and not bpy.data.filepath:   # the question first, as before
            common.object_mode(context)
            todo = self.collect(context)[0]
            jobs = core.resolve_jobs("auto", len(todo), [me for me, _obs in todo], low_memory=s.low_memory.lower())
            if jobs > 1:
                self.report({'INFO'}, "Save the scene first: Apply with several Blender processes opens it "
                                      "from disk - Apply continues after saving")
                widgets.continue_after_save(context, "mecsub.apply")
                bpy.ops.wm.save_as_mainfile('INVOKE_DEFAULT', filepath=widgets.save_as_name(context))
                return {'CANCELLED'}
        return _Stepped.invoke(self, context, event)

    def _begin(self, context):
        """The second tick (bar on screen): prepare() once - before, the parts were looked at twice when several
        Blenders were possible - then several Blenders or the steps here."""
        if not self.prepare(context):
            return self._abort(context)
        s = context.scene.mecsub
        if s.use_cores and not bpy.app.background:
            jobs = core.resolve_jobs("auto", len(self.items), [me for me, _obs in self.items],
                                     low_memory=s.low_memory.lower())
            if jobs > 1:
                context.window_manager.event_timer_remove(self._timer)
                return self._launch_workers(context, jobs)
        # one Blender: the large parts first, while its memory is still free (iMac M3 16 GB, 2026-11-30)
        first = core.memory.largest_first([me for me, _obs in self.items], max(self.levels))
        by_mesh = dict(self.items)
        self.items = [(me, by_mesh[me]) for me in first]
        self._weights(context)
        return None

    def _launch_workers(self, context, jobs):
        """Several Blenders bake (run 60) - from the modal tick, its handler stays; the timer is a slower one."""
        s = context.scene.mecsub
        for _me, obs in self.items:
            for ob in obs:
                ob.pop("rb_off", None)
        if bpy.data.is_dirty or core.LINKED_CHANGED[0]:   # the workers read the stand-ins from the file
            bpy.ops.wm.save_mainfile()
            core.LINKED_CHANGED[0] = False
        opts = ["--view-level", str(s.view_level), "--render-level", str(s.render_level),
                "--shading", "mecabricks" if s.variant == 'A' else "geometric",
                "--smooth-maps", "1" if maps_on(s) else "0",
                "--edges", "bevel" if s.edges == 'BEVEL' else "shader", "--edge-radius", f"{s.edge_radius:.3f}",
                "--bevel-segments", str(s.bevel_segments), "--bevel-shader", "1" if core.SHADER_TOO else "0"]
        self.workers = core.Workers(dict(self.items), jobs, opts, [me.name for me, _ in self.items])
        self.jobs, self.merging, self.t_start = jobs, False, time.time()
        s.running, s.progress, s.progress_text = True, 0.0, f"0 / {len(self.items)}   starting {jobs} Blenders"
        self._timer = context.window_manager.event_timer_add(0.25, window=context.window)
        redraw(context)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        if not getattr(self, "workers", None):
            return _Stepped.modal(self, context, event)
        w, s, n = self.workers, context.scene.mecsub, len(self.items)
        if event.type == 'ESC' and not self.merging:
            w.kill()
            self.cancelled, self.done = True, 0
            return self._end(context)
        if event.type != 'TIMER':
            return {'RUNNING_MODAL'}
        if self.merging:                     # shown for one redraw, then the (blocking) merge
            return self._merge(context)
        if getattr(self, "tail_pending", None) is not None or getattr(self, "in_tail", False):
            return self._tail(context)
        w.poll()
        s.progress = w.done_w / w.total_w
        elapsed = time.time() - self.t_start
        left = (elapsed / w.done_w * (w.total_w - w.done_w)
                if w.done_w and elapsed > 10.0 and w.done_w >= 0.03 * w.total_w else None)
        eta = "" if left is None else f"   about {fmt_time(left)} left"
        short = f", {w.retired} stopped for memory" if w.retired else ""
        s.progress_text = f"{len(w.done)} / {n}   {self.jobs} processes{short}{eta}"
        context.workspace.status_text_set(
            f"Renderbricker Apply in {self.jobs} Blender processes: {len(w.done)} / {n}{eta}   (Esc: cancel)")
        if not w.running():
            more = w.next_round()           # meshes of stopped or crashed workers: another round (run 120)
            if more:
                self.jobs = more
                redraw(context)
                return {'RUNNING_MODAL'}
            phase(f"workers ({self.jobs} Blenders)", self.t_start)
            self.merging = True
            what = ("writing the cache file and linking it" if s.use_cache and bpy.data.filepath
                    else "loading the copies into the scene")
            s.progress_text = f"{len(w.done)} / {n}   {what} ..."
            context.workspace.status_text_set(f"Renderbricker Apply: {what} ...")
        redraw(context)
        return {'RUNNING_MODAL'}

    def _merge(self, context):
        import os
        s = context.scene.mecsub
        try:
            def on_mesh(me, obs, rep):          # (a new function per tick; the generator keeps the first)
                self.tpoints = getattr(self, "tpoints", 0) + rep.get("t_verts", 0)
                if rep.get("flipped"):
                    self.folds += rep["flipped"]
                    common.add_problem(s, obs[0], me, f"{rep['flipped']} folded faces left")
                self.done += 1
            t0 = time.time()
            if s.use_cache and bpy.data.filepath:    # straight into the cache, never loaded here (run 66)
                path = core.cache_path_for(bpy.data.filepath)
                if getattr(self, "merge_gen", None) is None:
                    self.merge_gen, self.merge_t0 = self.workers.merge_to_cache_steps(path, on_mesh), t0
                done, st = step_gen(self.merge_gen, work_budget(self, 0.25))
                if not done:
                    show_step(context, "Apply", st)
                    tick_done(self)
                    return {'RUNNING_MODAL'}
                _reps, rest, n = st
                self.merge_gen = None
                self.cache_part = f", {n} copies in {os.path.basename(path)}"
                if not rest and not core.pending_copies():      # all copies are in the cache file already
                    self.tail = [t for t in self.tail if t[1] != self._cache_phase]
                phase("cache file written and linked", self.merge_t0)
            else:
                _reps, rest = self.workers.merge(on_mesh)
                phase("loading the copies into the scene", t0)
            items = dict(self.items)
            short = {}
            # a worker failed or retired for memory: these meshes are done here, the largest first, with the guard
            # (UPDATES #66: a part too large for the workers); a stud plate that does not fit whole goes in cells
            for me in core.memory.largest_first(rest):
                try:
                    core.batches.check_or_cells(me, max(self.levels))
                except core.MemoryShortage as e:
                    short[me.name] = str(e)
                    self.workers.skipped.append(me.name)
                    continue
                on_mesh(me, items[me], core.process(me, items[me]))
            # skipped for memory: Apply has converted the rest - named in the summary and the problem list (finish),
            # not as "Stopped:" (release 1.4.1 check: with several Blenders the summary began with "Stopped:")
            by_name = {me.name for me, _obs in self.items}
            for name in dict.fromkeys(self.workers.skipped):
                if name in by_name:
                    self.mem_short.append((name, short.get(name, "not enough free memory")))
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.workers.kill()
            self.merge_gen = None
            self.error = f"{type(e).__name__}: {e}"
            return self._end(context)
        self.merging, self.in_tail = False, True
        return self._tail(context)

    def step(self, context, i):
        s = context.scene.mecsub
        me, obs = self.items[i]
        try:
            # never bake what does not fit (run 49) - a stud plate that does not fit whole goes in cells ...
            core.batches.check_or_cells(me, max(self.levels))
        except core.MemoryShortage as e:            # ... but go on with the rest, as Convert Headless does
            self.mem_short.append((me.name, str(e)))    # (maintainer 2026-11-30, iMac: „der Rest wird in Blender
            print(f"SKIP {me.name!r}: {e}", flush=True)  # nicht weitergemacht“) - the part stays as imported
            return None
        for ob in obs:
            ob.pop("rb_off", None)
        if core.batches.wanted(core.original_of(me)):     # a large part: piece by piece, with its own progress (#54)
            return self._step_steps(context, me, obs)
        self._done_part(context, obs, core.process(me, obs))

    def _step_steps(self, context, me, obs):
        rep = yield from core.process_steps(me, obs)
        self._done_part(context, obs, rep)

    def _done_part(self, context, obs, rep):
        s = context.scene.mecsub
        self.fans += rep.get("t_fans_creased", 0)
        self.unresolved += rep.get("t_fans_unresolved", 0)
        self.tpoints = getattr(self, "tpoints", 0) + rep.get("t_verts", 0)
        if rep.get("flipped"):
            self.folds += rep["flipped"]
            common.add_problem(s, obs[0], obs[0].data, f"{rep['flipped']} folded faces left")
        self.done += 1

    def finish(self, context):
        s = context.scene.mecsub
        n = len(self.items)
        objs = sum(len(o) for _, o in self.items[:self.done])
        cores = f", {self.jobs} Blender processes" if getattr(self, "workers", None) else ""
        skipped = getattr(self, "skipped", 0)
        s.summary = ((f"Cancelled after {self.done} of {n} meshes, " if self.cancelled
                      else f"{common.plural(n, 'mesh', 'meshes')}, ")
                     + (f"{skipped} already up to date (skipped), " if skipped else "")
                     + f"{objs} objects, {time.time() - self.t0:.0f} s, variant {self.variant}, "
                     + f"viewport {self.levels[0]} / render {self.levels[1]}{cores}"
                     + (f", T points pinned {getattr(self, 'tpoints', 0)}" if core.METHOD == "weld"
                        else f", T fans creased {self.fans}")
                     + (f", unresolved {self.unresolved}" if self.unresolved else "")
                     + (f", folds left {self.folds}" if self.folds else "")
                     + (", " + core.linked_text() if core.linked_text() else "")
                     + _deform_part(self.items[:self.done] + getattr(self, "fresh", [])))
        if getattr(self, "cache_part", None) is None and maps_on(s) and not self.cancelled:   # scripts (execute)
            try:
                self.maps_rep = core.fit_maps(self.map_pairs(context))
            except Exception as e:              # the conversion stands without the maps
                import traceback
                traceback.print_exc()
                self.maps_rep = {"fitted": 0, "taken": 0, "failed": [("bevel maps", f"{type(e).__name__}: {e}")]}
        s.summary += core.maps_text(getattr(self, "maps_rep", None))
        short = getattr(self, "mem_short", None) or []
        by_name = {me.name: (me, obs) for me, obs in self.items}
        for name, _e in short:                  # in the problem list too, with the arrow that selects them
            me, obs = by_name[name]
            common.add_problem(s, obs[0], me, "skipped for memory - not converted")
        if short:                               # skipped for memory: they stay as imported, Apply is not up to date
            names = ", ".join(n for n, _e in short[:3]) + (" ..." if len(short) > 3 else "")
            s.summary += (f"; {common.plural(len(short), 'mesh', 'meshes')} skipped for memory ({names}), "
                          f"left as imported - close other programs and apply again"
                          + (common.MEMORY_WAY_OUT if not bpy.app.background else ""))
        if self.done or (self.refill and not self.cancelled):
            if getattr(self, "cache_part", None) is None:     # scripts (execute): no tail phases
                try:
                    self.cache_part = write_cache(context)
                except Exception as e:              # the copies stay in the scene then
                    import traceback
                    traceback.print_exc()
                    self.cache_part = f", cache file not written: {type(e).__name__}: {e}"
            s.summary += self.cache_part
            if self.refill and not core.slots_missing():
                s.summary += ", the materials now come along with Link and Append"
        if not self.cancelled:
            if not short:                       # a part skipped for memory: Apply stays to be done
                context.scene[widgets.APPLIED_KEY] = widgets.apply_key(context)
                context.scene[widgets.APPLIED_MAPS] = props.maps_on(s)
            if self.done and not bpy.app.background:
                from . import camera_ui
                camera_ui.viewport_clip(context, True, keep=False)     # 0.1 cm for real-size parts (#19)
        self.report({'WARNING'} if self.cancelled or short else {'INFO'}, "Renderbricker: " + s.summary)


class MECSUB_OT_check(_Stepped, bpy.types.Operator):
    bl_idname = "mecsub.check"
    bl_label = "Check"
    bl_description = "Look for folded faces and seam gaps in the subdivided render copies. Esc cancels"
    label = "Check"

    def prepare(self, context):
        common.object_mode(context)
        s = context.scene.mecsub
        self.items = list(common.by_mesh(common.targets(context)).items())
        s.problems.clear()
        self.checked = self.bad = 0
        return True

    def item_name(self, i):
        return self.items[i][0].name

    def step(self, context, i):
        s = context.scene.mecsub
        me, obs = self.items[i]
        cp = core.version_of(me, "render") or core.version_of(me, "view")
        if cp is None:                  # not converted (skipped for memory, or new): listed, select it with the arrow
            self.bad += 1               # (maintainer 2026-11-30: „Check zeigt dann, welche Teile nicht konvertiert
            common.add_problem(s, obs[0], me, "not converted")      # wurden?“)
            return
        self.checked += 1
        lv = int(cp.get("rb_level", 2))
        f = len(core.copy_folds(me, cp))
        if cp.get("rb_method") == "weld":          # rules 3.0: seams are welded, gaps only at T points
            gv = ge = core.weld_gap(core.original_of(me), cp)
        else:
            gv, ge = common.seam_gaps(me, cp, lv)
        if f or gv > 1e-3 or ge > 1e-3:
            self.bad += 1
            common.add_problem(s, obs[0], me, f"folds {f}, seam gap {max(gv, ge):.3f}")

    def finish(self, context):
        s = context.scene.mecsub
        s.summary = (("Check cancelled: " if self.cancelled else "Check: ")
                     + f"{self.checked} meshes, {self.bad} with problems")
        s.wt_checked, s.wt_bad = not self.cancelled and self.checked > 0, self.bad
        self.report({'INFO'} if not self.bad else {'WARNING'}, s.summary)


class MECSUB_OT_levels(_Stepped, bpy.types.Operator):
    bl_idname = "mecsub.levels"
    bl_label = "Set Levels"
    bl_description = ("Point the links to the copies of the chosen viewport / render level, computing copies "
                      "that do not exist yet (no rules run). Esc cancels")
    bl_options = {'REGISTER', 'UNDO'}
    label = "Levels"

    def prepare(self, context):
        common.object_mode(context)
        s = context.scene.mecsub
        self.items = props._processed_groups(context)         # builds the copy index (run 72)
        core.sync_stud_state([o for _me, obs in self.items for o in obs])
        self.view, self.render = s.view_level, s.render_level
        core.link_parked([(core.original_of(me), obs) for me, obs in self.items], (self.view, self.render))
        self.baked = 0
        self.t0 = time.time()
        self.cache_part, self.tail_pending = None, None
        need = any(core.missing_levels(core.original_of(me), self.view, self.render, obs) for me, obs in self.items)
        self.tail = [("writing the cache file", self._cache_phase)] if need else []   # a pure switch writes nothing
        if not self.items:
            core.copy_index_end()
        return bool(self.items)

    def _cache_phase(self, context):
        try:
            self.cache_part = write_cache(context) if self.baked else ""
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.cache_part = f", cache file not written: {type(e).__name__}: {e}"

    def item_name(self, i):
        return self.items[i][0].name

    def step(self, context, i):
        me, obs = self.items[i]
        if core.missing_levels(core.original_of(me), self.view, self.render, obs):
            core.batches.check_or_cells(me, max(self.view, self.render))
        self.baked += core.set_levels(me, self.view, self.render, obs)
        if i == len(self.items) - 1:
            core.copy_index_end()                        # the cache write builds its own

    def finish(self, context):
        core.copy_index_end()
        s = context.scene.mecsub
        s.summary = ((f"Levels cancelled after {self.i if hasattr(self, 'i') else 0} meshes, " if self.cancelled else "")
                     + f"viewport {self.view} / render {self.render}, {len(self.items)} meshes, "
                     + f"{self.baked} copies computed, {time.time() - self.t0:.0f} s")
        if self.baked and getattr(self, "cache_part", None) is None:     # scripts: no tail phases
            try:
                self.cache_part = write_cache(context)
            except Exception as e:
                import traceback
                traceback.print_exc()
                self.cache_part = f", cache file not written: {type(e).__name__}: {e}"
        s.summary += getattr(self, "cache_part", None) or ""
