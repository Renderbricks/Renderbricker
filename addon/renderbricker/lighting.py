"""Lighting, stage 1 (UPDATES #95, idea I-022; maintainer 29.12.2026: „Es muss ja ein sehr einfacher Workflow sein, dass
ich vermutlich Steine auswähle und sage hier, an die und die Stellen haben wir LEDs.“): LEDs in the model.

The lamp says what the user wants (rbcore/leds.py), its part is its parent; sync() brings the file in line with the
lamps - rule by the place, strength, visibility, the lit material of the part, light linking. It runs at the end of
every action of the area, after a change of colours or of the material system and once after a file is opened; also
when a file is saved, before F12 and with every use of the panel (settle: an LED may have been deleted or moved by hand); never
from a panel's draw, an undo or a depsgraph handler: undo brings lamps, slots, groups and the line back together.

    in a transparent part    seen through it; a clear part gets a tenth of its haze, every one a fifth of its fingerprints
    in a solid part          not seen; Random Walk (or Skin) for this part only, the measured strength of its colour, the
                             lamp linked to the part (a strong LED would shoot out of the open underside)
    free                     not seen, only its reflections; is a stud or a brick in the way of its light?

    sync()                         the file in line with its LEDs, idempotent
    set_in_parts, place, set_values, remove, targets      the actions; the first two return the line for the panel
    kind_at(ob)                    the rule of a part, its colour and material
    lit_group(base, method)        a class group's copy with Random Walk or Skin
    network_hook, hook, unhook     the library builds a network anew: the lit copies keep their group and haze"""
import collections
import json

import bpy
from mathutils import Matrix, Vector

from . import color_overrides as co
from . import physicalbricks
from .rbcore import colors, leds, night

MOST = 60                       # solid parts with an LED per scene: Blender knows 64 light-link sets (DNA_object_types.h)
HAZE_LIT, CLEAR_COLOUR = 0.1, 40
SOLID_GROUPS = ("rb_phys_solid", "rb_phys_rubber", "rb_phys_speckle", "rb_phys_glitter_opaque")
SUFFIX = {'RW': "_lit", 'SKIN': "_lit_skin"}
METHOD = {'RW': 'RANDOM_WALK', 'SKIN': 'RANDOM_WALK_SKIN'}

DARK, DARK_SKIN = "lets no light through", "lets no light through with Skin"
OWN_MATERIAL, LINKED = "has its own material", "is linked: solid parts need a library override"
NOT_A_PART = "is no Mecabricks part"
MODERN, SYSTEM = "needs Physicalbricks, Blender 5.0 or newer", "needs Physicalbricks"
NO_ROOM = "has no room for an LED"
THERE = "has a linked LED"
LIGHTS_OFF = f"The collection {leds.LIGHTS_NAME} is switched off in the Outliner"
FULL = f"no more than {MOST} solid parts with an LED"
CYCLES = "solid parts glow in Cycles only"
HINT = " – switch on Night to see "

Kind = collections.namedtuple("Kind", "rule colour material why")
Sync = collections.namedtuple("Sync", "removed off blocked")


# --------------------------------------------------------------------------------------------------- the rule of a part
def _ids(material, colour):
    """The colour ids a source shows now: in Physicalbricks with the part's entry and the file map, else those of its tree
    or name (below Blender 5.0 no reader runs)."""
    if co.physical():
        ids = co.effective_ids(material, colour)
        if ids:
            return ids
    return co.raw_ids(material) or list(co.acting().readers.colour_ids_from_name(colors.mb_name(material)) or [])


