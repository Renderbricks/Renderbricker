"""MMUA, the third material system (UPDATES #78): MecaMatUpgrader Advanced, an independent paid add-on by Bricksane and
LegoCrow. Nothing of it is in Renderbricker: the button is there for who has it installed (the maintainer, 03.12.2026:
„Wir dürfen das MMUA nutzen, aber aktiv wird es nur, wenn es installiert wird ... Gleiches Prinzip, wie bei
Mecabricks.“).

MMUA rebuilds a Mecabricks material in place and has no way back. So it works on copies: every Mecabricks material of
the model gets one (with a copy of every node group below it, each group once per file - several materials share
groups, and MMUA writes into them), MMUA's own operator runs on the copies, then the slots go to the copies. The way
back puts the slots on the originals again; the copies stay in the file with everything set in MMUA.

A copy is told by its properties, not by its name: ORIGINAL is a pointer to the material it was made from (it also
keeps that one in the file while no slot shows it), MB_NAME starts with FAMILY, so the Physicalbricks library leaves
the copy alone. Nothing is kept in Python between two runs: everything is read from the file.

    available()            MMUA's operator is there
    refusal(scene, mode)   why a button cannot do what it says, or ''
    mode(scene)            the file is in MMUA (all a panel reads)
    chain(scene, target)   the steps of a switch into or out of MMUA, (done, total, label); None when neither
    to_steps(only), back_steps()   the two ways without the library
    after_import names: needs_sync(names)
    repair(), on_load()    a file left in the middle of a run brought in order"""
import sys

import bpy
from bpy.app.handlers import persistent

from . import rbcore as core

# the library's file format, written out: installed over an older version in the same session, rbcore is the old one
# while the modules are imported (upgrade_install)
FAMILY, MB_NAME = "mmua:", "rb_phys_mb_name"
ORIGINAL, OWN_NAME, DONE, PARKED = "rb_mmua_original", "rb_mmua_name", "rb_mmua_done", "rb_mmua_parked"
GROUP_OF = "rb_mmua_group_of"
MODE_KEY, SKIPPED_KEY = "rb_mmua", "rb_mmua_skipped"
SHARED_SCALE = "mb_scale"   # Renderbricks Dev: one Scale group per import, Real Dimensions sets it for all its materials
SUFFIX, PARK, TMP = ":MMUA", "rb_parked ", "rb_mmua_tmp"
SLICE_MATERIALS = 30        # materials per call of MMUA: each call costs about 0.5 s of its own, plus its sync
                            # of the slice (NINJAGO City, 912 materials: slices of 10 228 s, of 50 133 s; run 316)

NEEDS = "MMUA needs the add-on MecaMatUpgrader Advanced, installed and enabled"
OBJECT_MODE = "MMUA works in Object Mode only - leave Edit Mode first"
PHYSICAL_FILE = "This file is in Physicalbricks - switch it to Mecabricks in Blender 5.0 or newer first"
TIP = ("Puts MecaMatUpgrader Advanced (MMUA) on copies of the Mecabricks materials and shows them on the model - the "
       "originals stay as they are, MMUA's settings stay in its own tab. MMUA is an independent paid add-on by "
       "Bricksane and LegoCrow, not part of Renderbricker")
TIP_MISSING = ("Needs MecaMatUpgrader Advanced (MMUA), installed and enabled - an independent paid add-on by Bricksane "
               "and LegoCrow, not part of Renderbricker (link below the buttons)")
# Where to get MMUA, shown below the Materials row while it is not installed (the maintainer, 05.12.2026: „wenn MUAA
# nicht installiert ist, brauchen wir ein zusätzliches Feld mit Link zum Add-on“) - LegoCrow's own shop page
SHOP = ("MMUA (paid)", "https://crowwobs.gumroad.com/l/mmua")

JOB = None                  # the run in progress


class Job:
    """One run of MMUA's operator: its temporary objects, the groups copied so far."""

    def __init__(self, scene):
        self.scene, self.memo, self.tmp, self.dead = scene, group_memo(), [], False
        self.back = set()   # originals a failure put back into the slots: their copies made again go there too


def available():
    """MMUA's operator is registered."""
    try:
        bpy.ops.mmua.add_mmua.get_rna_type()
        return True
    except (AttributeError, KeyError, RuntimeError):
        return False


