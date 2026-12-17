"""Studs per collection (UPDATES #84, studs-off): which faces of an import are a logo or a stud, the versions without
them, and which objects show them.

A copy can have two more versions: Plain, the same mesh less the children of the import's logo faces, and Off, less
the studs that can go and their letters too - cut out of the finished copy, or out of the Plain version - no rules, no
subdivision. They are told by the state copies.NOLOGO on the mesh (1 Plain, 2 Off) and copies.TAILS on the name; the
copy with logos keeps its name and stays what rb_view / rb_render name. The state is a property of the collection
(copies.NOLOGO, absent: Logo), the objects carry the same mark. The import is only read here."""
import contextlib
import json

import bmesh
import bpy
import numpy as np

from . import bevel, checks, config, copies, creases, cutting, linked, meshparts, studs, workscene

LOGO_ATTR = "rb_logo"                   # face attribute (INT) of a bevelled copy, per child: codes_of (1 logo, 2 Off)
GATE_NEAR, GATE_BASE, GATE_RADIUS = 2.2, 0.02, 1.9      # the gate mark between the letters (run 319, detect2.py)
GATE_SIZE = 2 * 3 ** .5 * (GATE_RADIUS + GATE_BASE)      # no island with a larger bounding box can be one
STEP = 50                               # parts per step of the progress bar; their versions are cut together
SEAM = 0.01                             # two open borders this close are one seam (letters sit 0-0.003 off the stud)
_FACTS = {}                             # mesh name -> _Facts: what this session knows of an import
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


class _Facts:
    """What this session knows of an import, valid for one fingerprint: src (source_hash), mask (the logo faces, all
    False on a cut surface), cut (the surface under the letters is cut away), letters (letters and gate marks, also on
    a cut surface), codes (removal, None until asked)."""
    __slots__ = ("src", "mask", "cut", "letters", "codes")

    def __init__(self, src, mask, cut, letters):
        self.src, self.mask, self.cut, self.letters, self.codes = src, mask, cut, letters, None


def _facts(orig):
    """The record of an import: one source_hash, one look-up; made new when the fingerprint or the face count
    differs."""
    src = copies.source_hash(orig)
    hit = _FACTS.get(orig.name)
    if hit is not None and hit.src == src and len(hit.mask) == len(orig.polygons):
        return hit
    mask = np.zeros(len(orig.polygons), bool)
    cut = bool(len(mask)) and _find_logos(orig, mask)
    letters = mask.copy()
    if cut:
        mask[:] = False
    hit = _FACTS[orig.name] = _Facts(src, mask, cut, letters)
    return hit


def logo_faces(orig):
    """The faces of the import that are a stud logo, as a mask: the letters (K7, creases.logo_normal) and the gate mark
    between them - another island on the letters' ground, lower than a letter may be, close to them and small. None
    where the import has no surface under the letters (surface_cut): without them the studs would have holes."""
    return _facts(orig).mask


def removal(orig):
    """Per face of the import (int8): 0 stays, 1 a stud logo - Plain and Off take it (logo_faces) -, 2 only Off takes
    it:
    a stud of the importer or one built into the part with a closed surface under it (studs.py) and the letters on that
    stud, also letters on a cut surface, which go only with their stud. A stud over an open surface stays and keeps
    what Plain leaves it."""
    facts = _facts(orig)
    if facts.codes is not None:
        return facts.codes
    codes = facts.mask.astype(np.int8)
    isl, go = studs.stud_islands(orig)
    if any(go):
        letters = np.flatnonzero(facts.letters)
        centre = None
        if len(letters):
            co, _ev, lv, _le, ls, lt = meshparts.topology(orig)
            loops = meshparts.face_loops(ls, lt, letters)
            first = np.concatenate(([0], np.cumsum(lt[letters])[:-1]))
            centre = np.add.reduceat(co[lv[loops]].astype(np.float64), first)
            centre /= lt[letters][:, None]
        for f, g, (base, up), own in zip(isl, go, studs.stud_frames(orig), studs.stud_letters(orig), strict=True):
            if not g:
                continue
            codes[f] = 2
            if own is not None:                         # a stud built into the part: the letters on its cap
                codes[own] = 2
            elif centre is not None:
                d = centre - base
                h = d @ up
                r = np.linalg.norm(d - h[:, None] * up, axis=1)
                codes[letters[(h > 0) & (h < studs.HEIGHT + 0.5) & (r < studs.DIAMETER / 2)]] = 2
    facts.codes = codes
    return codes


