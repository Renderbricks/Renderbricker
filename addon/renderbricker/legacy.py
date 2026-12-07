"""An older Renderbricker beside the extension (UPDATES #80, design 2026-12-07).

Renderbricker up to 1.5.0 was a legacy add-on (module `renderbricker`); from 1.6.0 it is an extension
(`bl_ext.<repository>.renderbricker`). Both register the same classes, so two at once would break each other. When
the extension finds an old Renderbricker - enabled, or only present in an add-on folder - it registers nothing but a
notice panel in the Renderbricker tab with Remove Old Renderbricker. After the removal and a restart the whole
add-on starts.

The same for Renderbricker in two repositories (zip by hand into Blender's local one, and from ours): the copy that
registers while another one is registered yields to the notice. No copy ever removes itself.
"""
import os
import shutil
import sys

import addon_utils
import bpy

LEGACY = "renderbricker"
DONE = [False]          # removed - restart Blender to finish
FAILED = [""]           # the folder that could not be deleted


def _old_folder(folder):
    """An old Renderbricker's folder: there, and without a manifest - a copy with one is an extension (1.6.0 or newer,
    also when unzipped by hand into an add-on folder or loaded from a script directory), never removed as old."""
    return (bool(folder) and os.path.isfile(os.path.join(folder, "__init__.py"))
            and not os.path.isfile(os.path.join(folder, "blender_manifest.toml")))


def _legacy_module():
    """The enabled legacy module: enabled under `renderbricker`, named so itself (a disabled one may stay in
    sys.modules until Blender restarts; an alias under that key is not one) and its folder an old one."""
    mod = sys.modules.get(LEGACY)
    if LEGACY not in bpy.context.preferences.addons or getattr(mod, "__name__", "") != LEGACY:
        return None
    path = getattr(mod, "__file__", None)
    if not path or not _old_folder(os.path.dirname(os.path.abspath(path))):
        return None
    return mod


def legacy_enabled():
    """Enabled in the Preferences and its files there - an entry whose files are gone ("Missing script files") is not
    an old Renderbricker any more."""
    return LEGACY in bpy.context.preferences.addons and legacy_path() is not None


def legacy_path():
    """The folder of the old Renderbricker: the registered module's, else the first in Blender's add-on folders."""
    mod = _legacy_module()
    if mod is not None:
        return os.path.dirname(os.path.abspath(mod.__file__))
    # the extension repositories are among Blender's add-on folders: a copy with a manifest is no old one
    for p in addon_utils.paths():
        folder = os.path.join(p, LEGACY)
        if _old_folder(folder):
            return folder
    return None


def other_copy():
    """The name of another, whole registered copy bl_ext.<repo>.renderbricker (not this one), or None."""
    me = __package__
    for name, mod in list(sys.modules.items()):
        parts = name.split(".")
        if (len(parts) == 3 and parts[0] == "bl_ext" and parts[2] == LEGACY and name != me
                and getattr(mod, "__name__", "") == name and getattr(mod, "_WHOLE", [False])[0]):
            return name
    return None


def blocked():
    """'LEGACY' when an old Renderbricker is enabled or present; 'DUPLICATE' when another copy is registered."""
    if __package__ == LEGACY:
        return None             # this copy itself runs as `renderbricker` (unzipped by hand): it is not the old one
    if legacy_path():
        return 'LEGACY'
    if other_copy():
        return 'DUPLICATE'
    return None


def remove_legacy():
    """Disable the old Renderbricker and delete its folder; (True, path) or (False, path) when it cannot be deleted."""
    path = legacy_path()
    if LEGACY in bpy.context.preferences.addons:
        addon_utils.disable(LEGACY, default_set=True)
        if not bpy.context.preferences.use_preferences_save:
            bpy.ops.wm.save_userpref()      # the entry must not come back after the restart
    if path:
        try:
            shutil.rmtree(path)
        except OSError:
            return False, path
    return True, path


def _lines(layout, text, context):
    from . import panels
    panels.wrapped(layout, text, context)


class MECSUB_PT_notice(bpy.types.Panel):
    bl_label = "Renderbricker"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Renderbricker"

    def draw(self, context):
        L = self.layout
        if DONE[0]:
            _lines(L, "Removed. Restart Blender to finish.", context)
            return
        if FAILED[0]:
            _lines(L, "The old Renderbricker is switched off, but its folder could not be deleted. Close Blender and "
                      "delete this folder by hand:", context)
            L.label(text=FAILED[0])
            return
        if blocked() == 'DUPLICATE':
            from . import updates
            other = other_copy() or ""
            names = " and ".join(f"\u201c{n.split('.')[1]}\u201d" for n in (__package__, other) if n.count(".") == 2)
            _lines(L, f"Renderbricker is installed twice, in the repositories {names}. This copy waits until one of "
                      "them is removed.", context)
            if updates.installed_from_ours():
                L.operator(MECSUB_OT_remove_copy.bl_idname, text=MECSUB_OT_remove_copy.bl_label, icon='TRASH')
            else:
                _lines(L, "Remove one of them under Get Extensions in the Preferences.", context)
                L.operator(updates.MECSUB_OT_open_extensions.bl_idname,
                           text=updates.MECSUB_OT_open_extensions.bl_label, icon='PREFERENCES')
            return
        if blocked() is None:
            _lines(L, "Restart Blender to start Renderbricker.", context)
            return
        _lines(L, "An older Renderbricker is installed. It has to go before this version can start.", context)
        L.operator(MECSUB_OT_remove_old.bl_idname, text=MECSUB_OT_remove_old.bl_label, icon='TRASH')


class MECSUB_OT_remove_old(bpy.types.Operator):
    bl_idname = "mecsub.remove_old"
    bl_label = "Remove Old Renderbricker"
    bl_description = "Switches the old Renderbricker off and deletes its folder. Then restart Blender"

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        try:
            ok, path = remove_legacy()
        except Exception as exc:        # noqa: BLE001 - never an error dialog for this
            ok, path = False, legacy_path() or str(exc)
        if ok:
            DONE[0], FAILED[0] = True, ""
            self.report({'INFO'}, "Old Renderbricker removed. Restart Blender to finish")
            return {'FINISHED'}
        FAILED[0] = path or ""
        self.report({'WARNING'}, f"The folder could not be deleted: {path}")
        return {'CANCELLED'}


class MECSUB_OT_remove_copy(bpy.types.Operator):
    bl_idname = "mecsub.remove_copy"
    bl_label = "Remove Other Renderbricker"
    bl_description = ("Uninstalls the other copy of Renderbricker, the one not from the update repository. "
                      "Then restart Blender")

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        from . import updates
        if updates.uninstall_copy(other_copy()):
            DONE[0] = True
            self.report({'INFO'}, "Other Renderbricker removed. Restart Blender to finish")
            return {'FINISHED'}
        self.report({'WARNING'}, "The other Renderbricker could not be removed - remove it under Get Extensions")
        return {'CANCELLED'}


def _classes():
    from . import updates
    return (MECSUB_PT_notice, MECSUB_OT_remove_old, MECSUB_OT_remove_copy, updates.MECSUB_OT_open_extensions)


_MINE = []      # the classes this notice registered itself


def register():
    _MINE.clear()
    for c in _classes():
        if getattr(bpy.types, c.__name__, None) is not None:
            continue                    # the whole copy has it (Open Extensions): never take another copy's class
        bpy.utils.register_class(c)
        _MINE.append(c)


def unregister():
    for c in reversed(_MINE):
        if c.is_registered:
            bpy.utils.unregister_class(c)
    _MINE.clear()
