"""Test of build_addon.py (system Python; needs Blender, so not in .precommit): the extension zip and the repository
index beside it - one package, the newest only, its archive the zip beside the index (UPDATES #80).
python scripts/core/test_build_addon.py   -> exit 0 when every check passes"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE)).replace(os.sep, "/")
sys.path.insert(0, HERE)
import build_addon  # noqa: E402

fails = []


def ok(name, cond, detail=""):
    print(f"CHECK {name}: {detail} {'PASS' if cond else 'FAIL'}")
    if not cond:
        fails.append(name)


p = subprocess.run([sys.executable, os.path.join(HERE, "build_addon.py")], capture_output=True, text=True)
out = p.stdout + p.stderr
v = build_addon.version()
z = f"{ROOT}/addon/dist/renderbricker-{v}.zip"
ok("exit 0, BUILT and INDEX lines", p.returncode == 0 and f"BUILT {z}" in out and "INDEX " in out, out[-300:])
idx_path = f"{ROOT}/addon/dist/index.json"
idx = json.load(open(idx_path, encoding="utf-8")) if os.path.isfile(idx_path) else {"data": [{}]}
ok("one package, the newest only", [(d.get("id"), d.get("version")) for d in idx["data"]] == [("renderbricker", v)],
   str([(d.get("id"), d.get("version")) for d in idx["data"]]))
d = idx["data"][0]
ok("the archive is the zip of this release (absolute: an old index never names a newer release's zip)",
   d.get("archive_url") == f"https://github.com/Renderbricks/Renderbricker/releases/download/v{v}/renderbricker-{v}.zip"
   and os.path.isfile(z) and d.get("archive_size") == os.path.getsize(z)
   and str(d.get("archive_hash", "")).startswith("sha256:"), str(d.get("archive_url")))
ok("no staging folder left", not os.path.isdir(f"{ROOT}/addon/dist/_index"))
print(f"RESULT {'all passed' if not fails else 'FAILED: ' + ', '.join(fails)}")
sys.exit(1 if fails else 0)