def surface_cut(orig):
    """True: the part has letters, but the import took the surface under them away (Renderbricks Dev, Studs for Random
    Walk), so they stay."""
    return _facts(orig).cut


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


def _blocks(orig, cp, faces):
    """Not bevelled: the children of the import's faces come in blocks (checks.cage_faces); None when they do not.
    faces: per face of the import the value its children get (codes, or a mask)."""
    sizes, owner = checks.cage_faces(orig, cp)
    kids = sizes * 4 ** (int(cp.get("rb_level", 1)) - 1)
    if int(kids.sum()) != len(cp.polygons):
        return None
    return np.repeat(faces[owner], kids)


def codes_of(orig, state=copies.OFF):
    """Per face of the import (int8), what the versions take: 1 Plain and Off (the logo faces, logo_faces), 2 Off only
    (the studs that can go and the letters on a cut surface that go with them) - the faces a version of state s lacks
    are those with 0 < code <= s (_lost). As removal, but a logo face is 1 also on a stud that goes: Plain takes it
    too. Up to Plain the stud detector is never started."""
    logo = logo_faces(orig)
    if int(state) <= copies.PLAIN:
        return logo.astype(np.int8)
    return np.where(logo, 1, np.where(removal(orig) > 0, 2, 0)).astype(np.int8)


def child_mask(orig, cp, state, codes=None):
    """The faces of the copy `cp` to take out for the version of `state`, as a mask: the children of the import's faces
    whose code (codes_of) lies above the state of `cp` and up to `state`. None when a bevelled copy does not say it
    (bevelled by an older version: no LOGO_COUNT for Plain, no STUD_COUNT for Off). codes: codes_of, where the caller
    has them (a mask of the logo faces counts as codes 1)."""
    state, have = int(state), copies.stud_state(cp)
    if not bevel.is_bevelled(cp):
        c = codes_of(orig, state) if codes is None else np.asarray(codes).astype(np.int8)
        return _blocks(orig, cp, (c > have) & (c <= state))
    if any(k not in cp for k in copies.count_keys(have, state)):
        return None
    if LOGO_ATTR in cp.attributes:
        v = meshparts.attribute_values(cp, LOGO_ATTR)[:, 0]
        return (v > have) & (v <= state)
    return np.zeros(len(cp.polygons), bool)


def mark_children(orig, cp):
    """Mark the children of the logo and stud faces on a copy that is about to be bevelled (codes_of: 1 Plain and
    Off take it, 2 Off only), with both counts: the bevel changes the layout the faces are told by. Only with Edges:
    Bevel - the stud detector runs here for every part, so that Off never waits for the next Apply."""
    if LOGO_ATTR in orig.attributes or LOGO_ATTR in cp.attributes:
        return                          # a batch of a large mesh: the whole mesh's answer came with it (batches.py)
    vals = _blocks(orig, cp, codes_of(orig, copies.OFF))
    if vals is None:
        return
    count_marks(cp, vals)
    if vals.any():
        cp.attributes.new(LOGO_ATTR, 'INT', 'FACE').data.foreach_set("value", vals.astype(np.intc))


def count_marks(cp, vals):
    """LOGO_COUNT and STUD_COUNT of a copy from the codes of its faces."""
    cp[copies.LOGO_COUNT] = int(np.count_nonzero(vals == 1))
    cp[copies.STUD_COUNT] = int(np.count_nonzero(vals == 2))