def kind_at(ob):
    """The rule for an LED in this part: by the material with the largest surface, in one of several colours by its
    first (as the Color Shelf). rule None: no Mecabricks part."""
    orig = colors.original_mesh(ob)
    if orig is None or not orig.polygons:
        return Kind(None, None, None, NOT_A_PART)
    index = 0
    if len(orig.materials) > 1:
        sums = leds.areas_by_material(orig)
        index = max(sorted(sums), key=lambda i: sums[i])
    source = orig.materials[index] if index < len(orig.materials) else None
    if source is None or not colors.mb_name(source).startswith("mb:"):
        return Kind(None, None, None, NOT_A_PART)
    ids = _ids(source, colors.entries(ob).get(colors.mb_name(source)))
    if not ids or ids[0] is None:
        return Kind(None, None, source, NOT_A_PART)
    kind = co.kind_of(ids[0])
    rule = leds.rule_of_class(kind)
    if rule == 'CLEAR' and len(set(ids)) > 1:           # printed or of two colours: the network renders no glass
        rule = 'SOLID'
    own = (index < len(ob.material_slots) and colors.is_own(ob.material_slots[index], source)
           and colors.OWN_LIT not in ob.material_slots[index].material)         # a lit one, made single user: it glows
    return Kind(rule, int(ids[0]), source, OWN_MATERIAL if own else "" if rule != 'NONE' else DARK)


def _physical_scene():
    """The scene that says Physicalbricks while the current one does not, None without. The mode is kept per scene, the
    materials are the file's: a new scene says Mecabricks, and an action there must not put out the other scenes' parts."""
    if co.physical() or not any("rb_phys_mb_name" in m for m in bpy.data.materials):
        return None
    return next((scene for scene in bpy.data.scenes if co.physical(scene)), None)


def _solid_works():
    """'' when solid parts can glow, else why not."""
    if not getattr(co.lib().constants, "AVAILABLE", False):
        return MODERN
    return "" if co.physical() else SYSTEM


def _is_cycles(scene):
    return scene.render.engine == 'CYCLES'


# ------------------------------------------------------------------------------------------------------- the lit groups
def _version(tree):
    return tree.get("rb_phys_version", 0)


def lit_group(base, method):
    """The copy of a solid class group whose light goes through the wall: every Principled of it with Random Walk (Skin),
    a nested solid group replaced by its own lit copy. Made once per file, anew when the library's group is newer."""
    if base.name.startswith("rb_phys_solid_rw"):        # the library's own for Phosphorescent White
        base = bpy.data.node_groups.get(("rb_phys_solid", None)) or base
    name = base.name + SUFFIX[method]
    group = bpy.data.node_groups.get((name, None))      # this file's, not a linked model's
    if group is not None and _version(group) >= _version(base):
        return group
    new = base.copy()
    for node in new.nodes:
        if node.type == 'GROUP' and node.node_tree is not None and node.node_tree.name in SOLID_GROUPS:
            node.node_tree = lit_group(node.node_tree, method)
        elif node.bl_idname == 'ShaderNodeBsdfPrincipled':
            node.subsurface_method = METHOD[method]
    if group is not None:
        group.user_remap(new)
        bpy.data.node_groups.remove(group)
    new.name = name
    return new


def network_hook(material):
    """The library has built the network of a material (host.AFTER_NETWORK): a lit copy keeps what makes it lit."""
    lit = material.get(colors.LIT_KEY)
    if not lit:
        return
    clear = lit == 'CLEAR' and co.effective_ids(material)[:1] == [CLEAR_COLOUR]
    for node in material.node_tree.nodes:
        if node.type != 'GROUP' or node.node_tree is None:
            continue
        if lit in SUFFIX:
            if node.node_tree.name in SOLID_GROUPS or node.node_tree.name.startswith("rb_phys_solid_rw"):
                node.node_tree = lit_group(node.node_tree, lit)
        elif clear and "Haze Density" in node.inputs:   # right by day, milk glass with a lamp inside
            node.inputs["Haze Density"].default_value *= HAZE_LIT


def hook():
    """Into this copy's AFTER_NETWORK, before the registry takes the copy's hooks into its entry."""
    unhook()
    bpy.app.handlers.load_post.append(on_load)
    bpy.app.handlers.save_pre.append(on_save)
    physicalbricks.host.AFTER_NETWORK.append(network_hook)
    co.AFTER_CHANGE.append(after_change)


def _ours(function, name):
    return getattr(function, "__module__", None) == __name__ and getattr(function, "__name__", None) == name


def unhook():
    """Out again, also those of an earlier load of this module (Reload Scripts)."""
    for lst, name in ((physicalbricks.host.AFTER_NETWORK, "network_hook"), (co.AFTER_CHANGE, "after_change"),
                      (bpy.app.handlers.load_post, "on_load"), (bpy.app.handlers.save_pre, "on_save")):
        lst[:] = [f for f in lst if not _ours(f, name)]


