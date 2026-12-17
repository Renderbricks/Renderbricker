"""Which slot of a part keeps which colour copy (Color Shelf, UPDATES #82; maintainer 09.12.2026: „User möchten Farben
verwenden, die man z.B. in Mecabricks nicht findet.“).

A part recoloured with the Color Shelf (target Selection) stores on its object which of its materials shows which
library colour; the add-on (color_overrides.py) makes one copy material per (source material, colour) and this module
puts it on the object's slot with link 'OBJECT' - only that object changes, every other part of the mesh keeps the
mesh's material. Pure bpy, no Physicalbricks import: the cache (cache.object_materials), the batch and the headless
conversion obey it without the add-on's UI.

    OBJECT_KEY      on an object: JSON {Mecabricks name of a slot's material: library colour id}
    PARKED_KEY      on every local scene: JSON {object name: entries} of the library-override objects (park_entries)
    MAP_KEY         on every scene: JSON {Mecabricks colour id: library colour id} (Same Color)
    COPY            on a copy: its colour id (physicalbricks.constants.COLOUR_COPY)
    MB_NAME         a material's Mecabricks name before Physicalbricks renamed it (physicalbricks.constants.MB_NAME)

JSON text instead of ID-property groups: a property name holds at most 63 characters; Mecabricks names are longer.

A library-override object loses OBJECT_KEY when the file is opened again (measured 17.12.2026 in 5.3.1 and 4.5.3, also
with property_overridable_library_set); its slots keep their copies. restore_entries gives the key back - from the
slots, else from the record park_entries writes at every save - in the load handler and when a headless run starts."""
import json

import bpy

from . import copies
from .scale import MB_NAME, mb_name  # noqa: F401 - part of this module's interface (the Mecabricks name)

OBJECT_KEY = "rb_colors"
PARKED_KEY = "rb_colors_parked"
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
    """The part's import, only read here: the local mesh its copy names (rb_original), else ob.data - a linked mesh
    too (a linked part before its first Apply, or after Remove). None without a mesh."""
    if ob is None or ob.type != 'MESH' or ob.data is None:
        return None
    name = ob.data.get("rb_original")
    if name and not copies.is_foreign_copy(ob.data):    # a linked model's own copy is its own import
        return bpy.data.meshes.get((name, None))
    return ob.data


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
    keep=False) goes back to link 'DATA': the mesh's material - the cache keeps the materials on its copies' meshes
    too (cache.py, _link_steps / override_materials), so `on` changes nothing (kept for the callers). Other slots
    stay as they are. Returns the number of slots that carry a copy afterwards."""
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
            slot.material = None
            slot.link = 'DATA'
    return n


# ---------------------------------------------------------------- library overrides: the entries through reopening
def _overrides():
    return [ob for ob in bpy.data.objects if ob.library is None and ob.override_library is not None]


def slot_entries(ob):
    """{Mecabricks name: colour id} of the slots that carry a copy on the object (link 'OBJECT')."""
    return {mb_name(s.material): int(s.material[COPY]) for s in ob.material_slots
            if s.link == 'OBJECT' and is_copy(s.material)}


def parked():
    """{object name: entries}: the record of the first local scene that has one, {} without."""
    for sc in bpy.data.scenes:
        text = sc.get(PARKED_KEY) if sc.library is None else None
        if not isinstance(text, str):
            continue
        try:
            data = json.loads(text)
        except ValueError:
            continue
        if isinstance(data, dict):
            return {str(name): {str(k): int(v) for k, v in values.items() if isinstance(v, (int, float))}
                    for name, values in data.items() if isinstance(values, dict)}
    return {}


def park_entries():
    """The record written anew from the entries of every library-override object, on every local scene; none with
    entries: the key removed. Returns the number of objects in it."""
    record = {}
    for ob in _overrides():
        values = entries(ob)
        if values:
            record[ob.name] = values
    text = json.dumps(record, sort_keys=True) if record else None
    for sc in bpy.data.scenes:
        if sc.library is not None:
            continue
        if text is not None:
            if sc.get(PARKED_KEY) != text:
                sc[PARKED_KEY] = text
        elif PARKED_KEY in sc:
            del sc[PARKED_KEY]
    return len(record)


def restore_entries():
    """Every library-override object without OBJECT_KEY gets its entries back: the record's, overlaid by what its
    slots carry; then its slots (apply_slots). An override object on a cache copy also loses the copy on its slot
    when the file is opened (the slot keeps link 'OBJECT', the copy stays in the file without a user). Local objects
    without an override are never touched. Returns how many got entries."""
    record = parked()
    n = 0
    for ob in _overrides():
        if OBJECT_KEY in ob:
            continue
        values = {**record.get(ob.name, {}), **slot_entries(ob)}
        if values:
            set_entries(ob, values)
            apply_slots(ob, original_mesh(ob), False)  # on a cache copy the slot lost its copy, which is still there
            n += 1
    return n