# ---------------------------------------------------------------------------------- the versions without logos or studs
def _reason(orig, state, known=False):
    """Why a copy gets no version of `state` though it was asked: "cut" (Plain: no surface under the letters), "kept"
    (Off: the part has studs, none can go - logo_steps counts them as hollow or open), else "none" (nothing to take: no
    logo, for Off no stud either). known: logo_faces was just asked (no second look)."""
    if state == copies.OFF and studs.stud_islands(orig)[0]:
        return "kept"
    return "cut" if state == copies.PLAIN and (_FACTS[orig.name].cut if known else surface_cut(orig)) else "none"


def _lost(codes, state):
    """The faces of the import a version of `state` lacks, from codes_of."""
    return (codes > 0) & (codes <= state)


def _finish(orig, src, mask, state, cut, codes):
    """Marks and notes of the new version `cut` of state `state`, cut from the copy `src` (the copy with logos or a
    lower version). codes: codes_of (None for a bevelled source, where they are not read)."""
    cut[copies.NOLOGO] = state
    cut.use_fake_user = True                        # the render version has no user (as copies.bake_copy)
    if LOGO_ATTR in cut.attributes and (state >= copies.OFF
                                        or not (meshparts.attribute_values(cut, LOGO_ATTR)[:, 0] > state).any()):
        cut.attributes.remove(cut.attributes[LOGO_ATTR])    # a Plain version keeps the marks Off still needs
    if not bevel.is_bevelled(src):                  # what Check needs (a bevelled copy carries its verdicts)
        cut[checks.NOLOGO_FACES] = _runs(_lost(codes, state))   # every face of the import it lost
        flat, tv = list(src.get("rb_tv", [])), []   # the T points: (point of the copy, face of the import)
        kept = np.zeros(len(src.vertices) if flat else 0, bool)
        if flat:
            kept[meshparts.corner_verts(src)[np.repeat(~mask, meshparts.face_sizes(src))]] = True
        verts = np.flatnonzero(kept)
        for v, host in zip(flat[0::2], flat[1::2], strict=True):
            j = int(np.searchsorted(verts, v))
            if j < len(verts) and verts[j] == v:
                tv += [j, host]
        cut["rb_tv"] = tv
    if copies._COPY_INDEX[0] is not None:
        copies._COPY_INDEX[0].setdefault(orig.name, []).append(cut)


def asked(obs):
    """The cut states (1 Plain, 2 Off) the objects `obs` carry."""
    return {copies.stud_state(o) for o in obs} - {copies.LOGO}


def _states(states):
    """The cut states of a job, sorted (Logo left out)."""
    return sorted({int(s) for s in states} - {copies.LOGO})


def cut_of(orig, made, states):
    """{(level, state): version} of freshly baked copies {level: mesh}, for the viewport and the render level and the
    cut states `states`, all cut from the copies with logos."""
    work, states, codes = [], _states(states), None
    for st in states:
        for lv in sorted({config.VIEW_LEVEL, config.RENDER_LEVEL} - {0}):
            if lv in made:
                if codes is None and not bevel.is_bevelled(made[lv]):
                    codes = codes_of(orig, states[-1])      # the import is looked at once for all of them
                mask = child_mask(orig, made[lv], st, None if bevel.is_bevelled(made[lv]) else codes)
                if mask is not None and mask.any():
                    work.append(((lv, st), made[lv], mask, st))
    cuts = cutting.without_faces([(full, mask, f"{full.name}~{st}") for _k, full, mask, st in work])
    for (_k, full, mask, st), cut in zip(work, cuts, strict=True):
        _finish(orig, full, mask, st, cut, codes)
    return {k: cut for (k, *_rest), cut in zip(work, cuts, strict=True)}


