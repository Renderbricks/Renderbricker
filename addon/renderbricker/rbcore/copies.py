"""The subdivided copies of a part: baking a level, UVs, links pointing to the copy of a level, masters."""
import bpy
import numpy as np
from . import bevel, checks, config, creases, maps, meshparts, outlines, reparam, workscene


CACHE_TAIL = "_rbcache.blend"       # a cache file's name ends so (cache.cache_path_for)


def is_foreign_copy(me):
    """A copy inside a linked model that was converted in its own file: linked, marked as a copy, and its file is no
    cache file. It is that model's - never a copy of a local import of the same name, never converted here."""
    return (me is not None and me.library is not None and bool(me.get("rb_original"))
            and not me.library.filepath.lower().endswith(CACHE_TAIL))


def original_of(me):
    """The imported mesh behind a (possibly subdivided) mesh; a foreign copy (is_foreign_copy) is its own."""
    name = me.get("rb_original")
    if not name or is_foreign_copy(me):
        return me
    return bpy.data.meshes.get((name, None), me)     # the local one (run 65)


STAND_IN = "rb_linked"                 # on a local mesh: the name of the linked mesh it stands in for (linked.py)


def is_stand_in(me):
    """A local stand-in of a linked original (library overrides, linked.py) - never a copy."""
    return me is not None and bool(me.get(STAND_IN)) and not me.get("rb_original")


STUD_STATE = "rb_nologo"        # the stud state (UPDATES #84, studs-off): absent / 0 Logo, 1 Plain (no stud logos),
#                             2 Off (no studs, no logos). On a copy: the version of its level in that state; on an
#                             object: it shows that version; on a collection: its switch. A scene saved before Off
#                             holds 1: Plain.
LOGO, PLAIN, OFF = 0, 1, 2
STATE_WORDS = ("with logo", "plain", "off")     # by state: the word of the summary and the bar of Studs
TAILS = ("", " NL", " NS")  # by state: the tail of the version's name after "<original> L<level>"
LOGO_COUNT = "rb_logo_n"    # on a bevelled copy: logo faces marked before the bevel (logos.mark_children, 0: none);
#                             a copy bevelled by an older version has none - its logos cannot be told
STUD_COUNT = "rb_stud_n"    # on a bevelled copy: faces only Off takes (studs and their letters), marked before the
#                             bevel


def stud_state(x):
    """The stud state of a collection, an object or a mesh: 0 Logo, 1 Plain, 2 Off (None: 0, above 2: 2)."""
    if x is None:
        return LOGO
    try:
        v = int(x.get(STUD_STATE, 0) or 0)
    except (TypeError, ValueError):
        v = PLAIN
    return min(max(v, LOGO), OFF)


def is_cut_version(me):
    """A version without stud logos - Plain or Off."""
    return me is not None and bool(me.get(STUD_STATE))


def wants_state(ob):
    """The state the object is to show: its mark, else that of its mesh (an override object loses the mark)."""
    return stud_state(ob) or stud_state(ob.data)


def copy_name(orig_name, level, state=LOGO):
    return f"{orig_name} L{level}" + TAILS[int(state)]


def base_name(name):
    """The name without the tail of a version (" NL", " NS")."""
    for t in TAILS[1:]:
        if name.endswith(t):
            return name[:-len(t)]
    return name


def level0(orig, state=PLAIN):
    """The import without its stud logos ("<original> L0 NL", state Plain) or without studs and logos ("... L0 NS",
    Off), logos.make_level0, or None: what an object of that state shows where the viewport shows the import itself -
    a part not converted, or viewport level 0. It carries rb_original, rb_level 0 and STUD_STATE, but it is no
    subdivided copy: all_copies leaves it out."""
    return bpy.data.meshes.get((copy_name(orig.name, 0, state), None))


def level0s(orig):
    """The level 0 stand-ins of the import in the file, Plain first."""
    return [z for st in (PLAIN, OFF) if (z := level0(orig, st)) is not None]


def is_level0(me):
    return me is not None and bool(me.get(STUD_STATE)) and bool(me.get("rb_original")) and not me.get("rb_level", 1)


