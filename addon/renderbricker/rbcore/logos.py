"""Stud logos per collection (UPDATES #84): which faces of an import are a logo, the copy without them, and which
objects show it.

A copy can have a second version: the same mesh less the children of the import's logo faces, cut out of the finished
copy - no rules, no subdivision. It is told by copies.NOLOGO on the mesh and copies.NOLOGO_TAIL on the name; the copy
with logos keeps its name and stays what rb_view / rb_render name. The switch is a property of the collection
(copies.NOLOGO, absent: logos on), the objects carry the same mark. The import is only read here."""
import bmesh
import bpy
import numpy as np
from mathutils import Vector

from . import bevel, checks, config, copies, creases, meshparts, workscene

LOGO_ATTR = "rb_logo"                   # face attribute (INT) of a bevelled copy: 1 on the children of a logo face
GATE_NEAR, GATE_BASE, GATE_RADIUS = 2.2, 0.02, 1.9      # the gate mark between the letters (run 319, detect2.py)
_MASKS = {}                             # mesh name -> (source_hash, mask): the answers of this session


# ---------------------------------------------------------------------------------------------- which faces are a logo
def _centre(comp):
    return sum((f.calc_center_median() for f in comp), Vector()) / len(comp)


def _span(comp, n):
    """The lowest and the highest point of an island along `n`."""
    h = [v.co.dot(n) for f in comp for v in f.verts]
    return min(h), max(h)


def logo_faces(orig):
    """The faces of the import that are a stud logo, as a mask: the letters (K7, creases.classify) and the gate mark
    between them - another island on the letters' ground, lower than a letter may be, close to them and small."""
    src = copies.source_hash(orig)
    hit = _MASKS.get(orig.name)
    if hit is not None and hit[0] == src and len(hit[1]) == len(orig.polygons):
        return hit[1]
    mask = np.zeros(len(orig.polygons), bool)
    bm = bmesh.new()
    bm.from_mesh(orig)
    try:
        islands = creases.classify(bm)
        letters = [(comp, n) for kind, comp, n in islands if kind == "logo"]
        for comp, _n in letters:
            mask[[f.index for f in comp]] = True
        if letters:
            at = np.array([_centre(comp) for comp, _n in letters])
            low = [_span(comp, n)[0] for comp, n in letters]
            for kind, comp, _n in islands:
                if kind != "logo" and _is_gate(comp, letters, at, low):
                    mask[[f.index for f in comp]] = True
    finally:
        bm.free()
    _MASKS[orig.name] = (src, mask)
    return mask


def _is_gate(comp, letters, at, low):
    ctr = _centre(comp)
    for k in np.nonzero(np.linalg.norm(at - np.array(ctr), axis=1) < GATE_NEAR)[0]:
        n = letters[k][1]
        a, b = _span(comp, n)
        if abs(a - low[k]) < GATE_BASE < b - low[k] < config.LOGO_HEIGHT[1]:
            off = (v.co - ctr for f in comp for v in f.verts)
            if max((d - n * d.dot(n)).length for d in off) < GATE_RADIUS:
                return True
    return False


def _blocks(orig, cp):
    """Not bevelled: the children of the import's faces come in blocks (checks.cage_faces); None when they do not."""
    sizes, owner = checks.cage_faces(orig, cp)
    kids = sizes * 4 ** (int(cp.get("rb_level", 1)) - 1)
    return np.repeat(logo_faces(orig)[owner], kids) if int(kids.sum()) == len(cp.polygons) else None


def child_mask(orig, cp):
    """The faces of the copy that belong to a logo, as a mask; None when the copy does not say it (bevelled by an
    older version)."""
    if not bevel.is_bevelled(cp):
        return _blocks(orig, cp)
    if LOGO_ATTR in cp.attributes:
        return meshparts.attribute_values(cp, LOGO_ATTR)[:, 0] > 0
    return np.zeros(len(cp.polygons), bool) if copies.LOGO_COUNT in cp else None


def mark_children(orig, cp):
    """Mark the children of the logo faces on a copy that is about to be bevelled: the bevel changes the layout the
    faces are told by."""
    if LOGO_ATTR in orig.attributes or LOGO_ATTR in cp.attributes:
        return                          # a batch of a large mesh: the whole mesh's answer came with it (batches.py)
    mask = _blocks(orig, cp)
    if mask is None:
        return
    cp[copies.LOGO_COUNT] = int(mask.sum())
    if mask.any():
        cp.attributes.new(LOGO_ATTR, 'INT', 'FACE').data.foreach_set("value", mask.astype(np.intc))


