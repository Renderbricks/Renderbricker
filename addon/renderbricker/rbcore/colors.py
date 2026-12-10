"""Which slot of a part keeps which colour copy (Color Shelf, UPDATES #82; maintainer 09.12.2026: „User möchten Farben
verwenden, die man z.B. in Mecabricks nicht findet.“).

A part recoloured with the Color Shelf (target Selection) stores on its object which of its materials shows which
library colour; the add-on (color_overrides.py) makes one copy material per (source material, colour) and this module
puts it on the object's slot with link 'OBJECT' - only that object changes, every other part of the mesh keeps the
mesh's material. Pure bpy, no Physicalbricks import: the cache (cache.object_materials), the batch and the headless
conversion obey it without the add-on's UI.

    OBJECT_KEY      on an object: JSON {Mecabricks name of a slot's material: library colour id}
    MAP_KEY         on every scene: JSON {Mecabricks colour id: library colour id} (All of This Color)
    COPY            on a copy: its colour id (physicalbricks.constants.COLOUR_COPY)
    MB_NAME         a material's Mecabricks name before Physicalbricks renamed it (physicalbricks.constants.MB_NAME)

JSON text instead of ID-property groups: a property name holds at most 63 characters; Mecabricks names are longer."""
import json

import bpy

from .scale import MB_NAME, mb_name  # noqa: F401 - part of this module's interface (the Mecabricks name)

OBJECT_KEY = "rb_colors"
MAP_KEY = "rb_color_map"
COPY = "rb_phys_colour_copy"

_INDEX = {}          # (Mecabricks name, colour id) -> material name of its copy


def entries(ob):
    """{Mecabricks name: colour id} of an object; {} without the key or with text that is no JSON object."""
    text = ob.get(OBJECT_KEY) if ob is not None else None
    if not isinstance(text, str):
        return {}
    try:
        data = json.loads(text)
    except ValueError:
        return {}
    if not isinstance(data, dict):
        return {}
    return {str(k): int(v) for k, v in data.items() if isinstance(v, (int, float))}


def set_entries(ob, values):
    """Store the entries; an empty dict removes the key."""
    if values:
        ob[OBJECT_KEY] = json.dumps({str(k): int(v) for k, v in values.items()}, sort_keys=True)
    elif OBJECT_KEY in ob:
        del ob[OBJECT_KEY]


def is_copy(material):
    return material is not None and COPY in material


def original_mesh(ob):
    """The local original mesh of a part: ob.data, or the mesh its copy names (rb_original); None without a mesh."""
    if ob is None or ob.type != 'MESH' or ob.data is None:
        return None
    name = ob.data.get("rb_original")
    if name:
        return bpy.data.meshes.get((name, None))
    return ob.data if ob.data.library is None else None


def find_copy(mb, colour):
    """The copy of the material named mb (Mecabricks name) in colour, or None. An index of names, checked on every
    hit and rebuilt on a miss - a renamed copy is found too."""
    key = (mb, int(colour))
    name = _INDEX.get(key)
    if name is not None:
        m = bpy.data.materials.get(name)
        if m is not None and m.get(COPY) == key[1] and mb_name(m) == mb:
            return m
    _INDEX.clear()
    for m in bpy.data.materials:
        if COPY in m:
            _INDEX[(mb_name(m), int(m[COPY]))] = m.name
    name = _INDEX.get(key)
    return bpy.data.materials.get(name) if name is not None else None


def slot_copies(ob, orig):
    """{slot index: copy} for the slots whose original material has an entry and whose copy exists."""
    values = entries(ob)
    if not values or orig is None:
        return {}
    out = {}
    for i, m in enumerate(orig.materials):
        if m is None or is_copy(m):
            continue
        colour = values.get(mb_name(m))
        if colour is not None:
            cp = find_copy(mb_name(m), colour)
            if cp is not None:
                out[i] = cp
    return out


def apply_slots(ob, orig, on, keep=True):
    """A slot of slot_copies gets link 'OBJECT' and its copy. Any other slot that carries a copy (every one with
    keep=False): on (the cache's object materials) -> the original's material on the object; off -> link 'DATA'.
    Other slots stay as they are. Returns the number of slots that carry a copy afterwards."""
    wanted = slot_copies(ob, orig) if keep else {}
    n = 0
    for i, slot in enumerate(ob.material_slots):
        if i in wanted:
            if slot.link != 'OBJECT':
                slot.link = 'OBJECT'
            if slot.material != wanted[i]:
                slot.material = wanted[i]
            n += 1
        elif slot.link == 'OBJECT' and is_copy(slot.material):
            if on and orig is not None:
                slot.material = orig.materials[i] if i < len(orig.materials) else None
            else:
                slot.material = None
                slot.link = 'DATA'
    return n