def after_change():
    sync()


@bpy.app.handlers.persistent
def on_load(*_args):
    """A file opened: strengths and groups of an older version follow. Writes nothing when all is right."""
    settle()


@bpy.app.handlers.persistent
def on_save(*_args):
    """What the user did to LEDs by hand is in order in the file."""
    settle()


def settle():
    """sync() beside another job - a file opened or saved, F12, a value for the next LED -, which goes on whatever happens."""
    try:
        sync()
    except Exception as error:  # noqa: BLE001 - see above
        print("Renderbricker: Lighting:", error)


# ---------------------------------------------------------------------------------------------------------------- sync
def _has_leds():
    """An LED, or what a removed one left on its part or in the panel."""
    return any(leds.LED_KEY in o or colors.LIT_KEY in o for o in bpy.data.objects) or \
        any(leds.RECEIVER_TAG in c for c in bpy.data.collections) or any(leds.info(s)["blocked"] for s in bpy.data.scenes)


def _instanced(ob):
    """An Empty that shows a collection: its parts cannot carry an LED themselves, it carries them."""
    return ob is not None and ob.type == 'EMPTY' and ob.instance_type == 'COLLECTION' and ob.instance_collection is not None


def _part_gone(lamp, scenes):
    """The part this LED belonged to was deleted: not there any more, or in no scene (a deleted object stays in the file
    while a collection outside the scenes holds it)."""
    if lamp.parent is not None:
        return lamp.parent not in scenes
    name = leds.state(lamp).get("part")
    if not name:
        return False
    part = bpy.data.objects.get(name)
    return part is None or part not in scenes


def _discard(lamps):
    """All at once: one by one Blender walks through the whole file for each. Nothing for none: also an empty batch_remove
    makes Blender build its dependency graph anew (0.2 s in a large set)."""
    if not lamps:
        return
    data = {lamp.data for lamp in lamps if lamp.data is not None}
    bpy.data.batch_remove(lamps)
    bpy.data.batch_remove([d for d in data if d.users == 0])


def _inside(lamp):
    """The lamp stands in the box of its part, a millimetre around it counts."""
    p = lamp.matrix_parent_inverse @ lamp.matrix_basis.translation
    corners = lamp.parent.bound_box
    return all(min(c[i] for c in corners) - 1 <= p[i] <= max(c[i] for c in corners) + 1 for i in range(3))


def _body(lamp, part):
    """[surface in mm2, closed share] of the part (leds.middle), kept in the lamp's state: finding it takes milliseconds."""
    orig = colors.original_mesh(part)
    known = leds.state(lamp).get("body")
    if known and known[2] == orig.name:
        return known
    return _measured(orig, leds.middle(orig)[1])


def _in_part(lamp):
    """An LED that was set into a part and is there still."""
    return lamp.parent is not None and lamp.parent.type == 'MESH' and leds.read(lamp)["place"] == "IN" and _inside(lamp)


def _measured(orig, closed):
    return [round(leds.area_mm2(orig), 3), round(closed, 4), orig.name]


def _judge(lamp, solid_why):
    """{rule, lit, watts, why, ...} of one lamp from its place and its part."""
    values, part = leds.read(lamp), lamp.parent
    out = {"rule": 'FREE', "lit": "", "why": "", "part": part.name if part is not None else ""}
    if values["place"] == "IN" and _instanced(part):    # placed in a transparent part of it (place)
        out.update(rule='CLEAR', watts=leds.watts(values, 'CLEAR'))
        return out
    if values["place"] != "IN" or values["kind"] != "DOT" or part is None or part.type != 'MESH' or not _inside(lamp):
        out["watts"] = leds.watts(values, 'FREE')
        return out
    kind = kind_at(part)
    if kind.rule is None:
        out["watts"] = leds.watts(values, 'FREE')
        return out
    out["rule"], out["colour"], factor = kind.rule, kind.colour, 1.0
    off = leds.is_off(lamp)
    if kind.rule == 'SOLID':
        method = 'SKIN' if values["skin"] else 'RW'
        out["body"] = _body(lamp, part)
        factor = leds.factor(kind.colour, method, *out["body"][:2])
        why = solid_why or kind.why or (LINKED if part.library is not None else "") or ("" if out["body"][1] else NO_ROOM)
        if why:
            out["why"], factor = why, 0.0
        elif factor is None:
            dark = leds.factor(kind.colour, 'RW', *out["body"][:2]) is None
            out["rule"], out["why"], factor = 'NONE', DARK if dark else DARK_SKIN, 0.0
        elif not off:
            out["lit"] = method
    elif kind.rule == 'CLEAR':
        if not off and not kind.why and co.physical() and part.library is None:
            out["lit"] = 'CLEAR'
    else:
        out["why"] = kind.why
    out["watts"] = leds.watts(values, out["rule"], factor)
    return out


