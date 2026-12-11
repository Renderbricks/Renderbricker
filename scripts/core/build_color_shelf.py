"""Build the Color Shelf's data (UPDATES #82): addon/renderbricker/color_shelf/colors.json and one preview per colour.

Usage:
  python build_color_shelf.py [--index <colour_index.json>] [--previews <folder of <code>.png>] [--format webp|jpg]
                              [--blend [--blender <exe>]]
The colours are those of the Editor's colour index (Renderbricks repository, _CLAUDE_/ldraw/colours/) whose Mecabricks
id has a record in the vendored Physicalbricks library and whose status is official or legacy; each preview is the
index's 128 x 128 PNG of a round 1 x 1 brick, saved as <record id>.webp (quality 90, alpha kept) or .jpg (on grey).
Defaults: $RENDERBRICKS_REPO, else the sibling folder *_Renderbricks of the add-on's main checkout. A rebuild without
changes changes nothing (no date in the file). System Python with Pillow.
The asset shelf below the 3D view (plan 2026-12-11-color-shelf-asset-shelf) reads colors.blend - one material asset per
colour, named as colors.json's "asset", in its group's catalog (blender_assets.cats.txt, fixed ids), tagged
rb_color:<id>, with the WebP as its preview. A .blend is not byte-stable, so colors.blend is rebuilt only with --blend
(Blender 5.2 LTS - the file opens from 4.5 on; make_color_library.py); json, previews and catalogs on every run."""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PKG = os.path.join(ROOT, "addon", "renderbricker")
OUT = os.path.join(PKG, "color_shelf")
STATUS = ("official", "legacy")
CATALOG_NAMESPACE = uuid.UUID("6f0c5a3e-2b1d-4c8e-9a57-3d2e1f4b8c60")   # fixed: the catalog ids never change
TAG = "rb_color:"
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def asset_name(colour):
    """The asset's name, the one place it is made: LEGO number and name ("26 Black"; no number: the name)."""
    return f"{colour['lego']} {colour['name']}".strip()


def catalogs(groups):
    """{group: catalog uuid} - uuid5 of the group's name, stable from build to build."""
    return {g: str(uuid.uuid5(CATALOG_NAMESPACE, g)) for g in groups}


def cats_text(cats):
    """blender_assets.cats.txt: VERSION 1 and one line <uuid>:<path>:<simple name> per group, in group order."""
    return "VERSION 1\n" + "".join(f"{u}:{g}:{g}\n" for g, u in cats.items())


def build_blend(blender):
    """colors.blend through make_color_library.py in a neutral work folder, then copied into the package."""
    import tempfile
    work = tempfile.mkdtemp(prefix="rb_color_library_", dir="C:/tmp" if os.path.isdir("C:/tmp") else None)
    out = os.path.join(work, "colors.blend")
    p = subprocess.run([blender, "-b", "--factory-startup", "--python", os.path.join(HERE, "make_color_library.py"),
                        "--", os.path.join(OUT, "colors.json"), os.path.join(OUT, "previews"),
                        os.path.join(PKG, "physicalbricks", "data", "materials.json"), out],
                       capture_output=True, text=True, creationflags=FLAGS, cwd=work)
    lines = [ln for ln in p.stdout.splitlines() if ln.startswith(("LIBRARY", "REFUSED", "ERROR"))]
    print("\n".join(lines))
    if p.returncode != 0 or not os.path.isfile(out) or not any(ln.startswith("LIBRARY") for ln in lines):
        print(p.stdout[-2000:] + p.stderr[-2000:], file=sys.stderr)
        return False
    shutil.copyfile(out, os.path.join(OUT, "colors.blend"))
    shutil.rmtree(work, ignore_errors=True)
    return True


def renderbricks_repo():
    env = os.environ.get("RENDERBRICKS_REPO")
    if env:
        return env
    env_git = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE")}
    try:
        common = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=ROOT,
                                capture_output=True, check=True, text=True, env=env_git).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None
    hits = sorted(glob.glob(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(common))), "*_Renderbricks")))
    return hits[0] if hits else None


def colours(index, records, groups):
    """The shelf's colours in order: group, class within the group, then id; each id once."""
    order = {cls: (g, k) for g, (_name, classes) in enumerate(groups) for k, cls in enumerate(classes)}
    seen, out = set(), []
    for c in index:
        cid = c.get("mecabricks")
        rec = records.get(str(cid)) if cid is not None else None
        if rec is None or c.get("status") not in STATUS or cid in seen or rec["class"] not in order:
            continue
        seen.add(cid)
        out.append({"id": cid, "name": rec["name"].replace("_", " "), "lego": c.get("lego") or "",
                    "class": rec["class"], "status": c["status"], "ldraw": c["code"]})
    return sorted(out, key=lambda c: (*order[c["class"]], c["id"]))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--index")
    ap.add_argument("--previews")
    ap.add_argument("--format", choices=("webp", "jpg"), default="webp")
    ap.add_argument("--blend", action="store_true", help="also rebuild colors.blend (Blender 5.2 LTS)")
    ap.add_argument("--blender", help="Blender for --blend (default: as build_addon.py finds it)")
    a = ap.parse_args(argv)
    repo = renderbricks_repo()
    base = os.path.join(repo, "_CLAUDE_", "ldraw", "colours") if repo else ""
    index_path = a.index or os.path.join(base, "colour_index.json")
    preview_dir = a.previews or os.path.join(base, "previews")
    if not os.path.isfile(index_path):
        print(f"no colour index: {index_path}", file=sys.stderr)
        return 1
    from PIL import Image
    index = json.load(open(index_path, encoding="utf-8"))
    records_path = os.path.join(PKG, "physicalbricks", "data", "materials.json")
    records = json.load(open(records_path, encoding="utf-8"))["records"]
    groups = [[g, list(ks)] for g, ks in index.get("groups") or json.load(
        open(os.path.join(repo, "materials", "colours.json"), encoding="utf-8"))["groups"]]
    shelf = colours(index["colours"], records, groups)
    target = os.path.join(OUT, "previews")
    os.makedirs(target, exist_ok=True)
    wanted = set()
    for c in shelf:
        src = os.path.join(preview_dir, f"{c['ldraw']}.png")
        if not os.path.isfile(src):
            print(f"no preview for {c['id']} {c['name']}: {src}", file=sys.stderr)
            return 1
        name = f"{c['id']}.{a.format}"
        wanted.add(name)
        img = Image.open(src).convert("RGBA")
        out = os.path.join(target, name)
        if a.format == "webp":
            img.save(out, "WEBP", quality=90, method=6)
        else:
            flat = Image.new("RGB", img.size, (48, 48, 48))
            flat.paste(img, mask=img.split()[3])
            flat.save(out, "JPEG", quality=90, optimize=True)
    for f in os.listdir(target):
        if f not in wanted:
            os.remove(os.path.join(target, f))
    for c in shelf:
        c["asset"] = asset_name(c)
    cats = catalogs([g for g, _ks in groups])
    with open(os.path.join(OUT, "blender_assets.cats.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(cats_text(cats))
    data = {"version": 2, "groups": groups, "catalogs": cats, "colors": shelf}
    with open(os.path.join(OUT, "colors.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
        f.write("\n")
    size = sum(os.path.getsize(os.path.join(target, f)) for f in wanted)
    print(f"COLORS {len(shelf)}  previews {size} bytes  {OUT}")
    if a.blend:
        blender = a.blender
        if not blender:
            sys.path.insert(0, HERE)
            from run_suite import _default_blender
            blender = _default_blender()
        if not build_blend(blender):
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
