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


def physical_name_of(mb, name_of, ids=None):
    """The PB name of the Mecabricks name `mb`: Nicolas' mb:<scope>:<part>:<ids> (part token: the part, with its scope
    when the scope is not 'o') or Dev's mb:<ids>[:<rest>] (part token: the rest); colour tokens name_of(id) or the
    number alone, in base order, each number with DIGITS digits before its name. None for any other name (mb:nodes, a
    material of the user's). ids: the colour ids to name in place of those in `mb` (the same count, else ignored); the
    part token is still found with the name's own ids."""
    ids_given = ids
    mb = SUFFIX.sub('', mb)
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


def physical_name(material):
    """physical_name_of(mb_name(material)) with the colour names of records.of(material, id); the ids through the
    host's COLOUR_IDS (readers.overridden)."""
    def name_of(colour_id):
        record = records.of(material, colour_id)
        return record.get('name') if record else None
    mb = mb_name(material)
    return physical_name_of(mb, name_of, overridden(material, _name_ids(mb)))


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
    """{stored Mecabricks name: the first material in bpy.data.materials that stores it}"""
    out = {}
    for material in bpy.data.materials:
        stored = material.get(MB_NAME)
        if stored and stored not in out and COLOUR_COPY not in material:   # a host's recoloured copy: never a target
            out[stored] = material
    return out


def duplicates(names=None):
    """[(duplicate, its PB material)]: a material without MB_NAME whose name another material stores - an importer
    that looks its materials up by name made it again. names: only these candidates (None: every material)."""
    stored = _stored()
    if not stored:
        return []
    pool = bpy.data.materials if names is None else [bpy.data.materials.get(n) for n in names]
    return [(m, stored[m.name]) for m in pool
            if m is not None and not m.get(MB_NAME) and m.name in stored and stored[m.name] is not m]


def merge_duplicates(names=None):
    """Every duplicate's users go to its PB material (ID.user_remap), the duplicate is removed. Two materials with one
    stored name: the first in bpy.data.materials takes the users. Returns the number removed."""
    pairs = duplicates(names)
    for duplicate, target in pairs:
        duplicate.user_remap(target)
        bpy.data.materials.remove(duplicate)
    return len(pairs)
