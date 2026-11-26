"""Shrink compensation (UPDATES #51) - round shapes keep their size through the subdivision (rule W19).

The smooth surface of Catmull-Clark lies inside its cage wherever the cage is round: a 16-sided cylinder loses about
2.5 % of its radius at the corners of the cage. Where two pieces of a part only touch in the import (a handle lying on
a plate, 3839v2), the subdivision opened a gap between them (maintainer 2026-10-14: "Durch die Schrumpfung bei SubDiv
entstehen Lücken und Abstände." - "Im Grunde eine Skalierung über die Normalen, aber das darf nur runde Formen
betreffen, die shrinken. Ein Würfel ist ja nicht betroffen."). Measured before (run 286): render copies up to 0.10 to
0.16 mm inside the import.

What is round: a smooth region of the welded cage (faces joined by edges that are not fully creased) that is a whole
cylinder - every face normal square to one axis, the points all round it (no gap of more than SHRINK_GAP degrees) and
at one distance from it (within SHRINK_TRUE of the radius). Bars, studs, tubes, axles, the walls of holes. Not round:
a rounding along an edge, the ends of a flat part (maintainer, after the first build: "Da darf auch nicht in jede
Richtung gegenkorrigiert werden. Z.B. flaches Teil mit zwei Rundungen rechts und links. Das wird dann auch leicht
dicker in der Höhe. Das darf nicht passieren."), a collar round a hole, a bent bar. The first build corrected every
point along its normal: flat parts with rounded edges grew in height, collars came out wavy, and the custom normals
of the moved points tipped with their faces (knotted shading, the maintainer's screenshots of 2026-10-14).

How: every point of a cylinder moves away from its axis - square to it, never along it - until the point of the
smooth surface that belongs to it (Blender's subdivision keeps the cage's point numbers for them: subdiv_foreach.cc,
vertices_corner_offset = 0) lies at the import point's distance from the axis again; damped rounds, the best kept,
no point further than SHRINK_GROW times its own shrink. Only shrink is corrected, never the other way. The cage's
custom normals are set again afterwards as they were (they are stored relative to the faces).
"""
import itertools
import math

import numpy as np

from . import cagegeom, contacts, meshparts, workscene

SHRINK_ROUNDS = 6           # subdivide, measure, correct - at most; a round that leaves more than the one before ends it
SHRINK_STEP = 0.7           # share of the measured shrink corrected per round (the full step overshot on 3839v2)
SHRINK_GROW = 1.5           # a point moves at most this many times its own measured shrink (a uniform cylinder: 1)
SHRINK_MIN = 1e-5           # mm: a point that lies this close to its place is left
SHRINK_MAX = 0.3            # mm: no point moves further from where it was
SHRINK_SQUARE = 0.1         # a cylinder: every face normal within this cosine of square to the axis
SHRINK_GAP = 45.0           # ... its points all round the axis, no gap wider than this (degrees)
SHRINK_TRUE = 0.03          # ... and at one distance from it, within this share of the radius
SHRINK_FREE = "_shrink_free"        # report key: points of the cage that are left free (W17)
SHRINK_APART = "_shrink_apart"      # report key: points of the cage that stay apart (welding, stage 9; W24a)


def _regions(wm, lv=None, lt=None):
    """The smooth regions of `wm`: faces joined by edges that are not fully creased. Returns a list of face index
    arrays. (A6, run 306 perf_build: from the corner arrays - the edge keys in the order the faces' edge_keys gave
    them, the same unions in the same order, so the same roots and the same order of the regions.)"""
    nf = len(wm.polygons)
    if not nf:
        return []
    parent = list(range(nf))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    ce = wm.attributes.get("crease_edge")
    crease = np.zeros(len(wm.edges), np.float32)
    if ce is not None:
        ce.data.foreach_get("value", crease)
    nv = len(wm.vertices)
    if lv is None:
        lv = meshparts.corner_verts(wm)
        lt = meshparts.fget(wm.polygons, "loop_total", nf, np.int64)
    ls = np.cumsum(lt) - lt
    nxt = np.arange(len(lv)) + 1
    nxt[ls + lt - 1] = ls
    a, b = lv, lv[nxt]
    key = np.minimum(a, b) * nv + np.maximum(a, b)      # MeshPolygon.edge_keys: corner i to corner i + 1, sorted
    face = np.repeat(np.arange(nf), lt)
    ev = meshparts.edge_verts(wm)
    ekey = ev.min(axis=1) * nv + ev.max(axis=1)
    eorder = np.argsort(ekey, kind="stable")             # {e.key: e.index}: the last edge of a key wins
    es = ekey[eorder]
    last = np.r_[es[1:] != es[:-1], True]
    ukey, uidx = es[last], eorder[last]
    order = np.argsort(key, kind="stable")               # the faces of a key in the order they gave it
    ks = key[order]
    start = np.nonzero(np.r_[True, ks[1:] != ks[:-1]])[0]
    count = np.diff(np.r_[start, len(ks)])
    two = start[count == 2]                              # keys of two faces, in the order of their first corner
    two = two[np.argsort(order[two], kind="stable")]
    f0, f1 = face[order[two]], face[order[two + 1]]
    soft = crease[uidx[np.searchsorted(ukey, ks[two])]] < 0.99
    for fa, fb in zip(f0[soft].tolist(), f1[soft].tolist(), strict=True):
        ra, rb = find(fa), find(fb)
        if ra != rb:
            parent[ra] = rb
    roots = np.array([find(i) for i in range(nf)], np.int64)
    by = np.argsort(roots, kind="stable")                # per root its faces ascending, the roots ascending
    cut = np.nonzero(np.diff(roots[by]))[0] + 1
    return np.split(by, cut) if nf else []


