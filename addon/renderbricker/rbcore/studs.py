"""Studs per collection, state Off: which faces of an import are a stud the importer placed, and which of them can go.

Run 327 (the whole part library, 4,666 meshes, 8,667 studs tagged at import): every stud of Nicolas' importer is an
island of its own, of one of two shapes - solid 96 faces / 384 corners, hollow 144 / 576 - and 5.11 x 1.82 x 5.11 mm
(the meshes stay in millimetres; Real Dimensions scales the objects). No other island of the library has a stud's
shape and extents. A stud can go when the part's own surface lies under it: 12 rays from inside the stud, 0.5 above
its base, straight down find the part without studs and logos closer than 0.65 (run 322, detect322.under).

Run 328 (step 2): studs built into the part - an open tube of quads (the wall, dia. 4.8, h. 1.82) closed on one rim
by a flat island (the cap), the letters on the cap. Over the library: 19,688 go (541 parts), 1,414 hollow and 213 over
an open surface stay (sheets A, B and C accepted by the maintainer 16./17.12.2026 - B: both stay, the switches
HOLLOW_STAYS and OPEN_STAYS). A built-in stud goes with its wall, its cap and the letters on the cap when its
cap is a full disc (three rays 0.4 off the axis hit it; a ring for a cap is a hollow stud, its inner tube would stand)
and 12 rays under its lower rim find the part's own surface within 0.65, as for the importer's studs.
The import is only read here."""
import math

import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import copies, meshparts

SHAPES = ((96, 384), (144, 576))                # (faces, corners) of the importer's two knobs (run 327)
HEIGHT, DIAMETER = 1.82, 5.11                   # mm, all 8,667 studs of run 327; diameter: twice the largest
#                                                 distance from the axis
EXTENT_TOL = 0.05                               # mm; run 327: no other island of the library comes this close
UNDER = [(r * math.cos(a), r * math.sin(a)) for r in (0, 1.2, 2.2) for a in (.3, 1.87, 3.44, 5.0)]
UNDER_HEIGHT, UNDER_REACH = 0.5, 0.65           # detect322.under: rays start 0.5 above the base, hit within 0.65
NUDGE = (6.1e-4, 3.7e-4)                        # mm: a ray exactly on a corner slips through (run 327, part 3622)
_STUDS = {}     # mesh name -> (source_hash, [faces of each stud], [can go], [(base, up)], [its letters or None],
#                                [hollow: a built-in stud with a ring for a cap])
_CALLS = [0]                                    # classify_stud() calls and built-in looks of this session (tests)
_LOOKS = [0]                                    # stud_islands() not answered from _STUDS (tests: Plain pays nothing)
_SEEN = {}                                      # shape key -> verdict


def classify_stud(pts, sizes):
    """True: an island with corner positions `pts` ((n, 3) mm) and corners per face `sizes` is a stud of the importer.
    Invariant to position, rotation and mirroring."""
    _CALLS[0] += 1
    if (len(sizes), int(np.sum(sizes))) not in SHAPES:
        return False
    c = pts - pts.mean(0)
    _w, v = np.linalg.eigh(c.T @ c)
    pr = c @ v                                  # column 0: along the shortest axis, the stud's height
    height = pr[:, 0].max() - pr[:, 0].min()
    diameter = 2 * np.sqrt(pr[:, 1] ** 2 + pr[:, 2] ** 2).max()     # does not turn with the stud as a 16-gon's width
    return bool(abs(height - HEIGHT) <= EXTENT_TOL and abs(diameter - DIAMETER) <= EXTENT_TOL)


def _frame(co, ev, le, ls, lt, faces):
    """The base centre and the up direction of a stud island: its open border is the base ring; up points from there to
    the island's middle."""
    loops = meshparts.face_loops(ls, lt, faces)
    cnt = np.bincount(le[loops])
    ring = np.unique(ev[np.flatnonzero(cnt == 1)].ravel())
    pts = co[np.unique(ev[le[loops]].ravel())].astype(np.float64)
    base = co[ring].astype(np.float64).mean(0) if len(ring) else pts.mean(0)
    c = pts - pts.mean(0)
    _w, v = np.linalg.eigh(c.T @ c)
    up = v[:, 0]                                # the shortest principal axis
    if np.dot(pts.mean(0) - base, up) < 0:
        up = -up
    return base, up


