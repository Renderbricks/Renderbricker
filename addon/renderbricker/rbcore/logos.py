"""Stud logos per collection (UPDATES #84): which faces of an import are a logo, the copy without them, and which
objects show it.

A copy can have a second version: the same mesh less the children of the import's logo faces, cut out of the finished
copy - no rules, no subdivision. It is told by copies.NOLOGO on the mesh and copies.NOLOGO_TAIL on the name; the copy
with logos keeps its name and stays what rb_view / rb_render name. The switch is a property of the collection
(copies.NOLOGO, absent: logos on), the objects carry the same mark. The import is only read here."""
import contextlib

import bmesh
import bpy
import numpy as np

from . import bevel, checks, config, copies, creases, cutting, linked, meshparts, studs, workscene

LOGO_ATTR = "rb_logo"                   # face attribute (INT) of a bevelled copy: 1 on the children of a logo face
GATE_NEAR, GATE_BASE, GATE_RADIUS = 2.2, 0.02, 1.9      # the gate mark between the letters (run 319, detect2.py)
GATE_SIZE = 2 * 3 ** .5 * (GATE_RADIUS + GATE_BASE)      # no island with a larger bounding box can be one
STEP = 50                               # parts per step of the progress bar; their versions are cut together
SEAM = 0.01                             # two open borders this close are one seam (letters sit 0-0.003 off the stud)
_MASKS = {}                             # mesh name -> (source_hash, mask, cut): the answers of this session
_LETTERS = {}                           # mesh name -> (source_hash, letters and gate marks, also on a cut surface)
_CODES = {}                             # mesh name -> (source_hash, removal codes)
_SHAPES = {}                            # shape of an island, wherever it lies -> the normal of a letter or None


# ---------------------------------------------------------------------------------------------- which faces are a logo
def _face_islands(lt, le):
    """The islands of a mesh, faces joined by shared edges: (faces island by island, first place, number)."""
    face = np.repeat(np.arange(len(lt)), lt)
    by_edge = np.argsort(le, kind="stable")             # two corners in a row with the same edge join their faces
    same = le[by_edge][1:] == le[by_edge][:-1]
    a, b = face[by_edge][:-1][same], face[by_edge][1:][same]
    lab = np.arange(len(lt))
    while True:                                         # the smallest face of each island (as meshparts.point_islands)
        low = np.minimum(lab[a], lab[b])
        new = lab.copy()
        np.minimum.at(new, a, low)
        np.minimum.at(new, b, low)
        new = new[new]
        if np.array_equal(new, lab):
            break
        lab = new
    order = np.argsort(lab, kind="stable")
    first = np.flatnonzero(np.concatenate(([True], np.diff(lab[order]) != 0)))
    return order, first, np.diff(np.concatenate((first, [len(order)])))


def logo_faces(orig):
    """The faces of the import that are a stud logo, as a mask: the letters (K7, creases.logo_normal) and the gate mark
    between them - another island on the letters' ground, lower than a letter may be, close to them and small. None
    where the import has no surface under the letters (surface_cut): without them the studs would have holes."""
    src = copies.source_hash(orig)
    hit = _MASKS.get(orig.name)
    if hit is not None and hit[0] == src and len(hit[1]) == len(orig.polygons):
        return hit[1]
    mask = np.zeros(len(orig.polygons), bool)
    cut = bool(len(mask)) and _find_logos(orig, mask)
    _LETTERS[orig.name] = (src, mask.copy())
    if cut:
        mask[:] = False
    _MASKS[orig.name] = (src, mask, cut)
    return mask


