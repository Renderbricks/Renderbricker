# SPDX-License-Identifier: GPL-3.0-or-later
"""Names of Physicalbricks materials (the maintainer 27.11.2026, recording 17:02: „wenn ich auf Physical Bricks
switche, dass die ihre eigene Benennung haben“ – scheme: „Underscores“).

A material switched to Physicalbricks is named PB_<colour number>_<colour record name>_<part>, the LEGO colour number
first with 4 digits (maintainer 28.11.2026: „die Farbnummer an den Anfang“ - „Leading Zeros“), e.g.
PB_0043_Transparent_Blue_3001; a multi-colour one PB_0021_Bright_Red_0026_Black_973; a Mecabricks part of its own
keeps its scope (PB_0021_Bright_Red_c272174). Only letters,
digits and '_': the name stays the same in a USD export and in Maya (usd_utils.cc make_safe_identifier). Before the
rename the material stores its Mecabricks name as the ID property constants.MB_NAME; readers.mb_name reads it, so
every reader and every mb: test works under either name. The way back gives the stored name back and deletes the
property - the material is the imported one again.

    clean(text)              every run of characters outside [A-Za-z0-9] -> one '_', outer '_' dropped
    physical_name_of(mb, name_of)   the PB name of a Mecabricks name; name_of(colour id) -> record name or None
    physical_name(material)  physical_name_of for a material, names from the colour records
    today(mb, name_of)       a Mecabricks name with today's colour names in place of the former ones (FORMER)
    automatic(material)      the material's name when it is one of ours, by today's or the former colour names
    name_physical(material)  stores the Mecabricks name and renames - only when the property is not there yet
    restore_name(material)   the stored name back, the property deleted
    duplicates(names=None)   what an importer made again: no stored name, its name another material's stored one
    merge_duplicates(names=None)   their users go to that material, they are removed; the count

Part of Physicalbricks (see __init__.py)."""
import re

import bpy

from . import records
from .constants import COLOUR_COPY, MB_NAME
from .readers import DEV_NAME, NICOLAS_NAME, SUFFIX, mb_name, overridden

PREFIX = 'PB_'
DIGITS = 4          # colour number first, 4 digits: every Mecabricks colour sorts in order also where names sort
                    # by character (bpy.data, Maya, file lists; the Outliner sorts naturally) - maintainer 28.11.2026
_OUTSIDE = re.compile(r'[^A-Za-z0-9]+')
# colours that carried the name of another one until 30.12.2026 (125, 213, 366 keep it; maintainer 22. and 29.12.2026):
# a file saved before has the former name in its material names, where Dev writes the colour names
FORMER = {121: 'Light_Orange', 195: 'Medium_Royal_Blue', 362: 'Transparent_Blue_Opal'}


def clean(text):
    """Every run of characters outside [A-Za-z0-9] becomes one '_'; '_' at either end dropped."""
    return _OUTSIDE.sub('_', str(text)).strip('_')


def _colour_names(segment, ids, name_of):
    """Whether `segment` is Dev's list of the colours' names (fit_names: the names in base order, '+' where the
    rest was cut off) for the colour ids `ids`."""
    tokens = segment.split(',')
    if tokens and tokens[-1] == '+':
        tokens = tokens[:-1]
    numbers = ids.split(',')
    if not tokens or len(tokens) > len(numbers):
        return False
    return all(clean(t) and clean(t) == clean(name_of(int(i)) or '') for t, i in zip(tokens, numbers, strict=False))


def today(mb, name_of):
    """Dev's name `mb` with name_of(id) in place of a colour's former name (FORMER); any other name as it is."""
    dev = DEV_NAME.match(mb)
    ids = [int(i) for i in dev.group(1).split(',')] if dev else []
    if not any(i in FORMER for i in ids):
        return mb
    head = dev.group(0)                          # 'mb:<ids>:', or 'mb:<ids>' with nothing after it
    segment, colon, part = mb[len(head):].partition(':')
    names = segment.split(',')
    for k, colour in enumerate(ids[:len(names)]):
        if names[k] == FORMER.get(colour):
            names[k] = name_of(colour) or names[k]
    return head + ','.join(names) + colon + part


def physical_name_of(mb, name_of, ids=None):
    """The PB name of the Mecabricks name `mb`: Nicolas' mb:<scope>:<part>:<ids> (part token: the part, with its scope
    when the scope is not 'o') or Dev's mb:<ids>[:<rest>] (part token: the rest); colour tokens name_of(id) or the
    number alone, in base order, each number with DIGITS digits before its name. None for any other name (mb:nodes, a
    material of the user's). ids: the colour ids to name in place of those in `mb` (the same count, else ignored); the
    part token is still found with the name's own ids."""
    ids_given = ids
    mb = today(SUFFIX.sub('', mb), name_of)
    nicolas = NICOLAS_NAME.match(mb)
    if nicolas:
        scope, part, ids = nicolas.groups()
        part_token = part if scope == 'o' else scope + part
    else:
        dev = DEV_NAME.match(mb)
        if not dev:
            return None
        ids = dev.group(1)
        rest = mb[len('mb:' + ids):].lstrip(':')
        first, _sep, after = rest.partition(':')
        # Dev since 2.1.17.38 writes the colour names after the ids (part_loader.get_material_name); they are the
        # colour tokens already - only what follows them is the part
        part_token = after if _colour_names(first, ids, name_of) else rest
    numbers = [int(i) for i in ids.split(',')]
    if ids_given is not None and len(ids_given) == len(numbers) and all(isinstance(i, int) for i in ids_given):
        numbers = list(ids_given)
    colours = [f'{i:0{DIGITS}d}_{name_of(i)}' if name_of(i) else f'{i:0{DIGITS}d}' for i in numbers]
    tokens = [t for t in map(clean, colours + [part_token]) if t]
    return PREFIX + '_'.join(tokens)