def is_subdivided(me):
    """A subdivided copy, in any of its versions - not the import without logos or studs (level0), which carries
    rb_original too, with rb_level 0."""
    return bool(me.get("rb_original")) and bool(me.get("rb_level", 1))


def version_named(name, state):
    """The version of state `state` of the copy named `name` (copy_name of Logo) in this file, or None."""
    return bpy.data.meshes.get((name + TAILS[state], None))


def fallback_states(state):
    """The states to look for when the version of `state` is not there: the state, the lower ones, then the higher."""
    return list(range(state, -1, -1)) + list(range(state + 1, len(TAILS)))


def count_keys(lower, upper):
    """The counts a bevelled copy of state `lower` must carry to be cut to `upper` (LOGO_COUNT for Plain, STUD_COUNT
    for Off)."""
    return [LOGO_COUNT if s == PLAIN else STUD_COUNT for s in range(lower + 1, upper + 1)]


def version_of(orig, which="view", state=LOGO):
    """The viewport or render copy in the wanted state; where that version is not in the file the next lower one, down
    to the copy with logos (a part without studs or logos has one copy; a click stopped in between), and only then a
    higher one (a copy with logos that nobody showed is gone). At level 0: None for Logo; else the stand-in of the state
    or the lower one (level0) when there is no view copy."""
    st = int(state)
    name = orig.get(f"rb_{which}", "")
    if not name:
        if st and not orig.get("rb_view"):
            return next((z for s in range(st, LOGO, -1) if (z := level0(orig, s)) is not None), None)
        return None
    # a higher one only when no lower is left: e.g. full and NL released while the bake for Logo was skipped for memory
    # or stopped - the object then shows fewer studs than asked until Apply, which up_to_date reports
    for s in fallback_states(st):
        m = version_named(name, s)
        if m is not None:
            return m
    return None


def copy_versions(orig):
    """({level: copy with logos}, {level: Plain version}, {level: Off version})."""
    out = ({}, {}, {})
    for m in all_copies(orig):
        out[stud_state(m)][int(m.get("rb_level", 0))] = m
    return out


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


def render_pairs(groups):
    """(import, its render copy, world matrix of one of its objects) of (import, objects), for the bevel maps: the
    version in the file that keeps most of the studs (version_of) - the copy with logos has left a file whose
    objects all show Plain or Off."""
    return [(me, version_of(me, "render"), obs[0].matrix_world.copy()) for me, obs in groups if obs]


# While a batch over many meshes runs (level switch, run 72) the copies are looked up in an
# index built once: searching all 13,845 meshes of Dungeon for each of its 2,769 originals
# took 23 s before the progress bar could even appear.
_COPY_INDEX = [None]


def copy_index_begin():
    idx = {}
    for m in bpy.data.meshes:
        if m.library is None:
            n = m.get("rb_original")
            if n and is_subdivided(m):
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
            and is_subdivided(m)]


def bake_copy(orig, work, level):
    """Evaluate `work` (the original with the finished creases) at `level` and store the
    result as a mesh of its own - positions and custom normals identical to the modifier
    (run 38: max. difference 0.0 on all 254 Porsche meshes)."""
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


def deforming(groups):
    """Names of the objects of (mesh, objects) pairs that deform: shape keys on the import mesh, or an enabled
    Armature modifier and vertex weights in the import mesh (the group names belong to the mesh: an object showing a
    copy lists none). The copies carry neither weights nor shape keys - such a part stands still while converted
    (UPDATES #85)."""
    out = []
    for me, obs in groups:
        orig = original_of(me)
        keys = orig.shape_keys
        shaped = keys is not None and len(keys.key_blocks) > 1
        weighted = None                         # looked at only for an object with an armature
        for ob in obs:
            rig = any(m.type == 'ARMATURE' and m.object is not None and (m.show_viewport or m.show_render)
                      for m in ob.modifiers)
            if rig and weighted is None:
                weighted = any(v.groups for v in orig.vertices)
            if shaped or (rig and weighted):
                out.append(ob.name)
    return out


