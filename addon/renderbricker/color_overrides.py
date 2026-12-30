"""The Color Shelf's recolouring (UPDATES #82; maintainer 09.12.2026: „User möchten Farben verwenden, die man z.B. in
Mecabricks nicht findet.“ – „Nur im Modus PB“): a part, or every part of one Mecabricks colour, gets any colour of
the Physicalbricks library.

Two ways, both only in mode Physicalbricks:
    Selection           the object stores {Mecabricks name of a slot's material: colour} (rbcore.colors); one copy
                        material per (source, colour), shared by every object with that entry, sits on the object's
                        slot with link 'OBJECT' - the mesh and every other part keep the source
    Same Color   the file stores {Mecabricks colour id: colour} on every scene; every material holding that id
                        is built again with the new colour - no copy, a later import gets it too

The colour enters through the library's hook host.COLOUR_IDS (colour_ids below), so the readers, the network, the
names and the records follow; BEFORE_SWITCH takes every copy out before the way back to Mecabricks, AFTER_SWITCH puts
them on again in Physicalbricks. The hooks sit in the lists of the acting copy of the library (registry.acting()):
when another copy acts that has no hooks (an older Renderbricks Dev), available() is False and the shelf is greyed."""
import json
import re
import sys

import bpy

from . import mmua
from .rbcore import colors, leds

AFTER_CHANGE = []           # functions(): called after a change of colours or of the material system (lighting.py)
_COUNTER = [0]              # raised by every change: in_model's cache key
_MAP_TEXT = [None, {}]      # the map's last parsed text and its dict
_IN_MODEL = [None, set()]   # (key, effective ids)


def lib():
    """The vendored library, looked up at call time."""
    return sys.modules[__package__ + ".physicalbricks"]


def acting():
    """The package whose modules do the work: the acting copy of the library, else Renderbricker's own."""
    L = lib()
    try:
        return L.registry.acting() or L
    except AttributeError:
        return L


def _bump():
    _COUNTER[0] += 1


def _changed():
    for function in list(AFTER_CHANGE):
        try:
            function()
        except Exception as error:  # noqa: BLE001 - the colour is done, the lamps must not take it back
            print("Renderbricker: Lighting after a color change:", error)


# ---------------------------------------------------------------- hooks
def _hooks():
    return (("COLOUR_IDS", colour_ids), ("BEFORE_SWITCH", before_switch), ("AFTER_SWITCH", after_switch))


def hook():
    """Our three functions in the lists of every loaded copy that has them, each once - so a later change of the
    acting copy (Renderbricks Dev of a higher revision enabled after us) keeps them; a copy without the lists:
    nothing. _keep_hooked repeats it for a copy that registers after us. Returns None (also as the timer's body)."""
    for package in _packages():
        host = getattr(package, "host", None)
        for name, function in _hooks():
            lst = getattr(host, name, None)
            if isinstance(lst, list) and function not in lst:
                lst.append(function)


HOOK_SECONDS = 2.0


def _keep_hooked():
    """Timer: hook() again every HOOK_SECONDS (a few list look-ups), for a copy enabled after Renderbricker."""
    try:
        hook()
    except Exception as error:  # noqa: BLE001 a timer that raises is dropped by Blender - keep it alive
        print("Renderbricker: Color Shelf hooks:", error)
    return HOOK_SECONDS


def keep_hooked(on=True):
    """The timer on (register, persistent across file loads) or off (unregister)."""
    if bpy.app.timers.is_registered(_keep_hooked):
        bpy.app.timers.unregister(_keep_hooked)
    if on:
        bpy.app.timers.register(_keep_hooked, first_interval=HOOK_SECONDS, persistent=True)


def _packages():
    out = [lib()]
    try:
        out += [e["package"] for e in lib().registry.copies() if e.get("package") is not None]
    except (AttributeError, KeyError, TypeError):
        pass
    return out