def stud_islands(orig):
    """([faces of each stud], [can go]) of the import `orig`, cached by name and source hash."""
    src = copies.source_hash(orig)
    hit = _STUDS.get(orig.name)
    if hit is not None and hit[0] == src:
        return hit[1], hit[2]
    _LOOKS[0] += 1
    co, ev, lv, le, ls, lt = meshparts.topology(orig)
    from .logos import _face_islands
    order, first, count = _face_islands(lt, le)
    studs = []
    for i in np.flatnonzero(np.isin(count, [s[0] for s in SHAPES])):
        faces = order[first[i]:first[i] + count[i]]
        loops = meshparts.face_loops(ls, lt, faces)
        p = co[lv[loops]].astype(np.float64)
        key = (np.round(p - p[0], 3) + 0.0).astype(np.float32).tobytes() + lt[faces].tobytes()
        if key not in _SEEN:
            _SEEN[key] = classify_stud(p, lt[faces])
        if _SEEN[key]:
            studs.append(np.sort(faces))
    frames = [_frame(co, ev, le, ls, lt, f) for f in studs]
    go = _can_go(orig, co, lt, studs, frames) if studs else []
    letters = [None] * len(studs)       # the importer's: the letters are found by the frame (logos.removal)
    hollow = [False] * len(studs)
    for faces, g, frame, on_cap, ring in _builtin(orig, co, lv, le, ls, lt, order, first, count, studs):
        studs.append(faces)
        go.append(g)
        frames.append(frame)
        letters.append(on_cap)
        hollow.append(ring)
    _STUDS[orig.name] = (src, studs, go, frames, letters, hollow)
    return studs, go


def stud_frames(orig):
    """[(base centre, up)] of the studs of stud_islands(orig), in the same order."""
    stud_islands(orig)
    return _STUDS[orig.name][3]


def stud_letters(orig):
    """Per stud of stud_islands(orig): the faces of the letters on a built-in stud's cap, None for the importer's
    (logos.removal finds those by the frame)."""
    stud_islands(orig)
    return _STUDS[orig.name][4]


def stud_hollow(orig):
    """Per stud of stud_islands(orig): a hollow stud built into the part - a ring for a cap (sheet B: it stays under
    Off); False for the importer's and the full ones."""
    stud_islands(orig)
    return _STUDS[orig.name][5]


# ------------------------------------------------------------------------------- studs built into the part (run 328)
B_DIA, B_HEIGHT, B_DIA_TOL, B_HEIGHT_TOL = 4.8, 1.82, 0.06, 0.05     # mm, run 327/328: walls of 16 quads
TUBE_SEG, TUBE_MAX = (8, 64), 12.0      # quads of a tube, the largest extent of one (run 328)
RADIAL_TOL, NORMAL_TOL, RIM_TOL = 0.03, 0.08, 0.05
CAP_FLAT, CAP_RIM, CAP_RADIUS, CAP_NORMAL = 0.02, 0.05, 0.05, 0.02
CAP_RAYS, CAP_OFF, CAP_FROM, CAP_HIT = (.3, 2.4, 4.5), 0.4, 0.5, 0.05     # three rays off the axis: not through the
#                                                                           centre point of a fan (30365)
LETTER_ABOVE, LETTER_RADIUS = 0.6, 0.05     # letters: centre 0 to 0.6 above the cap, inside the radius
HOLLOW_STAYS = True     # sheet B (maintainer 17.12.2026): a hollow stud - a ring for a cap - stays
OPEN_STAYS = True       # sheet B (maintainer 17.12.2026): a stud over an open surface stays
_CELL = 4.0             # grid of the island centres where a tube looks for its cap


def _tube(f, co, lt, ls, lv, le, fn):
    """(diameter, height, axis, centre, low, high) of an island that is an open tube - quads whose normals lie across
    one axis, every point at one radius from it, two open rims - else None (run 328, builtin328.tube)."""
    if not (TUBE_SEG[0] <= len(f) <= TUBE_SEG[1]) or np.any(lt[f] != 4):
        return None
    loops = (ls[f][:, None] + np.arange(4)).ravel()
    p = co[np.unique(lv[loops])]
    if np.linalg.norm(p.max(0) - p.min(0)) > TUBE_MAX:
        return None
    c = p.mean(0)
    w, v = np.linalg.eigh((p - c).T @ (p - c))
    ax = v[:, 0 if abs(w[1] - w[2]) < abs(w[0] - w[1]) else 2]     # lower than wide: the smallest, else the largest
    if np.abs(fn[f] @ ax).max() > NORMAL_TOL:
        return None
    h = (p - c) @ ax
    rad = np.linalg.norm((p - c) - np.outer(h, ax), axis=1)
    if rad.max() - rad.min() > RADIAL_TOL * 2:
        return None
    _e, cnt = np.unique(le[loops], return_counts=True)
    if (cnt == 1).sum() != 2 * len(f):                  # two open rims, one edge of each per face
        return None
    lo, hi = h.min(), h.max()
    if not ((np.abs(h - lo) < RIM_TOL) | (np.abs(h - hi) < RIM_TOL)).all():
        return None
    return float(2 * rad.mean()), float(hi - lo), ax, c, float(lo), float(hi)