def sync():
    """The file in line with its LEDs. Writes only what differs; without an LED it returns at once."""
    if not _has_leds():
        return Sync(0, 0, 0)
    other = _physical_scene()
    if other is None:
        return _sync()
    with bpy.context.temp_override(scene=other, view_layer=other.view_layers[0]):
        return _sync()


def _sync():
    colors.keep_edited()
    scenes, found, gone = leds.scenes_of(), [], []
    for lamp in leds.lamps():
        (gone if _part_gone(lamp, scenes) else found).append(lamp)
    _discard(gone)
    for scene in {s for lamp in found for s in scenes[lamp]}:
        for layer in scene.view_layers:
            layer.update()
    seen = set()
    for lamp in found:                                  # Alt + D: a light of its own for every lamp
        if lamp.data in seen:
            lamp.data = lamp.data.copy()
        seen.add(lamp.data)

    solid_why = _solid_works()
    verdicts = [(lamp, _judge(lamp, solid_why)) for lamp in found]
    _limit(verdicts, scenes)
    lit = {}
    news = {s for lamp, out in verdicts if out["why"] != leds.state(lamp).get("why", "") for s in scenes[lamp]}
    for lamp, out in verdicts:
        if out["lit"]:
            lit.setdefault(lamp.parent, out["lit"])
    _light_parts(lit)
    for lamp, out in verdicts:
        leds.set_state(lamp, **out)
        leds.derive(lamp)
        _link(lamp, lamp.parent if out["lit"] in SUFFIX else None)
    leds.tidy_receivers()
    _check_light([lamp for lamp, out in verdicts if out["rule"] in ('FREE', 'CLEAR')], scenes)
    for scene in {s for lamp in found for s in scenes[lamp]} | {s for s in bpy.data.scenes if s.library is None and leds.info(s)["blocked"]}:
        line = None
        if scene in news:                               # an LED went out, or can shine again: the line says what does not
            line = ", ".join(_reasons([(out["why"], out.get("colour")) for lamp, out in verdicts
                                       if out["why"] and scene in scenes[lamp]]))
        _inform(scene, line)
    return Sync(len(gone), sum(1 for _l, out in verdicts if out["why"]),
                sum(1 for lamp in found if leds.state(lamp).get("blocked")))


def is_clear(material):
    """Light passes this material: a transparent Mecabricks colour without a print, or a glass of the user's own."""
    if material is None:
        return False
    if colors.mb_name(material).startswith("mb:"):
        ids = _ids(material, None)
        return bool(ids) and ids[0] is not None and len(set(ids)) == 1 and leds.rule_of_class(co.kind_of(ids[0])) == 'CLEAR'
    for node in material.node_tree.nodes if material.node_tree is not None else ():
        if node.bl_idname == 'ShaderNodeBsdfGlass':
            return True
        if node.bl_idname == 'ShaderNodeBsdfPrincipled' and node.inputs["Transmission Weight"].default_value > 0.5:
            return True
    return False


def _clear():
    """is_clear for one check: every material is asked once."""
    known = {}

    def clear(material):
        if material not in known:
            known[material] = is_clear(material)
        return known[material]
    return clear


def _where(lamp):
    """Place and direction of a lamp as its state keeps them: moved or turned by hand, it is checked again."""
    m, unit = lamp.matrix_world, leds.state(lamp).get("unit") or leds.unit_of(lamp)
    return [round(v / unit, 2) for v in m.translation] + [round(v, 3) for row in m.to_3x3() for v in row]