def _cylinder(wm, faces, co, fn_all=None, area_all=None, pts=None):
    """(point on the axis, axis) of the region `faces` if it is a whole cylinder, else None. (A6: the face normals
    and areas of all faces and the region's points can be given as arrays - the same values.)"""
    if len(faces) < 4:
        return None
    fn = fn_all[faces] if fn_all is not None else np.array([wm.polygons[i].normal[:] for i in faces])
    area = area_all[faces] if area_all is not None else np.array([wm.polygons[i].area for i in faces])
    if area.sum() <= 0:
        return None
    _w, vec = np.linalg.eigh((fn * area[:, None]).T @ fn)
    axis = vec[:, 0]
    if np.abs(fn @ axis).max() > SHRINK_SQUARE:
        return None
    pts = co[pts if pts is not None else np.unique([v for i in faces for v in wm.polygons[i].vertices])]
    u = np.cross(axis, [1.0, 0.0, 0.0] if abs(axis[0]) < 0.9 else [0.0, 1.0, 0.0])
    u /= np.linalg.norm(u)
    w = np.cross(axis, u)
    x, y = pts @ u, pts @ w
    sol = np.linalg.lstsq(np.c_[x, y, np.ones(len(x))], -(x * x + y * y), rcond=None)[0]
    cx, cy = -sol[0] / 2, -sol[1] / 2
    r2 = cx * cx + cy * cy - sol[2]
    if r2 <= 0:
        return None
    r = math.sqrt(r2)
    if np.abs(np.hypot(x - cx, y - cy) - r).max() > SHRINK_TRUE * r:
        return None
    ang = np.sort(np.degrees(np.arctan2(y - cy, x - cx)))
    if np.diff(np.r_[ang, ang[0] + 360.0]).max() > SHRINK_GAP:
        return None
    return u * cx + w * cy, axis


def _limit_points(work, n):
    """The points of the smooth surface that belong to the first `n` points of the cage of `work` (level 1 of its
    Subdivision modifier, limit surface on)."""
    mod = work.modifiers.get("Subdivision")
    keep = mod.levels
    mod.levels = 1
    try:
        dg = workscene.depsgraph_of(work)
        dg.update()
        ev = work.evaluated_get(dg)
        me = ev.to_mesh()
        try:
            co = meshparts.positions(me)
        finally:
            ev.to_mesh_clear()
    finally:
        mod.levels = keep
    return co[:n]


def _cylinders(wm, target):
    """The whole cylinders of the cage `wm` at the places `target`: per point the point on its axis and the axis
    (the first cylinder that holds it), whether it is on one, and how many there are."""
    n = len(wm.vertices)
    centre, axis = np.zeros((n, 3)), np.zeros((n, 3))
    on = np.zeros(n, bool)
    found = 0
    nf = len(wm.polygons)
    lv = meshparts.corner_verts(wm)                     # A6: the faces' points, normals and areas as arrays
    lt = meshparts.fget(wm.polygons, "loop_total", nf, np.int64)
    fn_all = meshparts.fget(wm.polygons, "normal", nf * 3).reshape(-1, 3)
    area_all = meshparts.fget(wm.polygons, "area", nf)
    regs = _regions(wm, lv, lt)
    freg = np.zeros(nf, np.int64)                       # the region of every face, the corners by region
    if regs:
        freg[np.concatenate(regs)] = np.repeat(np.arange(len(regs)), [len(f) for f in regs])
    creg = np.repeat(freg, lt)
    corder = np.argsort(creg, kind="stable")
    cut = np.searchsorted(creg[corder], np.arange(len(regs) + 1))
    for r, faces in enumerate(regs):
        if len(faces) < 4:                              # (_cylinder's first test, before the points are asked)
            continue
        fpts = np.unique(lv[corder[cut[r]:cut[r + 1]]])
        cyl = _cylinder(wm, faces, target, fn_all, area_all, fpts)
        if cyl is None:
            continue
        found += 1
        pts = fpts[~on[fpts]]
        centre[pts], axis[pts], on[pts] = cyl[0], cyl[1], True
    return centre, axis, on, found


