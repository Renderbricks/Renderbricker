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
# the library's file as an absolute path: Save As remaps Library.filepath, not a string of ours - after a move the
# stored relative path would name another file of the same name
LINKED_ABS = "rb_linked_abs"
LINKED_KEYS = (copies.STAND_IN, LINKED_LIB, LINKED_SRC, LINKED_ABS)  # Remove leaves these on a stand-in that stays
LINKED_CHANGED = [False]   # stand-ins were made, refreshed or assigned that the file on disk does not have yet
LINKED_REPORT = {"parts": 0, "skipped": 0, "copies": 0, "finished": 0}      # of the last stand_ins call (finished: the
#                                                                           operator counts them, targets leaves them out)
# on the mesh of a part that was subdivided in another scene and appended here: the name of its import there
FINISHED = "rb_finished"


def is_finished(me):
    """A part subdivided in another scene and appended to this one: complete, without its import (settle_arrivals)."""
    return me is not None and bool(me.get(FINISHED))


def settle_arrivals():
    """A converted model that was linked or appended from another file (UPDATES #94) - after loading, after an arrival
    and before Apply and Remove. Returns (meshes marked, objects removed).

    Appended: the parts come as meshes of this file with their marks, but without their imports. Read as copies of
    this scene they were converted a second time and deleted with it, or took the colour of an import here that has
    the same name (measured with 1.7.2). They are finished parts: the mark rb_original becomes FINISHED, the name of
    a copy is free again, and everything that converts passes them over. The import without logos or studs of a part
    that was not converted (copies.level0) is an import like any other from now on.

    Linked: Blender puts one more object per part at the 3D cursor, showing the mesh in the model's cache file
    (blendfile_link_append.cc: it takes the reference of a library override for a mesh nobody uses). Those go."""
    from . import cache  # noqa: PLC0415 cache is a later module of the chain
    refs = {m.override_library.reference for m in bpy.data.meshes
            if m.library is not None and m.override_library is not None and m.get("rb_original")}
    cache.FOREIGN_LIBS.clear()
    cache.FOREIGN_LIBS.update(_abs(lib.filepath) for lib in {m.library for m in refs if m is not None} - {None})
    loose = [o for o in bpy.data.objects if o.library is None and o.override_library is None and o.type == 'MESH'
             and o.data in refs and o.name.startswith(o.data.name)] if refs else []
    if loose:
        bpy.data.batch_remove(loose)
    shown = {o.data for o in bpy.data.objects if o.library is None and o.type == 'MESH' and o.data is not None
             and o.data.library is None and o.data.get("rb_original")}
    came = _arrived(shown, cache) if shown else []
    if not came:
        return 0, len(loose)
    tied = [me for me in came if me.override_library is not None]      # appended without "Localize All": still tied to
    if tied:                                                           # that cache file
        came = [me for me in came if me.override_library is None] + cache.localize(tied)
    done = []
    for me in came:
        name, me.use_fake_user = me["rb_original"], False
        if copies.is_level0(me):
            _strip(me)
            me.name = name
            continue
        del me["rb_original"]
        me[FINISHED], me.name = name, f"{name} subdivided"
        done.append(me)
    cache.clear_slots(done, [o for o in bpy.data.objects if o.library is None and o.type == 'MESH'
                             and is_finished(o.data)])
    return len(done), len(loose)


def _arrived(shown, cache):
    """Those of the copies `shown` that were not made in this file. The name says little: a scene on Plain or Off
    leaves the names of the other versions free, a renamed import leaves its copies the old one.
    A copy of a cache file is this scene's when it comes from the library the imports here hold their copies of
    (cache.CACHE_KEEP: pointers, an appended part brings neither). A copy in the file itself has the fake user every
    copy gets when it is made, and which Blender takes away from whatever is linked or appended (readfile.cc,
    read_id_in_lib) - unless the user made it single user: then it equals a copy of this scene or its import."""
    local = [m for m in bpy.data.meshes if m.library is None]
    imports = {m.name: m for m in local if not m.get("rb_original")}
    homes = {me.override_library.reference.library for m in imports.values() for k in m.keys()
             if k.startswith(cache.CACHE_KEEP) and (me := m[k]) is not None
             and me.override_library is not None and me.override_library.reference is not None}
    named = {m.get(k) for m in local for k in ("rb_view", "rb_render")} - {None, ""}     # also by a renamed import

    def ours(me):
        if me.override_library is not None:
            return me.override_library.reference is None or me.override_library.reference.library in homes
        return me.use_fake_user and (me["rb_original"] in imports or copies.is_level0(me)
                                     or copies.base_name(me.name) in named)

    came = [me for me in shown if not ours(me)]
    if not came:
        return []
    known = {}                                  # import's name -> [(bake, materials)] of this scene's copies
    for m in local:
        if m.get("rb_original") and ours(m):
            known.setdefault(m["rb_original"], []).append((m.get("rb_src"), list(m.materials)))

    def equal(me):
        orig = imports.get(me["rb_original"])
        if me.override_library is not None or orig is None:
            return False
        mats = list(me.materials)
        return (me.get("rb_src"), mats) in known.get(orig.name, ()) \
            or (mats == list(orig.materials) and me.get("rb_src") == copies.source_hash(orig))
    return [me for me in came if not equal(me)]