def busy():
    return JOB is not None


# ---------------------------------------------------------------- the family
def is_copy(material):
    return material.library is None and str(material.get(MB_NAME) or "").startswith(FAMILY)


def family():
    return [m for m in bpy.data.materials if is_copy(m)]


def candidates():
    """The Mecabricks materials a copy can be made of: local ones with a tree."""
    return [m for m in core.scale.mb_materials() if m.override_library is None and not is_copy(m)]


def has_candidate():
    return bool(candidates())


def _slots():
    """Every material slot of the file that can be written: (the slots' owner, index, material)."""
    for me in bpy.data.meshes:
        if me.library is None:
            for i, mt in enumerate(me.materials):
                if mt is not None:
                    yield me, i, mt
    for ob in bpy.data.objects:
        if ob.library is None and ob.type == 'MESH':
            for i, slot in enumerate(ob.material_slots):
                if slot.link == 'OBJECT' and slot.material is not None:
                    yield ob, i, slot.material


def used():
    return {mt for owner, _i, mt in _slots() if not owner.get(TMP)}


def pairs():
    """({original: its copy}, [copies that are nobody's]): a copy the user duplicated for one part has the same
    original; the one that still has the name it was given counts, the others are the user's own."""
    by_original, others = {}, []
    for c in family():
        if not c.get(DONE):
            continue
        original = c.get(ORIGINAL)
        if original is None:
            others.append(c)
        else:
            by_original.setdefault(original, []).append(c)
    out = {}
    for original, copies in by_original.items():
        copies.sort(key=lambda c: (c.name != c.get(OWN_NAME) and c.get(PARKED) != c.get(OWN_NAME), c.name))
        out[original] = copies[0]
        others += copies[1:]
    return out, others


def group_memo():
    """{node group: its copy}, read from the file."""
    return {g[GROUP_OF]: g for g in bpy.data.node_groups if g.library is None and g.get(GROUP_OF) is not None}


# MMUA changes a roughness group and then hands its sockets out through the normal group above it - only the first
# time. Renderbricks Dev's normal groups share their roughness groups, so every copy of a normal group gets its own
ONE_EACH = ("mb_config_roughness", "mb_roughness_mask")


def _group_copies():
    return [g for g in bpy.data.node_groups if g.library is None and GROUP_OF in g]


def _copy_groups(tree, memo):
    for node in tree.nodes:
        group = node.node_tree if node.type == 'GROUP' else None
        if group is None or GROUP_OF in group or group.name.startswith(SHARED_SCALE):
            continue
        copy = None if group.name.startswith(ONE_EACH) else memo.get(group)
        if copy is None:
            copy = memo[group] = group.copy()
            copy[GROUP_OF] = group
            _copy_groups(copy, memo)
        node.node_tree = copy