def compensate_shrink(work, wm, free=(), known=None):
    """Widen the whole cylinders of the cage `wm` (on the object `work` with its Subdivision modifier) square to
    their axes until the smooth surface has the import's distance from the axis again. `free`: indices of points
    left as they are; `known` (a dict, B2): what this same cage gave before - its cylinders are read from it if there
    and kept in it if not. Returns (points moved, largest move in mm, largest shrink left on them in mm, cylinders);
    keeps the old places for undo_shrink."""
    n = len(wm.vertices)
    if not n or not len(wm.polygons) or work.modifiers.get("Subdivision") is None:
        return 0, 0.0, 0.0, 0
    target = meshparts.positions(wm)
    if known is not None and "cylinders" in known:      # B2: the same cage to the bit - the same cylinders
        centre, axis, on, found = known["cylinders"]
        on = on.copy()
    else:
        centre, axis, on, found = _cylinders(wm, target)
        if known is not None:
            known["cylinders"] = (centre, axis, on.copy(), found)
    on[list(free)] = False
    if not on.any():
        return 0, 0.0, 0.0, found
    radial = target - centre
    radial -= axis * (radial * axis).sum(axis=1)[:, None]
    radial /= np.maximum(np.linalg.norm(radial, axis=1), 1e-12)[:, None]
    normals = np.zeros(len(wm.loops) * 3, np.float32)
    wm.corner_normals.foreach_get("vector", normals)
    # every island of the cage goes its own rounds (UPDATES #54): its shrink left is its own mean, its best round is
    # kept and it stops on its own - the rounds of one stud do not depend on the other studs of a baseplate, so a
    # large mesh can be converted in batches of islands with the same result
    _ids, isl = np.unique(meshparts.point_islands(wm), return_inverse=True)
    k = len(_ids)
    co, best, best_left, reach = target.copy(), target.copy(), np.full(k, np.inf), None
    best_out = np.zeros(n)                              # A6: the shrink left measured in each island's best round
    active = np.ones(k, bool)
    for round_ in range(SHRINK_ROUNDS + 1):
        out = ((target - _limit_points(work, n)) * radial).sum(axis=1)     # > 0: the surface lies nearer the axis
        if reach is None:                           # who takes part, and how far: decided on the first measure
            on &= out > SHRINK_MIN
            reach = np.minimum(SHRINK_GROW * np.maximum(out, 0.0), SHRINK_MAX)
            active &= np.bincount(isl[on], minlength=k) > 0
        out = np.where(on, np.maximum(out, 0.0), 0.0)       # only shrink is corrected
        count = np.bincount(isl[on], minlength=k)
        left = np.bincount(isl[on], weights=out[on], minlength=k) / np.maximum(count, 1)
        better = active & (left < best_left)
        take = better[isl]
        best[take], best_left[better] = co[take], left[better]
        best_out[take] = out[take]
        if round_:
            active &= better                        # a round that leaves more than the one before ends the island
        active &= ~((round_ == SHRINK_ROUNDS) | (left < SHRINK_MIN))
        if not active.any():
            break
        step = active[isl]
        co[step] = co[step] + radial[step] * (SHRINK_STEP * out[step])[:, None]
        far = ((co - target) * radial).sum(axis=1)
        over = step & (far > reach)
        co[over] = target[over] + radial[over] * reach[over, None]
        wm.vertices.foreach_set("co", co.astype(np.float32).ravel())
        wm.update()
    co = best
    wm.vertices.foreach_set("co", co.astype(np.float32).ravel())
    wm.update()
    wm.normals_split_custom_set(normals.reshape(-1, 3))       # the normals as they were, on the new places
    moved = np.linalg.norm(co - target, axis=1)
    if not (moved > SHRINK_MIN).any():
        return 0, 0.0, 0.0, found
    # the shrink left on the final cage: each island stands as in its best round, and an island's smooth surface
    # depends on its own points only - the measure of that round (A6: one subdivision less)
    rest = best_out[on]
    WAS[wm.name] = (target, normals)
    return (int((moved > SHRINK_MIN).sum()), round(float(moved.max()), 5),
            round(float(rest.max()) if len(rest) else 0.0, 5), found)


def undo_shrink(work, wm, faces=None):
    """Put the points of `wm` back where they were before compensate_shrink - all, or (UPDATES #54) those of the
    islands of `faces`. Returns the number of points moved back."""
    was = WAS.get(wm.name)
    if was is None or len(was[0]) != len(wm.vertices):
        return 0
    co = meshparts.positions(wm)
    pick = np.ones(len(co), bool)
    if faces is not None:
        lab = meshparts.point_islands(wm)
        lv = meshparts.corner_verts(wm)
        ls = meshparts.fget(wm.polygons, "loop_start", len(wm.polygons), np.int64)
        pick = np.isin(lab, lab[lv[ls[np.asarray(sorted(faces), np.int64)]]])
    back = pick & (np.abs(co - was[0]).max(axis=1) > 0)
    if faces is None or back.all() or pick.all():
        WAS.pop(wm.name, None)
    co[pick] = was[0][pick]
    wm.vertices.foreach_set("co", co.astype(np.float32).ravel())
    wm.update()
    wm.normals_split_custom_set(was[1].reshape(-1, 3))
    workscene.depsgraph_of(work).update()
    return int(back.sum())


WAS = {}                    # cage name -> (the places, the corner normals) before the compensation (undo_shrink)