def make_versions(jobs):
    """The missing versions of the viewport and the render copies of jobs [(original, states)], cut together
    (cutting.py), each from the nearest lower version of its level in the file: Off from Plain bakes nothing. Returns
    {original: why one of its copies has none: "none", "cut" or "later"} - an original not in it has them. A copy with
    logos that left the file is brought back before (_bring_back, Apply)."""
    out, work = {}, []
    for orig, states in jobs:
        states = _states(states)
        codes = None                        # the import is looked at once for all its copies (codes_of)
        for name in sorted({orig.get("rb_view", ""), orig.get("rb_render", "")} - {""}):
            for st in states:
                if copies.version_named(name, st) is not None:
                    continue
                src = next((m for t in range(st - 1, -1, -1) if (m := copies.version_named(name, t)) is not None),
                           None)
                if src is None:
                    continue
                plain = not bevel.is_bevelled(src)
                if plain and codes is None:
                    codes = codes_of(orig, states[-1])
                mask = child_mask(orig, src, st, codes if plain else None)
                if mask is None:
                    out[orig] = "later"
                elif mask.any():
                    work.append((orig, src, mask, st, name + copies.TAILS[st], codes if plain else None))
                else:
                    out[orig] = _reason(orig, st, codes is not None)
    cuts = cutting.without_faces([(src, mask, name) for _o, src, mask, _st, name, _c in work])
    for (orig, src, mask, st, _name, codes), cut in zip(work, cuts, strict=True):
        _finish(orig, src, mask, st, cut, codes)
    return out


def studs_kept(orig):
    """(hollow, open): the studs of the import that stay under Off - built-in ones with a ring for a cap, and those with
    no closed surface under them (studs.py, sheet B)."""
    go, hollow = studs.stud_islands(orig)[1], studs.stud_hollow(orig)
    ring = sum(1 for g, h in zip(go, hollow, strict=True) if not g and h)
    return ring, sum(1 for g in go if not g) - ring


def _runs(faces):
    """A mask of the import's faces as runs (first, count, ...): what checks.NOLOGO_FACES holds."""
    edge = np.flatnonzero(np.diff(np.concatenate(([0], faces.view(np.int8), [0]))))
    return np.column_stack([edge[0::2], edge[1::2] - edge[0::2]]).ravel().tolist()


# -------------------------------------------------------------------------------------- the import without logos
def needs_level0(orig, obs):
    """The states whose import without logos or studs (copies.level0) the part needs: the viewport shows the import
    itself - the part is not converted, or viewport level 0 - and objects of `obs` ask for those states. A linked
    import gets its stand-in first (linked.py)."""
    if orig.library is not None or orig.get("rb_view"):
        return set()
    return asked(obs)


def make_level0(jobs):
    """The imports without their logo faces (Plain) or without studs and logos (Off) of jobs [(original, states)] that
    are missing or come from an import edited since (rb_src), cut together (cutting.py) from the import. The import is
    only read; what showed an old mesh shows the new one. Returns {original: why it has none: "none" or "cut"}."""
    out, work, emptied = {}, [], set()
    for orig, states in jobs:
        states = _states(states)
        if not states:
            continue
        codes = codes_of(orig, states[-1])
        src = _FACTS[orig.name].src                     # the fingerprint codes_of just took
        for st in states:
            faces = _lost(codes, st)
            old = copies.level0(orig, st)
            if not faces.any():
                out[orig] = _reason(orig, st, True)
                if old is not None:                     # the edit took the logos away
                    old.user_remap(orig)
                    bpy.data.meshes.remove(old)
                    emptied.add(orig)
            elif old is None or old.get("rb_src") != src:
                work.append((orig, st, faces, src, old))
    cuts = cutting.without_faces([(orig, faces, f"{orig.name}~L0~{st}") for orig, st, faces, _src, _old in work])
    for (orig, st, faces, src, old), cut in zip(work, cuts, strict=True):
        for key in [k for k in cut.keys() if k.startswith("rb_")]:
            del cut[key]                                # the import's own: rb_view, rb_render, the cache's holds
        cut["rb_original"], cut["rb_level"], cut[copies.NOLOGO], cut["rb_src"] = orig.name, 0, st, src
        cut[checks.NOLOGO_FACES] = _runs(faces)
        cut.use_fake_user = True
        copies.strip_copy(cut)
        if old is not None:
            old.user_remap(cut)
            bpy.data.meshes.remove(old)
        cut.name = copies.copy_name(orig.name, 0, st)
    for orig, _st in jobs:
        if copies.level0s(orig):
            orig.use_fake_user = True       # its objects all show a mesh without logos: unused, the import would
        elif orig in emptied and not (orig.get("rb_view") or orig.get("rb_render")):   # not be saved (as Apply
            orig.use_fake_user = False      # keeps a converted import, welding.finish)
    return out


