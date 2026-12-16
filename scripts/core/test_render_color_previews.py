"""Test of render_color_previews.py's pure functions (system Python with Pillow; no Blender): which colours lack a
preview, and the look check's measure (UPDATES #82, plan 2026-12-16-color-shelf-categories, task 1).
python scripts/core/test_render_color_previews.py   -> exit 0 when every check passes"""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE)).replace(os.sep, "/")
sys.path.insert(0, HERE)
import build_color_shelf  # noqa: E402
import render_color_previews as R  # noqa: E402

fails = []


def ok(name, cond, detail=""):
    print(f"CHECK {name}: {detail} {'PASS' if cond else 'FAIL'}")
    if not cond:
        fails.append(name)


records = json.load(open(f"{ROOT}/addon/renderbricker/physicalbricks/data/materials.json", encoding="utf-8"))["records"]
ok("all but Unknown", len(R.wanted_ids(records, set())) == 246 and R.wanted_ids(records, set())[0] == 1,
   str(len(R.wanted_ids(records, set()))))
ok("what is there is left out", 26 not in R.wanted_ids(records, {26}) and len(R.wanted_ids(records, {26})) == 245)
ok("thresholds", (R.COLOUR_MAX, R.ALPHA_MAX) == (0.015, 0.01))

shelf = json.load(open(f"{ROOT}/addon/renderbricker/color_shelf/colors.json", encoding="utf-8"))
ldraw = {c["id"]: c.get("ldraw") for c in shelf["colors"]}
repo = build_color_shelf.renderbricks_repo()


def png_of(cid):
    return os.path.join(repo, "_CLAUDE_", "ldraw", "colours", "previews", f"{ldraw[cid]}.png")


if repo and os.path.isfile(png_of(26)) and os.path.isfile(png_of(1)):
    tmp = tempfile.mkdtemp(prefix="rb_test_previews_")
    R.write_webp(png_of(26), os.path.join(tmp, "26.webp"))
    R.write_webp(png_of(1), os.path.join(tmp, "1.webp"))
    same = R.difference(png_of(26), os.path.join(tmp, "26.webp"))
    other = R.difference(png_of(26), os.path.join(tmp, "1.webp"))
    ok("a picture against its own WebP", same[0] <= 0.01 and same[1] == 0, f"{same[0]:.4f} {same[1]:.4f}")  # codec
    ok("another colour fails", other[0] > R.COLOUR_MAX, f"{other[0]:.4f}")
    shutil.rmtree(tmp, ignore_errors=True)
else:
    print("CHECK a picture against its own WebP: no Renderbricks repository SKIP")
    print("CHECK another colour fails: no Renderbricks repository SKIP")
print(f"RESULT {'all passed' if not fails else 'FAILED: ' + ', '.join(fails)}")
sys.exit(1 if fails else 0)
