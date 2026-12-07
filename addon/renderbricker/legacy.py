"""An older Renderbricker beside the extension (UPDATES #80, design 2026-12-07).

Renderbricker up to 1.5.0 was a legacy add-on (module `renderbricker`); from 1.6.0 it is an extension
(`bl_ext.<repository>.renderbricker`). Both register the same classes, so two at once would break each other. When
the extension finds an old Renderbricker - enabled, or only present in an add-on folder - it registers nothing but a
notice panel in the Renderbricker tab with Remove Old Renderbricker. After the removal and a restart the whole
add-on starts.
"""
import os
import shutil
import sys

import addon_utils
import bpy

LEGACY = "renderbricker"
DONE = [False]          # removed - restart Blender to finish
FAILED = [""]           # the folder that could not be deleted


def _legacy_module():
    """The enabled legacy module: enabled under `renderbricker` and named so itself (a disabled one may stay in
    sys.modules until Blender restarts; an alias under that key is not one)."""
    mod = sys.modules.get(LEGACY)
    if LEGACY not in bpy.context.preferences.addons or getattr(mod, "__name__", "") != LEGACY:
        return None
    return mod


def legacy_enabled():
    return LEGACY in bpy.context.preferences.addons


def legacy_path():
    """The folder of the old Renderbricker: the registered module's, else the first in Blender's add-on folders."""
    mod = _legacy_module()
    if mod is not None and getattr(mod, "__file__", None):
        return os.path.dirname(os.path.abspath(mod.__file__))
    for p in addon_utils.paths():
        if os.path.isfile(os.path.join(p, LEGACY, "__init__.py")):
            return os.path.join(p, LEGACY)
    return None


def blocked():
    """'LEGACY' when an old Renderbricker is enabled or present; else None."""
    if legacy_enabled() or legacy_path():
        return 'LEGACY'
    return None


def remove_legacy():
    """Disable the old Renderbricker and delete its folder; (True, path) or (False, path) when it cannot be deleted."""
    path = legacy_path()
    if legacy_enabled():
        addon_utils.disable(LEGACY, default_set=True)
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
            _lines(L, "The old Renderbricker is removed. Restart Blender to finish.", context)
            return
        if FAILED[0]:
            _lines(L, "The old Renderbricker is switched off, but its folder could not be deleted. Close Blender and "
                      "delete this folder by hand:", context)
            L.label(text=FAILED[0])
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


CLASSES = (MECSUB_PT_notice, MECSUB_OT_remove_old)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        if c.is_registered:
            bpy.utils.unregister_class(c)
