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


def main():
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
    print("BUILT", out)
    stage = f"{DIST}/_index"                # only this zip: the index lists the newest release only
    shutil.rmtree(stage, ignore_errors=True)
    os.makedirs(stage)
    try:
        shutil.copy2(out, stage)
        if not _blender(blender, "server-generate", "--repo-dir", stage):
            print("server-generate failed", file=sys.stderr)
            return 1
        shutil.copy2(f"{stage}/index.json", f"{DIST}/index.json")
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    print("INDEX", f"{DIST}/index.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
