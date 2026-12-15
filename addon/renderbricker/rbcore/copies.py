"""The subdivided copies of a part: baking a level, UVs, links pointing to the copy of a level, masters."""
import bpy
import numpy as np
from . import bevel, checks, config, creases, maps, meshparts, outlines, reparam, workscene


def original_of(me):
    """The imported mesh behind a (possibly subdivided) mesh."""
    name = me.get("rb_original")
    return bpy.data.meshes.get((name, None), me) if name else me     # the local one (run 65)


STAND_IN = "rb_linked"                 # on a local mesh: the name of the linked mesh it stands in for (linked.py)


def is_stand_in(me):
    """A local stand-in of a linked original (library overrides, linked.py) - never a copy."""
    return me is not None and bool(me.get(STAND_IN)) and not me.get("rb_original")


NOLOGO = "rb_nologo"        # on a copy: the version of its level without stud logos; on an object: it shows that
#                             version; on a collection: its switch is off (logos.py, UPDATES #84)
NOLOGO_TAIL = " NL"         # the version's name: "<original> L<level> NL"
LOGO_COUNT = "rb_logo_n"    # on a bevelled copy: logo faces marked before the bevel (logos.mark_children, 0: none);
#                             a copy bevelled by an older version has none - its logos cannot be told


def is_nologo(me):
    return me is not None and bool(me.get(NOLOGO))


def wants_nologo(ob):
    """The object is to show no stud logos: its mark, or what it shows (an override object loses the mark when the
    file is opened again)."""
    return bool(ob.get(NOLOGO)) or is_nologo(ob.data)


def copy_name(orig_name, level, nologo=False):
    return f"{orig_name} L{level}" + (NOLOGO_TAIL if nologo else "")


def level0(orig):
    """The import without its stud logos ("<original> L0 NL", logos.make_level0), or None: what an object without
    logos shows where the viewport shows the import itself - a part not converted, or viewport level 0. It carries
    rb_original, rb_level 0 and NOLOGO, but it is no subdivided copy: all_copies leaves it out."""
    return bpy.data.meshes.get((copy_name(orig.name, 0, True), None))


def is_level0(me):
    return me is not None and bool(me.get(NOLOGO)) and bool(me.get("rb_original")) and not me.get("rb_level", 1)


def version_of(orig, which="view", nologo=False):
    """The viewport or render copy in the wanted version; the other version when that one is not in the file (a part
    without logos has one copy; a copy with logos that nobody showed is gone). At level 0: None with logos; without
    them the import without logos (level0) when it is in the file and there is no view copy."""
    name = orig.get(f"rb_{which}", "")
    if not name:
        return level0(orig) if nologo and not orig.get("rb_view") else None
    full = bpy.data.meshes.get((name, None))
    if full is not None and not nologo:
        return full                                 # the way of every scene without the switch
    return bpy.data.meshes.get((name + NOLOGO_TAIL, None)) or full


def copy_versions(orig):
    """({level: copy with logos}, {level: version without})."""
    full, without = {}, {}
    for m in all_copies(orig):
        (without if m.get(NOLOGO) else full)[int(m.get("rb_level", 0))] = m
    return full, without


def source_hash(me):
    """Fingerprint of an import's geometry (UPDATES #18): positions, corners and UVs. Stored on every copy as
    rb_src when it is baked; Apply converts a mesh again when its import no longer matches - an edit in Edit Mode
    (or with Subdivision OFF) was kept as the old copy before."""
    import hashlib
    h = hashlib.blake2b(digest_size=12)
    if me.is_editmode:                      # the attributes are those of the edit mesh then
        co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", co)
        lv = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", lv)
    else:
        co, lv = meshparts.positions(me, np.float32).ravel(), meshparts.corner_verts(me, np.int32)
    h.update(np.round(co, 5).tobytes()); h.update(lv.tobytes())
    h.update(meshparts.face_sizes(me).astype(np.int32).tobytes())
    for u in me.uv_layers:
        h.update(np.round(meshparts.uvs(me, u.name, np.float32).ravel(), 5).tobytes())
    return h.hexdigest()


def copy_of(orig, which="view"):
    """The subdivided copy used in the viewport or the render (None: the original itself)."""
    name = orig.get(f"rb_{which}", "")
    return bpy.data.meshes.get((name, None)) if name else None      # local: the override, not its reference