def removal(orig):
    """Per face of the import (int8): 0 stays, 1 a stud logo - Plain and Off take it (logo_faces) -, 2 only Off takes
    it:
    a stud of the importer with a closed surface under it (studs.py) and the letters on that stud, also letters on a cut
    surface, which go only with their stud. A stud over an open surface stays and keeps what Plain leaves it."""
    src = copies.source_hash(orig)
    hit = _CODES.get(orig.name)
    if hit is not None and hit[0] == src and len(hit[1]) == len(orig.polygons):
        return hit[1]
    codes = logo_faces(orig).astype(np.int8)
    isl, go = studs.stud_islands(orig)
    if any(go):
        letters = np.flatnonzero(_LETTERS[orig.name][1])
        centre = None
        if len(letters):
            co, _ev, lv, _le, ls, lt = meshparts.topology(orig)
            loops = meshparts.face_loops(ls, lt, letters)
            first = np.concatenate(([0], np.cumsum(lt[letters])[:-1]))
            centre = np.add.reduceat(co[lv[loops]].astype(np.float64), first)
            centre /= lt[letters][:, None]
        for f, g, (base, up) in zip(isl, go, studs.stud_frames(orig), strict=True):
            if not g:
                continue
            codes[f] = 2
            if centre is not None:
                d = centre - base
                h = d @ up
                r = np.linalg.norm(d - h[:, None] * up, axis=1)
                codes[letters[(h > 0) & (h < studs.HEIGHT + 0.5) & (r < studs.DIAMETER / 2)]] = 2
    _CODES[orig.name] = (src, codes)
    return codes


def state_faces(orig, state):
    """The faces of the import a version of `state` (0 Logo, 1 Plain, 2 Off) lacks, as a mask."""
    if state <= 0:
        return np.zeros(len(orig.polygons), bool)
    if state == 1:
        return logo_faces(orig).copy()
    return removal(orig) > 0


def surface_cut(orig):
    """True: the part has letters, but the import took the surface under them away (Renderbricks Dev, Studs for Random
    Walk), so they stay."""
    logo_faces(orig)
    return _MASKS[orig.name][2]


def _on_a_hole(co, ev, le, lt, mask):
    """True when the outline of the letters is also an open border of the rest of the part."""
    corner = np.repeat(mask, lt)
    own, rest = np.bincount(le[corner], minlength=len(ev)), np.bincount(le[~corner], minlength=len(ev))
    mid = (co[ev[:, 0]].astype(np.float64) + co[ev[:, 1]]) / (2 * SEAM)
    a, b = mid[(own == 1) & (rest == 0)], mid[(rest == 1) & (own == 0)]
    for shift in (0.0, 0.5):                            # two grids: what one splits lies together in the other
        cells = {c.tobytes() for c in np.floor(b + shift).astype(np.int64)}
        if sum(c.tobytes() in cells for c in np.floor(a + shift).astype(np.int64)) > 2:
            return True
    return False


def _find_logos(orig, mask):
    """Fills the mask; returns whether the surface under the letters is cut away."""
    co, ev, lv, le, ls, lt = meshparts.topology(orig)
    order, first, count = _face_islands(lt, le)
    loops = meshparts.face_loops(ls, lt, order)         # the corners, island by island
    pts = co[lv[loops]].astype(np.float64)
    at = np.add.reduceat(lt[order], first)              # corners per island
    start = np.concatenate(([0], np.cumsum(at)[:-1]))
    size = np.linalg.norm(np.maximum.reduceat(pts, start) - np.minimum.reduceat(pts, start), axis=1)
    middle = np.add.reduceat(co[lv].astype(np.float64), ls) / lt[:, None]
    centre = np.add.reduceat(middle[order], first) / count[:, None]
    letters, others, bm = [], [], None                  # letters: (centre, normal, height of its ground)
    try:
        for i in np.flatnonzero(size <= max(config.LOGO_MAX_SIZE, GATE_SIZE) + 1e-3):
            faces, p = order[first[i]:first[i] + count[i]], pts[start[i]:start[i] + at[i]]
            # every letter lies in a large scene thousands of times: its shape is looked at once a session
            key = (np.round(p - p[0], 3) + 0.0).astype(np.float32).tobytes() + lt[faces].tobytes()
            if key not in _SHAPES:
                if bm is None:
                    bm = bmesh.new()
                    bm.from_mesh(orig)
                    bm.faces.ensure_lookup_table()
                n = creases.logo_normal([bm.faces[f] for f in faces.tolist()])
                _SHAPES[key] = None if n is None else np.array(n, np.float64)
            n = _SHAPES[key]
            if n is None:
                others.append((centre[i], p, faces))
            else:
                letters.append((centre[i], n, float((p @ n).min())))
                mask[faces] = True
    finally:
        if bm is not None:
            bm.free()
    if letters:
        near = np.array([c for c, _n, _low in letters])
        for c, p, faces in others:
            if _is_gate(c, p, letters, near):
                mask[faces] = True
    return bool(letters) and _on_a_hole(co, ev, le, lt, mask)