def _cap(t, cands, co, ls, lt, lv, fn):
    """The island of `cands` [(index, faces)] that closes one rim of tube t: (faces, 'hi' / 'lo'), else (None, None)
    - flat, across the axis, inside the radius, on a rim (builtin328.cap_of: the last that fits)."""
    dia, _h, ax, c, lo, hi = t
    best = (None, None)
    for _j, f in sorted(cands, key=lambda x: x[0]):
        p = co[np.unique(lv[np.concatenate([np.arange(ls[x], ls[x] + lt[x]) for x in f])])]
        h = (p - c) @ ax
        if h.max() - h.min() > CAP_FLAT:
            continue
        if np.linalg.norm((p - c) - np.outer(h, ax), axis=1).max() > dia / 2 + CAP_RADIUS:
            continue
        if np.abs(np.abs(fn[f] @ ax) - 1).max() > CAP_NORMAL:
            continue
        for rim, at in (("hi", hi), ("lo", lo)):
            if abs(h.mean() - at) < CAP_RIM:
                best = (f, rim)
    return best


def _across(up):
    a = np.cross(up, [1.0, 0, 0] if abs(up[0]) < .9 else [0, 1.0, 0])
    a /= np.linalg.norm(a)
    return a, np.cross(up, a)


def _builtin(orig, co, lv, le, ls, lt, order, first, count, knobs):
    """[(faces of wall and cap, can go, (base, up), letters on the cap, hollow)] of the studs built into the import:
    tubes of the stud's diameter and height with a cap on one rim, not the importer's (run 328)."""
    cand = np.flatnonzero((count >= TUBE_SEG[0]) & (count <= TUBE_SEG[1]))
    if not len(cand):
        return []
    co = co.astype(np.float64)
    nf = len(lt)
    fn = np.empty(nf * 3, np.float64)
    orig.polygons.foreach_get("normal", fn)
    fn = fn.reshape(-1, 3)
    tubes = []
    for i in cand:
        t = _tube(order[first[i]:first[i] + count[i]], co, lt, ls, lv, le, fn)
        if t is not None and abs(t[0] - B_DIA) < B_DIA_TOL and abs(t[1] - B_HEIGHT) < B_HEIGHT_TOL:
            tubes.append((i, t))
    if not tubes:
        return []
    _CALLS[0] += 1                                      # the detector looked at this import (tests: Plain pays nothing)
    from . import logos
    logos.logo_faces(orig)
    letters = logos._LETTERS[orig.name][1]             # also letters on a cut surface: they go only with their stud
    knob = np.zeros(nf, bool)
    for f in knobs:
        knob[f] = True
    # the caps: small islands, found by the grid of their centres
    small = np.flatnonzero(count <= 64)
    mid = np.add.reduceat(co[lv].astype(np.float64), ls) / lt[:, None]
    centre = np.add.reduceat(mid[order], first) / count[:, None]
    grid = {}
    for j in small:
        grid.setdefault(tuple(np.floor(centre[j] / _CELL).astype(int)), []).append(j)
    fc = mid
    orig.calc_loop_triangles()
    nt = len(orig.loop_triangles)
    tri, tf = np.empty(nt * 3, np.int32), np.empty(nt, np.int32)
    orig.loop_triangles.foreach_get("vertices", tri)
    orig.loop_triangles.foreach_get("polygon_index", tf)
    tri = tri.reshape(-1, 3)
    by_face = np.argsort(tf, kind="stable")
    tstart = np.searchsorted(tf[by_face], np.arange(nf + 1))
    keep = ~(knob | letters)                            # the part's own surface (each stud's own faces skipped below)
    kept = np.flatnonzero(keep[tf])
    pts = co.tolist()
    bvh = BVHTree.FromPolygons(pts, tri[kept].tolist(), all_triangles=True) if len(kept) else None
    out = []
    for i, t in tubes:
        wall = order[first[i]:first[i] + count[i]]
        if knob[wall].any():
            continue
        dia, _h, ax, c, lo, hi = t
        near = set()
        for at in (c + ax * hi, c + ax * lo):
            k = np.floor(at / _CELL).astype(int)
            for d in np.ndindex(3, 3, 3):
                near.update(grid.get(tuple(k + np.array(d) - 1), ()))
        cap, rim = _cap(t, [(j, order[first[j]:first[j] + count[j]]) for j in near if j != i], co, ls, lt, lv, fn)
        if cap is None:
            continue                                    # no cap: no stud (a pin, a hole)
        up = ax if rim == "hi" else -ax
        top, base = (hi, lo) if rim == "hi" else (-lo, -hi)
        ct = tri[np.concatenate([by_face[tstart[x]:tstart[x + 1]] for x in cap])]
        cb = BVHTree.FromPolygons(pts, ct.tolist(), all_triangles=True)
        a, b = _across(up)
        start = c + up * (top + CAP_FROM)
        full = True
        for ang in CAP_RAYS:
            hit = cb.ray_cast(Vector(start + CAP_OFF * (a * math.cos(ang) + b * math.sin(ang))), Vector(-up))
            full &= hit[0] is not None and abs(hit[3] - CAP_FROM) < CAP_HIT
        d = fc - c
        hh = d @ up
        rr = np.linalg.norm(d - np.outer(hh, up), axis=1)
        on_cap = np.flatnonzero(letters & (hh > top - 0.01) & (hh < top + LETTER_ABOVE)
                                & (rr < dia / 2 + LETTER_RADIUS))
        own = np.zeros(nf, bool)
        own[wall] = own[cap] = True
        own[on_cap] = True
        hits = 0
        for x, y in UNDER:
            q = c + up * (base + UNDER_HEIGHT) + a * (x + NUDGE[0]) + b * (y + NUDGE[1])
            hits += _hits_own_surface(bvh, kept, tf, own, q, -up)
        go = (full or not HOLLOW_STAYS) and (hits == len(UNDER) or not OPEN_STAYS)
        out.append((np.sort(np.concatenate([wall, cap])), bool(go), (c + up * base, up), on_cap, not full))
    return out


