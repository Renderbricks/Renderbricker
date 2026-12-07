"""Updates through Renderbricker's own extension repository (UPDATES #80, design 2026-12-07).

The only module that touches Blender's extension system (`bl_pkg`, the operators `extensions.*` and
`preferences.extension_repo_add`). It reads what Blender already knows and starts Blender's own operators - no network
call, download or unpack of its own. Every access sits in try/except: when Blender's internals differ, the rows are
simply not drawn.
"""
import bpy

REPO_URL = "https://github.com/Renderbricks/Renderbricker/releases/latest/download/index.json"
PKG_ID = "renderbricker"


def _norm(url):
    return (url or "").strip().rstrip("/").lower()


def _repos():
    try:
        return list(bpy.context.preferences.extensions.repos)
    except Exception:       # noqa: BLE001 - no extension system: no rows
        return []


def repo_of(module_name):
    """(index, repository) of the repository a module bl_ext.<repo>.renderbricker lives in, or None."""
    parts = (module_name or "").split(".")
    if len(parts) < 3 or parts[0] != "bl_ext":
        return None
    for i, r in enumerate(_repos()):
        if getattr(r, "module", None) == parts[1]:
            return i, r
    return None


def own_repo():
    """(index, repository) this copy of Renderbricker was installed into."""
    return repo_of(__package__)


def is_ours(repo):
    """Our remote repository - the URL compared without case and a trailing slash."""
    try:
        return bool(repo.use_remote_url) and _norm(repo.remote_url) == _norm(REPO_URL)
    except Exception:       # noqa: BLE001
        return False


def installed_from_ours():
    found = own_repo()
    return bool(found) and is_ours(found[1])


def uninstall_copy(module_name):
    """Uninstall another copy of Renderbricker (Blender's own operator); False instead of an error, and False when its
    folder is still there afterwards. The repository goes by its folder: Blender's repo_index counts only enabled
    repositories with a folder (bl_extension_ops.py:819-841), not the list of the Preferences."""
    found = repo_of(module_name)
    if not found:
        return False
    import os
    folder = os.path.join(found[1].directory, PKG_ID)
    try:
        bpy.ops.extensions.package_uninstall(repo_index=-1, repo_directory=found[1].directory, pkg_id=PKG_ID)
    except Exception:       # noqa: BLE001
        return False
    return not os.path.isdir(folder)


class MECSUB_OT_open_extensions(bpy.types.Operator):
    bl_idname = "mecsub.open_extensions"
    bl_label = "Open Extensions"
    bl_description = "Opens the Preferences at Get Extensions, where installed extensions are listed and removed"

    def execute(self, context):
        try:
            context.preferences.active_section = 'EXTENSIONS'
            bpy.ops.screen.userpref_show('INVOKE_DEFAULT')
        except Exception:   # noqa: BLE001 - no window (background)
            return {'CANCELLED'}
        return {'FINISHED'}


# ---------------------------------------------------------------- the panel's rows
REPO_NAME = "Renderbricker"
_CACHE = [0.0, None]        # (time, state) - draw is called often; the state is kept a few seconds
_KEEP = 5.0


def find_ours():
    """(index, repository) of our remote repository in the Preferences, also when it is disabled."""
    for i, r in enumerate(_repos()):
        if is_ours(r):
            return i, r
    return None


def forget():
    _CACHE[0], _CACHE[1] = 0.0, None


def newest():
    """The version of Renderbricker in our repository as Blender's cache has it (after its last check), or None."""
    found = own_repo()
    if not found:
        return None
    import bl_pkg
    store = bl_pkg.repo_cache_store_ensure()
    pkgs = store.refresh_remote_from_directory(directory=found[1].directory, error_fn=lambda exc: None)
    pkg = (pkgs or {}).get(PKG_ID)
    return getattr(pkg, "version", None)


def _tuple(version):
    return tuple(int(x) for x in str(version).split("."))


def _state():
    if installed_from_ours():
        if not bpy.app.online_access or bpy.context.window_manager.extensions_updates <= 0:
            return None                 # Blender does not check, or knows no update; a stale cache shows no row
        from . import common
        version = newest()
        if version and _tuple(version) > _tuple(common.VERSION):
            return ('UPDATE', version)
        return None
    if own_repo() is None:
        return None                     # not an extension install (a test or a development copy)
    ours = find_ours()
    return ('NOT_FROM_REPO', '') if ours and ours[1].enabled else ('NO_REPO', '')


def state():
    """('UPDATE', version) Blender knows a newer Renderbricker in our repository; ('NO_REPO', '') this copy is not
    from our repository and Blender has none of ours; ('NOT_FROM_REPO', '') ours exists, this copy is from another;
    None otherwise - also when Blender's internals cannot be read."""
    import time
    now = time.monotonic()
    if now - _CACHE[0] < _KEEP:
        return _CACHE[1]
    try:
        result = _state()
    except Exception:       # noqa: BLE001 - internals differ: no row
        result = None
    _CACHE[0], _CACHE[1] = now, result
    return result


def draw_rows(layout, context):
    """At the top of the panel: the row that applies, or nothing."""
    try:
        st = state()
        if not st:
            return
        box = layout.box()
        col = box.column(align=True)
        kind = st[0]
        if kind == 'UPDATE':
            col.label(text=f"Renderbricker {st[1]} is available", icon='IMPORT')
            found = own_repo()
            # Blender's own install, as its extension list draws it - no operator of ours around it: the install
            # disables this add-on while it runs (bl_extension_ops.py:3362-3369)
            op = col.operator("extensions.package_install", text="Update", icon='FILE_REFRESH')
            op.repo_index = -1                      # by its folder: see uninstall_copy
            op.repo_directory = found[1].directory
            op.pkg_id = PKG_ID
        elif kind == 'NO_REPO':
            col.label(text="This installation gets no updates", icon='INFO')
            if not bpy.app.online_access:
                col.label(text="Allow Online Access is off in the Preferences", icon='BLANK1')
            col.operator(MECSUB_OT_add_update_repo.bl_idname, text=MECSUB_OT_add_update_repo.bl_label,
                         icon='URL')
        elif kind == 'NOT_FROM_REPO':
            col.label(text="Install Renderbricker from the update repository", icon='INFO')
            col.operator(MECSUB_OT_open_extensions.bl_idname, text=MECSUB_OT_open_extensions.bl_label,
                         icon='PREFERENCES')
    except Exception:       # noqa: BLE001 - never break the panel
        return


class MECSUB_OT_add_update_repo(bpy.types.Operator):
    bl_idname = "mecsub.add_update_repo"
    bl_label = "Add Update Repository"
    bl_description = ("Adds Renderbricker's update repository to the Preferences, with Check for Updates on Startup. "
                      "Then install Renderbricker from it once under Get Extensions")

    def execute(self, context):
        try:
            found = find_ours()
            if found:
                found[1].enabled = True        # there already: switched on, never a second one
            else:
                bpy.ops.preferences.extension_repo_add(name=REPO_NAME, type='REMOTE', remote_url=REPO_URL,
                                                       use_sync_on_startup=True)
        except Exception as exc:    # noqa: BLE001
            self.report({'WARNING'}, f"The update repository could not be added: {exc}")
            return {'CANCELLED'}
        forget()
        self.report({'INFO'}, "Update repository added. Install Renderbricker from it once under Preferences > "
                              "Get Extensions")
        return {'FINISHED'}


CLASSES = (MECSUB_OT_open_extensions, MECSUB_OT_add_update_repo)