# ------------------------------------------------------------------------------------------- the version without logos
def make_nologo(orig, full, name=None):
    """The copy `full` without the children of the logo faces: (mesh, "") - or (None, why): "none", the part has no
    logo, "later", the copy does not say which faces are one."""
    mask = child_mask(orig, full)
    if mask is None:
        return None, "later"
    if not mask.any():
        return None, "none"
    cut, verts, _e, _f = meshparts.sub_mesh(full, np.nonzero(~mask)[0], name or full.name + copies.NOLOGO_TAIL)
    cut[copies.NOLOGO] = 1
    cut.use_fake_user = True                        # the render version has no user (as copies.bake_copy)
    if LOGO_ATTR in cut.attributes:
        cut.attributes.remove(cut.attributes[LOGO_ATTR])
    if not bevel.is_bevelled(full):                 # what Check needs (a bevelled copy carries its verdicts)
        edge = np.flatnonzero(np.diff(np.concatenate(([0], logo_faces(orig).view(np.int8), [0]))))
        cut[checks.NOLOGO_FACES] = np.column_stack([edge[0::2], edge[1::2] - edge[0::2]]).ravel().tolist()
        flat, tv = list(full.get("rb_tv", [])), []  # the T points: (point of the copy, face of the import)
        for v, host in zip(flat[0::2], flat[1::2], strict=True):
            j = int(np.searchsorted(verts, v))
            if j < len(verts) and verts[j] == v:
                tv += [j, host]
        cut["rb_tv"] = tv
    if copies._COPY_INDEX[0] is not None:
        copies._COPY_INDEX[0].setdefault(orig.name, []).append(cut)
    return cut, ""


def nologo_of(orig, made):
    """{level: version without logos} of freshly baked copies {level: mesh}, for the viewport and the render level."""
    out = {}
    for lv in {config.VIEW_LEVEL, config.RENDER_LEVEL} - {0}:
        if lv in made:
            cut, _why = make_nologo(orig, made[lv], made[lv].name + "~nl")
            if cut is not None:
                out[lv] = cut
    return out


def make_versions(orig):
    """The missing versions without logos of the viewport and the render copy: (number made, why the last one was
    not: "", "none" or "later")."""
    made, why = 0, ""
    for name in sorted({orig.get("rb_view", ""), orig.get("rb_render", "")} - {""}):
        full = bpy.data.meshes.get((name, None))
        if full is None or bpy.data.meshes.get((name + copies.NOLOGO_TAIL, None)) is not None:
            continue
        cut, no = make_nologo(orig, full)
        made += cut is not None
        why = no or why
    return made, why


# --------------------------------------------------------------------------------------------- collections and objects
def off_collections():
    """The collections whose parts lose their logos: switched off themselves, or all their parents are - as Blender
    hides what lies in a hidden collection."""
    flagged = {c for c in bpy.data.collections if c.get(copies.NOLOGO)}
    if not flagged:
        return set()
    parents = {}
    for c in list(bpy.data.collections) + [sc.collection for sc in bpy.data.scenes]:
        for ch in c.children:
            parents.setdefault(ch, []).append(c)
    memo = {}

    def is_off(c):
        if c not in memo:
            memo[c] = False
            memo[c] = c in flagged or (c in parents and all(is_off(p) for p in parents[c]))
        return memo[c]
    return {c for c in bpy.data.collections if is_off(c)}


def sync_logo_state(obs):
    """Write the collections' switches on the objects: without logos is an object whose collections are all off.
    Returns the objects whose mark changed."""
    off = off_collections()
    where = {}
    if off:                                         # one pass over the collections, not users_collection per object
        for c in list(bpy.data.collections) + [sc.collection for sc in bpy.data.scenes]:
            for o in c.objects:
                where.setdefault(o, []).append(c)
    changed = []
    for ob in obs:
        want = ob in where and all(c in off for c in where[ob])
        if want != bool(ob.get(copies.NOLOGO)):
            if want:
                ob[copies.NOLOGO] = 1
            else:
                del ob[copies.NOLOGO]
            changed.append(ob)
    return changed


def release_versions(origs=None, users=None, keep_full=False):
    """Remove the versions no object asks for (a scene without the cache file: they would only cost memory). The copy
    with logos goes when all objects of the part are without and that version is there, the version without when none
    is. `users`: {original: its objects}. keep_full: the copies with logos stay. Returns the number removed."""
    if origs is None:
        origs = {copies.original_of(m) for m in bpy.data.meshes
                 if m.get(copies.NOLOGO) and m.library is None and m.override_library is None}
    if not origs:
        return 0
    if users is None:
        users = {}
        for o in bpy.data.objects:
            if o.type == 'MESH' and o.data is not None:
                users.setdefault(copies.original_of(o.data), []).append(o)
    gone = []
    for orig in origs:
        obs = users.get(orig, ())
        wants_nl = any(copies.wants_nologo(o) for o in obs)
        wants_full = not obs or any(not copies.wants_nologo(o) for o in obs)
        for name in {orig.get("rb_view", ""), orig.get("rb_render", "")} - {""}:
            full = bpy.data.meshes.get((name, None))
            cut = bpy.data.meshes.get((name + copies.NOLOGO_TAIL, None))
            if full is not None and cut is not None and not wants_full and not keep_full:
                gone.append(full)
            if cut is not None and not wants_nl:
                gone.append(cut)
    gone = [m for m in gone if m.library is None and m.override_library is None and copies.real_users(m) == 0]
    bpy.data.batch_remove(gone)
    return len(gone)