def sync_level0(groups):
    """Before the objects of (original, its objects) are pointed at their meshes - Apply, a level change, an edited
    import: the imports without logos or studs they need are made, or made again. Those nobody needs any more go with
    release_versions / release_level0, once the objects have left them."""
    return make_level0([(orig, st) for orig, obs in groups if (st := needs_level0(orig, obs))])


def users_by_original():
    """{import: the objects that show it or a mesh of it}, one pass over the objects."""
    users = {}
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.data is not None:
            users.setdefault(copies.original_of(o.data), []).append(o)
    return users


def users_of(orig):
    """The objects that show the import `orig` or a mesh of it."""
    return [o for o in bpy.data.objects
            if o.type == 'MESH' and o.data is not None and copies.original_of(o.data) == orig]


def settle_level0(orig, obs):
    """After the objects `obs` of `orig` were pointed at their meshes: the import without logos goes when nothing
    shows it and the part does not need it (every object of the part is asked, not only `obs`)."""
    if not copies.level0s(orig):
        return 0
    return release_level0([(orig, users_of(orig))])


def release_unused_level0():
    """release_level0 for every import without logos in the file (the end of Apply, the render scene)."""
    zs = [m for m in bpy.data.meshes if m.library is None and copies.is_level0(m)]
    if not zs:
        return 0
    users = users_by_original()
    return release_level0([(orig, users.get(orig, ())) for orig in {copies.original_of(z) for z in zs}])


def release_level0(groups):
    """Remove the imports without logos or studs of (original, its objects) that no object shows and no part needs."""
    gone, left = [], {}
    for orig, obs in groups:
        zs = copies.level0s(orig)
        if not zs:
            continue
        need = needs_level0(orig, obs)
        go = [z for z in zs if copies.real_users(z) == 0 and copies.stud_state(z) not in need]
        gone += go
        left[orig] = len(zs) - len(go)
    for orig, n in left.items():
        if not n and not (orig.get("rb_view") or orig.get("rb_render")):
            orig.use_fake_user = False      # make_level0 kept it; a converted import keeps Apply's
    if gone:
        bpy.data.batch_remove(gone)
    return len(gone)


# --------------------------------------------------------------------------------------------- collections and objects
def collection_states():
    """{collection: its stud state} of the collections whose parts show less than Logo: the higher of its own state
    and the lowest of its parents' - as Blender hides what lies in a hidden collection (two states: off when switched
    off itself or all its parents are)."""
    own = {c: copies.stud_state(c) for c in bpy.data.collections if c.get(copies.NOLOGO)}
    if not own:
        return {}
    parents = {}
    for c in list(bpy.data.collections) + [sc.collection for sc in bpy.data.scenes]:
        for ch in c.children:
            parents.setdefault(ch, []).append(c)
    memo = {}

    def state_of(c):
        if c not in memo:
            memo[c] = copies.LOGO                   # a circle counts as Logo
            up = min((state_of(p) for p in parents[c]), default=copies.LOGO) if c in parents else copies.LOGO
            memo[c] = max(own.get(c, copies.LOGO), up)
        return memo[c]
    return {c: st for c in bpy.data.collections if (st := state_of(c))}