def _check_light(lamps, scenes):
    """LEDs that are new, were moved or are blocked: is a stud or a brick in the way of a free one, does one in a transparent
    part stand inside another part? One in a solid part meets that part only (_link). Nothing is moved here."""
    asked = {}
    for lamp in lamps:
        old = leds.state(lamp)
        if old.get("blocked") or old.get("at") != _where(lamp):
            for scene in scenes[lamp][:1]:
                asked.setdefault(scene, []).append(lamp)
    for scene, rows in asked.items():
        layer = bpy.context.view_layer if scene == bpy.context.scene else scene.view_layers[0]
        rows = [lamp for lamp in rows if lamp.name in layer.objects]      # its collection excluded: no matrix to trust
        if rows:
            layer.update()                              # the lit materials went on just now: a ray into the old state crashes Blender
            boxes, clear = leds.Boxes(layer.depsgraph), _clear()
            for lamp in rows:
                blocked = leds.free_light(lamp, boxes, clear).blocked if leds.state(lamp).get("rule") == 'FREE' \
                    else leds.buried(lamp, boxes, clear)
                leds.set_state(lamp, blocked=blocked, at=_where(lamp))


def _limit(verdicts, scenes):
    """No more than MOST lit solid parts per scene: those that are lit already first, then by name."""
    by_scene = {}
    for lamp, out in verdicts:
        if out["lit"] in SUFFIX:
            for scene in scenes[lamp]:
                by_scene.setdefault(scene, []).append((lamp, out))
    for rows in by_scene.values():
        parts = {lamp.parent for lamp, _out in rows}
        if len(parts) <= MOST:
            continue
        keep = set(sorted(parts, key=lambda p: (colors.LIT_KEY not in p, p.name))[:MOST])
        for lamp, out in rows:
            if lamp.parent not in keep:
                out.update(lit="", why=FULL, watts=0.0)


def _light_parts(lit):
    """LIT_KEY and the slots of the parts: {part: RW | SKIN | CLEAR}; every other part back to normal."""
    work = []
    for ob in bpy.data.objects:
        if colors.LIT_KEY in ob and ob not in lit and ob.library is None:
            del ob[colors.LIT_KEY]
            work.append(ob)
    for ob, how in lit.items():
        if ob.get(colors.LIT_KEY) != how:
            ob[colors.LIT_KEY] = how
        work.append(ob)
    if not work:
        return
    if co.physical():
        co.apply_objects(work)
    else:
        for ob in work:
            colors.apply_slots(ob, colors.original_mesh(ob), keep=False)
    co.purge()


def _link(lamp, part):
    """The lamp lights this part only, and only this part throws a shadow: on a stud the neighbour fills the hollow, the LED
    would stand in it and the part stay dark (measured 30.12.2026). None: everything."""
    want, link = leds.receiver(part) if part is not None else None, lamp.light_linking
    if link.receiver_collection != want:
        link.receiver_collection = want
    if link.blocker_collection != want:
        link.blocker_collection = want


def _inform(scene, line=None):
    """What the panel shows: the last line, the blocked LEDs, those in a collection of the user's."""
    old, found = leds.info(scene), leds.lamps(scene)
    blocked = [o.name for o in found if leds.state(o).get("blocked")]
    ours = {o for c in leds.light_collections(scene) for o in c.objects}
    apart = [o.name for o in found if o not in ours]
    text = json.dumps({"line": old["line"] if line is None else line, "blocked": blocked, "apart": apart}, sort_keys=True)
    if scene.get(leds.INFO_KEY) != text:
        scene[leds.INFO_KEY] = text


# ------------------------------------------------------------------------------------------------------------ the actions
def targets(context):
    """The LEDs of the selection: selected themselves, or by their part. Asked from the collections of LEDs, so a panel may."""
    chosen = set(context.selected_objects or ())
    if not chosen:
        return []
    found = {o: None for o in in_scene(context.scene) if o in chosen or o.parent in chosen}
    found.update({o: None for o in chosen if o.type == 'LIGHT' and leds.LED_KEY in o and o.library is None})
    return list(found)


