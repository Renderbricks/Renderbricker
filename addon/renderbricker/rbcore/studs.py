"""Studs per collection, state Off: which faces of an import are a stud the importer placed, and which of them can go.

Run 327 (the whole part library, 4,666 meshes, 8,667 studs tagged at import): every stud of Nicolas' importer is an
island of its own, of one of two shapes - solid 96 faces / 384 corners, hollow 144 / 576 - and 5.11 x 1.82 x 5.11 mm
(the meshes stay in millimetres; Real Dimensions scales the objects). No other island of the library has a stud's
shape and extents. A stud can go when the part's own surface lies under it: 12 rays from inside the stud, 0.5 above
its base, straight down find the part without studs and logos closer than 0.65 (run 322, detect322.under). Studs built
into a part (a wall, a cap and the letters, e.g. 3307) are not found here (run 327 README: step 2).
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
_STUDS = {}                                   # mesh name -> (source_hash, [faces of each stud], [can go], [(base, up)])
_CALLS = [0]                                    # classify_stud() calls of this session (tests: a shape is looked at once)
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
    _STUDS[orig.name] = (src, studs, go, frames)
    return studs, go


def stud_frames(orig):
    """[(base centre, up)] of the studs of stud_islands(orig), in the same order."""
    stud_islands(orig)
    return _STUDS[orig.name][3]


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