def _is_gate(centre, pts, letters, near):
    for k in np.flatnonzero(np.linalg.norm(near - centre, axis=1) < GATE_NEAR):
        _c, n, ground = letters[k]
        h = pts @ n
        if abs(h.min() - ground) < GATE_BASE < h.max() - ground < config.LOGO_HEIGHT[1]:
            off = pts - centre
            if np.linalg.norm(off - np.outer(off @ n, n), axis=1).max() < GATE_RADIUS:
                return True
    return False


def _blocks(orig, cp, faces=None):
    """Not bevelled: the children of the import's faces come in blocks (checks.cage_faces); None when they do not.
    faces: logo_faces(orig), where the caller has it."""
    sizes, owner = checks.cage_faces(orig, cp)
    kids = sizes * 4 ** (int(cp.get("rb_level", 1)) - 1)
    if int(kids.sum()) != len(cp.polygons):
        return None
    return np.repeat((logo_faces(orig) if faces is None else faces)[owner], kids)


def child_mask(orig, cp, faces=None):
    """The faces of the copy that belong to a logo, as a mask; None when the copy does not say it (bevelled by an
    older version)."""
    if not bevel.is_bevelled(cp):
        return _blocks(orig, cp, faces)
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
def _plan(orig, fulls):
    """Which of the copies `fulls` {key: copy} get a version without the children of the logo faces: ({key: (copy,
    mask of those children, logo faces)}, {key: why not}) - "none", the part has no logo, "cut", it has no surface
    under them, "later", the copy does not say which faces are one. The import is looked at once for all of them."""
    todo, why, faces = {}, {}, None
    for key, full in fulls.items():
        plain = not bevel.is_bevelled(full)
        if plain and faces is None:
            faces = logo_faces(orig)
        mask = child_mask(orig, full, faces if plain else None)
        if mask is None:
            why[key] = "later"
        elif mask.any():
            todo[key] = full, mask, faces if plain else None
        else:
            why[key] = "cut" if (_MASKS[orig.name][2] if faces is not None else surface_cut(orig)) else "none"
    return todo, why


def _finish(orig, full, mask, faces, cut):
    """Marks and notes of the new version `cut` of the copy `full`."""
    cut[copies.NOLOGO] = 1
    cut.use_fake_user = True                        # the render version has no user (as copies.bake_copy)
    if LOGO_ATTR in cut.attributes:
        cut.attributes.remove(cut.attributes[LOGO_ATTR])
    if faces is not None:                           # what Check needs (a bevelled copy carries its verdicts)
        cut[checks.NOLOGO_FACES] = _runs(faces)
        flat, tv = list(full.get("rb_tv", [])), []  # the T points: (point of the copy, face of the import)
        kept = np.zeros(len(full.vertices) if flat else 0, bool)
        if flat:
            kept[meshparts.corner_verts(full)[np.repeat(~mask, meshparts.face_sizes(full))]] = True
        verts = np.flatnonzero(kept)
        for v, host in zip(flat[0::2], flat[1::2], strict=True):
            j = int(np.searchsorted(verts, v))
            if j < len(verts) and verts[j] == v:
                tv += [j, host]
        cut["rb_tv"] = tv
    if copies._COPY_INDEX[0] is not None:
        copies._COPY_INDEX[0].setdefault(orig.name, []).append(cut)


def nologo_of(orig, made):
    """{level: version without logos} of freshly baked copies {level: mesh}, for the viewport and the render level."""
    todo, _why = _plan(orig, {lv: made[lv] for lv in {config.VIEW_LEVEL, config.RENDER_LEVEL} - {0} if lv in made})
    cuts = cutting.without_faces([(full, mask, full.name + "~nl") for full, mask, _f in todo.values()])
    for (full, mask, faces), cut in zip(todo.values(), cuts, strict=True):
        _finish(orig, full, mask, faces, cut)
    return dict(zip(todo, cuts, strict=True))