# --------------------------------------------------------------------------------------------------------- the click
def logo_steps(coll, off, keep_full=False):
    """Switch the stud logos of a collection off or on: generator (fraction, text). Returns the report {off, objects,
    parts: switched; none: parts without a logo; shared: objects another collection keeps as they are; later: parts
    bevelled by an older version; pending: parts not converted yet; linked: copies from the cache file; baked: copies
    made again; short: parts skipped for memory}. Nothing is written to disk. Stopped in between, the collection and
    the objects say what is wanted and Apply makes the rest so."""
    if off:
        coll[copies.NOLOGO] = 1
        if coll.override_library is not None:       # else the switch is lost when the file is opened again
            try:
                coll.property_overridable_library_set(f'["{copies.NOLOGO}"]', True)
            except (TypeError, RuntimeError, AttributeError) as e:
                print(f"Stud Logos: {coll.name} may forget its switch ({e})", flush=True)
    elif copies.NOLOGO in coll:
        del coll[copies.NOLOGO]
    yield 0.0, "collecting the parts"
    obs = [o for o in coll.all_objects if o.type == 'MESH' and o.data is not None and o.library is None
           and not copies.is_master(o) and o.name != workscene.WORK_NAME]
    changed = sync_logo_state(obs)
    groups, users = {}, {}
    for o in changed:
        groups.setdefault(copies.original_of(o.data), []).append(o)
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.data is not None:
            users.setdefault(copies.original_of(o.data), []).append(o)
    todo = {orig: gobs for orig, gobs in groups.items() if orig.get("rb_view") or orig.get("rb_render")}
    rep = {"off": off, "objects": sum(len(g) for g in todo.values()), "parts": len(todo), "none": 0,
           "shared": sum(1 for o in obs if bool(o.get(copies.NOLOGO)) != off), "later": 0,
           "pending": len(groups) - len(todo), "linked": 0, "baked": 0, "short": []}
    began = copies._COPY_INDEX[0] is None
    if began:
        copies.copy_index_begin()
    try:
        yield from _bring_back({orig: users[orig] for orig in todo}, rep)
        for i, (orig, gobs) in enumerate(todo.items()):
            if i % 20 == 0:
                yield 0.7 + 0.25 * i / len(todo), f"stud logos {'off' if off else 'on'} {i} / {len(todo)}"
            if any(o.get(copies.NOLOGO) for o in gobs):
                _made, why = make_versions(orig)
                if why:
                    rep[why] += 1
            copies.point_links([o for o in gobs if not o.get("rb_off")], orig, "view")
        release_versions(list(todo), users, keep_full)
    finally:
        if began:
            copies.copy_index_end()
    return rep


def _bring_back(users, rep):
    """The copies with logos that an object of {original: its objects} needs and this file does not have (generator):
    linked from the scene's cache file when they lie there, baked again otherwise - the largest part first."""
    from . import batches, cache, memory, welding
    need = {}
    for orig, obs in users.items():
        if any(not o.get(copies.NOLOGO) for o in obs):
            names = [n for n in sorted({orig.get("rb_view", ""), orig.get("rb_render", "")} - {""})
                     if bpy.data.meshes.get((n, None)) is None]
            if names:
                need[orig] = names
    if not need:
        return
    steps = cache.link_parked_steps([n for names in need.values() for n in names])
    while True:
        try:
            frac, text = next(steps)
        except StopIteration as e:
            found = e.value
            break
        yield 0.02 + 0.28 * frac, text
    rep["linked"] = len(found)
    need = {orig: left for orig, names in need.items() if (left := [n for n in names if n not in found])}
    for i, orig in enumerate(memory.largest_first(list(need))):
        yield 0.3 + 0.4 * i / len(need), f"baking the copies with logos {i} / {len(need)}"
        levels = [cache._level_of(n) for n in need[orig]]
        try:
            batches.check_or_cells(orig, max(levels))
        except memory.MemoryShortage:
            rep["short"].append(orig.name)
            continue
        welding.bake_levels(orig, levels)
        rep["baked"] += len(levels)