def in_scene(scene):
    """The scene's LEDs without a walk through all its objects, for the panel: those in the collections of LEDs, and those the
    last action found elsewhere."""
    found = {o: None for c in leds.light_collections(scene) for o in c.objects if leds.LED_KEY in o and o.library is None}
    for name in leds.info(scene)["apart"]:
        ob = scene.objects.get(name)
        if ob is not None and leds.LED_KEY in ob and ob.library is None:
            found[ob] = None
    return list(found)


def _lights_off(scene):
    """The collection of the LEDs, or one above it, is unticked or switched off in the view layer: an LED set there would
    neither be seen nor stand where it should."""
    lights = leds.lights_collection(scene, create=False)
    if lights is None or scene != bpy.context.scene:
        return False

    def off(layer):
        """None: not below this one."""
        if layer.collection == lights:
            return layer.exclude or lights.hide_viewport
        for child in layer.children:
            found = off(child)
            if found is not None:
                return found or layer.exclude or layer.collection.hide_viewport
        return None
    return bool(off(bpy.context.view_layer.layer_collection))


def _count(n, one, many):
    return f"{n} {one if n == 1 else many}"


def _set_line(scene, n, first):
    """'3 LEDs set'; the first ones of a scene by day point to Night: at their real strength one hardly sees them there."""
    if not first or not n or night.is_on(scene):
        return _count(n, "LED set", "LEDs set")
    return ("LED set" + HINT + "it") if n == 1 else (f"{n} LEDs set" + HINT + "them")


def set_night(scene, on):
    """Night on or off; the hint in the panel's line has done its work."""
    settle()
    night.set_night(scene, on)
    if on and HINT in leds.info(scene)["line"]:
        _inform(scene, "")


def _reasons(rows):
    """'1 part lets no light through: Dark Red' ... from [(why, colour)]."""
    out = []
    for why in dict.fromkeys(w for w, _c in rows):
        names = list(dict.fromkeys(co.colour_name(c) for w, c in rows if w == why and c is not None))
        n = sum(1 for w, _c in rows if w == why)
        if why == FULL:
            out.append(why)
        elif why in (DARK, DARK_SKIN):
            out.append(f"{_count(n, 'part', 'parts')} {why if n == 1 else why.replace('lets', 'let')}: {', '.join(names)}")
        else:
            out.append(f"{_count(n, 'part', 'parts')} {why}" if n == 1 else f"{n} parts " + _plural(why))
    return out


def _plural(why):
    for one, many in (("has its own", "have their own"), ("has no", "have no"), ("has a", "have a"),
                      ("is linked", "are linked"), ("is no Mecabricks part", "are no Mecabricks parts"),
                      ("needs", "need")):
        if why.startswith(one):
            return many + why[len(one):]
    return why


def _refuse(part, values, closed, lit):
    """(why, colour) when no LED can be set in this part, else None. closed(): leds.middle's share, asked last. lit: the
    solid parts that glow; this one joins them."""
    kind = kind_at(part)
    if kind.rule is None:
        return NOT_A_PART, None
    if kind.rule == 'NONE':
        return kind.why, kind.colour
    if kind.why:
        return kind.why, kind.colour
    if kind.rule == 'SOLID':
        why = _solid_works() or (LINKED if part.library is not None else "")
        if why:
            return why, None
        if leds.factor(kind.colour, 'SKIN' if values["skin"] else 'RW', 1.0, 1.0) is None:
            return (DARK if leds.factor(kind.colour, 'RW', 1.0, 1.0) is None else DARK_SKIN), kind.colour
        if part not in lit and len(lit) >= MOST:
            return FULL, None
        if not closed():
            return NO_ROOM, None
        lit.add(part)
    return None


def _step_aside(fresh):
    """New LEDs in transparent parts that stand inside another part - a bar through the plate - move to the nearest place in
    their part without. fresh: {lamp: (mesh, world matrix of the part)}. Without such a place they stay and count as blocked."""
    rows = [lamp for lamp in fresh if leds.state(lamp).get("blocked")]
    if not rows:
        return
    bpy.context.view_layer.update()
    boxes, clear = leds.Boxes(bpy.context.evaluated_depsgraph_get()), _clear()
    for lamp in rows:
        there = leds.beside(lamp, *fresh[lamp], boxes, clear)
        if there is not None:
            leds.stand(lamp, there)
    sync()


