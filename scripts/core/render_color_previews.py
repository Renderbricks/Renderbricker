"""Previews for the Color Shelf's colours that have none (UPDATES #82, plan 2026-12-16-color-shelf-categories, task 1).

Usage:
  python render_color_previews.py [--list] [--check] [--ids <id> ...] [--template <.blend>] [--blender <exe>]
                                  [--work <dir>] [--sheet <png>]
  --list    print WANTED <n>: <ids> - every Physicalbricks record but Unknown (0) without previews/<id>.webp - and stop
  --check   render CONTROLS into the work folder only and compare each with its shipped preview:
            LOOK <id> colour <x> alpha <y> PASS|FAIL, exit 1 on any FAIL (against the shipped ACES previews; with
            --view template --probe against the Farm's AgX pictures of 30.11.)
  --all     render all 246 anew (maintainer 16.12.2026: every preview in ACES 2.0 + Reference Gamut Compression)
  --view    aces (default: ACES 2.0 with the look Reference Gamut Compression, set for the render only) or template
  --sheet   after the run (or alone): the controls shipped | new, then the new tiles with id and name, on the shelf grey
  without --list / --check: render the wanted ids (or --ids) and write each as previews/<id>.webp (quality 90, alpha)

The first 202 previews were rendered on the Renderfarm on 30.11.2026 from the Editor's scene editor_colours.blend
(Renderbricks repository, _CLAUDE_/materials_blender/07_Renderfarm/scenes/) in AgX; since 16.12.2026 all 246 are
rendered here from the same scene in ACES 2.0 with Reference Gamut Compression (the rule for every render). The scene
is copied into the work folder and opened there (color_preview_scene.py), never written. Blender runs headless,
without a window, at low priority, on the GPU; the footer shows the progress. System Python with Pillow and numpy."""
import argparse
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PKG = os.path.join(ROOT, "addon", "renderbricker")
PREVIEWS = os.path.join(PKG, "color_shelf", "previews")
MATERIALS = os.path.join(PKG, "physicalbricks", "data", "materials.json")
COLOUR_MAX = 0.015      # mean |premultiplied RGB| difference, 0..1, where either picture is opaque
ALPHA_MAX = 0.01        # share of pixels whose alpha differs by more than 0.25
CONTROLS = (1, 26, 43, 1001, 114, 127, 200, 20)   # White, Black, Trans Blue; first rubber, glitter, pearl, metal, milky
GREY = (48, 48, 48)
PROBE = [False]         # --probe: render the controls even when the view is not ACES (a sheet, nothing shipped)
VIEW = ["aces"]         # --view: ACES 2.0 + Reference Gamut Compression (maintainer 16.12.2026: all 246 so), or the
                        # template's own view (AgX, as the Farm rendered the first 202 on 30.11.) for --check --probe
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
sys.path.insert(0, HERE)


def records():
    return json.load(open(MATERIALS, encoding="utf-8"))["records"]


def have_ids():
    return {int(os.path.splitext(f)[0]) for f in os.listdir(PREVIEWS) if f.endswith(".webp")}


def wanted_ids(recs, have):
    """Every record id but 0 (Unknown) that has no preview, ascending."""
    return sorted(int(k) for k in recs if k != "0" and int(k) not in have)


def _rgba(path):
    import numpy as np
    from PIL import Image
    return np.asarray(Image.open(path).convert("RGBA"), dtype=np.float64) / 255.0


def difference(png_path, webp_path):
    """(colour, alpha): the mean absolute difference of alpha-premultiplied RGB over the pixels where either alpha is
    above 0.5, and the share of all pixels whose alpha differs by more than 0.25."""
    import numpy as np
    a, b = _rgba(png_path), _rgba(webp_path)
    if a.shape != b.shape:
        return 1.0, 1.0
    pa, pb = a[..., :3] * a[..., 3:], b[..., :3] * b[..., 3:]
    mask = (a[..., 3] > 0.5) | (b[..., 3] > 0.5)
    colour = float(np.abs(pa - pb)[mask].mean()) if mask.any() else 0.0
    alpha = float((np.abs(a[..., 3] - b[..., 3]) > 0.25).mean())
    return colour, alpha


