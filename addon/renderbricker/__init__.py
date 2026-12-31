"""Renderbricker - Blender add-on for Mecabricks imports (registration; the code is in the modules)."""

import bpy
from bpy.app.handlers import persistent
from bpy.props import PointerProperty
from . import rbcore as core
# Reload Scripts / re-enabling runs this file again, but Python keeps the modules in memory: the header
# showed 1.5.4 while the rules of 1.5.3 ran (run 42). So every module is reloaded explicitly.
if "props" in locals():
    import importlib
    import sys as _sys
    # the vendored Physicalbricks library is never reloaded in place (its registry's handler would stay behind): its
    # modules are dropped, so the import below loads it anew (the tested way of the library, handover §2); the
    # package's attribute goes too - `from . import` takes an attribute that is there without importing
    for _name in [n for n in _sys.modules if n == __name__ + ".physicalbricks"
                  or n.startswith(__name__ + ".physicalbricks.")]:
        del _sys.modules[_name]
    globals().pop("physicalbricks", None)
    core.reload_all()
    # the core package itself too: installed over an older version, its MODULES and OWNER are the old ones and a core
    # module new in this version (scale over 1.3.0, studio over 1.4.1) is not reachable through core.NAME
    importlib.reload(core)
    # only the modules the old version bound: installing over an older version reloads this file in its namespace,
    # where a module new in this version (materials_ui over 1.3.0) is missing - the import below loads it
    for _n in ("collection_list", "common", "hyphens", "importer", "props", "render", "camera_ui", "logfile",
               "widgets", "convert", "operators", "guide", "mmua", "mb_colors", "materials_ui", "panels", "edit",
               "load_bar", "scale_ui", "legacy", "updates", "color_overrides", "color_shelf", "color_drop", "lighting",
               "lighting_ui"):
        if _n in globals():
            importlib.reload(globals()[_n])
from . import (collection_list, common, hyphens, import_watch, importer, props, render, camera_ui, logfile, widgets, convert,
               operators, guide, mmua, mb_colors, materials_ui, panels, edit, load_bar, scale_ui, legacy, updates)  # noqa: F401 mb_colors: only for the reload list above
from . import color_overrides, color_shelf       # the Color Shelf (UPDATES #82)
from . import color_drop                          # colours dragged from the Asset Browser (UPDATES #88)
from . import lighting, lighting_ui              # Lighting: LEDs in the model (UPDATES #95)
from . import physicalbricks        # the vendored library (UPDATES #59): not in the reload list, not in OWNER

# the package reads and writes like one module: renderbricker.NAME finds NAME in the module that holds it,
# renderbricker.NAME = value sets it there (the tests replace open_file and start_script)
import sys as _sys, types as _types


def _owners(modules):
    """name -> module that defines it: everything a module binds itself (functions and classes defined
    there, its constants); names it imported (bpy, other modules, their functions) are left out."""
    out = {}
    for m in modules:
        short = m.__name__.rsplit(".", 1)[1]
        for name, value in vars(m).items():
            if name.startswith("__") or isinstance(value, _types.ModuleType):
                continue
            home = getattr(value, "__module__", None)
            if callable(value) and home is not None and home != m.__name__:
                continue
            out.setdefault(name, short)
    return out


OWNER = _owners((collection_list, common, props, render, camera_ui, logfile, widgets, convert, operators, guide,
                  materials_ui, panels, edit, importer))


class _Package(_types.ModuleType):
    def __getattr__(self, name):
        m = OWNER.get(name)
        if m is None:
            raise AttributeError(f"renderbricker has no {name!r}")
        return getattr(_sys.modules[__name__ + "." + m], name)

    def __setattr__(self, name, value):
        m = OWNER.get(name) if name != "OWNER" else None
        if m is not None and m != name:
            setattr(_sys.modules[__name__ + "." + m], name, value)
        else:
            super().__setattr__(name, value)


_sys.modules[__name__].__class__ = _Package