def make_versions(origs):
    """The missing versions without logos of the viewport and the render copies of `origs`, cut together (cutting.py).
    Returns {original: why one of its copies has none: "none", "cut" or "later"} - an original not in it has them."""
    out, jobs = {}, []
    for orig in origs:
        fulls = {}
        for name in sorted({orig.get("rb_view", ""), orig.get("rb_render", "")} - {""}):
            full = bpy.data.meshes.get((name, None))
            if full is not None and bpy.data.meshes.get((name + copies.NOLOGO_TAIL, None)) is None:
                fulls[name] = full
        todo, why = _plan(orig, fulls)
        jobs += [(orig, *job) for job in todo.values()]
        if why:
            out[orig] = list(why.values())[-1]
    cuts = cutting.without_faces([(full, mask, full.name + copies.NOLOGO_TAIL) for _o, full, mask, _f in jobs])
    for (orig, full, mask, faces), cut in zip(jobs, cuts, strict=True):
        _finish(orig, full, mask, faces, cut)
    return out


def _runs(faces):
    """A mask of the import's faces as runs (first, count, ...): what checks.NOLOGO_FACES holds."""
    edge = np.flatnonzero(np.diff(np.concatenate(([0], faces.view(np.int8), [0]))))
    return np.column_stack([edge[0::2], edge[1::2] - edge[0::2]]).ravel().tolist()


# -------------------------------------------------------------------------------------- the import without logos
def needs_level0(orig, obs):
    """The viewport shows the import itself - the part is not converted, or viewport level 0 - and one of its
    objects `obs` is to show no stud logos: the part needs its import without them (copies.level0). A linked import
    gets its stand-in first (linked.py)."""
    return orig.library is None and not orig.get("rb_view") and any(o.get(copies.NOLOGO) for o in obs)


def make_level0(origs):
    """The imports without their logo faces of `origs` that are missing or come from an import edited since
    (rb_src), cut together (cutting.py). The import is only read; what showed an old mesh shows the new one.
    Returns {original: why it has none: "none" or "cut"}."""
    out, jobs = {}, []
    for orig in origs:
        faces = logo_faces(orig)
        src, _mask, holes = _MASKS[orig.name]
        old = copies.level0(orig)
        if faces is None or not faces.any():
            out[orig] = "cut" if holes else "none"
            if old is not None:                         # the edit took the logos away
                old.user_remap(orig)
                bpy.data.meshes.remove(old)
                if not (orig.get("rb_view") or orig.get("rb_render")):
                    orig.use_fake_user = False
        elif old is None or old.get("rb_src") != src:
            jobs.append((orig, faces, src, old))
    cuts = cutting.without_faces([(orig, faces, orig.name + "~L0") for orig, faces, _src, _old in jobs])
    for (orig, faces, src, old), cut in zip(jobs, cuts, strict=True):
        for key in [k for k in cut.keys() if k.startswith("rb_")]:
            del cut[key]                                # the import's own: rb_view, rb_render, the cache's holds
        cut["rb_original"], cut["rb_level"], cut[copies.NOLOGO], cut["rb_src"] = orig.name, 0, 1, src
        cut[checks.NOLOGO_FACES] = _runs(faces)
        cut.use_fake_user = True
        copies.strip_copy(cut)
        if old is not None:
            old.user_remap(cut)
            bpy.data.meshes.remove(old)
        cut.name = copies.copy_name(orig.name, 0, True)
    for orig in origs:
        if copies.level0(orig) is not None:
            orig.use_fake_user = True       # its objects all show the mesh without logos: unused, the import would
    return out                              # not be saved (as Apply keeps a converted import, welding.finish)


def sync_level0(groups):
    """Before the objects of (original, its objects) are pointed at their meshes - Apply, a level change, an edited
    import: the imports without logos they need are made, or made again. Those nobody needs any more go with
    release_versions / release_level0, once the objects have left them."""
    return make_level0([orig for orig, obs in groups if needs_level0(orig, obs)])


def users_of(orig):
    """The objects that show the import `orig` or a mesh of it."""
    return [o for o in bpy.data.objects
            if o.type == 'MESH' and o.data is not None and copies.original_of(o.data) == orig]


