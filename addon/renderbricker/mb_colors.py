"""Physicalbricks Colors: the measured colours of Physicalbricks in the Mecabricks and the MMUA materials (the
maintainer, 04.12.2026: „Ein Schalter für den Switch der Physicalbrickswerte auf Mecabricks und MMUA.“ - „Alle
Materialien“).

Every base material of a Mecabricks material takes its colour from a colour node in front of it (Nicolas' mb_color,
MMUA's mmua_color in its place). The switch writes into that node the Mecabricks value that Mecabricks' own base
shader turns into the Physicalbricks colour - Mecabricks' and MMUA's shaders read the value the same way:

    solid, rubber, metal, milky, *_paint   Base Color = Color                       the colour itself
    pearlescent     Hue/Saturation/Value: saturation x 1.05, value x 0.75        divided back
    chrome          Hue/Saturation/Value: saturation x 0.9 (at most 1), value x 2  divided back; the colour is the one
                    Physicalbricks' chrome shows in EEVEE (its lacquer tint x the aluminium)
    transparent, glitter, opal   the 4 mm transmittance as the wall tint of Physicalbricks' EEVEE glass
    speckle         Speckle Color too: the record's particle colour

(read from the shipped trees 04.12.2026; Blender's Hue/Saturation/Value multiplies and clamps the saturation to 1,
gpu_shader_material_hue_sat_val.bsl.hh). A colour without a record and a material without a colour id stay as they
are. MMUA tells white and skin by the exact Mecabricks value (mmua_RW SSS): its Color Raw keeps the original.

The original values are kept on the material (KEY) while the switch is on; off writes them back exactly. A copy for
MMUA carries them along. Nothing is kept in Python.

    is_on()                 any material carries Physicalbricks colours
    set_on(on)              all Mecabricks and MMUA materials of the file; the number changed
    steps(on)               the same, one material per step: (done, total, LABEL) for the bar; returns the number
    apply(materials)        Physicalbricks colours where they are missing (an import, new copies for MMUA)
    target(record, kind)    {input name: RGBA} for a base of this Mecabricks kind"""
import colorsys
import importlib
import re
import sys
from types import SimpleNamespace

import bpy

KEY = "rb_mb_colors"
SOLID = "rb_mb_colors_solid"            # material: its viewport (Solid) colour before, while the switch is on
SUFFIX = re.compile(r'\.\d{3,}$')
GLASS = ("transparent", "glitter", "opal")
# Mecabricks' Hue/Saturation/Value in front of Base Color: (saturation, value)
HSV = {"pearlescent": (1.05, 0.75), "chrome": (0.9, 2.0)}
MMUA_ORIGINAL = "rb_mmua_original"      # (mmua.ORIGINAL)
LABEL = "Physicalbricks Colors"         # what the bar says while the switch runs
TIP = ("The measured colours of Physicalbricks in the Mecabricks and MMUA materials - off brings back Mecabricks' own "
       "(Blender 5.0+)")


def _lib():
    """The vendored library's modules, looked up at call time (enabling the add-on again imports them anew)."""
    package = __package__ + ".physicalbricks"
    return SimpleNamespace(**{name: importlib.import_module(package + "." + name)
                              for name in ("colour", "glass", "network", "readers", "records", "surface")})


def kind(tree_name):
    """'solid', 'pearlescent' ... of a Mecabricks base group name (mb_base_<kind>, a .001 dropped); None otherwise."""
    name = SUFFIX.sub('', tree_name or '')
    return name[len("mb_base_"):] if name.startswith("mb_base_") else None


def solid_colour(record, base_kind):
    """The Solid view's colour of a record, as Physicalbricks sets it (network.py: the glass's transmittance after
    4 mm, else the record's colour; clipped to 1), None without a record."""
    if record is None or base_kind is None or base_kind == "decoration":
        return None
    lib = _lib()
    trans = record.get('transmittance')
    if trans and 'acescg' in trans:
        depth = trans.get('depth_mm', 4.0) or 4.0
        rgb = _working(lib, [max(c, 1e-6) ** (4.0 / depth) for c in trans['acescg']], acescg=True)
        yellowing = record.get('yellowing')
        if yellowing and 'acescg' in yellowing:     # blended to the yellowing end as Physicalbricks' slider says
            ydepth = yellowing.get('depth_mm', 4.0) or 4.0
            end = _working(lib, [max(c, 1e-6) ** (4.0 / ydepth) for c in yellowing['acescg']], acescg=True)
            t = _yellowing(lib, yellowing)
            rgb = [a + (b - a) * t for a, b in zip(rgb, end, strict=True)]
    else:
        rgb = [max(v, 0.0) for v in lib.network.record_working_colour(record)]
    return [min(v, 1.0) for v in rgb[:3]]