def set_in_parts(scene, objects, values):
    """One LED in the middle of every part; a part that has one keeps it and takes the new values. Returns the line."""
    if _lights_off(scene):
        _inform(scene, LIGHTS_OFF)
        return LIGHTS_OFF
    values = {**leds.DEFAULTS, **values, "kind": "DOT", "place": "IN"}
    bpy.context.view_layer.update()
    before = leds.lamps(scene)
    first, there = not before, {}
    for lamp in before:
        if _in_part(lamp):                              # one pulled out stays where it is, the part gets a new one
            there.setdefault(lamp.parent, lamp)
    theirs = {o.parent for o in scene.objects if o.type == 'LIGHT' and o.library is not None and leds.LED_KEY in o
              and leds.read(o)["place"] == "IN"}
    lit = {lamp.parent for lamp in before if leds.state(lamp).get("lit") in SUFFIX}
    refused, done, middles, fresh = [], [], {}, {}

    def middle(part):
        orig = colors.original_mesh(part)
        if orig.name not in middles:
            middles[orig.name] = leds.middle(orig)
        return middles[orig.name]

    for part in objects:
        if part.type != 'MESH':
            continue
        why = (THERE, None) if part in theirs else _refuse(part, values, lambda part=part: middle(part)[1], lit)
        if why is not None:
            refused.append(why)
            continue
        lamp = there.get(part)
        if lamp is None:
            at, closed = middle(part)
            lamp = leds.new_lamp(scene, values, part, part.matrix_world @ at)
            leds.set_state(lamp, body=_measured(colors.original_mesh(part), closed))
            fresh[lamp] = (colors.original_mesh(part), part.matrix_world.copy())
        else:
            leds.write(lamp, **{k: v for k, v in values.items() if k != "place"})
        done.append(lamp)
    sync()
    _step_aside(fresh)
    full = [lamp for lamp in done if leds.state(lamp).get("why") == FULL and lamp.parent not in there]
    if full:                                            # not set at all: an LED that never shines helps nobody
        done = [lamp for lamp in done if lamp not in full]
        refused += [(FULL, None)] * len(full)
        _discard(full)
        sync()
    said = [_set_line(scene, len(done), first)] if done or not refused else []
    if any(leds.state(lamp).get("rule") == 'SOLID' for lamp in done) and not _is_cycles(scene):
        said.append(CYCLES)
    line = ", ".join(said + _reasons(refused))
    _inform(scene, line)
    return line


ABOVE = {"DOT": 0.5, "SPOT": 3.0}         # millimetres above the surface; a strip as far as nothing sticks through it


def _carrier(scene, hit):
    """The object of the scene an LED placed there belongs to: the one clicked, for a part in an instance the instance."""
    here = scene in hit.object.users_scene
    if here and _alike(hit.object.matrix_world, hit.matrix):
        return hit.object
    for inst in bpy.context.evaluated_depsgraph_get().object_instances:
        if inst.is_instance and inst.object.original == hit.object and _alike(inst.matrix_world, hit.matrix):
            return inst.parent.original
    return hit.object if here else None


def _alike(a, b):
    size = max(abs(v) for row in b for v in row)
    return all(abs(x - y) <= 1e-5 * size for p, q in zip(a, b, strict=True) for x, y in zip(p, q, strict=True))


def _tangents(matrix, normal):
    """Two directions along the surface, as the object lies: its axes without the one across the surface."""
    axes = sorted((c.normalized() for c in matrix.to_3x3().col), key=lambda c: abs(c.dot(normal)))
    first = (axes[0] - normal * axes[0].dot(normal)).normalized()
    return first, normal.cross(first)


def _in_instance(scene, hit, carrier, values):
    """An LED in the middle of a transparent part that an Empty shows; one that is there takes the values."""
    at = hit.matrix @ leds.middle(colors.original_mesh(hit.object))[0]
    unit = leds.unit_at(carrier)
    for lamp in leds.lamps(scene):
        if lamp.parent == carrier and leds.read(lamp)["place"] == "IN" and (lamp.matrix_world.translation - at).length < unit:
            leds.write(lamp, **values)
            return lamp
    return leds.new_lamp(scene, values, carrier, at, unit=unit)


