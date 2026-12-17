"""Make the Color Shelf's asset library colors.blend (plan 2026-12-11-color-shelf-asset-shelf, task 1).

blender -b --factory-startup --python make_color_library.py -- <colors.json> <previews dir> <materials.json> <out.blend>
An empty file with one plain material per colour: named as colors.json's "asset", viewport colour = the Physicalbricks
record's colour, marked as an asset in no catalog (the sidebar's Group filters the shelf), tagged rb_color:<id>,
described with both numbers and a note for the Asset Browser, marked rb_color_placeholder (a material dragged from
the Asset Browser is appended: color_shelf.placeholder() finds it), the WebP as its preview - premultiplied, as
Blender draws preview images ("Preview images use premultiplied alpha.", editors/interface/interface_icons.cc): a
colour under a fully transparent pixel of the WebP was added to the shelf as bars and blocks (a user's report on
1.7.0). Nothing else is saved (the loaded images are removed again).
Called by build_color_shelf.py --blend; Blender 5.2 LTS only, so the file opens from 4.5 on (BLENDER_FILE_MIN_VERSION
405)."""
import json
import os
import sys

import bpy
import numpy as np

TAG = "rb_color:"
PLACEHOLDER = "rb_color_placeholder"     # = color_shelf.PLACEHOLDER


def main(colors_json, previews, materials_json, out):
    if bpy.app.version[:2] != (5, 2):
        print(f"REFUSED Blender {bpy.app.version_string}: colors.blend is saved with 5.2 LTS", flush=True)
        return 1
    data = json.load(open(colors_json, encoding="utf-8"))
    records = json.load(open(materials_json, encoding="utf-8"))["records"]
    bpy.ops.wm.read_homefile(use_empty=True)
    for block in (bpy.data.materials, bpy.data.images, bpy.data.meshes, bpy.data.objects, bpy.data.node_groups,
                  bpy.data.texts):
        for item in list(block):
            block.remove(item)
    for c in data["colors"]:
        mat = bpy.data.materials.new(c["asset"])
        rgb = records[str(c["id"])]["colour"]["rgb"]
        mat.diffuse_color = (*rgb, 1.0)
        mat.asset_mark()
        meta = mat.asset_data
        meta.tags.new(f"{TAG}{c['id']}")
        meta.description = (f"LEGO {c['lego'] or '-'} · Mecabricks {c['id']}. Use it from the Color Shelf: dragged "
                            "from the Asset Browser, it is a placeholder, gray in renders")
        mat[PLACEHOLDER] = int(c["id"])     # color_shelf.placeholder() knows it in a file after an append
        meta.author = "Renderbricks"
        img = bpy.data.images.load(os.path.join(previews, f"{c['id']}.webp"))
        prv = mat.preview_ensure()
        prv.image_size = tuple(img.size)
        px = np.array(img.pixels[:], np.float32).reshape(-1, 4)
        px[:, :3] *= px[:, 3:]                      # straight alpha of the WebP -> premultiplied
        prv.image_pixels_float = px.ravel().tolist()
        bpy.data.images.remove(img)
    bpy.ops.wm.save_as_mainfile(filepath=out, compress=True, relative_remap=False)
    print(f"LIBRARY {len(data['colors'])} materials  {os.path.getsize(out)} bytes", flush=True)
    return 0


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    code = main(*args[:4])
    sys.stdout.flush()
    os._exit(code)