def sync_logo_state(obs):
    """Write the collections' states on the objects: an object shows the lowest state of its collections.
    Collections outside the scenes (Blender's RigidBodyWorld) count only for an object that lies in no other.
    Returns the objects whose state changed - an override object may have lost its mark and still show a version."""
    states = collection_states()
    inside, outside = {}, {}
    if states:                                      # one pass over the collections, not users_collection per object
        scenes = {c for sc in bpy.data.scenes for c in [sc.collection, *sc.collection.children_recursive]}
        for c in scenes | set(bpy.data.collections):
            where = inside if c in scenes else outside
            for o in c.objects:
                where.setdefault(o, []).append(c)
    changed = []
    for ob in obs:
        colls = inside.get(ob) or outside.get(ob)
        want = min(states.get(c, copies.LOGO) for c in colls) if colls else copies.LOGO
        marked = copies.stud_state(ob)
        if want != marked:
            if want:
                ob[copies.NOLOGO] = want
            else:
                del ob[copies.NOLOGO]
            changed.append(ob)
        elif want != copies.wants_state(ob):
            changed.append(ob)
    return changed


def marks_on_load():
    """A file was opened: the objects of library overrides lost their mark (copies.wants_state)."""
    if any(c.get(copies.NOLOGO) for c in bpy.data.collections):
        sync_logo_state([o for o in bpy.data.objects if o.type == 'MESH' and o.library is None and o.data is not None
                         and not copies.is_master(o)])


def release_versions(origs=None, users=None, keep_full=False):
    """Remove the versions no object asks for (a scene without the cache file: they would only cost memory). A version
    goes when no object of the part shows it - asks for its state, or for a higher one whose version is not there; the
    copy with logos also only when every object's version is there and not keep_full. `users`: {original: its
    objects}. Returns the number removed."""
    if origs is None:
        origs = {copies.original_of(m) for m in bpy.data.meshes
                 if m.get(copies.NOLOGO) and m.library is None and m.override_library is None}
    if not origs:
        return 0
    if users is None:
        users = users_by_original()
    gone = []
    for orig in origs:
        obs = users.get(orig, ())
        states = {copies.wants_state(o) for o in obs}
        for name in {orig.get("rb_view", ""), orig.get("rb_render", "")} - {""}:
            have = [copies.version_named(name, t) for t in range(len(copies.TAILS))]
            serves = {next((t for t in range(st, -1, -1) if have[t] is not None), None) for st in states}
            for t in (copies.PLAIN, copies.OFF):
                if have[t] is not None and t not in serves:
                    gone.append(have[t])
            if have[copies.LOGO] is not None and obs and copies.LOGO not in serves and not keep_full:
                gone.append(have[copies.LOGO])
    gone = [m for m in gone if m.library is None and m.override_library is None and copies.real_users(m) == 0]
    bpy.data.batch_remove(gone)
    return len(gone) + release_level0([(orig, users.get(orig, ())) for orig in origs])


def release_unused(cache_in_use):
    """The end of Apply: release_unused_level0(), and release_versions() when no cache file holds the versions (a
    scene without the cache file: they would only cost memory). Returns the number removed."""
    n = release_unused_level0()
    if not cache_in_use:
        n += release_versions()
    return n


# --------------------------------------------------------------------------------------------------------- the click
def _set_switch(coll, state):
    """The collection's stud state written (Logo: the key removed); on an override collection made overridable."""
    if state > copies.LOGO:
        coll[copies.NOLOGO] = state
        if coll.override_library is not None:       # else the switch is lost when the file is opened again
            try:
                coll.property_overridable_library_set(f'["{copies.NOLOGO}"]', True)
            except (TypeError, RuntimeError, AttributeError) as e:
                print(f"Studs: {coll.name} may forget its switch ({e})", flush=True)
    elif copies.NOLOGO in coll:
        del coll[copies.NOLOGO]