def deforming_text(names):
    """The summary's point about deforming parts (deforming); "" for none. Without ", ": the panel draws a point per
    ", "."""
    if not names:
        return ""
    n = len(names)
    shown = " / ".join(names[:3]) + (" ..." if n > 3 else "")
    return (f"{n} part{'s deform' if n > 1 else ' deforms'} (Armature or Shape Keys) and stand{'' if n > 1 else 's'} "
            f"still while converted - Remove brings {'them' if n > 1 else 'it'} back ({shown})")


def point_links(obs, orig, which="view"):
    """Let the objects use the viewport (or render) copy of their original. They are marked as converted (rb_on): at
    viewport level 0 they show the original like an object of the same mesh outside the scope, and only the marked
    ones go to the render copy for F12 (UPDATES #24)."""
    target = {LOGO: version_of(orig, which) or orig}
    converted = target[LOGO] is not orig or version_of(orig, "render") is not None
    for ob in obs:
        st = stud_state(ob)
        if st not in target:
            target[st] = version_of(orig, which, st) or orig
        target_ob = target[st]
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
        rc = version_of(orig, "render", wants_state(ob))
        if rc is None or ob.data == rc:
            continue
        view = orig.get("rb_view", "")
        mine = ob.data.library is None and ob.data.get("rb_original") == orig.name
        # on the view copy in any of its versions: a click on Studs stopped in between left this one behind
        on_view_version = mine and (ob.data.name in {view + t for t in TAILS} if view else is_level0(ob.data))
        # on the import, converted: a stand-in is converted by itself - an override object loses rb_on when the file
        # is opened again
        on_import_converted = ob.data == orig and (ob.get("rb_on") or is_stand_in(orig) or orig not in marked)
        if on_view_version or on_import_converted:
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


def copies_by_level(orig, state=LOGO):
    """{level: copy} - the copies with stud logos, or the versions of a state."""
    return copy_versions(orig)[int(state)]


def missing_levels(orig, view, render, obs=()):
    """The levels that must be baked. A level with a cut version needs no copy with logos as long as none of the
    objects `obs` shows logos and every state they ask for has its version there or a lower one to be cut from."""
    have = copy_versions(orig)
    asked = {stud_state(ob) for ob in obs}
    out = []
    for lv in sorted({view, render} - {0}):
        if lv in have[LOGO]:
            continue
        full_kept = bool(have[LOGO])                                # the part keeps copies with logos
        no_cut_version_here = not any(lv in h for h in have[1:])
        state_not_served = any(all(lv not in have[t] for t in range(st + 1)) for st in asked)
        if full_kept or no_cut_version_here or state_not_served:
            out.append(lv)
    return out


def _can_give(have, lv, st):
    """A version of state `st` at level `lv` is there, or the nearest lower one can be cut to it: not bevelled, or
    bevelled with the counts of the states between (a copy bevelled by an older version does not say)."""
    for t in range(st, -1, -1):
        m = have[t].get(lv)
        if m is None:
            continue
        if t == st or not bevel.is_bevelled(m):
            return True
        return all(k in m for k in count_keys(t, st))
    return False


def up_to_date(orig, view, render, obs=()):
    """The copies of this mesh for the viewport and render level exist and come from the current rules,
    variant and method and the import was not edited since (rb_src) - Apply can skip the mesh (user, 2026-09-28).
    Copies made before 1.0.0 carry no rules version, before 1.2.6 no source fingerprint: converted again.
    A level counts in any of its versions (Logo, Plain, Off); every version there must be current. With `obs` also
    what these objects ask for: a state that no version in the file can give or be cut to - logos whose copy has left
    the file, or a bevelled copy of an older version that does not say which faces to take (LOGO_COUNT, STUD_COUNT)."""
    have = copy_versions(orig)
    need = {lv for lv in (view, render) if lv}
    if not need or any(all(lv not in h for h in have) for lv in need):
        return False
    for st in {stud_state(ob) for ob in obs}:
        if any(not _can_give(have, lv, st) for lv in need):
            return False
    src = source_hash(orig)
    return all(is_current(h[lv], src) for h in have for lv in need if lv in h)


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