classes = (props.MECSUB_Problem, props.MECSUB_CollectionItem, props.MECSUB_Settings, props.MECSUB_UL_collections,
           props.MECSUB_OT_collection_add, props.MECSUB_OT_collection_remove, props.MECSUB_OT_collection_clear,
           props.MECSUB_MT_collection_add, props.MECSUB_MT_collection_remove, logfile.MECSUB_OT_open_log, convert.MECSUB_OT_apply, convert.MECSUB_OT_check, convert.MECSUB_OT_levels, operators.MECSUB_OT_toggle,
           operators.MECSUB_OT_studs,
           operators.MECSUB_OT_remove, operators.MECSUB_OT_clear_scene, operators.MECSUB_OT_select,
           operators.MECSUB_OT_headless,
           materials_ui.MECSUB_OT_material_system, materials_ui.MECSUB_OT_materials_reconcile,
           materials_ui.MECSUB_OT_mmua_reconcile, materials_ui.MECSUB_OT_pb_colors,
           scale_ui.MECSUB_OT_real_dimensions,
           *updates.CLASSES, panels.MECSUB_OT_support, panels.MECSUB_PT_panel, *color_shelf.CLASSES, *color_drop.CLASSES, materials_ui.MECSUB_PT_print,
           materials_ui.MECSUB_PT_parts_jitter, operators.MECSUB_OT_move_cache, operators.MECSUB_OT_copy_cache, operators.MECSUB_OT_cache_after_save,
           operators.MECSUB_OT_cache_switch, operators.MECSUB_OT_render_scene, render.MECSUB_OT_render, panels.MECSUB_PT_about,
           guide.MECSUB_OT_guide_start, guide.MECSUB_OT_guide_nav, guide.MECSUB_OT_guide_exit, props.MECSUB_OT_level_confirm,
           camera_ui.MECSUB_OT_frame_camera, camera_ui.MECSUB_OT_render_camera, camera_ui.MECSUB_OT_camera_view, camera_ui.MECSUB_OT_samples,
           render.MECSUB_OT_render_views, camera_ui.MECSUB_OT_sun_follow, camera_ui.MECSUB_OT_studio_follow, edit.MECSUB_OT_edit_mode, edit.MECSUB_OT_edit_finish,
           camera_ui.MECSUB_OT_transparent, camera_ui.MECSUB_OT_sun_step, camera_ui.MECSUB_OT_sun_reset,
           camera_ui.MECSUB_OT_look, camera_ui.MECSUB_OT_studio_step, camera_ui.MECSUB_OT_studio_reset,
           camera_ui.MECSUB_OT_import_mecabricks, camera_ui.MECSUB_OT_sun_picture,
           camera_ui.MECSUB_OT_render_engine, *lighting_ui.CLASSES)


def _wrap_loaders():
    """Timer: the load bar around Nicolas' loaders (load_bar.py) once his add-on is loaded - it may register after
    this one; tries again every 2 s for a minute."""
    _WRAP_TRIES[0] += 1
    if load_bar.wrap() or _WRAP_TRIES[0] >= 30:
        return None
    return 2.0


_WRAP_TRIES = [0]


@persistent
def _wrap_on_load(*_args):
    load_bar.wrap()


@persistent
def _unlock(*args):
    """A progress state saved or left behind by a crashed or stuck run must not lock the
    panel: nothing can be running when a file is loaded or the add-on is (re)registered.
    A missing cache file (moved or deleted): the objects show their originals (run 62)."""
    for sc in bpy.data.scenes:
        if getattr(sc, "mecsub", None) and sc.mecsub.running:
            sc.mecsub.running = False
        if getattr(sc, "mecsub", None) and sc.mecsub.collection is not None and not len(sc.mecsub.collections):
            sc.mecsub.collections.add().collection = sc.mecsub.collection
    try:
        for sc in props.scope_from_before():        # saved with the scope All (up to 1.2.7, UPDATES #33)
            sc.mecsub.summary = ("The scope All is gone: select a part of the model and press + to put its collection "
                                 "into the list - converted parts stay as they are")
    except Exception:
        pass
    try:
        core.settle_arrivals()                  # a converted model linked or appended from another file (linked.py)
    except Exception:
        pass
    try:
        relinked = core.relink_cache_on_load()      # scene and cache moved or renamed together
    except Exception:
        relinked = False
    try:
        n = core.cache_missing_fix()
    except Exception:
        n = 0
    try:
        core.override_materials()               # cache copies: materials of the original on the mesh
    except Exception:
        pass
    try:
        core.restore_states()                   # the Studs switch of library-override collections (logos.py)
    except Exception:
        pass
    try:
        core.marks_on_load()                    # Stud Logos on library overrides (logos.py)
    except Exception:
        pass
    try:
        core.restore_entries()                  # Color Shelf colours on library overrides (colors.py)
    except Exception:
        pass
    try:
        core.leds.restore_lit()                 # LEDs in parts with a library override (leds.py)
    except Exception:
        pass
    try:
        props.refresh_state()
    except Exception:
        pass
    if relinked:
        for sc in bpy.data.scenes:
            if getattr(sc, "mecsub", None):
                sc.mecsub.summary = "Cache file found next to the scene and linked again - save the scene to keep it"
    if n:
        for sc in bpy.data.scenes:
            if getattr(sc, "mecsub", None):
                sc.mecsub.summary = (f"Cache file missing: {n} objects show their original mesh, "
                                     f"Apply again to rebuild it")
    return None