# While a batch over many meshes runs (level switch, run 72) the copies are looked up in an
# index built once: searching all 13,845 meshes of Dungeon for each of its 2,769 originals
# took 23 s before the progress bar could even appear.
_COPY_INDEX = [None]


def copy_index_begin():
    idx = {}
    for m in bpy.data.meshes:
        if m.library is None:
            n = m.get("rb_original")
            if n and m.get("rb_level", 1):      # not the import without logos (level0): no subdivided copy
                idx.setdefault(n, []).append(m)
    _COPY_INDEX[0] = idx
    return idx


def copy_index_end():
    _COPY_INDEX[0] = None


def all_copies(orig):
    """The copies of a mesh in this file (linked meshes of a cache are only the references of
    their overrides, run 65)."""
    idx = _COPY_INDEX[0]
    if idx is not None:
        out = []
        for m in idx.get(orig.name, ()):
            try:
                if m.get("rb_original") == orig.name:
                    out.append(m)
            except ReferenceError:              # removed meanwhile
                pass
        return out
    return [m for m in bpy.data.meshes if m.library is None and m.get("rb_original") == orig.name
            and m.get("rb_level", 1)]


def bake_copy(orig, work, level):
    """Evaluate `work` (the original with the finished creases) at `level` and store the
    result as a mesh of its own - positions and custom normals identical to the modifier
    (run 38: max. difference 0.0 on all 254 Porsche meshes)."""
    pass
    keep = config.LEVELS
    config.LEVELS = level
    mod = work.modifiers.get("Subdivision")
    # UPDATES #70: the bake quality and W14c's linear UVs are for this copy only - put back below, so that whatever
    # measures the work object after a bake (W19 / W23 in a refit: shrink._limit_points) finds it as the first fit did
    keep_mod = (mod.quality, mod.uv_smooth) if mod else None
    try:
        if mod:
            creases.add_subsurf(work)                   # level and custom normals for this copy
            # the limit surface near free two-edge boundary vertices is only approximated at
            # the default quality 3: seams opened by up to 0.018 (run 42). Quality 10 is exact
            # there (0.0); used only for the copies, the checks keep the fast default.
            mod.quality = bake_quality(orig)
            if config.REPARAM:
                mod.uv_smooth = 'NONE'                  # W14c: linear UVs, the points slide back below
                reparam.mark(work)
        dg = workscene.depsgraph_of(work)
        oe = work.evaluated_get(dg)
        cp = bpy.data.meshes.new_from_object(oe, preserve_all_data_layers=True, depsgraph=dg)
        lay = checks.layout_of(orig, work.data)     # W18: a cage whose faces are not the import's one to one
        if lay:
            cp[checks.LAYOUT] = lay
        if mod and config.REPARAM:
            try:
                par = reparam.param_positions(cp)
                if par is not None:
                    stay = outlines.stay_points(work.data, level, len(cp.vertices))     # W21's outlines (W14c)
                    reparam.slide(cp, *par, orig=orig, level=level, stay=stay)
            except Exception as e:                      # never leave linear UVs on unslid points: W14's smoothed UVs
                print(f"Renderbricker: reparametrisation failed for {orig.name} ({type(e).__name__}: {e}) - smoothed UVs")
                bpy.data.meshes.remove(cp)
                mod.uv_smooth = config.UV_SMOOTH
                dg = workscene.depsgraph_of(work); dg.update()
                cp = bpy.data.meshes.new_from_object(work.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
                if lay:
                    cp[checks.LAYOUT] = lay
    finally:
        config.LEVELS = keep
        if keep_mod is not None:
            mod.quality, mod.uv_smooth = keep_mod
    cp.name = f"{orig.name} L{level}"
    cp["rb_original"], cp["rb_level"], cp["rb_variant"] = orig.name, level, config.SHADING
    cp["rb_rules"] = config.RULES_VERSION          # Apply skips meshes whose copies are up to date (user, 2026-09-28)
    cp["rb_src"] = source_hash(orig)                # ... and whose import was not edited since (UPDATES #18)
    if not bevel.signature() and (maps.SMOOTH_MAPS or any(c.get(maps.MARK) for c in all_copies(orig))):
        maps.mark_copy(cp, orig)                        # the material switches to the bevel map baked for it (#40)
    if _COPY_INDEX[0] is not None:
        _COPY_INDEX[0].setdefault(orig.name, []).append(cp)
    cp.use_fake_user = True      # a copy no link uses right now (L1, the render copy) is saved too (run 40)
    if config.UV_PROJECT:
        project_uvs(orig, cp, level)
    strip_copy(cp)
    return cp


def swap_copy(orig, old, new):
    """`new` takes the place of `old` in the copy index (the bevelled copy replaces the baked one)."""
    if _COPY_INDEX[0] is not None:
        lst = _COPY_INDEX[0].setdefault(orig.name, [])
        if old in lst:
            lst[lst.index(old)] = new
        elif new not in lst:
            lst.append(new)


def discard_copy(orig, cp):
    """Remove a copy baked in this run again (baked anew after a late fold repair, W10b)."""
    idx = _COPY_INDEX[0]
    if idx is not None and cp in idx.get(orig.name, []):
        idx[orig.name].remove(cp)
    bpy.data.meshes.remove(cp)


# Data of the welded work mesh that the finished copies do not need (run 61: 11 % of an L2
# copy of Ratatouille): creases (already in the geometry), island and face numbers of the
# rules, the selection flags of the import (a copy is never edited).
COPY_DROP = ("crease_edge", "crease_vert", "rb_island", "rb_fi", "rb_param", "rb_rim", "rb_shell", "rb_closed")


COPY_DROP_PREFIX = (".select_", ".uv_select_", ".vs.", ".es.", ".pn.")


def strip_copy(cp):
    for a in [a.name for a in cp.attributes]:
        if a in COPY_DROP or a.startswith(COPY_DROP_PREFIX):
            try:
                cp.attributes.remove(cp.attributes[a])
            except (RuntimeError, KeyError):
                pass


def project_uvs(orig, cp, level):
    """Optional (UV_PROJECT, off - run 58): UVs of the copy taken from the original. Every
    corner of a child face is placed on the triangles of its own original face and gets the
    UVs interpolated there. Exact for points on the original face, but the subdivision also
    moves vertices within a plane, across face borders - clamped to their own face, the
    lettering of 86209 was distorted. Kept for tests; the copies use smoothed UVs (W14).
    Welding keeps the face order, so child faces follow their original face in blocks."""
    if not orig.uv_layers or not cp.uv_layers or not len(orig.polygons):
        return
    orig.calc_loop_triangles()
    nt = len(orig.loop_triangles)
    tl = np.empty(nt * 3, np.int64); orig.loop_triangles.foreach_get("loops", tl); tl = tl.reshape(-1, 3)
    tp = np.empty(nt, np.int64); orig.loop_triangles.foreach_get("polygon_index", tp)
    order = np.argsort(tp, kind="stable"); tl, tp = tl[order], tp[order]
    npoly = len(orig.polygons)
    tcount = np.bincount(tp, minlength=npoly); tstart = np.concatenate(([0], np.cumsum(tcount)[:-1]))
    lv = np.empty(len(orig.loops), np.int64); orig.loops.foreach_get("vertex_index", lv)
    oc = np.empty(len(orig.vertices) * 3); orig.vertices.foreach_get("co", oc); oc = oc.reshape(-1, 3)
    A, B, C = oc[lv[tl[:, 0]]], oc[lv[tl[:, 1]]], oc[lv[tl[:, 2]]]
    # child faces -> original face (blocks of loop_total * 4^(level-1) faces)
    sizes, own_face = checks.cage_faces(orig, cp)
    per = sizes * 4 ** (level - 1)
    if per.sum() != len(cp.polygons):
        return                                  # not a plain subdivision of this original
    owner_f = np.repeat(own_face, per)
    ctot = np.empty(len(cp.polygons), np.int64); cp.polygons.foreach_get("loop_total", ctot)
    owner = np.repeat(owner_f, ctot)            # per loop of the copy
    cl = np.empty(len(cp.loops), np.int64); cp.loops.foreach_get("vertex_index", cl)
    cc = np.empty(len(cp.vertices) * 3); cp.vertices.foreach_get("co", cc); cc = cc.reshape(-1, 3)
    n = len(cl)
    best = np.full(n, np.inf); btri = np.full(n, -1, np.int64); bw = np.zeros((n, 3))
    kmax = int(tcount.max()) if nt else 0
    for k in range(kmax):
        for c0 in range(0, n, config.UV_CHUNK):          # chunks: a 4.5 M-face copy has 18 M corners
            idx = np.nonzero(tcount[owner[c0:c0 + config.UV_CHUNK]] > k)[0] + c0
            if not len(idx):
                continue
            t = tstart[owner[idx]] + k
            a, b, c, x = A[t], B[t], C[t], cc[cl[idx]]
            v0, v1, v2 = b - a, c - a, x - a
            d00, d01, d11 = (v0 * v0).sum(1), (v0 * v1).sum(1), (v1 * v1).sum(1)
            d20, d21 = (v2 * v0).sum(1), (v2 * v1).sum(1)
            den = d00 * d11 - d01 * d01
            ok = den > 1e-18
            den = np.where(ok, den, 1.0)
            wv = (d11 * d20 - d01 * d21) / den
            ww = (d00 * d21 - d01 * d20) / den
            w = np.stack((1.0 - wv - ww, wv, ww), 1)
            out = np.clip(-w, 0, None).sum(1)       # how far outside the triangle (0: inside)
            w = np.clip(w, 0, None)
            w /= np.maximum(w.sum(1, keepdims=True), 1e-12)
            p = a * w[:, :1] + b * w[:, 1:2] + c * w[:, 2:]
            score = np.where(ok, out * 1e3 + np.linalg.norm(x - p, axis=1), np.inf)
            better = score < best[idx]
            j = idx[better]
            best[j], btri[j], bw[j] = score[better], t[better], w[better]
    hit = btri >= 0
    if not hit.any():
        return
    for lay in orig.uv_layers:
        dst = cp.uv_layers.get(lay.name)
        if dst is None:
            continue
        ou = np.empty(len(orig.loops) * 2); lay.data.foreach_get("uv", ou); ou = ou.reshape(-1, 2)
        cu = np.empty(n * 2); dst.data.foreach_get("uv", cu); cu = cu.reshape(-1, 2)
        tt = tl[btri[hit]]
        cu[hit] = (ou[tt[:, 0]] * bw[hit, :1] + ou[tt[:, 1]] * bw[hit, 1:2] + ou[tt[:, 2]] * bw[hit, 2:])
        dst.data.foreach_set("uv", cu.ravel())


def real_users(m):
    return m.users - (1 if m.use_fake_user else 0)


def point_links(obs, orig, which="view"):
    """Let the objects use the viewport (or render) copy of their original. They are marked as converted (rb_on): at
    viewport level 0 they show the original like an object of the same mesh outside the scope, and only the marked
    ones go to the render copy for F12 (UPDATES #24)."""
    target = version_of(orig, which) or orig
    without = version_of(orig, which, True) or orig if any(ob.get(NOLOGO) for ob in obs) else target
    converted = target is not orig or version_of(orig, "render") is not None
    for ob in obs:
        target_ob = without if ob.get(NOLOGO) else target
        if ob.data != target_ob:
            ob.data = target_ob
        if converted and not ob.get("rb_on"):
            ob["rb_on"] = 1


def render_targets(obs):
    """(object, render copy) for every object of `obs` that a render shows on the render copy: those on the view
    copy, and those on the original that Apply marked (rb_on, viewport level 0) - an object of the same mesh outside
    the scope stays on the original (UPDATES #24). Meshes converted before 1.2.8 have no mark at all: all their
    objects on the original go, as before. Switched-off objects (rb_off) stay."""
    obs = [ob for ob in obs if ob.type == 'MESH' and ob.data is not None and not ob.get("rb_off")]
    marked = {original_of(ob.data) for ob in obs if ob.get("rb_on")}
    out = []
    for ob in obs:
        orig = original_of(ob.data)
        nologo = wants_nologo(ob)
        rc = version_of(orig, "render", nologo)
        if rc is None or ob.data == rc:
            continue
        # a stand-in is converted by itself: an override object loses rb_on when the file is opened again
        # on the view copy - in either version: a click on Stud Logos stopped in between left this one behind
        if ob.data in (version_of(orig, "view", nologo), version_of(orig, "view", not nologo)) or (ob.data == orig and (
                ob.get("rb_on") or is_stand_in(orig) or orig not in marked)):
            out.append((ob, rc))
    return out


def drop_copies(orig, keep=()):
    """Remove the copies of a mesh that nothing uses any more (keep: the copies to keep)."""
    for m in all_copies(orig):
        if m not in keep and real_users(m) == 0:
            bpy.data.meshes.remove(m)


QUALITY_PIN = [None]           # a batch of a large mesh is baked at the quality of the whole mesh (batches.py)


def bake_quality(me):
    if QUALITY_PIN[0] is not None:
        return QUALITY_PIN[0]
    return config.BAKE_QUALITY if len(me.polygons) <= config.QUALITY_FACE_LIMIT else config.BAKE_QUALITY_LARGE


def copies_by_level(orig, nologo=False):
    """{level: copy} - the copies with stud logos, or the versions without."""
    return copy_versions(orig)[1 if nologo else 0]


def missing_levels(orig, view, render, obs=()):
    """The levels that must be baked. A level whose version without logos is there needs no copy with logos as long
    as none of the objects `obs` shows logos."""
    full, without = copy_versions(orig)
    with_logos = bool(full) or not without or any(not ob.get(NOLOGO) for ob in obs)
    return sorted(lv for lv in {view, render} - {0} if lv not in full and (with_logos or lv not in without))


def up_to_date(orig, view, render, obs=()):
    """The copies of this mesh for the viewport and render level exist and come from the current rules,
    variant and method and the import was not edited since (rb_src) - Apply can skip the mesh (user, 2026-09-28).
    Copies made before 1.0.0 carry no rules version, before 1.2.6 no source fingerprint: converted again.
    A level counts in either version, with or without stud logos; where both are there, both must be current. With
    `obs` also what these objects ask for: logos whose copy has left the file, or none on a bevelled copy of an older
    version that does not say which faces are a logo (LOGO_COUNT)."""
    full, without = copy_versions(orig)
    need = {lv for lv in (view, render) if lv}
    if not need or any(lv not in full and lv not in without for lv in need):
        return False
    if any(lv not in full for lv in need) and any(not ob.get(NOLOGO) for ob in obs):
        return False
    if any(lv not in without and bevel.is_bevelled(full[lv]) and LOGO_COUNT not in full[lv] for lv in need) \
            and any(ob.get(NOLOGO) for ob in obs):
        return False
    src = source_hash(orig)
    return all(is_current(have[lv], src) for have in (full, without) for lv in need if lv in have)


def is_current(cp, src):
    """The copy comes from the current rules, variant, method and edges and from the import of the hash `src`."""
    return (cp.get("rb_rules") == config.RULES_VERSION and cp.get("rb_variant") == config.SHADING
            and (cp.get("rb_method") == "weld") == (config.METHOD == "weld")
            and cp.get("rb_src") == src and bevel.is_current(cp))   # Edges (UPDATES #43)


def same_bake(a, b):
    """Two copies of a part were made with the same rules and settings from the same import."""
    return all(a.get(k) == b.get(k) for k in ("rb_rules", "rb_variant", "rb_method", "rb_src", bevel.EDGE_MARK,
                                              "rb_edges_v"))


MASTER_COLL = "Renderbricks Masters"


MOD_INST = "Renderbricks Instance"


OLD_MODS = ("Subdivision", "Mecabricks Subdiv", "Mecabricks Smooth", "Smooth After Subdiv")


def find_master(me):
    coll = bpy.data.collections.get(MASTER_COLL)
    return next((o for o in coll.objects if o.data == me), None) if coll else None


def is_master(ob):
    coll = bpy.data.collections.get(MASTER_COLL)
    return bool(coll) and ob.name in coll.objects


def unlink_instance(ob):
    for name in (MOD_INST,) + OLD_MODS:
        if ob.modifiers.get(name):
            ob.modifiers.remove(ob.modifiers[name])


def remove_master(me):
    m = find_master(me)
    ng = bpy.data.node_groups.get(f"RB Instance {me.name}")
    if ng:
        bpy.data.node_groups.remove(ng)
    if m:
        bpy.data.objects.remove(m)
    coll = bpy.data.collections.get(MASTER_COLL)
    if coll and not coll.objects:
        bpy.data.collections.remove(coll)