def _changed_groups(coll):
    """-> (groups, users, stay, obs): the objects whose state changed, by import; every object by import
    (users_by_original); the linked imports among the groups that got no stand-in; the collection's objects."""
    obs = [o for o in coll.all_objects if o.type == 'MESH' and o.data is not None and o.library is None
           and not copies.is_master(o) and o.name != workscene.WORK_NAME]
    inside = set(obs)                   # and what left a switched-off collection with its mark (a moved duplicate)
    changed = sync_logo_state(obs + [o for o in bpy.data.objects if o.get(copies.NOLOGO) and o not in inside
                                     and o.type == 'MESH' and o.data is not None and o.library is None])
    to_stand_in = {}                    # a linked import gets its stand-in the way Apply makes it (linked.py)
    for o in changed:
        if copies.stud_state(o) and o.data.library is not None:
            to_stand_in.setdefault(o.data, []).append(o)
    if to_stand_in:
        linked.stand_ins(to_stand_in)
    groups = {}
    for o in changed:
        groups.setdefault(copies.original_of(o.data), []).append(o)
    users = users_by_original()
    stay = [orig for orig in groups if orig.library is not None]     # a linked import without a stand-in
    return groups, users, stay, obs


def logo_steps(coll, state, keep_full=False):
    """Set the stud state of a collection - 0 Logo, 1 Plain, 2 Off: generator (fraction, text). Returns the report:
        state
        objects, parts      switched
        none                parts without a logo (Off: without a stud either)
        cut                 parts that keep their logos (surface_cut)
        kept                parts whose studs all stay (Off)
        open, hollow        studs that stay: no closed surface under them; hollow built-in ones (sheet B)
        shared_more, _less  objects another collection keeps as they are, with more / fewer of their studs
        later               parts bevelled by an older version
        pending             linked imports that got no stand-in
        linked, baked       copies from the cache file, copies made again
        short               parts skipped for memory
    Nothing is written to disk. Stopped in between, the collection and the objects say what is wanted and Apply makes
    the rest so."""
    state = min(max(int(state), copies.LOGO), copies.OFF)
    _set_switch(coll, state)
    yield 0.0, "collecting the parts"
    groups, users, stay, obs = _changed_groups(coll)
    todo = {orig: gobs for orig, gobs in groups.items() if orig.get("rb_view") or orig.get("rb_render")}
    shown = [copies.stud_state(o) for o in obs]
    rep = {"state": state, "objects": sum(len(g) for orig, g in groups.items() if orig not in stay),
           "parts": len(groups) - len(stay), "none": 0, "cut": 0, "kept": 0, "open": 0, "hollow": 0,
           "shared_more": sum(1 for st in shown if st < state), "shared_less": sum(1 for st in shown if st > state),
           "later": 0, "pending": len(stay), "linked": 0, "baked": 0, "short": []}
    began = copies._COPY_INDEX[0] is None
    if began:
        copies.copy_index_begin()
    try:
        yield from _bring_back({orig: users[orig] for orig in todo}, rep)
        parts = [(orig, gobs) for orig, gobs in groups.items() if orig not in stay]
        for i in range(0, len(parts), STEP):
            yield 0.7 + 0.25 * i / len(parts), f"studs {('with logo', 'plain', 'off')[state]} {i} / {len(parts)}"
            some = [(orig, gobs) for orig, gobs in parts[i:i + STEP] if asked(gobs)]
            why = sync_level0(some)
            why.update(make_versions([(orig, asked(gobs)) for orig, gobs in some if orig in todo]))
            for reason in why.values():
                rep[reason] += 1
            for orig, gobs in some:
                if copies.OFF in asked(gobs):
                    ring, open_ = studs_kept(orig)
                    rep["hollow"] += ring
                    rep["open"] += open_
            for orig, gobs in parts[i:i + STEP]:
                copies.point_links([o for o in gobs if not o.get("rb_off")], orig, "view")
        release_versions([orig for orig, _gobs in parts], users, keep_full)
        back_to_linked([orig for orig, _gobs in parts])
    finally:
        if began:
            copies.copy_index_end()
    return rep