def default_template():
    import build_color_shelf
    repo = build_color_shelf.renderbricks_repo()
    return os.path.join(repo, "_CLAUDE_", "materials_blender", "07_Renderfarm", "scenes", "editor_colours.blend") \
        if repo else ""


def render(ids, template, blender, work, out):
    """color_preview_scene.py over the ids; returns the ids that came out (PREVIEW lines)."""
    from progress import Progress
    copy = os.path.join(work, "template", os.path.basename(template))
    os.makedirs(os.path.dirname(copy), exist_ok=True)
    shutil.copyfile(template, copy)
    os.makedirs(out, exist_ok=True)
    cmd = [blender, "-b", "--factory-startup", "--python", os.path.join(HERE, "color_preview_scene.py"), "--",
           copy, os.path.join(ROOT, "addon"), MATERIALS, out, *map(str, ids)]
    prog = Progress("Renderbricker: color previews")
    prog.set_stage(1, "render", total=len(ids))
    done, lines = [], []
    env = dict(os.environ, RB_PREVIEW_VIEW="ACES") if VIEW[0] == "aces" else dict(os.environ)
    if PROBE[0]:
        env["RB_PREVIEW_PROBE"] = "1"
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace",
                         creationflags=FLAGS, cwd=work, env=env)
    for line in p.stdout:
        lines.append(line)
        if line.startswith(("ROUTE", "LOOKSET", "DEVICES", "REFUSED", "PROBE")):
            print(line.rstrip(), flush=True)
        if line.startswith("PREVIEW "):
            done.append(int(line.split()[1]))
            print(line.rstrip(), flush=True)
            prog.tick()
    p.wait()
    prog.finish()
    with open(os.path.join(work, "render_color_previews.log"), "a", encoding="utf-8") as f:
        f.write("".join(lines))
    if p.returncode != 0:
        print(f"Blender ended with {p.returncode}; log: {os.path.join(work, 'render_color_previews.log')}",
              file=sys.stderr)
    return done


def check(template, blender, work):
    """The route check: the controls rendered from the template and compared with the shipped previews. The shipped
    previews are ACES since 16.12.2026, so the default --view aces compares like with like; --view template --probe
    reproduced the Farm's AgX pictures of 30.11. (run 325: route T 6/8, the two flake colours differ only where the
    flakes lie)."""
    out = os.path.join(work, "check" if not PROBE[0] else f"probe_{VIEW[0]}")
    done = render(list(CONTROLS), template, blender, work, out)
    fails = 0
    for cid in CONTROLS:
        if cid not in done:
            print(f"LOOK {cid} not rendered FAIL")
            fails += 1
            continue
        colour, alpha = difference(os.path.join(out, f"{cid}.png"), os.path.join(PREVIEWS, f"{cid}.webp"))
        good = colour <= COLOUR_MAX and alpha <= ALPHA_MAX
        fails += not good
        print(f"LOOK {cid} colour {colour:.4f} alpha {alpha:.4f} {'PASS' if good else 'FAIL'}")
    return 1 if fails else 0


def write_webp(png, target):
    """The render as WebP (quality 90, alpha): no colour under a fully transparent pixel, and exact so the encoder keeps
    it so - Blender draws previews premultiplied, such a colour showed as bars next to the bricks (a user, 1.7.0)."""
    import numpy as np
    from PIL import Image
    px = np.array(Image.open(png).convert("RGBA"))
    px[px[..., 3] == 0, :3] = 0
    Image.fromarray(px, "RGBA").save(target, "WEBP", quality=90, method=6, exact=True)


