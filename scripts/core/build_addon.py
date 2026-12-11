"""Package the add-on as a Blender extension and write its repository index (system Python; UPDATES #80).

Usage:
  python build_addon.py
Builds addon/renderbricker with Blender's `extension build` to addon/dist/renderbricker-<version>.zip, validates it,
and writes addon/dist/index.json - the repository index that goes onto every GitHub release beside the zip (it lists
this zip only: Blender's remote URL .../releases/latest/download/index.json always names the newest release).
Blender: RENDERBRICKER_BLENDER, else _CLAUDE_/blender_path.txt, else `blender` on PATH (run_suite._default_blender).
"""
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE)).replace(os.sep, "/")
PKG = f"{ROOT}/addon/renderbricker"
DIST = f"{ROOT}/addon/dist"
RELEASES = "https://github.com/Renderbricks/Renderbricker/releases/download"   # + /vX.Y.Z/<zip>
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)       # no console window per Blender (global rule)


def version():
    """The version in blender_manifest.toml (system Python 3.10 has no tomllib)."""
    text = open(f"{PKG}/blender_manifest.toml", encoding="utf-8").read()
    return re.search(r'^version\s*=\s*"([^"]+)"', text, re.M).group(1)


def _blender(blender, *args):
    p = subprocess.run([blender, "--factory-startup", "--command", "extension", *args],
                       capture_output=True, text=True, creationflags=FLAGS)
    if p.returncode != 0:
        print(p.stdout + p.stderr, file=sys.stderr)
    return p.returncode == 0


def shelf_files():
    """The Color Shelf's files the zip must hold (UPDATES #82): colors.json, the asset library colors.blend with its
    catalogs, one preview per colour; None: missing."""
    import json
    path = f"{PKG}/color_shelf/colors.json"
    if not os.path.isfile(path):
        return None
    ids = [c["id"] for c in json.load(open(path, encoding="utf-8"))["colors"]]
    folder = f"{PKG}/color_shelf/previews"
    stems = {os.path.splitext(f)[0]: f for f in (os.listdir(folder) if os.path.isdir(folder) else [])}
    if any(str(i) not in stems for i in ids):
        return None
    library = ["color_shelf/colors.blend", "color_shelf/blender_assets.cats.txt"]
    if not all(os.path.isfile(f"{PKG}/{f}") for f in library):
        return None
    return ["color_shelf/colors.json", *library] + [f"color_shelf/previews/{stems[str(i)]}" for i in ids]


def main():
    wanted = shelf_files()
    if wanted is None:
        print("Color Shelf data missing - run scripts/core/build_color_shelf.py", file=sys.stderr)
        return 1
    sys.path.insert(0, HERE)
    from run_suite import _default_blender
    blender = _default_blender()
    os.makedirs(DIST, exist_ok=True)
    out = f"{DIST}/renderbricker-{version()}.zip"
    if os.path.exists(out):
        os.remove(out)
    if not (_blender(blender, "build", "--source-dir", PKG, "--output-filepath", out)
            and _blender(blender, "validate", out)):
        print("extension build or validate failed", file=sys.stderr)
        return 1
    import zipfile
    held = set(zipfile.ZipFile(out).namelist())
    if not set(wanted) <= held:
        print(f"the zip lacks Color Shelf files: {sorted(set(wanted) - held)[:5]}", file=sys.stderr)
        return 1
    print("BUILT", out)
    stage = f"{DIST}/_index"                # only this zip: the index lists the newest release only
    shutil.rmtree(stage, ignore_errors=True)
    os.makedirs(stage)
    try:
        shutil.copy2(out, stage)
        if not _blender(blender, "server-generate", "--repo-dir", stage):
            print("server-generate failed", file=sys.stderr)
            return 1
        # the archive as the absolute URL of this release: Blender resolves "./<zip>" against the index URL, and
        # .../latest/download/ names the newest release at download time - a copy of an older index would then
        # point at a zip that is not there (404)
        import json
        idx = json.load(open(f"{stage}/index.json", encoding="utf-8"))
        for d in idx["data"]:
            d["archive_url"] = f"{RELEASES}/v{version()}/{os.path.basename(out)}"
        with open(f"{DIST}/index.json", "w", encoding="utf-8", newline="\n") as f:
            json.dump(idx, f, indent=2)
            f.write("\n")
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    print("INDEX", f"{DIST}/index.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