COARSE = 0.17               # a point whose residual is larger than this x its shortest edge is a coarse corner, no rounding
CHAIN_LAM = 1e-6            # the damping of a chain run that has coarse corners (their moves are then free)
OVER_END = 0.0025           # mm: W22b - a chain point lifts the limit curve over a straight piece by no more than this
STRAIGHT_DEG = cagegeom.FLAT_DEG    # W22b: the import's hard edges run straight on through a point within this
_T = np.array([0.25, 0.5, 0.75])    # W22b: the level-2 places on a chain edge
_N2 = (-3 * _T ** 3 + 3 * _T ** 2 + 3 * _T + 1) / 6     # the B-spline weights there of the moving point ...
_N3 = _T ** 3 / 6                                       # ... and of its other neighbour


def _half_creased(T):
    """W22a: the points with an edge of two faces creased 0 < crease < HARD, or such a point crease (W3 / W16 and the
    fold repair leave them). OpenSubdiv treats the edge as sharp for the first levels - the point is a corner there,
    its limit is not the limit of a point with two hard edges (W22's model is 0.11 to 0.57 mm off on them, 6e-6 mm
    on the others)."""
    semi = np.zeros(T["n"], bool)
    e = (T["cr"] > 1e-6) & (T["cr"] < cagegeom.HARD) & (T["efaces"] == 2)
    semi[T["ev"][e].ravel()] = True
    return semi | ((T["vcr"] > 1e-6) & (T["vcr"] < cagegeom.HARD))


def _guard(T, C, idx, dc):
    """W22b, the guard (design w22_guard, variant GD). Per moving chain point i (its move dc, after the reach cut) and
    each of its chain edges (i, j), k its other chain neighbour: the edge is a STRAIGHT PIECE when the import's hard
    edges run straight on through j within STRAIGHT_DEG ((a): at a point with two hard edges its other neighbour h, at a
    junction or corner any hard edge there), or when it is more than ROUNDING_RATIO x as long as the chain edges that
    follow it at both ends ((b): (i, k), and (j, h) where j has two hard edges). Then i's move across the line (j, i),
    away from k, is at most
        cap = min over t in (1/4, 1/2, 3/4) of (OVER_END + N3(t) s) / N2(t),   s = the distance of q[k] from the line
    - what i's move lifts the limit curve between j and i over the import's line stays within OVER_END at the level-2
    places. Import places only (no neighbour's move, no order: batches give the same). A larger move is scaled down as
    a whole, by the smaller factor of its two edges. Returns which of idx were clamped; dc is changed in place."""
    q = np.asarray(T["co"], np.float64)
    nb = C["nb"]
    cos_s = math.cos(math.radians(STRAIGHT_DEG))
    two = (nb[:, 0] >= 0) & (nb[:, 1] >= 0)
    mv = np.linalg.norm(dc, axis=1) > SHRINK_MIN
    scale = np.ones(len(idx))
    adj = None                      # the hard edges per point, built when a piece ends at a junction or corner
    i = idx
    for side in (0, 1):
        j = nb[i, side]
        k = nb[i, 1 - side]
        ok = mv & (j >= 0) & (k >= 0)
        tji = q[i] - q[j]
        L = np.linalg.norm(tji, axis=1)
        Lk = np.linalg.norm(q[k] - q[i], axis=1)
        ok &= (L > 1e-9) & (Lk > 1e-9)
        t = tji / np.maximum(L, 1e-12)[:, None]
        h = np.where(nb[j, 0] == i, nb[j, 1], nb[j, 0])            # j's other chain neighbour
        chain_j = two[j] & (h >= 0)
        tj = q[j] - q[np.maximum(h, 0)]
        Lh = np.linalg.norm(tj, axis=1)
        tj /= np.maximum(Lh, 1e-12)[:, None]
        straight = chain_j & ((tj * t).sum(axis=1) > cos_s)        # (a) at a point with two hard edges
        follow = np.where(chain_j & (Lh > 1e-9), np.maximum(Lk, Lh), Lk)
        straight |= L > cagegeom.ROUNDING_RATIO * follow           # (b), at both ends
        cand = np.nonzero(ok & ~chain_j & ~straight)[0]            # (a) at a junction or corner: any hard edge there
        if len(cand):
            if adj is None:
                adj = {}
                for a, b in T["ev"][C["hard"]].tolist():
                    adj.setdefault(a, []).append(b)
                    adj.setdefault(b, []).append(a)
            for c in cand.tolist():
                jj, ii = int(j[c]), int(i[c])
                for w in adj.get(jj, ()):
                    if w != ii:
                        v = q[jj] - q[w]
                        lv = np.linalg.norm(v)
                        if lv > 1e-9 and (v / lv) @ t[c] > cos_s:
                            straight[c] = True
                            break
        sel = np.nonzero(ok & straight)[0]
        if not len(sel):
            continue
        t_ = t[sel]
        nrm = q[i[sel]] - q[k[sel]]                                 # square to the line, away from k
        nrm -= t_ * (nrm * t_).sum(axis=1)[:, None]
        s_k = np.linalg.norm(nrm, axis=1)
        nrm /= np.maximum(s_k, 1e-12)[:, None]
        o_i = (dc[sel] * nrm).sum(axis=1)
        cap = ((OVER_END + _N3[None] * s_k[:, None]) / _N2[None]).min(axis=1)
        bad = (s_k > 1e-9) & (o_i > cap + 1e-9)
        np.minimum.at(scale, sel, np.where(bad, cap / np.maximum(o_i, 1e-12), 1.0))
    clamped = scale < 1.0
    dc[clamped] *= scale[clamped][:, None]
    return clamped