def unhook():
    """Our functions out of every loaded copy's lists - also those of an earlier load of this module (Reload
    Scripts): matched by module and name. The timer goes too."""
    keep_hooked(False)
    for package in _packages():
        host = getattr(package, "host", None)
        for name, function in _hooks():
            lst = getattr(host, name, None)
            if isinstance(lst, list):
                lst[:] = [f for f in lst if not (getattr(f, "__module__", None) == __name__
                                                 and getattr(f, "__name__", None) == function.__name__)]


def available():
    """The library works in this Blender and the acting copy has the colour hooks; hooks us in."""
    L = lib()
    if not getattr(getattr(L, "constants", None), "AVAILABLE", False):
        return False
    if not isinstance(getattr(getattr(acting(), "host", None), "COLOUR_IDS", None), list):
        return False
    hook()
    return True


def physical(scene=None):
    """Mode Physicalbricks (not MMUA)."""
    scene = scene or bpy.context.scene
    if scene is None:
        return False
    try:
        s = lib().registry.settings_of(scene)
    except (AttributeError, KeyError):
        return False
    return getattr(s, "material_system", None) == 'PHYSICAL' and not mmua.mode(scene)


# ---------------------------------------------------------------- the file map (Same Color)
def _parse_map(text):
    if text == _MAP_TEXT[0]:
        return _MAP_TEXT[1]
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        data = {}
    out = {}
    if isinstance(data, dict):
        for k, v in data.items():
            try:
                out[int(k)] = int(v)
            except (TypeError, ValueError):
                continue
    _MAP_TEXT[0], _MAP_TEXT[1] = text, out
    return out


def colour_map(scene=None):
    """{Mecabricks colour id: library colour id}: the scene's map, else the first scene's that has one."""
    scene = scene or bpy.context.scene
    text = scene.get(colors.MAP_KEY) if scene is not None else None
    if not isinstance(text, str):
        text = next((s[colors.MAP_KEY] for s in bpy.data.scenes if isinstance(s.get(colors.MAP_KEY), str)), None)
    return dict(_parse_map(text)) if text is not None else {}


def set_colour_map(mapping):
    """The map as JSON on every local scene; an empty map removes the key everywhere."""
    text = json.dumps({str(k): int(v) for k, v in sorted(mapping.items())}) if mapping else None
    for s in bpy.data.scenes:
        if s.library is not None:
            continue
        if text is not None:
            s[colors.MAP_KEY] = text
        elif colors.MAP_KEY in s:
            del s[colors.MAP_KEY]
    _bump()


# ---------------------------------------------------------------- colours
def raw_ids(material):
    """The colour ids the material's tree and name give (no hook); [] when no reader knows it."""
    try:
        reading = acting().readers.read(material, overrides=False)
    except (AttributeError, TypeError):
        return []
    return list(reading.colour_ids) if reading is not None else []


def _record(colour):
    try:
        return acting().records.get(colour)
    except (AttributeError, TypeError, ValueError):
        return None


def _glass(colour):
    A = acting()
    return A.network.render_kind(_record(colour)) in A.constants.GLASS


def colour_ids(material, ids):
    """The COLOUR_IDS hook: in Physicalbricks every id through the file map, then base #1 the copy's colour (the part
    beats the map); a changed id of a glass colour is taken back unless the result is one glass colour on all bases
    (the network renders glass only so)."""
    ids = list(ids)
    if not ids or not physical():
        return ids
    cmap = colour_map()
    out = [cmap.get(i, i) if i is not None else i for i in ids]
    own = material.get(colors.COPY) if material is not None else None
    if own is not None and int(own) >= 0:        # OWN: a lit copy in its source's colour
        out[0] = int(own)
    if out != ids:
        single_glass = len(set(out)) == 1 and _glass(out[0])
        if not single_glass:
            out = [o if o == i or not _glass(o) else i for o, i in zip(out, ids, strict=True)]
    return out


def colour_name(colour):
    """The record's name with spaces; the number when there is no record."""
    record = _record(colour)
    return record["name"].replace("_", " ") if record else str(colour)