def settle_level0(orig, obs):
    """After the objects `obs` of `orig` were pointed at their meshes: the import without logos goes when nothing
    shows it and the part does not need it (every object of the part is asked, not only `obs`)."""
    if copies.level0(orig) is None:
        return 0
    return release_level0([(orig, users_of(orig))])


def release_unused_level0():
    """release_level0 for every import without logos in the file (the end of Apply, the render scene)."""
    zs = [m for m in bpy.data.meshes if m.library is None and copies.is_level0(m)]
    if not zs:
        return 0
    users = {}
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.data is not None:
            users.setdefault(copies.original_of(o.data), []).append(o)
    return release_level0([(orig, users.get(orig, ())) for orig in {copies.original_of(z) for z in zs}])


def release_level0(groups):
    """Remove the imports without logos of (original, its objects) that no object shows and no part needs."""
    gone = [(orig, z) for orig, obs in groups if (z := copies.level0(orig)) is not None and copies.real_users(z) == 0
            and not needs_level0(orig, obs)]
    for orig, _z in gone:
        if not (orig.get("rb_view") or orig.get("rb_render")):
            orig.use_fake_user = False      # make_level0 kept it; a converted import keeps Apply's
    if gone:
        bpy.data.batch_remove([z for _orig, z in gone])
    return len(gone)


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
    Collections outside the scenes (Blender's RigidBodyWorld) count only for an object that lies in no other.
    Returns the objects whose state changed - an override object may have lost its mark and still show no logos."""
    off = off_collections()
    inside, outside = {}, {}
    if off:                                         # one pass over the collections, not users_collection per object
        scenes = {c for sc in bpy.data.scenes for c in [sc.collection, *sc.collection.children_recursive]}
        for c in scenes | set(bpy.data.collections):
            where = inside if c in scenes else outside
            for o in c.objects:
                where.setdefault(o, []).append(c)
    changed = []
    for ob in obs:
        colls = inside.get(ob) or outside.get(ob)
        want = bool(colls) and all(c in off for c in colls)
        marked = bool(ob.get(copies.NOLOGO))
        if want and not marked:
            ob[copies.NOLOGO] = 1
            changed.append(ob)
        elif not want and copies.wants_nologo(ob):
            if marked:
                del ob[copies.NOLOGO]
            changed.append(ob)
    return changed


def marks_on_load():
    """A file was opened: the objects of library overrides lost their mark (copies.wants_nologo)."""
    if any(c.get(copies.NOLOGO) for c in bpy.data.collections):
        sync_logo_state([o for o in bpy.data.objects if o.type == 'MESH' and o.library is None and o.data is not None
                         and not copies.is_master(o)])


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
    return len(gone) + release_level0([(orig, users.get(orig, ())) for orig in origs])


# --------------------------------------------------------------------------------------------------------- the click
def logo_steps(coll, off, keep_full=False):
    """Switch the stud logos of a collection off or on: generator (fraction, text). Returns the report {off, objects,
    parts: switched; none: parts without a logo; cut: parts that keep theirs (surface_cut); shared: objects another
    collection keeps as they are; later: parts bevelled by an older version; pending: linked imports that got no
    stand-in; linked: copies from the cache file; baked: copies made again; short: parts skipped for memory}.
    Nothing is written to disk. Stopped in between, the collection and the objects say what is wanted and Apply
    makes the rest so."""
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
    inside = set(obs)                   # and what left a switched-off collection with its mark (a moved duplicate)
    changed = sync_logo_state(obs + [o for o in bpy.data.objects if o.get(copies.NOLOGO) and o not in inside
                                     and o.type == 'MESH' and o.data is not None and o.library is None])
    to_stand_in = {}                    # a linked import gets its stand-in the way Apply makes it (linked.py)
    for o in changed:
        if o.get(copies.NOLOGO) and o.data.library is not None:
            to_stand_in.setdefault(o.data, []).append(o)
    if to_stand_in:
        linked.stand_ins(to_stand_in)
    groups, users = {}, {}
    for o in changed:
        groups.setdefault(copies.original_of(o.data), []).append(o)
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.data is not None:
            users.setdefault(copies.original_of(o.data), []).append(o)
    todo = {orig: gobs for orig, gobs in groups.items() if orig.get("rb_view") or orig.get("rb_render")}
    stay = [orig for orig in groups if orig.library is not None]     # a linked import without a stand-in
    rep = {"off": off, "objects": sum(len(g) for orig, g in groups.items() if orig not in stay),
           "parts": len(groups) - len(stay), "none": 0, "cut": 0,
           "shared": sum(1 for o in obs if bool(o.get(copies.NOLOGO)) != off), "later": 0,
           "pending": len(stay), "linked": 0, "baked": 0, "short": []}
    began = copies._COPY_INDEX[0] is None
    if began:
        copies.copy_index_begin()
    try:
        yield from _bring_back({orig: users[orig] for orig in todo}, rep)
        parts = [(orig, gobs) for orig, gobs in groups.items() if orig not in stay]
        for i in range(0, len(parts), STEP):
            yield 0.7 + 0.25 * i / len(parts), f"stud logos {'off' if off else 'on'} {i} / {len(parts)}"
            asked = [(orig, gobs) for orig, gobs in parts[i:i + STEP] if any(o.get(copies.NOLOGO) for o in gobs)]
            why = sync_level0(asked)
            why.update(make_versions([orig for orig, _gobs in asked if orig in todo]))
            for reason in why.values():
                rep[reason] += 1
            for orig, gobs in parts[i:i + STEP]:
                copies.point_links([o for o in gobs if not o.get("rb_off")], orig, "view")
        release_versions([orig for orig, _gobs in parts], users, keep_full)
        back_to_linked([orig for orig, _gobs in parts])
    finally:
        if began:
            copies.copy_index_end()
    return rep


def back_to_linked(origs):
    """Logos on: a stand-in the click made (not converted - no rb_view, no rb_render) whose import without logos is
    gone puts its objects back on the linked mesh and goes, as Remove does. Returns how many went."""
    gone = []
    for orig in origs:
        if copies.is_stand_in(orig) and not (orig.get("rb_view") or orig.get("rb_render")) \
                and copies.level0(orig) is None:
            linked.restore_linked(orig, [o for o in users_of(orig) if o.data == orig])
            if copies.real_users(orig) == 0:
                gone.append(orig)
    if gone:
        bpy.data.batch_remove(gone)
    return len(gone)


def _bring_back(users, rep):
    """The copies with logos that an object of {original: its objects} needs and this file does not have (generator):
    linked from the scene's cache file when they lie there, baked again otherwise - the largest part first."""
    from . import batches, cache, memory, welding
    need = _gone(users.items())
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
        # with the edges of the version that is there: a choice in the panel not applied yet is Apply's (bake_levels
        # takes the variant from it too)
        twin = next(iter(copies.all_copies(orig)), None)
        with bevel.edges_of(twin) if twin is not None else contextlib.nullcontext():
            welding.bake_levels(orig, levels)
        rep["baked"] += len(levels)


def _gone(groups, levels=None):
    """{original: names of its copies with logos that one of its objects needs and this file does not have} of
    (original, objects). levels: instead of those rb_view / rb_render name."""
    need = {}
    for orig, obs in groups:
        wanted = ({copies.copy_name(orig.name, lv) for lv in levels if lv} if levels is not None
                  else {orig.get("rb_view", ""), orig.get("rb_render", "")} - {""})
        names = [n for n in sorted(wanted) if bpy.data.meshes.get((n, None)) is None]
        if names and any(not o.get(copies.NOLOGO) for o in obs):
            need[orig] = names
    return need


def link_parked(groups, levels):
    """Before Apply and a level change bake: copies with logos of these levels that lie in the cache file only
    (cache.link_parked_steps). Only parts shown without logos can have any: nothing is read without such a copy."""
    from . import cache
    groups = [(orig, obs) for orig, obs in groups if any(copies.is_nologo(m) for m in copies.all_copies(orig))]
    need = _gone(groups, levels)
    return cache.run_steps(cache.link_parked_steps([n for names in need.values() for n in names])) if need else {}