def _as_advanced(copy):
    """MMUA finds its nodes by the names Nicolas' Advanced gives them. Renderbricks Dev builds the same tree with one
    node more (a Scale group), so every name is off by one, and it leaves out three sockets nothing in its own tree
    needs (compared 03.12.2026, plans/2026-12-03-mmua-design.md). On the copy both are put right; the labels are the
    same in both importers. Nothing happens to a tree without them (Lite)."""
    tree = copy.node_tree
    groups = [n for n in tree.nodes if n.type == 'GROUP' and n.node_tree is not None]
    by_label = {n.label: n for n in groups}
    order = [by_label.get(label) for label in ("Normal", "Customize", "Mix Shader", "Eevee Shader")]
    if None in order or "Base Material #1" not in by_label:
        return
    for k in (1, 2):
        base = by_label.get(f"Base Material #{k}")
        if base is not None:
            links = base.inputs["Color"].links if "Color" in base.inputs else ()
            order += [links[0].from_node if links and links[0].from_node.type == 'GROUP' else None, base]
    order.append(by_label.get("Decoration"))
    want = {n: "Group" if i == 0 else f"Group.{i:03d}" for i, n in enumerate(order) if n is not None}
    # MMUA takes a Group.007 for a second base material, and its sliders take Group.008 (else Group.006) as the
    # decoration - a printed part from Dev still has a Group.008 of its own there (Physicalbricks' normals): without
    # this, every print slider stopped with a KeyError and MMUA took 105 of NINJAGO City's 912 materials not at all
    taken = set(want.values()) | {"Group.007", "Group.008"}
    for n in groups:
        if n not in want and n.name in taken:
            n.name = "rb " + n.name                 # every rename costs an update of the file's trees: only these
    for again in (False, True):
        for n, name in want.items():                # Dev's names are one higher: in this order each is free
            if n.name != name:
                n.name = name
        if all(n.name == name for n, name in want.items()) or again:
            break
        for n, name in want.items():
            if n.name != name:
                n.name = "rb " + name
    for label, base in by_label.items():
        if label.startswith("Base Material #"):
            _socket(base.node_tree, "Color Raw", 'INPUT', 'NodeSocketColor')
    mix, decoration = order[2], order[-1]
    inner = mix.node_tree
    if "Normal" not in mix.outputs:
        _socket(inner, "Normal1", 'INPUT', 'NodeSocketVector')
        _socket(inner, "Normal Dec.", 'INPUT', 'NodeSocketVector')
        _socket(inner, "Normal", 'OUTPUT', 'NodeSocketVector')
        given = next(n for n in inner.nodes if n.type == 'GROUP_INPUT')
        out = next(n for n in inner.nodes if n.type == 'GROUP_OUTPUT')
        node = inner.nodes.new("ShaderNodeMix")
        node.data_type, node.label = 'VECTOR', "Normal"
        node.location = (out.location.x - 200.0, out.location.y - 260.0)
        ends = [s for s in node.inputs if s.enabled]
        for source, sock in zip(("Shader Dec. Mask", "Normal1", "Normal Dec."), ends, strict=True):
            if source in given.outputs:
                inner.links.new(given.outputs[source], sock)
        inner.links.new(next(s for s in node.outputs if s.enabled), out.inputs["Normal"])
    if decoration is not None and "Normal" in decoration.outputs and not mix.inputs["Normal Dec."].is_linked:
        tree.links.new(decoration.outputs["Normal"], mix.inputs["Normal Dec."])


def _socket(tree, name, in_out, kind):
    if not any(i.item_type == 'SOCKET' and i.name == name and i.in_out == in_out for i in tree.interface.items_tree):
        tree.interface.new_socket(name, in_out=in_out, socket_type=kind)


def make_copy(original, memo):
    """A copy that shares no node group with an original; it counts (DONE) once MMUA has taken it."""
    name = (original.get(MB_NAME) or original.get(PARKED) or original.name).removeprefix(FAMILY)   # parked: a run
    copy = original.copy()
    if PARKED in copy:
        del copy[PARKED]
    copy.name = name + SUFFIX
    copy[OWN_NAME] = copy.name
    copy[MB_NAME] = FAMILY + name
    copy[ORIGINAL] = original
    copy.use_fake_user = True
    _copy_groups(copy.node_tree, memo)
    _as_advanced(copy)
    return copy


def _groups_below(tree, seen=None):
    seen = set() if seen is None else seen
    for node in tree.nodes:
        if node.type == 'GROUP' and node.node_tree is not None and node.node_tree not in seen:
            seen.add(node.node_tree)
            _groups_below(node.node_tree, seen)
    return seen


def _drop_groups():
    """Group copies nobody uses any more (MMUA takes Mecabricks' base shaders out; a refused copy left its own)."""
    while True:
        idle = [g for g in _group_copies() if g.users == int(g.use_fake_user)]
        if not idle:
            return
        bpy.data.batch_remove(idle)


# ---------------------------------------------------------------- MMUA's operator
def _park(material):
    """Out of the way of MMUA's closing sync, which runs over every mb: material at each call, originals and waiting
    copies too (419 materials: 300 s, finished copies parked 55 s; NINJAGO City 912: sync 134 s of 344 s)."""
    if PARKED not in material:
        material[PARKED] = material.name
        material.name = PARK + material.name


def _sync_reach():
    """Every material MMUA's sync would look at: named mb:, not ours parked already."""
    return [m for m in bpy.data.materials if m.library is None and m.name.startswith("mb:") and m.name != "mb:nodes"]


def _unpark_all():
    for m in bpy.data.materials:
        if PARKED in m:
            _unpark(m)


def _unpark(material):
    name = material.get(PARKED)
    if name is not None:
        del material[PARKED]
        material.name = name