def map_text(x, y, parts, materials):
    return f"{colour_name(x)} → {colour_name(y)}: {parts} parts in {materials} materials"


def paintable(source, colour):
    """'' when the source can show the colour, else why not."""
    if _record(colour) is None:
        return f"colour {colour} has no record"
    if _glass(colour) and len(raw_ids(source)) > 1:
        return f"{colour_name(colour)} is transparent: it needs a part of one color"
    return ""


def _understood(material):
    try:
        return material is not None and not colors.is_copy(material) and acting().switch.understood(material)
    except (AttributeError, TypeError):
        return False


def _sources(ob):
    """The original mesh and its understood source materials (no copies)."""
    orig = colors.original_mesh(ob)
    if orig is None:
        return None, []
    return orig, [m for m in orig.materials if _understood(m)]


# ---------------------------------------------------------------- copies (Selection)
FINGERPRINTS_LIT = 0.2       # a fifth: lit from behind they hide the room (docs/figures/261229_light_kits)


def effective_ids(source, colour=None):
    """The colour ids the source shows with an entry `colour` (None: its own, through the file map)."""
    try:
        reading = acting().readers.read(source)
    except (AttributeError, TypeError):
        return []
    ids = list(reading.colour_ids) if reading is not None else []
    return [colour] + ids[1:] if ids and colour is not None else ids


def kind_of(colour):
    """How a colour renders: the class of its record (physicalbricks.network.render_kind), None without one."""
    return acting().network.render_kind(_record(colour)) if colour is not None else None


def lit_fits(source, colour, lit):
    """A lit copy makes sense for this source: clear parts CLEAR, solid ones RW or SKIN."""
    ids = effective_ids(source, colour)
    if not ids or ids[0] is None:
        return False
    rule = leds.rule_of_class(kind_of(ids[0]))
    return rule == 'CLEAR' and len(set(ids)) == 1 if lit == 'CLEAR' else rule == 'SOLID'


def _make_copies(triples):
    """One copy per (source, colour, lit), built in one rebuild, then named."""
    A = acting()
    new = []
    for source, colour, lit in triples:
        cp = source.copy()
        cp[colors.COPY] = int(colour)
        if lit:
            cp[colors.LIT_KEY] = lit
            if lit == 'CLEAR':
                for node in cp.node_tree.nodes:
                    sock = node.inputs.get("Fingerprints") if node.type == 'GROUP' and not node.get(A.constants.NET) else None
                    if sock is not None and not sock.is_linked:
                        sock.default_value *= FINGERPRINTS_LIT
        cp[colors.MB_NAME] = colors.mb_name(source)    # a linked source never went Physical: it stores no name
        new.append(cp)
    if new:
        A.switch.rebuild(new)
        for cp in new:
            A.names.rename(cp)
            if colors.LIT_KEY in cp:
                cp[colors.MADE_AS] = cp.name
        _bump()
    return new


def apply_objects(objects):
    """The copies the objects' entries want and that are missing, made in one rebuild; then every object's slots
    (rbcore.colors.apply_slots). Returns the number of slots that carry a copy. Outside Physicalbricks: nothing."""
    if not physical():
        return 0
    colors.keep_edited()
    wanted = {}
    work = []
    for ob in objects:
        if ob is None or ob.library is not None:
            continue
        values, lit = colors.entries(ob), ob.get(colors.LIT_KEY, "")
        orig, sources = _sources(ob)
        if orig is None:
            continue
        work.append((ob, orig))
        for m in sources:
            mb, colour = colors.mb_name(m), values.get(colors.mb_name(m))
            if colour is not None and paintable(m, colour):
                continue
            key = (mb, colors.OWN if colour is None else colour, lit)
            if lit and (key in wanted or colors.find_copy(*key) is not None or lit_fits(m, colour, lit)):
                pass
            elif colour is not None:
                key = (mb, colour, "")
            else:
                continue
            if colors.find_copy(*key) is None:
                wanted.setdefault(key, (m, *key[1:]))
    _make_copies(list(wanted.values()))
    n = 0
    for ob, orig in work:
        n += colors.apply_slots(ob, orig)
    return n


