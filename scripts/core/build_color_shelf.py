"""Build the Color Shelf's data (UPDATES #82): color_shelf/colors.json, the catalogs and colors.blend in the add-on.

Usage:
  python build_color_shelf.py [--index <colour_index.json>] [--blend [--blender <exe>]]
The colours are every record of the vendored Physicalbricks library but Unknown (id 0) - 246 - in the website's ten
classes plus Unofficial (CATEGORIES; a colour whose availability is unofficial goes there only), ordered by category,
then id. Status from the record's availability. The Editor's colour index (Renderbricks repository,
_CLAUDE_/ldraw/colours/, default $RENDERBRICKS_REPO, else the sibling folder *_Renderbricks of the add-on's main
checkout) gives the LDraw code of the colours it has (official or legacy). The previews are the package's own
previews/<id>.webp, rendered by render_color_previews.py (ACES 2.0 + Reference Gamut Compression, maintainer
16.12.2026); a colour without one ends the build. A rebuild without changes changes nothing (no date in the file).
System Python.
The asset shelf below the 3D view reads colors.blend - one material asset per colour, named as colors.json's "asset",
in its category's catalog (blender_assets.cats.txt, "01 Opaque" ... "11 Unofficial", ids uuid5 of the category key),
tagged rb_color:<id>, with the WebP as its preview. A .blend is not byte-stable, so colors.blend is rebuilt only with
--blend (Blender 5.2 LTS - the file opens from 4.5 on; make_color_library.py); json and catalogs on every run."""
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
INDEX_STATUS = ("official", "legacy")       # index entries whose LDraw code a colour takes
STATUS = {"current": "official", "legacy": "legacy", "unofficial": "unofficial"}    # record availability -> status
# The website's order and labels (its build's #library-data, texts.groups / texts.classes, 16.12.2026): the ten
# Physicalbricks classes, plus Unofficial (maintainer 15.12.2026: colours no LEGO set has).
CATEGORIES = [("solid", "Opaque"), ("rubber", "Rubber"), ("speckle", "Speckle"), ("transparent", "Transparent"),
              ("milky", "Milky"), ("opal", "Opal"), ("glitter", "Glitter"), ("pearlescent", "Pearlescent"),
              ("metal", "Metallic"), ("chrome", "Chrome"), ("unofficial", "Unofficial")]
CATALOG_NAMESPACE = uuid.UUID("6f0c5a3e-2b1d-4c8e-9a57-3d2e1f4b8c60")   # fixed: the catalog ids never change
TAG = "rb_color:"
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def asset_name(colour):
    """The asset's name, the one place it is made: LEGO number and name ("26 Black"; no number: the name)."""
    return f"{colour['lego']} {colour['name']}".strip()


def catalogs(categories):
    """{category key: catalog uuid} - uuid5 of the key, stable from build to build and across relabelling."""
    return {k: str(uuid.uuid5(CATALOG_NAMESPACE, k)) for k, _label in categories}


def catalog_name(place, label):
    """The catalog's path and name: numbered, so the shelf's All (sorted by catalog path) follows the website's order
    (maintainer 16.12.2026: „Website-Reihenfolge“); the sidebar's Group keeps the plain labels. A new category gets
    the next free number at the end - never renumber or relabel a catalog: Blender keeps a user's ticked tabs in the
    Preferences by path, and a changed path leaves a tab that shows nothing (asset_shelf.cc 869-879)."""
    return f"{place:02d} {label}"


def cats_text(categories, cats):
    """blender_assets.cats.txt: VERSION 1 and one line <uuid>:<NN label>:<NN label> per category, in order."""
    return "VERSION 1\n" + "".join(f"{cats[k]}:{catalog_name(i, label)}:{catalog_name(i, label)}\n"
                                    for i, (k, label) in enumerate(categories, 1))


def category_of(record):
    """'unofficial' when the record's availability is unofficial, else its class."""
    return "unofficial" if record["availability"]["status"] == "unofficial" else record["class"]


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


def colours(records, index):
    """The shelf's colours: every record but 0, ordered by category, then id. ValueError on a class or status the
    tables do not know."""
    keys = [k for k, _label in CATEGORIES]
    ldraw = {}
    for c in index:
        if c.get("mecabricks") is not None and c.get("status") in INDEX_STATUS:
            ldraw.setdefault(c["mecabricks"], c["code"])
    out = []
    for key, rec in records.items():
        cid = int(key)
        if cid == 0:
            continue
        status = rec.get("availability", {}).get("status")
        if status not in STATUS or category_of(rec) not in keys:
            raise ValueError(f"colour {cid}: class {rec.get('class')!r} / status {status!r} not in the tables")
        lego = rec["availability"].get("lego_id")
        colour = {"id": cid, "name": rec["name"].replace("_", " "), "lego": "" if lego is None else str(lego),
                  "class": rec["class"], "status": STATUS[status], "category": category_of(rec)}
        if cid in ldraw:
            colour["ldraw"] = ldraw[cid]
        colour["asset"] = asset_name(colour)
        out.append(colour)
    return sorted(out, key=lambda c: (keys.index(c["category"]), c["id"]))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--index")
    ap.add_argument("--blend", action="store_true", help="also rebuild colors.blend (Blender 5.2 LTS)")
    ap.add_argument("--blender", help="Blender for --blend (default: as build_addon.py finds it)")
    a = ap.parse_args(argv)
    repo = renderbricks_repo()
    index_path = a.index or (os.path.join(repo, "_CLAUDE_", "ldraw", "colours", "colour_index.json") if repo else "")
    if not os.path.isfile(index_path):
        print(f"no colour index: {index_path}", file=sys.stderr)
        return 1
    index = json.load(open(index_path, encoding="utf-8"))
    records_path = os.path.join(PKG, "physicalbricks", "data", "materials.json")
    records = json.load(open(records_path, encoding="utf-8"))["records"]
    try:
        shelf = colours(records, index["colours"])
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    target = os.path.join(OUT, "previews")
    for c in shelf:
        if not os.path.isfile(os.path.join(target, f"{c['id']}.webp")):
            print(f"no preview for {c['id']} {c['name']}: run scripts/core/render_color_previews.py", file=sys.stderr)
            return 1
    wanted = {f"{c['id']}.webp" for c in shelf}
    for f in os.listdir(target):
        if f not in wanted:
            os.remove(os.path.join(target, f))
    cats = catalogs(CATEGORIES)
    with open(os.path.join(OUT, "blender_assets.cats.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(cats_text(CATEGORIES, cats))
    data = {"version": 3, "categories": [list(p) for p in CATEGORIES], "catalogs": cats, "colors": shelf}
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
        if os.path.isdir(blender):      # a Blender folder: its executable (always started with -b)
            blender = os.path.join(blender, "blender.exe" if os.name == "nt" else "blender")
        if not build_blend(blender):
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
