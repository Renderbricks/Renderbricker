"""Linked originals (library overrides, plan 2026-12-11): a part whose mesh is linked from another file (a linked
rig with a library override) cannot take creases or the copies' bookkeeping on that mesh. Where the scope is
collected, each linked mesh gets a local stand-in - an exact copy, marked with the linked mesh's name, its library
and its fingerprint - and its objects are pointed to it. From there the stand-in is the original for the whole
pipeline (copies, levels, workers, cache). Remove puts the objects back on the linked mesh. The linked file is never
written."""
import os

import bpy

from . import copies

LINKED_LIB, LINKED_SRC = "rb_linked_lib", "rb_src"   # library.filepath as stored; source_hash of the linked mesh
LINKED_KEYS = (copies.STAND_IN, LINKED_LIB, LINKED_SRC)      # Remove leaves these on a stand-in that stays
LINKED_CHANGED = [False]   # stand-ins were made, refreshed or assigned that the file on disk does not have yet
LINKED_REPORT = {"parts": 0, "skipped": 0, "copies": 0}      # of the last stand_ins call


def _strip(me):
    for k in [k for k in me.keys() if k.startswith("rb_")]:
        del me[k]


def stand_ins(users):
    """{original: objects} -> the same with every linked original replaced by its local stand-in. A scene without
    a linked mesh in scope and without a stand-in gets its argument back unchanged."""
    LINKED_REPORT.update(parts=0, skipped=0, copies=0)
    have = {(m[copies.STAND_IN], m.get(LINKED_LIB)): m for m in bpy.data.meshes if copies.is_stand_in(m)}
    if not have and not any(ob.data.library is not None for obs in users.values() for ob in obs):
        return users
    refs = {o.override_library.reference for o in bpy.data.objects
            if o.library is None and o.override_library is not None}
    out = {}
    for orig, obs in users.items():
        for ob in obs:
            me = ob.data
            if me.library is None:                     # a local part - or already on a stand-in or its copy
                out.setdefault(orig, []).append(ob)
            elif ob.library is not None:               # a linked object cannot take another mesh
                LINKED_REPORT["skipped"] += ob not in refs
            elif me.get("rb_original"):                # a copy inside a converted asset (approach 2, rejected)
                LINKED_REPORT["copies"] += 1
            else:
                key = (me.name, me.library.filepath)
                s = have.get(key)
                if s is None:
                    s = have[key] = me.copy()          # local, Blender's unique local name, materials kept
                    _strip(s)
                    s[copies.STAND_IN], s[LINKED_LIB], s[LINKED_SRC] = me.name, key[1], copies.source_hash(me)
                ov = ob.override_library
                if ov is not None and ov.is_system_override:
                    ov.is_system_override = False      # what Shift-click in the Outliner does (rna_ID.cc:2238)
                ob.data = s
                LINKED_CHANGED[0] = True
                out.setdefault(s, []).append(ob)
    for s in [m for m in out if copies.is_stand_in(m)]:           # the asset changed since (UPDATES #18 path)
        src = linked_mesh_of(s, out[s])
        if src is not None and s.get(LINKED_SRC) != copies.source_hash(src):
            new = refresh_stand_in(s, src)
            out = {(new if m == s else m): obs for m, obs in out.items()}
            LINKED_CHANGED[0] = True
    LINKED_REPORT["parts"] = sum(len(obs) for m, obs in out.items() if copies.is_stand_in(m))
    return out


def _usable(me):
    return me is not None and me.library is not None and not getattr(me, "is_missing", False)


def linked_mesh_of(stand_in, obs=()):
    """The linked mesh a stand-in stands for: by its marks, else through an override's reference (heals a library
    path gone stale when the scene was saved elsewhere), else linked again from the file (a local object on a
    linked mesh was its last user). None when it cannot be found - the stand-in then stays like a local import."""
    name, path = stand_in[copies.STAND_IN], stand_in.get(LINKED_LIB, "")
    try:
        me = bpy.data.meshes.get((name, path))
    except (KeyError, TypeError):
        me = None
    if _usable(me):
        return me
    for ob in obs:
        ov = ob.override_library
        ref = ov.reference if ov is not None else None
        me = getattr(ref, "data", None)
        if _usable(me) and me.name == name:
            stand_in[LINKED_LIB] = me.library.filepath
            return me
    if path and os.path.isfile(bpy.path.abspath(path)):
        with bpy.data.libraries.load(bpy.path.abspath(path), link=True, relative=path.startswith("//")) as (src, dst):
            dst.meshes = [name] if name in src.meshes else []
        me = dst.meshes[0] if dst.meshes else None
        if _usable(me):
            stand_in[LINKED_LIB] = me.library.filepath
            return me
    return None


def refresh_stand_in(stand_in, linked):
    """The asset's mesh changed: a fresh copy of it takes over the stand-in's users, name and marks; the copies,
    whose rb_src no longer matches, are baked again by the next conversion. Returns the new stand-in."""
    name, fake = stand_in.name, stand_in.use_fake_user
    marks = {k: stand_in[k] for k in stand_in.keys() if k.startswith("rb_")}    # rb_view, rb_render, the three
    new = linked.copy()
    _strip(new)
    for k, v in marks.items():
        new[k] = v
    new[LINKED_LIB], new[LINKED_SRC] = linked.library.filepath, copies.source_hash(linked)
    new.use_fake_user = fake
    stand_in.user_remap(new)                           # objects on the stand-in, a master object
    bpy.data.meshes.remove(stand_in)
    new.name = name                                    # free again: the copies' rb_original stays right
    return new


def restore_linked(stand_in, obs):
    """Objects on a stand-in back to the linked mesh. Returns (objects moved back, objects left on the stand-in)."""
    found = linked_mesh_of(stand_in)
    back = kept = 0
    for ob in obs:
        me = found or linked_mesh_of(stand_in, (ob,))
        if me is None:
            kept += 1
            continue
        found = found or me
        ob.data = me
        back += 1
    return back, kept


def _n(k, one, many):
    return f"{k} {one if k == 1 else many}"


def linked_text():
    """The linked parts of the last stand_ins call for the summary; "" when there were none."""
    r = LINKED_REPORT
    out = []
    if r["parts"]:
        out.append(f"{_n(r['parts'], 'linked part', 'linked parts')} converted")
    if r["skipped"]:
        out.append(f"{_n(r['skipped'], 'linked part', 'linked parts')} without a library override skipped")
    if r["copies"]:
        out.append(f"{_n(r['copies'], 'linked part', 'linked parts')} already subdivided in their asset skipped")
    return ", ".join(out)