SOLVE_TOL = 1e-6            # W22: a run's solution holds when its normal equations are met to this share of their scale


def _holds(M, rhs, a):
    """`a` solves |M a - rhs|^2 -> min: finite, and the normal equations M^T (M a - rhs) = 0 hold within SOLVE_TOL of
    their scale (|M|^2 |a| + |M| |rhs|)."""
    if not np.isfinite(a).all():
        return False
    nm = np.linalg.norm(M)
    g = M.T @ (M @ a - rhs)
    return np.abs(g).max() <= SOLVE_TOL * (nm * nm * np.linalg.norm(a) + nm * np.linalg.norm(rhs)) + 1e-300


def _solve_run(M, rhs):
    """The least-squares solution of one chain run of fit_chains, checked. Returns (a, how): how "lstsq" - numpy's
    lstsq, the answer as it always was; "qr" - lstsq failed and the same problem was solved through QR; (None, None)
    - the run has no fit.
    Why (handover 22.11.2026, run fix_dlascl): Blender's numpy is built without OpenBLAS - its LAPACK is numpy's own
    lapack_lite (np.show_config: lapack "lapack"; 4.5.3, 5.2.3 and 5.3 alike) - and its dgelsd fails on some runs that
    are well posed: the frog 33320 (sets 10224-1, 10218-1, 10264-1), a closed chain of 16 points, 32 unknowns, singular
    values 0.33 to 1.0, raised "On entry to DLASCL parameter number 4 had an illegal value"; the same matrix scaled or
    with a 2-d right side gave NaN or 1e145 without a word. The system's numpy (OpenBLAS) solves it. So lstsq's answer
    is taken only when it is finite and holds (_holds); else QR (Householder, then the triangle R solved) - the unique
    solution when M has full column rank, as every run with a coarse corner has (its damping rows). A run whose R has
    a zero on its diagonal (rank-deficient) and whose lstsq failed has no fit here: the caller leaves it where it is."""
    try:
        a = np.linalg.lstsq(M, rhs, rcond=None)[0]
        if _holds(M, rhs, a):
            return a, "lstsq"
    except (ValueError, np.linalg.LinAlgError):     # lapack_lite's dgelsd: DLASCL, "SVD did not converge"
        pass
    try:
        Q, R = np.linalg.qr(M)
        dia = np.abs(np.diag(R))
        if len(dia) and dia.min() > np.finfo(float).eps * max(M.shape) * dia.max():
            a = np.linalg.solve(R, Q.T @ rhs)
            if _holds(M, rhs, a):
                return a, "qr"
    except (ValueError, np.linalg.LinAlgError):
        pass
    return None, None