@persistent
def _park_on_save(*_args):
    """The Studs switch of library-override collections into the record on the scenes (logos.park_states); the
    placeholders of the cache file on the objects (cache.hold_slots)."""
    try:
        core.park_states()
    except Exception as exc:  # noqa: BLE001 - saving must go on
        print("Renderbricker: Studs of linked collections not recorded -", exc)
    try:
        core.hold_slots()                       # the cache copies' materials come along with Link and Append
    except Exception as exc:  # noqa: BLE001 - saving must go on
        print("Renderbricker: placeholders of the cache not held -", exc)


@persistent
def _engine_watch(scene, depsgraph=None):
    """While the render camera is on: EEVEE's sun lamp follows direct edits of the sky and an engine switched
    elsewhere; the camera follows a change of the parts' scale (Mecabricks panel Scale)."""
    try:
        core.on_depsgraph(scene, depsgraph)
    except Exception:
        pass


HANDLERS = ((bpy.app.handlers.depsgraph_update_post, _engine_watch),
            (bpy.app.handlers.render_pre, render._render_pre), (bpy.app.handlers.render_post, render._render_post),
            (bpy.app.handlers.render_cancel, render._render_post), (bpy.app.handlers.load_post, _unlock),
            (bpy.app.handlers.render_cancel, render._views_cancelled),
            (bpy.app.handlers.depsgraph_update_post, edit._watch), (bpy.app.handlers.load_post, edit._forget),
            (bpy.app.handlers.save_post, edit._cache_on_save),
            (bpy.app.handlers.save_post, operators.cache_after_save),             # ask about the cache (#41)
            (bpy.app.handlers.save_pre, color_overrides.park_on_save),            # colours of linked parts
            (bpy.app.handlers.save_pre, _park_on_save),                           # their collections' Studs
            (bpy.app.handlers.depsgraph_update_post, import_watch.on_depsgraph),  # an imported model goes into
            (bpy.app.handlers.load_post, import_watch.on_load),                   # the collection list (#41)
            (bpy.app.handlers.load_post, _wrap_on_load),                          # the import's load bar
            (bpy.app.handlers.load_post, mmua.on_load),                           # MMUA's copies in order
            (bpy.app.handlers.load_post, scale_ui.on_load),                       # Real Dimensions: the file's size
            (bpy.app.handlers.undo_post, scale_ui.on_undo), (bpy.app.handlers.redo_post, scale_ui.on_undo),
            *color_drop.HANDLERS)                                                 # a drop from the Asset Browser (#88)


_NOTICE_ONLY = [False]          # an old Renderbricker or another copy found: only legacy's notice (UPDATES #80)
_WHOLE = [False]                # this copy registered whole - another copy that starts later yields (legacy.other_copy)


