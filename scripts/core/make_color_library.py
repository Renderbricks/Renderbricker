"""Make the Color Shelf's asset library colors.blend (plan 2026-12-11-color-shelf-asset-shelf, task 1).

blender -b --factory-startup --python make_color_library.py -- <colors.json> <previews dir> <materials.json> <out.blend>
An empty file with one plain material per colour: named as colors.json's "asset", viewport colour = the Physicalbricks
record's colour, marked as an asset in its group's catalog, tagged rb_color:<id>, described with both numbers, the
WebP as its preview. Nothing else is saved (the loaded images are removed again). Called by build_color_shelf.py
--blend; Blender 5.2 LTS only, so the file opens from 4.5 on (BLENDER_FILE_MIN_VERSION 405)."""
import json
import os
import sys

import bpy

TAG = "rb_color:"


def main(colors_json, previews, materials_json, out):
    if bpy.app.version[:2] != (5, 2):
        print(f"REFUSED Blender {bpy.app.version_string}: colors.blend is saved with 5.2 LTS", flush=True)
        return 1
    data = json.load(open(colors_json, encoding="utf-8"))
    records = json.load(open(materials_json, encoding="utf-8"))["records"]
    group_of = {k: g for g, ks in data["groups"] for k in ks}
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
        meta.catalog_id = data["catalogs"][group_of[c["class"]]]
        meta.tags.new(f"{TAG}{c['id']}")
        meta.description = f"LEGO {c['lego'] or '-'} · Mecabricks {c['id']}"
        meta.author = "Renderbricks"
        img = bpy.data.images.load(os.path.join(previews, f"{c['id']}.webp"))
        prv = mat.preview_ensure()
        prv.image_size = tuple(img.size)
        prv.image_pixels_float = list(img.pixels)
        bpy.data.images.remove(img)
    bpy.ops.wm.save_as_mainfile(filepath=out, compress=True, relative_remap=False)
    print(f"LIBRARY {len(data['colors'])} materials  {os.path.getsize(out)} bytes", flush=True)
    return 0


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    code = main(*args[:4])
    sys.stdout.flush()
    os._exit(code)
