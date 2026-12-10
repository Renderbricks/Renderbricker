"""Build the Color Shelf's data (UPDATES #82): addon/renderbricker/color_shelf/colors.json and one preview per colour.

Usage:
  python build_color_shelf.py [--index <colour_index.json>] [--previews <folder of <code>.png>] [--format webp|jpg]
The colours are those of the Editor's colour index (Renderbricks repository, _CLAUDE_/ldraw/colours/) whose Mecabricks
id has a record in the vendored Physicalbricks library and whose status is official or legacy; each preview is the
index's 128 x 128 PNG of a round 1 x 1 brick, saved as <record id>.webp (quality 90, alpha kept) or .jpg (on grey).
Defaults: $RENDERBRICKS_REPO, else the sibling folder *_Renderbricks of the add-on's main checkout. A rebuild without
changes changes nothing (no date in the file). System Python with Pillow."""
import argparse
import glob
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PKG = os.path.join(ROOT, "addon", "renderbricker")
OUT = os.path.join(PKG, "color_shelf")
STATUS = ("official", "legacy")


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
    data = {"version": 1, "groups": groups, "colors": shelf}
    with open(os.path.join(OUT, "colors.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
        f.write("\n")
    size = sum(os.path.getsize(os.path.join(target, f)) for f in wanted)
    print(f"COLORS {len(shelf)}  previews {size} bytes  {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