def _temporary(job, count):
    while len(job.tmp) < count:
        mesh = bpy.data.meshes.new(TMP)
        ob = bpy.data.objects.new(TMP, mesh)
        mesh[TMP] = ob[TMP] = 1
        mesh.materials.append(None)
        job.scene.collection.objects.link(ob)
        job.tmp.append(ob)
    return job.tmp[:count]


def _call(job, copies):
    """MMUA's operator on these copies: one object each, handed over as the selection - the user's stays."""
    obs = _temporary(job, len(copies))
    for ob, copy in zip(obs, copies, strict=True):
        ob.data.materials[0] = copy
        ob.active_material_index = 0
    with bpy.context.temp_override(selected_objects=obs, active_object=obs[0], object=obs[0]):
        bpy.ops.mmua.add_mmua()


def _sizes(groups):
    return {g.name: (len(g.nodes), len(g.links), len(g.interface.items_tree)) for g in groups}


def one_call():
    """The installed MMUA converts any number of materials in one call and says so (APPLY_IN_ONE_CALL): the copies go
    in one call then. Such an MMUA replaces the materials and groups it changes by others of the same name and ID
    properties - everything held across its call is held by name."""
    return bool(getattr(sys.modules.get("MecaMatUpgraderAdvanced"), "APPLY_IN_ONE_CALL", False))


def _slices(copies, size):
    return [copies[i:i + size] for i in range(0, len(copies), size)]


def _name(material):
    """A copy's name with the park prefix taken off."""
    return material.get(PARKED) or material.name


def apply_steps(job, copies):
    """MMUA on the copies - in one call when MMUA offers it (one_call), else in slices; yields the number of copies
    done after each call. Returns (taken, refused originals). MMUA's operator has no error handling per material: a
    raise leaves one material and perhaps a group others share half changed - every copy that reaches such a group is
    made again, the failing call's copies one by one (a failed single call: in slices)."""
    taken, refused, done = set(), set(), 0                  # taken: names
    for m in _sync_reach():                                 # its closing sync walks them all at every call
        _park(m)
    queue = _slices(copies, max(len(copies), 1) if one_call() else SLICE_MATERIALS)
    while queue:
        part = queue.pop(0)
        for c in part:
            _unpark(c)
        names = [c.name for c in part]
        before = {c.name: {n.name for n in c.node_tree.nodes} for c in part}
        original = {c.name: c[ORIGINAL] for c in part}
        sizes = _sizes(_group_copies())
        try:
            _call(job, part)
        except Exception as exc:  # noqa: BLE001 another add-on's operator: the call's copies are made again
            print(f"Renderbricker: MMUA stopped at {names[:3]} - {type(exc).__name__}: {exc}")
            now = _sizes(_group_copies())
            touched = {g for g in sizes if now.get(g) != sizes[g]}
            groups = bpy.data.node_groups
            touched |= {g for g in sizes if g in groups and {x.name for x in _groups_below(groups[g])} & touched}
            own = {c.name for c in pairs()[1]}              # the user's own copies are never ours to remove
            here = [bpy.data.materials[n] for n in names if n in bpy.data.materials]
            victims = here + [c for c in family() if c.name not in before and c.name not in own
                              and {x.name for x in _groups_below(c.node_tree)} & touched]
            gone = {_name(c) for c in victims}
            queue = [left for left in ([c for c in q if _name(c) not in gone] for q in queue) if left]  # waiting too
            back = {c: original.get(c.name) or c.get(ORIGINAL) for c in victims}
            back = {c: o for c, o in back.items() if o is not None}
            again = list(back.values())
            done = max(0, done - len(victims) + len(part))
            job.back |= {o for c, o in back.items() if c in used()}
            swap(back)
            taken -= gone
            for ob in job.tmp:
                ob.data.materials[0] = None
            if len(part) == 1:
                refused.add(original[names[0]])
                again = [o for o in again if o not in refused]
            bpy.data.batch_remove(victims)
            _drop_groups()                                  # (with nobody left they go, the half changed ones too)
            for g in bpy.data.node_groups:
                if g.name in touched and GROUP_OF in g:     # one of the user's own materials holds it: never ours
                    del g[GROUP_OF]
            job.memo = group_memo()
            made = [make_copy(o, job.memo) for o in dict.fromkeys(again)]
            queue = _slices(made, 1 if len(part) <= SLICE_MATERIALS else SLICE_MATERIALS) + queue
            for q in queue:
                for c in q:
                    _park(c)
            yield done
            continue
        part = [bpy.data.materials[n] for n in names]       # (one_call: MMUA put others of the same name in)
        job.memo = group_memo()
        for c in part:
            if {n.name for n in c.node_tree.nodes} != before[c.name]:
                c[DONE] = 1
                taken.add(c.name)
            else:
                refused.add(original[c.name])
            _park(c)
        unused = [c for c in part if _name(c) not in taken]
        if unused:
            for ob in job.tmp:
                ob.data.materials[0] = None
            bpy.data.batch_remove(unused)
        done += len(part)
        yield done
    _unpark_all()
    return {bpy.data.materials[n] for n in taken if n in bpy.data.materials}, refused