# ------------------------------------------------------- library overrides: the switch through reopening (as colors.py)
STATES_PARKED = "rb_studs_parked"   # on every local scene: JSON {collection name: stud state} of the library-override
#                                     collections below Logo, written when the file is saved (park_states)


def _override_collections():
    return [c for c in bpy.data.collections if c.library is None and c.override_library is not None]


def parked_states():
    """{collection name: stud state}: the record of the first local scene that has one, {} without."""
    for sc in bpy.data.scenes:
        text = sc.get(STATES_PARKED) if sc.library is None else None
        if not isinstance(text, str):
            continue
        try:
            data = json.loads(text)
        except ValueError:
            continue
        if isinstance(data, dict):
            return {str(k): int(v) for k, v in data.items() if isinstance(v, (int, float))}
    return {}


def park_states():
    """The record written anew from the states of the library-override collections, on every local scene - an
    override collection loses its switch when the file is opened again (measured 17.12.2026, also with
    property_overridable_library_set); none below Logo: the key removed. Returns the number of collections in it."""
    record = {c.name: st for c in _override_collections() if (st := copies.stud_state(c))}
    text = json.dumps(record, sort_keys=True) if record else None
    for sc in bpy.data.scenes:
        if sc.library is not None:
            continue
        if text is not None:
            if sc.get(STATES_PARKED) != text:
                sc[STATES_PARKED] = text
        elif STATES_PARKED in sc:
            del sc[STATES_PARKED]
    return len(record)


def restore_states():
    """Every library-override collection without the switch gets the state of the record back (before the objects
    take theirs: marks_on_load, sync_logo_state). A collection set back to Logo is not in the record. Local
    collections without an override are never touched. Returns how many got a state."""
    record = parked_states()
    n = 0
    for c in _override_collections():
        st = min(max(record.get(c.name, copies.LOGO), copies.LOGO), copies.OFF)
        if st and copies.NOLOGO not in c:
            c[copies.NOLOGO] = st
            n += 1
    return n


def back_to_linked(origs):
    """Logos on: a stand-in the click made (not converted - no rb_view, no rb_render) whose import without logos is
    gone puts its objects back on the linked mesh and goes, as Remove does. Returns how many went."""
    gone = []
    for orig in origs:
        if copies.is_stand_in(orig) and not (orig.get("rb_view") or orig.get("rb_render")) \
                and not copies.level0s(orig):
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
    (original, objects): an object asks for Logo, or for a state with no version of it and no lower one in the file
    to be cut from. levels: instead of those rb_view / rb_render name."""
    need = {}
    for orig, obs in groups:
        wanted = ({copies.copy_name(orig.name, lv) for lv in levels if lv} if levels is not None
                  else {orig.get("rb_view", ""), orig.get("rb_render", "")} - {""})
        states = {copies.stud_state(o) for o in obs}
        names = [n for n in sorted(wanted) if bpy.data.meshes.get((n, None)) is None and any(
            all(copies.version_named(n, t) is None for t in range(st + 1)) for st in states)]
        if names:
            need[orig] = names
    return need


def link_parked(groups, levels):
    """Before Apply and a level change bake: copies with logos of these levels that lie in the cache file only
    (cache.link_parked_steps). Only parts shown without logos can have any: nothing is read without such a copy."""
    from . import cache
    groups = [(orig, obs) for orig, obs in groups if any(copies.is_nologo(m) for m in copies.all_copies(orig))]
    need = _gone(groups, levels)
    return cache.run_steps(cache.link_parked_steps([n for names in need.values() for n in names])) if need else {}