def fit_chains(T, C, d, moved, contact=None, report=None):
    """W22 (rules 3.16, run 303 stage 1): the points of hard chains move square to their chain - the directions `u` of
    cagegeom.classes - until their limit point (x[a] + 4 x[i] + x[b]) / 6 (a point with two hard edges, the creases
    infinitely sharp) lies on the import point q[i] in those directions; x = q + d. `T`, `C`: cagegeom.arrays /
    classes of the cage at the import's places; `d` (n,3) the moves so far (W19's); `moved` (n) the points W19 moved -
    they keep their place, as every point that does not move, and count as fixed neighbours.
    W22a (Task 8, design w22_guard): a point with a half-creased edge (_half_creased) does not take part - held, a fixed
    neighbour; W17's free points that would be chain points (C["ku_free"]) take part as coarse corners, moving in
    their would-be chain directions (C["u_free"]).
    W22k (rework 3, run 306): a point of an open rim (an edge with one face) without a contact row (`contact`: per
    point, has a row in contacts.find's contacts - W24 / W26 move both sides of a touching rim together) does not take
    part: lifted, an open rim lying on something - its own shell (4599v2, 7102) or across a slit of the import (75485,
    97793) - stands off the surface under it, which does not follow. `contact` None: no such hold.
    Solved exactly per connected run of moving chain points. A coarse corner (residual before the solve larger than
    COARSE x its shortest edge, or a free point) keeps its unknowns and loses its equations; a run with one is solved
    damped, |M a - b|^2 + CHAIN_LAM |a|^2. No point further than SHRINK_GROW x its own residual and SHRINK_MAX (cut);
    then W22b, the guard (_guard): no point lifts the limit curve over a straight piece of its chain by more than
    OVER_END (clamped - reported in cut too: for both the exact equation does not hold).
    Each run is solved by _solve_run: a run it finds no fit for keeps its places (no move, as a chain W22 does not
    take); `report` (a dict, or None): "chain_unfit" - such runs, "chain_qr" - runs lstsq failed on and QR solved, each
    only when there are any.
    Returns (the moves (n,3), points moved, coarse corners left, cut (n) bool). No Blender call."""
    n = T["n"]
    q = np.asarray(T["co"], np.float64)
    d = np.asarray(d, np.float64)
    d_new = d.copy()
    cut = np.zeros(n, bool)
    nb, u = C["nb"], C["u"]
    moved = np.asarray(moved, bool)
    act = (C["kind"] == 2) & (C["ku"] > 0) & ~moved & ~_half_creased(T)
    if contact is not None:                                             # W22k: a rim no contact closes again stays
        rim = np.zeros(n, bool)
        rim[T["ev"][T["efaces"] == 1].ravel()] = True
        act &= ~(rim & ~np.asarray(contact, bool))
    free = (C["ku_free"] > 0) & ~moved                                 # W17's points, as coarse corners
    if free.any():
        u = np.where(free[:, None, None], C["u_free"], u)
        act |= free
    if not act.any():
        return d_new, 0, 0, cut
    # the residual before the solve, in the move directions (unused directions of u are zero rows)
    x = q + d
    idx = np.nonzero(act)[0]
    lim = (x[nb[idx, 0]] + 4.0 * x[idx] + x[nb[idx, 1]]) / 6.0
    b = np.einsum("nkj,nj->nk", u[idx], q[idx] - lim)                  # (m,2)
    own = np.linalg.norm(b, axis=1)
    coarse = (own > COARSE * C["short"][idx]) | free[idx]
    b[coarse] = 0.0                                                     # a coarse corner has no equation
    # the runs: moving chain points joined by their hard edges
    pos = np.full(n, -1, np.int64)
    pos[idx] = np.arange(len(idx))
    pa, pb = pos[nb[idx, 0]], pos[nb[idx, 1]]
    m = len(idx)
    lab = np.arange(m)              # every point's label: the smallest point of its run (label jumps, as cagegeom)
    while True:
        new = lab.copy()
        for p in (pa, pb):
            ok = np.nonzero(p >= 0)[0]
            low = np.minimum(new[ok], new[p[ok]])
            np.minimum.at(new, ok, low)
            np.minimum.at(new, p[ok], low)
        new = new[new]
        if np.array_equal(new, lab):
            break
        lab = new
    order = np.argsort(lab, kind="stable")
    bounds = np.r_[0, np.nonzero(np.diff(lab[order]))[0] + 1, m]
    rank = np.empty(m, np.int64)
    a_all = np.zeros((m, 2))
    unfit = qr = 0
    for s, e in itertools.pairwise(bounds.tolist()):
        run = order[s:e]                                                # local numbers of the run's points
        k = len(run)
        rank[run] = np.arange(k)
        U = u[idx[run]]                                                 # (k,2,3)
        M = np.zeros((k, 2, k, 2))
        r = np.arange(k)
        M[r, :, r, :] = (4.0 / 6.0) * np.einsum("kij,klj->kil", U, U)
        for p in (pa, pb):
            nbp = p[run]
            ok = np.nonzero(nbp >= 0)[0]
            j = rank[nbp[ok]]
            M[ok, :, j, :] += (1.0 / 6.0) * np.einsum("kij,klj->kil", U[ok], U[j])
        M[coarse[run]] = 0.0                                            # no equations of coarse corners
        M = M.reshape(2 * k, 2 * k)
        rhs = b[run].reshape(-1)
        if coarse[run].any():
            M = np.vstack([M, math.sqrt(CHAIN_LAM) * np.eye(2 * k)])
            rhs = np.r_[rhs, np.zeros(2 * k)]
        a, how = _solve_run(M, rhs)
        if a is None:                                                   # no fit: the run keeps its places
            unfit += 1
            continue
        qr += how == "qr"
        a_all[run] = a.reshape(k, 2)
    if report is not None:
        report.update({key: v for key, v in (("chain_unfit", unfit), ("chain_qr", qr)) if v})
    dc = np.einsum("nk,nkj->nj", a_all, u[idx])
    # no point further than SHRINK_GROW x its own residual and SHRINK_MAX
    reach = np.minimum(SHRINK_GROW * own, SHRINK_MAX)
    far = np.linalg.norm(dc, axis=1)
    over = far > reach + 1e-9
    dc[over] *= (reach[over] / np.maximum(far[over], 1e-12))[:, None]
    clamped = _guard(T, C, idx, dc)                                     # W22b
    d_new[idx] = d[idx] + dc
    cut[idx[over | clamped]] = True
    return d_new, int((np.linalg.norm(dc, axis=1) > SHRINK_MIN).sum()), int(coarse.sum()), cut


FIT_ROUNDS = 6              # W23: subdivide, measure, correct - at most
FIT_STEP = 0.8              # W23: share of the measured residual corrected per round


def _set_points(wm, x):
    wm.vertices.foreach_set("co", np.asarray(x, np.float32).ravel())
    wm.update()