def _name_ids(mb):
    """The colour ids in a Mecabricks name, in base order ([] for any other name)."""
    mb = SUFFIX.sub('', mb)
    match = NICOLAS_NAME.match(mb)
    ids = match.group(3) if match else (DEV_NAME.match(mb).group(1) if DEV_NAME.match(mb) else '')
    return [int(i) for i in ids.split(',') if i.strip().isdigit()]


def _record_name(material):
    """name_of for a material: the names of records.of(material, id)."""
    def name_of(colour_id):
        record = records.of(material, colour_id)
        return record.get('name') if record else None
    return name_of


def physical_name(material):
    """physical_name_of(mb_name(material)) with the colour names of records.of(material, id); the ids through the
    host's COLOUR_IDS (readers.overridden)."""
    mb = mb_name(material)
    return physical_name_of(mb, _record_name(material), overridden(material, _name_ids(mb)))


def automatic(material):
    """The material's name when it is one the library gives - physical_name, or that name with the former colour names
    (FORMER: a file saved before), each also with _2, _3 ... -, else None: a name of the user's."""
    mb = mb_name(material)
    ids = overridden(material, _name_ids(mb))
    name_of = _record_name(material)
    for names in (name_of, lambda colour_id: FORMER.get(colour_id) or name_of(colour_id)):
        ours = physical_name_of(mb, names, ids)
        if ours and re.fullmatch(re.escape(ours) + r'(_\d+)?', material.name):
            return material.name
    return None


def rename(material):
    """The material's PB name now (physical_name, a name another material holds gets _2 ...); None when it has none."""
    name = physical_name(material)
    if name is None:
        return None
    material.name = _free(name, material)
    return material.name


def follow(material, before):
    """The material still carries the automatic name `before` (or before_2, before_3 ...): rename(); True. A name of
    the user's stays: False."""
    if not before:
        return False
    name = material.name
    if name != before and not re.fullmatch(re.escape(before) + r'_\d+', name):
        return False
    rename(material)
    return True


def _free(name, material):
    """`name`, or name_2, name_3 ... when another material holds it (the setter would give Blender's .001, which leaves
    [A-Za-z0-9_]: two Mecabricks names that differ only by .001, or by characters clean() drops)."""
    candidate, n = name, 1
    while True:
        holder = bpy.data.materials.get(candidate)
        if holder is None or holder == material:
            return candidate
        n += 1
        candidate = f"{name}_{n}"


def name_physical(material):
    """A material without MB_NAME stores its name there and gets its PB name; True. A material that has the property
    keeps whatever name it has (a user's own name survives rebuilds); False. No PB name for it: nothing changes."""
    if material.get(MB_NAME):
        return False
    name = physical_name(material)
    if name is None:
        return False
    material[MB_NAME] = material.name
    material.name = _free(name, material)
    return True


def restore_name(material):
    """MB_NAME there: the stored name back, the property deleted; True. Else False."""
    stored = material.get(MB_NAME)
    if not stored:
        return False
    del material[MB_NAME]
    material.name = stored
    return True


def _stored():
    """{stored Mecabricks name, with today's colour names: the first material in bpy.data.materials that stores it}"""
    out = {}
    for material in bpy.data.materials:
        stored = material.get(MB_NAME) if material.library is None else None
        if stored and COLOUR_COPY not in material:                         # a host's recoloured copy: never a target
            out.setdefault(today(stored, _record_name(material)), material)
    return out


def duplicates(names=None):
    """[(duplicate, its PB material)]: a material without MB_NAME whose name another material stores - an importer
    that looks its materials up by name made it again (also where one of the two has a colour's former name). names:
    only these candidates (None: every material). The materials of a linked model are no duplicates."""
    stored = _stored()
    if not stored:
        return []
    pool = bpy.data.materials if names is None else [bpy.data.materials.get(n) for n in names]
    pairs = [(m, stored.get(today(m.name, _record_name(m)))) for m in pool
             if m is not None and m.library is None and not m.get(MB_NAME)]
    return [(m, target) for m, target in pairs if target is not None and target is not m]


def merge_duplicates(names=None):
    """Every duplicate's users go to its PB material (ID.user_remap), the duplicate is removed. Two materials with one
    stored name: the first in bpy.data.materials takes the users. Returns the number removed."""
    pairs = duplicates(names)
    for duplicate, target in pairs:
        duplicate.user_remap(target)
        bpy.data.materials.remove(duplicate)
    return len(pairs)