def place(scene, values, hit, shift=False, target=None):
    """One LED where the user clicked (color_shelf.Hit, None: nothing there). A Dot goes into a transparent part, with Shift
    into a solid one too; everything else stands on the surface and shines away from it, a Spot at `target` (a world
    place). A Dot clicked into a lamp shade stands at its mouth. A free LED whose light is in the way moves to the nearest free place, else it stays and counts as blocked.
    Returns (lamp or None, the line)."""
    if hit is None:
        return None, ""
    if _lights_off(scene):
        _inform(scene, LIGHTS_OFF)
        return None, LIGHTS_OFF
    values = {**leds.DEFAULTS, **values, "place": "ON"}
    ob, first = hit.object, not leds.lamps(scene)
    bpy.context.view_layer.update()
    carrier = _carrier(scene, hit)
    rule = kind_at(ob).rule if ob.type == 'MESH' and values["kind"] == "DOT" else None
    if rule == 'CLEAR' or (shift and rule is not None):
        if carrier == ob:
            line = set_in_parts(scene, [ob], values)
            return next((lamp for lamp in leds.lamps(scene) if lamp.parent == ob and _in_part(lamp)), None), line
        if rule != 'CLEAR':
            line = ", ".join(_reasons([(_solid_works() or LINKED, None)]))
            _inform(scene, line)
            return None, line
        there = set(leds.lamps(scene))
        lamp, line = _in_instance(scene, hit, carrier, {**values, "place": "IN"}), _set_line(scene, 1, first)
        sync()
        if lamp not in there:
            _step_aside({lamp: (colors.original_mesh(hit.object), hit.matrix.copy())})
        _inform(scene, line)
        return lamp, line

    unit, along = leds.unit_at(carrier), None
    boxes, clear = leds.Boxes(bpy.context.evaluated_depsgraph_get()), _clear()
    if values["kind"] == "STRIP":
        along = leds.strip_axis(hit.at, hit.normal, _tangents(hit.matrix, hit.normal), boxes, unit)
        above = leds.strip_height(hit.at, hit.normal, along, boxes, unit)
    else:
        above = ABOVE[values["kind"]] * unit
    at, to = hit.at + hit.normal * above, hit.normal
    if values["kind"] == "SPOT" and target is not None and (Vector(target) - at).length > unit:
        to = Vector(target) - at
    lamp = leds.new_lamp(scene, values, carrier, at, direction=to, along=along, unit=unit)
    bpy.context.view_layer.update()
    out = leds.out_of_hollow(lamp, boxes, clear, unit) if values["kind"] == "DOT" else None
    if out is not None:
        leds.stand(lamp, out)
        bpy.context.view_layer.update()
    blocked = leds.free_light(lamp, boxes, clear, unit).blocked
    if blocked:
        free = leds.nearest_free(lamp, boxes, clear, unit)
        if free is not None:
            blocked = False
            leds.stand(lamp, Matrix.Translation(free) @ lamp.matrix_world.to_3x3().to_4x4())
            bpy.context.view_layer.update()
    leds.set_state(lamp, blocked=blocked, at=_where(lamp))
    sync()
    line = _set_line(scene, 1, first)
    _inform(scene, line)
    return lamp, "1 LED is blocked" if blocked else line


def set_values(lamps, **values):
    """Change LEDs; the panel's line says what does not shine."""
    lamps = list(lamps)
    for lamp in lamps:
        leds.write(lamp, **values)
    sync()
    off = [(leds.state(lamp)["why"], leds.state(lamp).get("colour")) for lamp in lamps if leds.state(lamp).get("why")]
    for scene in {s for lamp in lamps for s in lamp.users_scene}:
        _inform(scene, ", ".join(_reasons(off)))


def remove(lamps):
    """The LEDs away, their parts back to normal. Returns how many."""
    lamps = list(lamps)
    scenes = {s for lamp in lamps for s in lamp.users_scene}
    n = len(lamps)
    _discard(lamps)
    sync()
    for scene in scenes:
        for lights in leds.light_collections(scene):
            if not lights.objects and not lights.children:
                bpy.data.collections.remove(lights)
        _inform(scene, _count(n, "LED removed", "LEDs removed"))
    return n