def fit_surface(work, wm, T, C, d, held):
    """W23 (rules 3.16, run 303 stage 2): the surface points - no or one hard edge, the directions `u` of
    cagegeom.classes, one each: the point normal without the normals of its flat faces - move along that direction
    until their limit point lies on the import point in it, both signs. Rounds through Blender as W19's: residual
    r = u . (q - limit point) with the cage at q + d + the moves of the rounds; the first round decides who takes part
    (|r| > SHRINK_MIN, not a coarse corner: |r| <= COARSE x its shortest edge) and how far (min(SHRINK_GROW |r|,
    SHRINK_MAX)); every round moves by FIT_STEP r u; per island of the cage the round with the smallest mean |r| is
    kept and an island stops when a round leaves more than the one before. `held` (n) bool: points that keep their
    place (W19's). Leaves the cage at the places of its last round. Returns (the moves (n,3), points moved, coarse
    corners left, largest residual left on the points that took part in mm)."""
    n = T["n"]
    q = np.asarray(T["co"], np.float64)
    d = np.asarray(d, np.float64)
    on = (C["kind"] == 1) & (C["ku"] > 0) & ~np.asarray(held, bool)
    if not on.any() or work.modifiers.get("Subdivision") is None:
        return d.copy(), 0, 0, 0.0
    u = C["u"][:, 0]
    _ids, isl = np.unique(meshparts.point_islands(wm), return_inverse=True)
    k = len(_ids)
    dj, best = np.zeros((n, 3)), np.zeros((n, 3))
    best_r = np.zeros(n)
    best_left = np.full(k, np.inf)
    active = np.ones(k, bool)
    reach, coarse = None, 0
    for round_ in range(FIT_ROUNDS + 1):
        _set_points(wm, q + d + dj)
        r = ((q - _limit_points(work, n)) * u).sum(axis=1)
        if reach is None:                           # who takes part, and how far: decided on the first measure
            far_off = on & (np.abs(r) > COARSE * C["short"])
            coarse = int(far_off.sum())
            on &= (np.abs(r) > SHRINK_MIN) & ~far_off
            reach = np.minimum(SHRINK_GROW * np.abs(r), SHRINK_MAX)
            active &= np.bincount(isl[on], minlength=k) > 0
            if not active.any():
                break
        r = np.where(on, r, 0.0)
        count = np.bincount(isl[on], minlength=k)
        left = np.bincount(isl[on], weights=np.abs(r[on]), minlength=k) / np.maximum(count, 1)
        better = active & (left < best_left)
        take = better[isl]
        best[take], best_r[take], best_left[better] = dj[take], np.abs(r[take]), left[better]
        if round_:
            active &= better                        # a round that leaves more than the one before ends the island
        active &= ~((round_ == FIT_ROUNDS) | (left < SHRINK_MIN))
        if not active.any():
            break
        step = active[isl] & on
        dj[step] = dj[step] + u[step] * (FIT_STEP * r[step])[:, None]
        far = np.linalg.norm(dj, axis=1)
        over = step & (far > reach)
        dj[over] *= (reach[over] / np.maximum(far[over], 1e-12))[:, None]
    moved = np.linalg.norm(best, axis=1) > SHRINK_MIN
    return d + best, int(moved.sum()), coarse, round(float(best_r[on].max()) if on.any() else 0.0, 5)


def compensate(work, wm, free=(), quality=None, apart=(), still=()):
    """The shrink compensation of rules 3.16 on the cage `wm` (on the object `work` with its Subdivision modifier),
    in this order: W19 (compensate_shrink, as built - what it moves is done), W22 (fit_chains), W23 (fit_surface),
    W24 (contacts.close - the contacts found by contacts.find in the import's places). `free`: points left as they
    are (W17); `quality`: the subdivision quality W24 measures its slits at - the copies' bake quality (None: the
    modifier's own); `apart`: the points that stay apart (welding, stage 9) - W24 does not move them (W24a); `still`:
    points that keep the import's places - W19's move undone too, W22 and W23 leave them (W25b / W25c: the points of
    a cage face whose child folds or shows a bow tie - W24 then closes on what stands; branch review 15.11.: keeping
    W19's move on them brought the folds back, 65253 0 -> 45 red pixels, 8009 0 -> 58). No point moves further than SHRINK_MAX in all. The cage's
    custom normals are set again once at the end, as they were, if W22 to W24 moved a point (W19 sets them itself);
    WAS keeps the places and normals before W19 for undo_shrink. Returns a dict: points, max (mm), left (mm: the
    largest residual left - W19's shrink, W23's residual), cylinders, chain_points, surface_points, coarse_left,
    contact_points, contact_moved, chain_unfit and chain_qr (fit_chains, only when any), and snap: (the contacts, the
    cage's edges, `apart`) for W26 (contacts.snap on the copies; None: no cage to compensate).
    Every subdivision in here is read for its points only: the modifier's custom normals are off meanwhile (Task 7: the
    points are the same to the bit, an evaluation costs a third - the custom normals of 600,000 corners were most of it;
    the subdivision itself is kept, its settings do not hold the normals) and back on at the end."""
    mod = work.modifiers.get("Subdivision")
    keep = mod.use_custom_normals if mod is not None else None
    if mod is not None:
        mod.use_custom_normals = False
    try:
        return _compensate(work, wm, free, quality, apart, still)
    finally:
        if mod is not None:
            mod.use_custom_normals = keep