def _abs(path, lib=None):
    """A library path as a comparable absolute file path."""
    return os.path.normcase(os.path.normpath(bpy.path.abspath(path, library=lib)))


def _file_of(stand_in):
    """The asset file a stand-in stands for (absolute)."""
    return stand_in.get(LINKED_ABS) or _abs(stand_in.get(LINKED_LIB, ""))


def _mark(s, me):
    """The linked mesh's name, library and fingerprint on its stand-in."""
    s[copies.STAND_IN], s[LINKED_LIB], s[LINKED_SRC] = me.name, me.library.filepath, copies.source_hash(me)
    s[LINKED_ABS] = _abs(me.library.filepath)


def _strip(me):
    for k in [k for k in me.keys() if k.startswith("rb_")]:
        del me[k]


def stand_ins(users):
    """{original: objects} -> the same with every linked original replaced by its local stand-in. A scene without
    a linked mesh in scope and without a stand-in gets its argument back unchanged."""
    LINKED_REPORT.update(parts=0, skipped=0, copies=0, finished=0)
    have = {(m[copies.STAND_IN], _file_of(m)): m for m in bpy.data.meshes if copies.is_stand_in(m)}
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
            elif me.get("rb_original"):                # a copy in a model converted in its own file: skipped, counted
                LINKED_REPORT["copies"] += 1
            else:
                key = (me.name, _abs(me.library.filepath))
                s = have.get(key)
                if s is None:
                    s = have[key] = me.copy()          # local, Blender's unique local name, materials kept
                    _strip(s)
                    _mark(s, me)
                elif s.get(LINKED_LIB) != me.library.filepath:     # the scene was saved elsewhere
                    s[LINKED_LIB] = me.library.filepath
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
            from . import logos  # noqa: PLC0415 logos imports this module: its import without logos follows (rb_src)
            logos.sync_level0([(new, out[new])])
    LINKED_REPORT["parts"] = sum(len(obs) for m, obs in out.items() if copies.is_stand_in(m))
    return out


def _usable(me):
    return me is not None and me.library is not None and not getattr(me, "is_missing", False)


def linked_mesh_of(stand_in, obs=()):
    """The linked mesh a stand-in stands for: a linked mesh of its name from its asset file (compared as absolute
    files: Save As remaps Library.filepath, not our marks), else through an override's reference (heals a stale
    file), else linked again from the asset file (a local object on a linked mesh was its last user). Never from a
    relative path resolved anew - after a move it names another file of the same name. None when it cannot be
    found - the stand-in then stays like a local import."""
    name, path, where = stand_in[copies.STAND_IN], stand_in.get(LINKED_LIB, ""), _file_of(stand_in)
    for me in bpy.data.meshes:
        if me.name == name and _usable(me) and _abs(me.library.filepath) == where:
            stand_in[LINKED_LIB] = me.library.filepath
            return me
    for ob in obs:
        ov = ob.override_library
        ref = ov.reference if ov is not None else None
        me = getattr(ref, "data", None)
        if _usable(me) and me.name == name:
            _mark_place(stand_in, me)
            return me
    if where and os.path.isfile(where):
        with bpy.data.libraries.load(where, link=True, relative=path.startswith("//")) as (src, dst):
            dst.meshes = [name] if name in src.meshes else []
        me = dst.meshes[0] if dst.meshes else None
        if _usable(me):
            _mark_place(stand_in, me)
            return me
    return None


def _mark_place(stand_in, me):
    stand_in[LINKED_LIB], stand_in[LINKED_ABS] = me.library.filepath, _abs(me.library.filepath)


def refresh_stand_in(stand_in, linked):
    """The asset's mesh changed: a fresh copy of it takes over the stand-in's users, name and marks; the copies,
    whose rb_src no longer matches, are baked again by the next conversion. Returns the new stand-in."""
    name, fake = stand_in.name, stand_in.use_fake_user
    marks = {k: stand_in[k] for k in stand_in.keys() if k.startswith("rb_")}    # rb_view, rb_render, the three
    new = linked.copy()
    _strip(new)
    for k, v in marks.items():
        new[k] = v
    _mark(new, linked)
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
    if r["finished"]:
        out.append(f"{_n(r['finished'], 'part', 'parts')} already subdivided in another scene skipped")
    return ", ".join(out)