def _hits_own_surface(bvh, kept, tf, own, q, down):
    """A ray from q straight down meets the part's surface - not the stud's own faces - closer than UNDER_REACH."""
    if bvh is None:
        return False
    q, way, gone = Vector(q), Vector(down), 0.0
    for _ in range(4):
        hit = bvh.ray_cast(q, way, UNDER_REACH - gone)
        if hit[0] is None:
            return False
        if not own[tf[kept[hit[2]]]]:
            return gone + hit[3] < UNDER_REACH
        gone += hit[3] + 1e-4
        q = hit[0] + way * 1e-4
    return False


def _can_go(orig, co, lt, studs, frames):
    """Per stud: the part without its studs lies under it (12 rays of 12)."""
    keep = np.ones(len(lt), bool)
    for f in studs:
        keep[f] = False
    orig.calc_loop_triangles()
    nt = len(orig.loop_triangles)
    tri, tf = np.empty(nt * 3, np.int32), np.empty(nt, np.int32)
    orig.loop_triangles.foreach_get("vertices", tri)
    orig.loop_triangles.foreach_get("polygon_index", tf)
    tri = tri.reshape(-1, 3)[keep[tf]]
    if not len(tri):
        return [False] * len(studs)
    bvh = BVHTree.FromPolygons(co.astype(np.float64).tolist(), tri.tolist(), all_triangles=True)
    out = []
    for base, up in frames:
        a = np.cross(up, [1.0, 0, 0] if abs(up[0]) < .9 else [0, 1.0, 0])
        a /= np.linalg.norm(a)
        b = np.cross(up, a)
        down = Vector(-up)
        n = 0
        for x, y in UNDER:
            hit = bvh.ray_cast(Vector(base + up * UNDER_HEIGHT + a * (x + NUDGE[0]) + b * (y + NUDGE[1])), down)
            n += hit[0] is not None and hit[3] < UNDER_REACH
        out.append(n == len(UNDER))
    return out


def stud_mask(orig):
    """The faces of the import that are a stud of the importer (whole islands), as a mask."""
    mask = np.zeros(len(orig.polygons), bool)
    for f in stud_islands(orig)[0]:
        mask[f] = True
    return mask