# ---------------------------------------------------------------- the slots
def _radius_moves(mapping):
    """Edges: Shader - the Radius Renderbricker set on a material goes with the slots; the one that leaves gets the
    importer's value back, so Remove need not know about materials no slot shows."""
    for left, came in mapping.items():
        for node in core.bevel._material_radius_nodes(left):
            if core.bevel.RADIUS_WAS in node:
                core.bevel._set_radius(core.bevel._material_radius_nodes(came), node.inputs["Bevel"].default_value)
                break
        core.bevel._restore_radius(core.bevel._material_radius_nodes(left))


def swap(mapping):
    """Every slot that shows a key of {material: material} gets its value. Returns the number of slots."""
    shown = set()
    n = 0
    for owner, i, mt in list(_slots()):
        to = mapping.get(mt)
        if to is None or owner.get(TMP):
            continue
        if isinstance(owner, bpy.types.Object):
            owner.material_slots[i].material = to
        else:
            owner.materials[i] = to
        shown.add(mt)
        n += 1
    _radius_moves({left: mapping[left] for left in shown})
    bevelled = {core.original_of(me) for me in bpy.data.meshes if me.get(core.EDGE_MARK)} - {None} if shown else ()
    for orig in bevelled:                                # Edges: Bevel - the material's own rounding off there too
        core.build_switches(orig)
    return n


def in_file():
    """A slot shows a copy of ours."""
    copies = set(pairs()[0].values())
    return any(mt in copies for _owner, _i, mt in _slots())


def mode(scene):
    return bool(scene.get(MODE_KEY))


def _set_mode(on, skipped=0):
    for sc in bpy.data.scenes:
        if sc.library is None:
            sc[MODE_KEY], sc[SKIPPED_KEY] = int(on), skipped


# ---------------------------------------------------------------- the two ways
def _end_job():
    global JOB
    job, JOB = JOB, None
    if job is None:
        return
    if job.dead:                        # an undo or another file came in between: nothing held from before is touched
        if not bpy.app.timers.is_registered(_repair_later):
            bpy.app.timers.register(_repair_later, first_interval=0.1)
    else:
        repair()


def dead():
    """undo_pre / redo_pre / load_pre."""
    if JOB is not None:
        JOB.dead = True


def _repair_later():
    if JOB is None:
        on_load()
    return None


def to_steps(only=None):
    """The model to MMUA: copies for the materials that have none (only: just these names), MMUA on them, then the
    slots. Yields (done, total, label); returns (materials shown by a copy, materials left as they are)."""
    global JOB
    JOB = job = Job(bpy.context.scene)
    try:
        repair()
        real = core.scale.file_real()                       # before the temporary objects: they carry a material too
        job.memo = group_memo()
        have, shown = pairs()[0], used()
        todo = sorted((m for m in candidates() if m in shown and m not in have and (only is None or m.name in only)),
                      key=lambda m: m.name) if available() else []
        copies = []
        for k, original in enumerate(todo, 1):
            copies.append(make_copy(original, job.memo))
            if k % 20 == 0 or k == len(todo):
                yield k, len(todo), "MMUA: Copies"
        worked = bool(copies)
        if copies:
            steps, total = apply_steps(job, copies), len(copies)
            del copies                                      # (a copy made again is another one)
            yield 0, total, "MMUA"
            for done in steps:
                yield done, total, "MMUA"
        before, have = set(have.values()), pairs()[0]
        new = [c for c in have.values() if c not in before]
        if new or worked:           # the file's value, at first SSS_DEFAULT: MMUA puts its own 20 % on every copy it takes
            if SSS_KEY not in job.scene:
                for sc in bpy.data.scenes:
                    if sc.library is None:
                        sc[SSS_KEY] = SSS_DEFAULT
            set_sss_depth(sss_depth(job.scene), list(have.values()))
        if new:                                             # Physicalbricks Colors: MMUA keeps the raw values
            from . import mb_colors
            if mb_colors.is_on():
                mb_colors.apply(new)
        if have and real is not None:                       # MMUA's lengths are made for Mecabricks' size
            core.scale.mmua_lengths(core.scale.target(real))
        if have:
            swap({o: c for o, c in have.items() if o in shown or o in job.back})
        left = sum(1 for m in candidates() if m in shown and m not in have)
        count = len(set(have.values()) & used())
        _set_mode(count > 0, left if count else 0)
        return count, left
    finally:
        _end_job()