def recolour(objects, colour):
    """Selection: each object's understood slots get `colour` (an entry; a colour equal to what the slot shows
    without its entry removes it). Returns (the objects changed, why none was or '')."""
    colour = int(colour)
    changed, why = [], ""
    cmap = colour_map()
    for ob in objects:
        if ob is None or ob.library is not None:
            continue
        source = _first_source(ob)            # the part's main colour: its first slot (design, as Same Color)
        if source is None:
            why = f"{ob.name} is not a Mecabricks part – nothing changed"
            continue
        refused = paintable(source, colour)
        if refused:
            why = f"{refused} – {ob.name} left as it is" if "transparent" in refused else refused
            continue
        values = colors.entries(ob)
        new = dict(values)
        ids = raw_ids(source)
        x = ids[0] if ids else None
        if x is not None and colour == cmap.get(x, x):
            new.pop(colors.mb_name(source), None)
        else:
            new[colors.mb_name(source)] = colour
        if new == values:
            why = f"{ob.name} is {colour_name(colour)} already"
            continue
        colors.set_entries(ob, new)
        changed.append(ob)
    if changed:
        apply_objects(changed)
        purge()
        _bump()
        _changed()
    return changed, ("" if changed else why)


def reset(objects):
    """Selection: the objects' entries removed, their slots back to the source. Returns how many had entries."""
    n = 0
    for ob in objects:
        if ob is None or colors.OBJECT_KEY not in ob:
            continue
        colors.set_entries(ob, {})
        orig = colors.original_mesh(ob)
        colors.apply_slots(ob, orig)
        n += 1
    if n:
        purge()
        _bump()
        _changed()
    return n


def _has_nodes_of_its_own(copy):
    """The user has put nodes into this copy that its source does not have."""
    names = getattr(getattr(acting(), "own_nodes", None), "own_names", None)
    source = next((m for m in bpy.data.materials if not colors.is_copy(m) and colors.OWN_LIT not in m
                   and colors.mb_name(m) == colors.mb_name(copy) and m.node_tree is not None), None)
    if names is None or source is None or copy.node_tree is None:
        return False
    return bool(names(copy.node_tree) - names(source.node_tree))


def purge():
    """Copies no slot uses any more, removed; a lit one with nodes the user put in stays for the next time the LED is on.
    Returns how many."""
    colors.keep_edited()
    gone = []
    for m in [m for m in bpy.data.materials if colors.is_copy(m) and m.users == 0]:
        if colors.LIT_KEY in m and _has_nodes_of_its_own(m):
            m.use_fake_user = True
        else:
            gone.append(m)
    for m in gone:
        bpy.data.materials.remove(m)
    if gone:
        _bump()
    return len(gone)


# ---------------------------------------------------------------- the map (Same Color)
def _first_source(ob):
    _orig, sources = _sources(ob)
    return sources[0] if sources else None


def map_colour_steps(ob, colour):
    """Same Color as a generator of (done, total, 'Color Shelf'); returns (x, parts, materials). x None: ob is
    no Mecabricks part. colour == x removes x's entry."""
    source = _first_source(ob)
    ids = raw_ids(source) if source is not None else []
    if not ids or ids[0] is None:
        return None, 0, 0
    x, colour = int(ids[0]), int(colour)
    if not physical() or paintable(source, colour):
        return x, 0, 0
    cmap = colour_map()
    new = dict(cmap)
    if colour == x:
        new.pop(x, None)
    else:
        new[x] = colour
    if new == cmap:
        return x, 0, 0
    A = acting()
    read = A.readers.read
    materials = [m for m in bpy.data.materials if A.switch.switchable(m)]

    def ids_of(m):
        return list(getattr(read(m), "colour_ids", None) or [])
    before = [(m, _automatic(A, m), ids_of(m)) for m in materials]   # automatic names, before the map changes
    set_colour_map(new)
    affected = [(m, name) for m, name, ids_before in before if ids_of(m) != ids_before]
    steps = A.switch.rebuild_steps([m for m, _name in affected])
    while True:
        try:
            done, total = next(steps)
        except StopIteration:
            break
        yield done, total, "Color Shelf"
    for m, name in affected:
        A.names.follow(m, name)
    affected = [m for m, _name in affected]
    shown = set(affected)
    parts = sum(1 for o in bpy.data.objects if any(s.material in shown for s in o.material_slots))
    _bump()
    _changed()
    return x, parts, len(affected)