_KNOWN = {}                 # B2: what the last cage compensated gave that depends on its arrays and `free` only


def _same(a, b, skip=()):
    """The arrays of two cages (cagegeom.arrays) the same to the bit - but for the keys `skip`."""
    if a.keys() != b.keys():
        return False
    for k, x in a.items():
        if k in skip:
            continue
        y = b[k]
        if isinstance(x, np.ndarray) or isinstance(y, np.ndarray):
            x, y = np.asarray(x), np.asarray(y)
            if x.dtype != y.dtype or x.shape != y.shape or x.tobytes() != y.tobytes():
                return False
        elif x != y:
            return False
    return True


def _known(T, free, flat):
    """B2 (run 306 perf_build): a refit (W25b, W25c) compensates the cage again from the import's places. classes,
    contacts.find and W19's cylinders are pure functions of the cage's arrays, `free` and the flat faces; the shading
    normals (T["cn"]) enter them only through `flat` (cagegeom.flat_faces) - undo_shrink encodes them again and they
    change in the last bits (13765, 20595: up to 0.0005), so `flat` is made each time and compared instead. Kept for
    the last cage: the same dict when the arrays but the shading normals, `free` and `flat` are the same to the bit."""
    free = list(free)
    if (_KNOWN.get("free") == free and "T" in _KNOWN and _same(_KNOWN["T"], T, skip=("cn",))
            and np.array_equal(_KNOWN["flat"], flat)):
        return _KNOWN
    _KNOWN.clear()
    _KNOWN.update({"T": T, "free": free, "flat": flat})
    return _KNOWN


def _compensate(work, wm, free, quality, apart=(), still=()):
    out = {"points": 0, "max": 0.0, "left": 0.0, "cylinders": 0, "chain_points": 0, "surface_points": 0,
           "coarse_left": 0, "contact_points": 0, "contact_moved": 0, "snap": None}
    n = len(wm.vertices)
    if not n or not len(wm.polygons) or work.modifiers.get("Subdivision") is None:
        return out
    T = cagegeom.arrays(wm)                         # the import's places and shading, before any move
    q = T["co"].copy()
    normals = np.zeros(len(wm.loops) * 3, np.float32)
    wm.corner_normals.foreach_get("vector", normals)
    _roots, flat = cagegeom.flat_faces(T)
    known = _known(T, free, flat)
    if "C" not in known:
        known["C"] = cagegeom.classes(T, free, flat)
        known["K"] = contacts.find(wm, T, flat, known["C"]["planes"])     # W24: who touches whom, at the import's places
    C, K = known["C"], known["K"]
    out["snap"] = (K, T["ev"], tuple(apart))        # W26 closes the copies' seams with it
    _pts19, _max19, left19, out["cylinders"] = compensate_shrink(work, wm, free, known)
    x19 = meshparts.positions(wm)                   # the cage as W19 left it (with its normals set, if it moved any)
    d = x19 - q
    moved = np.linalg.norm(d, axis=1) > 1e-6        # W19's points: done, the others build on their places
    contact = np.zeros(n, bool)                     # W22k: the points with a contact row
    if len(K["contacts"]):
        contact[np.asarray(K["contacts"][:, 0], np.int64)] = True
    d, out["chain_points"], coarse_c, _cut = fit_chains(T, C, d, moved, contact, report=out)
    d, out["surface_points"], coarse_s, left_s = fit_surface(work, wm, T, C, d, moved)
    out["coarse_left"] = coarse_c + coarse_s
    far = np.linalg.norm(d, axis=1)
    d *= np.minimum(1.0, SHRINK_MAX / np.maximum(far, 1e-12))[:, None]       # no point further than SHRINK_MAX
    _set_points(wm, q + d)
    if len(still):                                  # W25b / W25c: the points of faces whose children showed - W19's
                                                    # move undone too (keeping it reopened 65253's and 8009's folds)
        d[np.asarray(sorted(int(v) for v in still), np.int64)] = 0.0
        _set_points(wm, q + d)
    if len(K["contacts"]):                          # W24 last, inside the same SHRINK_MAX in all
        freeset = np.asarray(sorted(int(v) for v in free), np.int64)
        out["contact_points"] = int((~np.isin(K["contacts"][:, 0], freeset)).sum())
        d, out["contact_moved"], _slit = contacts.close(work, wm, K, free, q, d, quality, hold=apart,
                                                        planes=C["planes"])
        _set_points(wm, q + d)
    x = meshparts.positions(wm)
    if np.any(x != x19):        # the normals as they were, on the new places - only if W22 to W24 moved a point (an
        wm.normals_split_custom_set(normals.reshape(-1, 3))   # untouched cage gains no custom normals; review, Task 5)
    far = np.linalg.norm(x - q, axis=1)
    if not (far > SHRINK_MIN).any():
        WAS.pop(wm.name, None)
        return out
    WAS[wm.name] = (q, normals)
    out.update({"points": int((far > SHRINK_MIN).sum()), "max": round(float(far.max()), 5),
                "left": round(max(float(left19), float(left_s)), 5)})
    return out