def register():
    if legacy.blocked():
        legacy.register()
        _NOTICE_ONLY[0] = True
        return
    # always load the rule module fresh: re-enabling or Reload Scripts kept the old one
    # in memory (header 1.5.4, rules of 1.5.3 - run 42)
    core.reload_all()
    import os
    import bpy.utils.previews
    pc = bpy.utils.previews.new()
    logo = os.path.join(os.path.dirname(__file__), "icons", "renderbricks_logo.png")
    if os.path.isfile(logo):
        pc.load("logo", logo, 'IMAGE')
    for name in (st.icon for st in props.STUDS):    # the row icon of the collection list (32 px: the
        png = os.path.join(os.path.dirname(__file__), "icons", name + ".png")   # size of a previews icon)
        if os.path.isfile(png):
            pc.load(name, png, 'IMAGE')
    panels._icons["main"] = pc
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.mecsub = PointerProperty(type=props.MECSUB_Settings)
    bpy.types.Scene.mecsub_led = PointerProperty(type=lighting_ui.MECSUB_LedSettings)
    color_shelf.register_properties()        # window manager: the switch, target, Show, Group, Recent
    color_shelf.ensure_library()             # library "Renderbricker Colors" (5.0+; written only if not right)
    for lst, fn in HANDLERS:
        if fn not in lst:
            lst.append(fn)
    bpy.app.timers.register(_unlock, first_interval=0.1)     # after (re)installing in a stuck session
    _WRAP_TRIES[0] = 0
    bpy.app.timers.register(_wrap_loaders, first_interval=1.0)   # the import's load bar (load_bar.py)
    bpy.types.TOPBAR_MT_render.prepend(render._render_menu)
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc:                                   # F12 / Ctrl+F12 switch the level in the main thread (run 72)
        km = kc.keymaps.new(name="Screen", space_type='EMPTY')
        kmi = km.keymap_items.new(render.MECSUB_OT_render.bl_idname, 'F12', 'PRESS')
        kmi.properties.use_viewport = True
        render._keymaps.append((km, kmi))
        kmi = km.keymap_items.new(render.MECSUB_OT_render.bl_idname, 'F12', 'PRESS', ctrl=True)
        kmi.properties.animation = True
        kmi.properties.use_viewport = True
        render._keymaps.append((km, kmi))
    edit.register_keymap()                   # Tab on a converted part edits its import (UPDATES #18)
    # last: the library's load_post handler after import_watch.on_load; one acting copy among all loaded ones
    lighting.hook()                          # before: the registry takes AFTER_NETWORK into this copy's entry
    physicalbricks.registry.register('Renderbricker')
    color_overrides.hook()                   # the Color Shelf's colour hooks in every copy (UPDATES #82)
    color_overrides.keep_hooked()            # ... and for a copy enabled later
    _WHOLE[0] = True


def unregister():
    _WHOLE[0] = False
    if _NOTICE_ONLY[0]:
        legacy.unregister()
        _NOTICE_ONLY[0] = False
        return
    materials_ui.end_run()                   # a switch in progress: its guards go, its generator closes
    color_shelf.remove_library()             # early: nothing of Renderbricker stays in the Preferences
    color_overrides.unhook()                 # out of every copy's lists, before the copies elect again
    physicalbricks.registry.unregister()     # first: the other copies elect again
    lighting.unhook()                        # after: the registry gave this copy its own hooks back
    import bpy.utils.previews                # (binds bpy locally for the whole function - nothing above uses bpy)
    if bpy.app.timers.is_registered(_wrap_loaders):
        bpy.app.timers.unregister(_wrap_loaders)
    load_bar.unwrap()                        # Nicolas' loaders as they were
    for pc in panels._icons.values():
        bpy.utils.previews.remove(pc)
    panels._icons.clear()
    for km, kmi in render._keymaps:
        try:
            km.keymap_items.remove(kmi)
        except (ReferenceError, RuntimeError):
            pass
    render._keymaps.clear()
    edit.unregister_keymap()
    if bpy.app.timers.is_registered(render._views_tick):
        bpy.app.timers.unregister(render._views_tick)
    render._VIEWS.clear()
    bpy.types.TOPBAR_MT_render.remove(render._render_menu)
    for lst, fn in HANDLERS:
        if fn in lst:
            lst.remove(fn)
    import_watch.forget()
    color_drop.forget()
    mmua.forget()
    scale_ui.forget()
    del bpy.types.Scene.mecsub, bpy.types.Scene.mecsub_led
    color_shelf.unregister_properties()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