def back_steps():
    """The slots to the originals; the copies stay. Returns (slots changed, copies of the user's own in slots)."""
    repair()
    have, others = pairs()
    yield 0, 1, "Mecabricks"
    n = swap({c: o for o, c in have.items()})
    _set_mode(False)
    return n, len(set(others) & used())


def _library(L, target):
    """The library's own switch as steps with a label."""
    label = 'Physicalbricks' if target == 'PHYSICAL' else 'Mecabricks'
    stepwise = getattr(L.registry, "switch_steps", None)
    steps = stepwise(target) if stepwise is not None else None
    if steps is None:                                       # Renderbricks Dev's settings: its update switches at once
        return L.registry.switch(target)
    while True:
        try:
            done, total = next(steps)
        except StopIteration as stop:
            return stop.value
        yield done, total, label


def chain(scene, target):
    """A switch into or out of MMUA. None: neither the file nor the target is MMUA."""
    if target != 'MMUA' and not mode(scene):
        return None
    return _chain(scene, target)


def _chain(scene, target):
    from . import materials_ui
    L = materials_ui.lib()
    s = materials_ui.settings(scene)
    if target == 'MMUA':
        if L.AVAILABLE and getattr(s, "material_system", None) == 'PHYSICAL':
            if mode(scene):                                 # a mixed file (Renderbricks Dev's import switched it)
                yield from back_steps()
            yield from _library(L, 'MECABRICKS')
        return (yield from to_steps())
    n, _own = yield from back_steps()
    if L.AVAILABLE and (target == 'PHYSICAL' or getattr(s, "material_system", None) == 'PHYSICAL'):
        return (yield from _library(L, target))
    return n, 0


def refusal(scene, target):
    """'' or the message a press of the button ends with."""
    from . import materials_ui
    L = materials_ui.lib()
    if target == 'PHYSICAL' and not L.AVAILABLE:
        return materials_ui.NEEDS_5
    if target != 'MMUA':
        return ""
    if not available():
        return NEEDS
    if bpy.context.mode != 'OBJECT':
        return OBJECT_MODE
    if not has_candidate():
        return materials_ui.NO_MODEL
    if not L.AVAILABLE and L.switch.current_mode() == 'PHYSICAL':
        return PHYSICAL_FILE
    return ""


def report_text(count, skipped):
    if not count:
        return ("MMUA took none of the materials - it works with models imported by Mecabricks Advanced (or "
                "Renderbricks Dev), not Mecabricks Lite. The file stays in Mecabricks")
    return f"MMUA: {count} materials" + (f", {skipped} left as they are" if skipped else "")


# ---------------------------------------------------------------- SSS Depth for all (the maintainer, 03.12.2026: „Ja, bau
# den Regler SSS Depth ein.“): MMUA's own slider reaches only the selected parts and hides while an Empty is active
# 10 % (the maintainer 04.12.2026: „Wir verwenden doch 10 % als Initial SSS.“, before that day „MMUA: SSS auf 5%“);
# MMUA itself starts at 20 % = 3 mm
SSS_KEY, SSS_INPUT, SSS_DEFAULT = "rb_mmua_sss_depth", "Sss Depth", 10.0


def _sss_inputs(copies):
    for c in copies:
        for n in c.node_tree.nodes:
            if n.type == 'GROUP' and SSS_INPUT in n.inputs and not n.inputs[SSS_INPUT].is_linked:
                yield n.inputs[SSS_INPUT]