def _yellowing(lib, yellowing):
    """The value of Physicalbricks' slider Yellowing: its settings group's, else the record's default (what the first
    switch to Physicalbricks sets, surface.py)."""
    group = bpy.data.node_groups.get(lib.surface.SETTINGS_GROUP)
    node = group.nodes.get('Yellowing') if group else None
    return float(node.outputs[0].default_value) if node is not None else float(yellowing.get('default', 0.0))


def _working(lib, values, acescg=False):
    rgb = lib.colour.from_acescg(values) if acescg else lib.colour.to_working(values)
    return [max(float(v), 0.0) for v in rgb[:3]]


def _inverse_hsv(rgb, sat, val):
    h, s, v = colorsys.rgb_to_hsv(*rgb)
    return list(colorsys.hsv_to_rgb(h, min(s / sat, 1.0), v / val))


def target(record, base_kind):
    """{input of the base or its colour node: RGBA} for a record shown by a base of this Mecabricks kind."""
    if record is None or base_kind is None or base_kind == "decoration":
        return {}
    lib = _lib()
    trans = record.get('transmittance')
    if base_kind in GLASS and trans and 'acescg' in trans:
        depth = trans.get('depth_mm', 4.0) or 4.0                    # as network.py: Beer-Lambert to 4 mm
        four = [max(c, 1e-6) ** (4.0 / depth) for c in trans['acescg']]
        colour = [c ** lib.glass.wall_exponent() for c in _working(lib, four, acescg=True)]
    else:
        colour = [max(v, 0.0) for v in lib.network.record_working_colour(record)]
        metal = (record.get('effect') or {}).get('metal_rgb')
        if record.get('class') == 'chrome' and metal:                # tint x metal, as the chrome's EEVEE colour
            colour = [a * b for a, b in zip(colour, _working(lib, metal), strict=True)]
    if base_kind in HSV:
        colour = _inverse_hsv(colour, *HSV[base_kind])
    out = {"Color": colour + [1.0]}
    particles = (record.get('particles') or {}).get('acescg')
    if base_kind == "speckle" and particles:
        out["Speckle Color"] = _working(lib, particles, acescg=True) + [1.0]
    return out


# ---------------------------------------------------------------- the trees
def _source(material):
    """The material whose tree says the kinds and colour ids: a copy for MMUA reads its original."""
    original = material.get(MMUA_ORIGINAL)
    return original if isinstance(original, bpy.types.Material) else material


def _plan(material):
    """[(base number, Mecabricks kind, record)] of a material; [] for one the library cannot read."""
    lib = _lib()
    source = _source(material)
    reading = lib.readers.read(source)
    if reading is None:
        return []
    out = []
    for base, colour_id in zip(reading.bases, reading.colour_ids, strict=True):
        number = int(base.label.split('#')[1])
        out.append((number, kind(base.node_tree.name if base.node_tree else ''), lib.records.of(source, colour_id)))
    return out


def _base(tree, number):
    """Base Material #n - or the node MMUA put in its place (mmua_base_<kind>, the second one with _2)."""
    node = next((n for n in tree.nodes if n.label == f"Base Material #{number}"), None)
    if node is not None:
        return node
    for n in tree.nodes:
        name = SUFFIX.sub('', n.name)                   # (a .001 Blender added)
        if n.type == 'GROUP' and name.startswith("mmua_base_") and name.endswith("_2") == (number == 2):
            return n
    return None


def _colour_node(base):
    """The colour node in front of the base, None where its Color is not fed by one."""
    sock = base.inputs.get("Color")
    if sock is None or not sock.is_linked:
        return None
    node = sock.links[0].from_node
    return node if node.type == 'GROUP' and "Color" in node.inputs else None


def _sockets(base):
    """{input name: the socket that holds it}: Color on the colour node (else on the base), Speckle Color on the
    base."""
    out = {}
    node = _colour_node(base)
    if node is not None:
        out["Color"] = node.inputs["Color"]
    elif base.inputs.get("Color") is not None:
        out["Color"] = base.inputs["Color"]
    if base.inputs.get("Speckle Color") is not None and not base.inputs["Speckle Color"].is_linked:
        out["Speckle Color"] = base.inputs["Speckle Color"]
    return out


def _raw_link(tree, base):
    """The link of the colour node's Color Raw into the base, or None."""
    sock = base.inputs.get("Color Raw")
    if sock is None or not sock.is_linked:
        return None
    link = sock.links[0]
    return link if link.from_socket.name == "Color Raw" else None


def _set(sock, value):
    if any(abs(a - b) > 1e-7 for a, b in zip(sock.default_value, value, strict=True)):
        sock.default_value = value


def _keep_raw(tree, base, original):
    """The base reads the original colour as its raw value (MMUA's white and skin)."""
    link = _raw_link(tree, base)
    if link is None:
        return False
    sock = link.to_socket
    hidden = list(sock.default_value)               # the value under the link, back with it (_off)
    tree.links.remove(link)
    sock.default_value = original
    return hidden