def _automatic(A, material):
    """The material's name when it is the PB name the library gives it now (or that name with _2, _3 ...), or gave it
    before a colour was renamed (names.automatic, library REVISION 9), else None: a name of the user's is never
    followed."""
    if hasattr(A.names, "automatic"):               # the acting copy can be an older one, of Renderbricks Dev
        return A.names.automatic(material)
    auto = A.names.physical_name(material)
    name = material.name
    if auto and (name == auto or re.fullmatch(re.escape(auto) + r"_\d+", name)):
        return name
    return None


def _drain(steps):
    while True:
        try:
            next(steps)
        except StopIteration as stop:
            return stop.value


def map_colour(ob, colour):
    return _drain(map_colour_steps(ob, colour))


def reset_map_steps(ob):
    """X's map entry removed (X the base #1 colour of the object's first source)."""
    source = _first_source(ob)
    ids = raw_ids(source) if source is not None else []
    if not ids or ids[0] is None:
        return None, 0, 0
    return (yield from map_colour_steps(ob, int(ids[0])))


def reset_map(ob):
    return _drain(reset_map_steps(ob))


# ---------------------------------------------------------------- the switch
def before_switch(mode):
    """The way back to Mecabricks: every slot with a copy released, every copy removed (the entries stay)."""
    if mode == 'PHYSICAL':
        return
    for ob in bpy.data.objects:
        if ob.library is None and any(s.link == 'OBJECT' and colors.is_copy(s.material) for s in ob.material_slots):
            orig = colors.original_mesh(ob)
            colors.apply_slots(ob, orig, keep=False)
    sources = {colors.mb_name(m): m for m in bpy.data.materials if not colors.is_copy(m) and colors.OWN_LIT not in m and m.get(colors.MB_NAME)}
    for m in [m for m in bpy.data.materials if colors.is_copy(m)]:
        source = sources.get(colors.mb_name(m))
        if source is not None and m.users:
            m.user_remap(source)       # a copy the user put on another slot by hand: that slot shows the source
        bpy.data.materials.remove(m)
    _bump()


def after_switch(mode):
    """Physicalbricks: the copies of every object with entries on again."""
    if mode == 'PHYSICAL':
        apply_objects([ob for ob in bpy.data.objects if colors.OBJECT_KEY in ob or colors.LIT_KEY in ob])
    _changed()


@bpy.app.handlers.persistent
def park_on_save(*_args):
    """The colours of library-override objects into the record on the scenes (colors.park_entries): such an object
    loses its entries when the file is opened again."""
    try:
        colors.park_entries()
    except Exception as exc:  # noqa: BLE001 - saving must go on
        print("Renderbricker: colours of linked parts not recorded -", exc)


def in_model():
    """The effective colour ids of the file's Mecabricks materials and of the copies on its parts; cached."""
    key = (len(bpy.data.materials), bpy.data.filepath, _COUNTER[0])
    if _IN_MODEL[0] == key:
        return _IN_MODEL[1]
    out = set()
    try:
        read = acting().readers.read
        for m in bpy.data.materials:
            if _understood(m) or (colors.is_copy(m) and m.users):
                reading = read(m)
                if reading is not None:
                    out.update(i for i in reading.colour_ids if i is not None)
    except AttributeError:
        pass
    _IN_MODEL[0], _IN_MODEL[1] = key, out
    return out