def sss_depth(scene):
    return scene.get(SSS_KEY, SSS_DEFAULT)


def set_sss_depth(value, copies=None):
    """MMUA's Sss Depth (in %) of every copy, the user's own too (copies: only of these). Returns the number of inputs."""
    if copies is None:
        for sc in bpy.data.scenes:
            if sc.library is None:
                sc[SSS_KEY] = float(value)
    _mmua_slider(value)
    n = 0
    for sock in _sss_inputs(family() if copies is None else copies):
        if abs(sock.default_value - value / 100.0) > 1e-6:
            sock.default_value = value / 100.0
        n += 1
    return n


def _mmua_slider(value):
    """MMUA's own slider Minifig > SSS Depth shows the value too (an integer percent in its scene property; it reads
    the active part's material only when the selection changes). Written as an ID property, so MMUA's update, which
    works on the selected parts, does not run (the maintainer 04.12.2026: „Warum ist unter MMUA Minifig SSS doch bei
    20%?“)."""
    for sc in bpy.data.scenes:
        group = getattr(sc, "mmua_properties_minifig", None) if sc.library is None else None
        if group is not None:
            group["sss_depth"] = int(round(value))


def needs_sync(names):
    """After an import into a file in MMUA: a slot shows a material that has a copy, or a new one MMUA can take."""
    have, shown = pairs()[0], used()
    if any(m in have for m in shown):
        return True
    names = set(names)
    return available() and any(m.name in names and m in shown for m in candidates())


# ---------------------------------------------------------------- order in the file
def repair():
    """What a run that did not end left behind (a crash, an autosave in the middle): temporary objects, parked names,
    copies MMUA never took. A copy whose original was deleted takes the one that has its name again. Harmless when all
    is well."""
    objects = [o for o in bpy.data.objects if o.library is None and o.get(TMP)]
    meshes = [m for m in bpy.data.meshes if m.library is None and m.get(TMP)]
    if objects or meshes:
        bpy.data.batch_remove(objects + meshes)
    _unpark_all()                                       # originals too: a run parks every mb: material
    copies = family()
    raw = [c for c in copies if not c.get(DONE)]
    if raw:
        swap({c: c[ORIGINAL] for c in raw if c.get(ORIGINAL) is not None})
        bpy.data.batch_remove(raw)
    orphans = [c for c in family() if c.get(ORIGINAL) is None]
    if orphans:
        have = pairs()[0]
        free = {core.scale.mb_name(m): m for m in candidates() if m not in have}
        for c in orphans:
            original = free.pop(core.scale.mb_name(c), None)
            if original is not None:
                c[ORIGINAL] = original
    _drop_groups()
    return {"temporary": len(objects), "unfinished": len(raw)}


def _drop_idle():
    """Copies of a model that is gone: nothing shows the copy, nothing its original - their fake user would keep
    MMUA's textures in the file for ever."""
    pointers = {}
    for c in family():
        pointers[c.get(ORIGINAL)] = pointers.get(c.get(ORIGINAL), 0) + 1
    idle = [c for o, c in pairs()[0].items()
            if c.users == int(c.use_fake_user) and o.users == int(o.use_fake_user) + pointers[o]]
    if idle:
        bpy.data.batch_remove(idle)
        _drop_groups()
    return len(idle)


@persistent
def on_load(*_args):
    """A file opened: in order, and every scene knows whether the file is in MMUA."""
    global JOB
    JOB = None
    try:
        if not any(is_copy(m) for m in bpy.data.materials):
            if any(sc.get(MODE_KEY) for sc in bpy.data.scenes):
                _set_mode(False)
            return
        repair()
        _drop_idle()
        on = in_file()
        skipped = max((sc.get(SKIPPED_KEY, 0) for sc in bpy.data.scenes), default=0)
        _set_mode(on, skipped if on else 0)
    except Exception as exc:  # noqa: BLE001 opening a file must never fail because of this
        print(f"Renderbricker: MMUA's copies not checked - {type(exc).__name__}: {exc}")


def forget():
    """The add-on goes: no timer stays."""
    if bpy.app.timers.is_registered(_repair_later):
        bpy.app.timers.unregister(_repair_later)