def _on(material):
    """Physicalbricks colours into one material; its originals under KEY. True when anything was written."""
    tree = material.node_tree
    stored = material.get(KEY)
    if stored is not None:                          # on already (a copy for MMUA brings it): only the raw values
        for number, entry in stored.items():
            base = _base(tree, int(number))
            # MMUA links Color Raw again on every copy it takes, whatever the original had
            hidden = _keep_raw(tree, base, list(entry["Color"])) if base is not None and "Color" in entry else False
            if hidden:
                entry["raw"], entry["raw_hidden"] = 1, hidden
        return False
    kept = {}
    solid = None
    for number, base_kind, record in _plan(material):
        if number == 1:                             # the Solid view shows the first colour (as Physicalbricks)
            solid = solid_colour(record, base_kind)
        want = target(record, base_kind)
        base = _base(tree, number)
        if not want or base is None:
            continue
        sockets = _sockets(base)
        entry = {name: list(sockets[name].default_value) for name in want if name in sockets}
        if not entry:
            continue
        for name in entry:
            _set(sockets[name], want[name])
        entry["via_node"] = int(_colour_node(base) is not None)
        hidden = _keep_raw(tree, base, entry["Color"]) if "Color" in entry else False
        if hidden:
            entry["raw"], entry["raw_hidden"] = 1, hidden
        kept[str(number)] = entry
    if kept:
        material[KEY] = kept
        if solid is not None and SOLID not in material:
            material[SOLID] = list(material.diffuse_color)
            material.diffuse_color = solid + [material.diffuse_color[3]]
    return bool(kept)


def _off(material):
    """The kept originals back into one material. A base no longer found (its tree changed since) keeps its entry,
    so its original is not lost (branch review, finding 1)."""
    stored = material.get(KEY)
    if stored is None:
        return False
    tree = material.node_tree
    done = []
    for number, entry in stored.items():
        base = _base(tree, int(number))
        node = _colour_node(base) if base is not None else None
        if base is None or (entry.get("via_node", 1) and node is None):     # not the socket it was written to
            continue
        sockets = _sockets(base)
        for name, sock in sockets.items():
            if name in entry:
                _set(sock, list(entry[name]))
        if entry.get("raw") and node is not None and "Color Raw" in node.outputs and "Color Raw" in base.inputs:
            if "raw_hidden" in entry:
                base.inputs["Color Raw"].default_value = list(entry["raw_hidden"])
            tree.links.new(node.outputs["Color Raw"], base.inputs["Color Raw"])
        done.append(number)
    for number in done:
        del stored[number]
    if not stored.keys():
        del material[KEY]
        if SOLID in material:
            material.diffuse_color = list(material[SOLID])
            del material[SOLID]
    return bool(done)


# ---------------------------------------------------------------- the file
def materials():
    """Every local Mecabricks material with a tree, the copies for MMUA included."""
    from .rbcore import scale
    return [m for m in scale.mb_materials() if m.override_library is None]


def available():
    lib = sys.modules.get(__package__ + ".physicalbricks")
    return lib is not None and bool(lib.AVAILABLE)


def is_on():
    return any(KEY in m for m in bpy.data.materials if m.library is None)


def apply(mats=None):
    """Physicalbricks colours where they are missing; the number of materials written."""
    if not available():
        return 0
    n = 0
    for m in (materials() if mats is None else mats):
        if m.node_tree is None:
            continue
        try:
            n += _on(m)
        except Exception as exc:  # noqa: BLE001 one material must not stop an import or an MMUA run (review, 2)
            print(f"Renderbricker: Physicalbricks Colors left out of {m.name} - {type(exc).__name__}: {exc}")
    return n


def steps(on):
    """The switch one material at a time (maintainer 06.12.2026: „Für den Wechsel auf Physicalbricks-Colors brauchen
    wir auch einen Fortschrittsbalken“): yields (done, total, LABEL), returns the number of materials changed."""
    if on and not available():
        return 0
    todo = materials() if on else [m for m in bpy.data.materials if m.library is None and m.node_tree is not None]
    n = 0
    for done, m in enumerate(todo, 1):
        if not on:
            n += _off(m)
        elif m.node_tree is not None:
            try:
                n += _on(m)
            except Exception as exc:  # noqa: BLE001 one material must not stop the switch (as apply)
                print(f"Renderbricker: Physicalbricks Colors left out of {m.name} - {type(exc).__name__}: {exc}")
        yield done, len(todo), LABEL
    return n


def set_on(on):
    """In one call (the property, scripts)."""
    run = steps(on)
    while True:
        try:
            next(run)
        except StopIteration as stop:
            return stop.value
