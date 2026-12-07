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
    """Uninstall another copy of Renderbricker (Blender's own operator); False instead of an error."""
    found = repo_of(module_name)
    if not found:
        return False
    try:
        return 'FINISHED' in bpy.ops.extensions.package_uninstall(repo_index=found[0], pkg_id=PKG_ID)
    except Exception:       # noqa: BLE001
        return False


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