def sheet(path, work, new_ids):
    """The controls as shipped | new (when the check ran), then the new tiles with id and name, on the shelf grey."""
    from PIL import Image, ImageDraw
    recs = records()
    tile, label, cols = 128, 30, 8
    check_dir = os.path.join(work, "check")
    controls = [c for c in CONTROLS if os.path.isfile(os.path.join(check_dir, f"{c}.png"))]
    rows_c = (len(controls) * 2 + cols - 1) // cols
    rows_n = (len(new_ids) + cols - 1) // cols
    head = 28
    img = Image.new("RGB", (cols * tile, head * 2 + (rows_c + rows_n) * (tile + label)), GREY)
    draw = ImageDraw.Draw(img)

    def put(i, row0, png, text):
        x, y = (i % cols) * tile, row0 + (i // cols) * (tile + label)
        pic = Image.open(png).convert("RGBA")
        img.paste(pic, (x, y), pic)
        draw.text((x + 4, y + tile + 2), text[:22], fill=(230, 230, 230))

    draw.text((6, 8), "controls: shipped | new", fill=(255, 255, 255))
    for k, cid in enumerate(controls):
        put(2 * k, head, os.path.join(PREVIEWS, f"{cid}.webp"), f"{cid} shipped")
        put(2 * k + 1, head, os.path.join(check_dir, f"{cid}.png"), f"{cid} new")
    y0 = head + rows_c * (tile + label)
    draw.text((6, y0 + 8), f"new previews: {len(new_ids)}", fill=(255, 255, 255))
    for k, cid in enumerate(new_ids):
        put(k, y0 + head, os.path.join(PREVIEWS, f"{cid}.webp"), f"{cid} {recs[str(cid)]['name'].replace('_', ' ')}")
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    img.save(path)
    print(f"SHEET {path}")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--ids", nargs="*", type=int)
    ap.add_argument("--template")
    ap.add_argument("--blender", help="Blender executable or its folder")
    ap.add_argument("--work", default="C:/tmp/rb_color_previews")
    ap.add_argument("--all", action="store_true", help="render every colour anew, not only those without a preview")
    ap.add_argument("--view", choices=("template", "aces"), default="aces",
                    help="the template's view transform, or ACES 2.0 with Reference Gamut Compression")
    ap.add_argument("--probe", action="store_true", help="with --check: render even when the view is not ACES")
    ap.add_argument("--sheet", help="write the sheet to this PNG (with --ids: the tiles shown as new)")
    a = ap.parse_args(argv)
    VIEW[0] = a.view
    PROBE[0] = a.probe
    wanted = wanted_ids(records(), have_ids())
    if a.list:
        print(f"WANTED {len(wanted)}: {' '.join(map(str, wanted))}")
        return 0
    if a.sheet and not a.check and a.ids is not None and not a.blender:
        sheet(a.sheet, a.work, a.ids)
        return 0
    template = a.template or default_template()
    if not os.path.isfile(template):
        print(f"no template scene: {template}", file=sys.stderr)
        return 1
    blender = a.blender
    if not blender:
        from run_suite import _default_blender
        blender = _default_blender()
    if os.path.isdir(blender):      # a Blender folder: its executable (always started with -b, see render())
        blender = os.path.join(blender, "blender.exe" if os.name == "nt" else "blender")
    os.makedirs(a.work, exist_ok=True)
    if a.check:
        return check(template, blender, a.work)
    ids = a.ids if a.ids else wanted_ids(records(), set()) if a.all else wanted
    if not ids:
        print("WROTE 0 previews")
        return 0
    out = os.path.join(a.work, "out")
    done = render(ids, template, blender, a.work, out)
    for cid in done:
        write_webp(os.path.join(out, f"{cid}.png"), os.path.join(PREVIEWS, f"{cid}.webp"))
    print(f"WROTE {len(done)} previews")
    if a.sheet:
        sheet(a.sheet, a.work, done)
    return 0 if len(done) == len(ids) else 1


if __name__ == "__main__":
    sys.exit(main())
