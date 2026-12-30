"""The cache file next to the scene: write, link (library overrides), move, copy, embed, remove."""
import bpy, json, os, queue, shutil, subprocess, tempfile, threading, time, types
from . import colors, config, copies, linked, workscene


# ---------------------------------------------------------------- cache file (run 62)
# The copies are 20x the import (Dungeon: 2.7 GB file for a 152 MB import). With the cache they
# live in a .blend next to the scene, linked as a library (relative path): the scene file stays
# about as large as the import and saves fast; render memory stays one copy per mesh.
# Linked meshes are read-only and would bring their own copies of the materials, so the copies
# are written with placeholder materials (SLOT), and a library override per linked copy carries the
# materials of the original (write_cache_steps); the objects keep the materials on their mesh.
# A linked mesh nobody uses is not kept when the scene is saved: the original holds it by an
# ID property.
CACHE_KEEP = "rb_keep_L"


# Placeholders (UPDATES #94, issue #6). Blender records an override's materials and puts them on the mesh by itself
# when the scene is opened, linked or appended, with or without this add-on - but it passes over a slot that is empty
# in the cache file (rna_mesh.cc, rna_Mesh_materials_override_apply). So every slot there holds a material without a
# look, one per slot index for all copies: it replaces every slot with the same material, one for all would give a part
# of several colours a single one. The dot hides them in Blender's material lists.
# Blender finds the slot by a pointer that keeps nothing alive: what is linked or appended has to bring the placeholders
# along. The objects hold them by ID properties (hold_slots) - an override mesh loses its properties when the file is
# opened again, and with them the materials from the second save on (run link_append_261230).
SLOT = ".rb_slot_"
SLOT_HOLD = "rb_slot_"


FOREIGN_LIBS = set()      # absolute files of cache libraries that belong to a linked model (linked.settle_arrivals)


CACHE_DEBUG = False


LINK_RATE = [80e6]        # bytes per second linking a cache file, measured on each link (run 70)


CACHE_WRITTEN = [None]    # copies the parallel run already put into the cache (run 66)


def cache_path_for(blend, tag=None):
    """<scene>_rbcache.blend next to the scene (run 62; the version belongs in the scene name,
    a cache belongs to exactly one scene file)."""
    return os.path.splitext(blend)[0] + copies.CACHE_TAIL


def _is_copy(m):
    # a copy's name ends in " L<level>"; a linked asset's mesh named by its part number alone ("3070") is none
    return bool(m.get("rb_original")) or _level_of(copies.base_name(m.name)) is not None


def _cache_libraries():
    seen = set()
    foreign = {lib for lib in bpy.data.libraries if linked._abs(lib.filepath) in FOREIGN_LIBS} if FOREIGN_LIBS else ()
    for m in bpy.data.meshes:
        lib = None
        if m.library is None and m.override_library is not None and _is_copy(m):
            ref = m.override_library.reference
            lib = ref.library if ref is not None else None
        elif (m.library is not None and not m.is_library_indirect and _is_copy(m)
              and m.library.filepath.lower().endswith(copies.CACHE_TAIL)
              and m.library not in foreign):
            lib = m.library
        if lib is not None and lib not in seen:
            seen.add(lib)
            yield lib


def cache_libraries():
    """The libraries this scene's copies are linked from, in the order found: where the reference of a local override
    of a copy lies; and a file named *_rbcache.blend whose copies are linked directly (ID.is_library_indirect False:
    a missing cache file's placeholders, a scene of before the overrides) - not the cache of a linked model."""
    return list(_cache_libraries())


def cache_library():
    """The library the copies are linked from (None without a cache): the first of cache_libraries."""
    return next(_cache_libraries(), None)


def cache_state():
    """(library, its file, the file it should be next to the scene, file exists) or None."""
    lib = cache_library()
    if lib is None:
        return None
    cur = os.path.abspath(bpy.path.abspath(lib.filepath))
    want = os.path.abspath(cache_path_for(bpy.data.filepath)) if bpy.data.filepath else cur
    if os.path.normcase(cur) == os.path.normcase(want):
        want = cur                           # the same file: compared without case (Windows)
    return lib, cur, want, os.path.exists(cur)


def relink_cache(lib, path):
    """Point the cache library to `path` (relative to the scene) and read it again."""
    lib.filepath = bpy.path.relpath(path) if bpy.data.filepath else path
    lib.reload()
    override_materials()                 # the overrides lose their materials on a reload


def move_cache():
    """The cache file next to the scene under the scene's name, the link updated (run 63: after
    Save As under another name or in another folder). Returns (old path, new path)."""
    return run_steps(move_cache_steps())


MOVE_CHUNK = 16 << 20       # bytes copied per step when the cache moves to another drive


def move_cache_steps():
    """move_cache as steps (fraction, text) for the bar (maintainer 2026-11-15: real progress instead of a fixed
    50 %): on the same drive the file is renamed at once; to another drive it is copied in pieces - the bar follows
    the bytes - and the old file goes after the copy; then the link (one call of Blender, the text says how long).
    Returns (old path, new path)."""
    st = cache_state()
    if st is None:
        raise RuntimeError("no cache file linked")
    lib, cur, want, exists = st
    if cur == want:
        return cur, want
    share = 0.0                              # of the bar for the copy
    if exists:
        if os.path.exists(want):
            os.remove(want)                  # the caller confirmed replacing it
        yield 0.0, "moving the cache file"
        try:
            os.replace(cur, want)            # want keeps the case of the scene name
        except OSError:                      # another drive: copy, then delete
            share, tmp = 0.8, want + ".moving"
            total = max(1, os.path.getsize(cur))
            job = {"done": 0, "error": None, "stop": False}

            def copy():                      # a plain file copy in a thread: it goes on while Blender redraws
                try:
                    with open(cur, "rb") as fi, open(tmp, "wb") as fo:
                        while not job["stop"]:
                            b = fi.read(MOVE_CHUNK)
                            if not b:
                                break
                            fo.write(b)
                            job["done"] += len(b)
                except Exception as e:
                    job["error"] = e

            thread = threading.Thread(target=copy, daemon=True)
            thread.start()
            try:
                while thread.is_alive():
                    done = job["done"]
                    yield share * done / total, f"moving the cache file {done / 1e9:.1f} / {total / 1e9:.1f} GB"
                    thread.join(0.02)
                if job["error"] is not None:
                    raise job["error"]
                done = job["done"]
                yield share, f"moving the cache file {done / 1e9:.1f} / {total / 1e9:.1f} GB"
                shutil.copystat(cur, tmp)
                os.replace(tmp, want)
            except BaseException:            # GeneratorExit too: no half file left
                job["stop"] = True
                thread.join()
                if os.path.exists(tmp):
                    os.remove(tmp)
                raise
            os.remove(cur)
    elif not os.path.exists(want):
        raise RuntimeError(f"cache file not found: {cur}")
    yield share, _link_text(want) + " ..."
    relink_cache(lib, want)
    return cur, want


def _link_text(path):
    try:
        est = os.path.getsize(path) / LINK_RATE[0]
    except OSError:
        return "linking the cache file"
    return f"linking the cache file (about {est:.0f} s)" if est >= 3 else "linking the cache file"


def relink_cache_on_load():
    """After loading: the linked cache file is gone, but <scene>_rbcache.blend lies next to the
    scene (both moved or renamed in the Explorer) - link that one. Returns True if relinked."""
    st = cache_state()
    if st is None or st[3] or not bpy.data.filepath:
        return False
    if os.path.exists(st[2]):
        relink_cache(st[0], st[2])
        return True
    return False


def processed_originals():
    return [m for m in bpy.data.meshes if m.library is None and not m.get("rb_original")
            and (m.get("rb_view") or m.get("rb_render") or copies.all_copies(m))]


def _users_of(orig):
    return [o for o in bpy.data.objects if o.type == 'MESH' and o.data is not None
            and (o.data == orig or (o.data.get("rb_original") == orig.name and not copies.is_foreign_copy(o.data)))]


def keep_key(cp):
    """The property of an original that holds this copy of the cache in the file (CACHE_KEEP): its level, then N for
    the Plain version, S for the Off version."""
    return f"{CACHE_KEEP}{int(cp['rb_level'])}{('', 'N', 'S')[copies.stud_state(cp)]}"


def pending_copies():
    """Copies that lie in the scene file itself, not in a cache file."""
    return any(copies.is_subdivided(m) and m.library is None and m.override_library is None for m in bpy.data.meshes)


def materials_to_mesh(ob, orig):
    """The object's slots take the materials from the mesh again; a slot with a Color Shelf copy
    (colors.slot_copies) keeps the copy on the object (UPDATES #82)."""
    colors.apply_slots(ob, orig, others=True)


def run_steps(gen, wait=0.2):
    """Run a step generator to its end (headless, scripts); it yields (fraction, text[, waiting])
    and returns its result. waiting: nothing to do but wait for a helper process."""
    try:
        while True:
            st = next(gen)
            if len(st) > 2 and st[2]:
                time.sleep(wait)
    except StopIteration as e:
        return e.value


def write_cache(path, files=(), fresh=()):
    return run_steps(write_cache_steps(path, files, fresh))


def write_cache_steps(path, files=(), fresh=()):
    """Generator of write_cache (run 69): yields (fraction, text[, waiting]) between short pieces
    of work so the add-on can show a progress bar; the helper Blender runs in the background.
    files: .blend files with new copies (the workers' parts), fresh: their (original, level)
    keys - they go into the cache without being loaded into this file (run 66: loading 5,538
    copies into the open Dungeon took 134 s, writing them again 65 s).
    All copies in use (the viewport and render level of every processed mesh) into the cache
    at `path`, then linked back as library overrides. Returns the number of copies.
    The objects keep the materials on their mesh: the override of each copy carries the
    original's materials (with object-level materials Cycles stopped sharing a mesh between
    objects - Dungeon ran out of GPU memory, run 64/65). One pass over meshes and objects; copies
    of an earlier cache that stay are carried over by a helper Blender (run 62).

    The phases, each a function below, hand their results on in one namespace `c`:
    _index (read the scene) -> _objects_to_originals -> _sort_copies (new, to drop, to carry over)
    -> _write_file_steps (the file, next to its place) -> _remove_copies -> _link_steps (the file
    at its place, linked) -> _override_steps (overrides, materials, objects back on their copies).
    Stopped (Esc closes the generator) or failed while the file is written, the scene is as before (_put_back);
    stopped once the file is there, the rest runs to its end - without its copies the scene would show the imports."""
    c = types.SimpleNamespace(path=path, files=files, tmp=path + ".writing", T=[time.time()])
    yield (0.0, "preparing the cache file")
    _index(c)
    try:
        _objects_to_originals(c)
        _mark(c, "objects to originals")
        _sort_copies(c, fresh)
        yield (0.05, "writing the cache file")
        yield from _write_file_steps(c)
        _mark(c, "write")
        yield (0.76, "writing the cache file")
    except BaseException:                   # GeneratorExit too
        _put_back(c)
        raise
    rest = _take_file_steps(c)
    try:
        for st in rest:
            yield st
    except GeneratorExit:
        for _st in rest:
            pass
        raise
    return len(c.names)


def _take_file_steps(c):
    """Phases 5 to 7: this scene takes its copies from the file that was written."""
    path = c.path
    _remove_copies(c)
    _mark(c, "remove")
    if not c.names:
        _back_on_level0(c)
        return
    os.replace(c.tmp, path)
    refs_new = yield from _link_steps(c)
    _mark(c, "link")
    yield from _override_steps(c, refs_new)
    _mark(c, "overrides")


def _put_back(c):
    """The run ended before the file was there: every object shows its copy again, the imports hold their copies of
    the earlier cache, the new copies have their materials, nothing half written is left."""
    for ob, me in c.before:
        ob.data = me
    for orig, key, me in c.held:
        orig[key] = me
    originals = {orig.name: orig for orig in c.origs}
    for cp in getattr(c, "new", ()):
        for i, mt in enumerate(originals[cp["rb_original"]].materials):
            if i < len(cp.materials):
                cp.materials[i] = mt
        for i, mt in enumerate(cp.materials):
            if is_placeholder(mt):
                cp.materials[i] = None
    drop_placeholders()
    for f in (c.tmp, c.tmp + "@"):
        if os.path.exists(f):
            os.remove(f)


def is_placeholder(mt):
    return mt is not None and mt.name.startswith(SLOT)


def fill_slots(meshes):
    """Every material slot of these local meshes gets the placeholder of its index; placeholders that came along with
    copies of another file go."""
    slots = {}
    for me in meshes:
        for i in range(len(me.materials)):
            if i not in slots:
                slots[i] = bpy.data.materials.get((f"{SLOT}{i}", None)) or bpy.data.materials.new(f"{SLOT}{i}")
            me.materials[i] = slots[i]
    drop_placeholders(set(slots.values()))


def drop_placeholders(keep=()):
    """The placeholders of this file itself go (they lie in the cache file)."""
    gone = [m for m in bpy.data.materials if m.library is None and is_placeholder(m) and m not in keep]
    if gone:
        bpy.data.batch_remove(gone)


def hold_slots():
    """Every object that shows a copy of the cache holds the placeholders of its slots, so that they come along when it
    is linked or appended. After the cache file is linked and before every save (parts duplicated or switched on
    meanwhile, library overrides that lost their properties). Returns the number of objects."""
    slots, n = {}, 0
    for ob in bpy.data.objects:
        me = ob.data
        if ob.type != 'MESH' or ob.library is not None or me is None or me.library is not None:
            continue
        have = slots.get(me)
        if have is None:
            ref = me.override_library.reference if me.override_library is not None else None
            have = slots[me] = [(f"{SLOT_HOLD}{i}", mt) for i, mt in enumerate(ref.materials) if is_placeholder(mt)] \
                if ref is not None and me.get("rb_original") else []
        for key, mt in have:
            if ob.get(key) != mt:
                ob[key] = mt
        n += bool(have)
    return n


def _release_slots(ob):
    for k in [k for k in ob.keys() if k.startswith(SLOT_HOLD)]:
        del ob[k]


def clear_slots(meshes, obs):
    """Appended copies (linked.settle_arrivals): a slot that was empty in the import is empty again, the objects hold
    nothing, and the placeholders that came along go."""
    for me in meshes:
        for i, mt in enumerate(me.materials):
            if is_placeholder(mt):
                me.materials[i] = None
    for ob in obs:
        _release_slots(ob)
    drop_placeholders()


def slots_missing():
    """The cache file was written before the placeholders: its copies have empty slots. All of a file are of one kind,
    the first with a slot tells."""
    for me in bpy.data.meshes:
        ref = me.override_library.reference if me.library is None and me.override_library is not None else None
        if ref is None or not me.get("rb_original") or getattr(ref, "is_missing", False) or not len(ref.materials):
            continue
        return any(mt is None for mt in ref.materials)
    return False


def _back_on_level0(c):
    """The objects that showed the import without logos or studs show it again (_objects_to_originals put them on
    the import)."""
    for orig in c.origs:
        for ob in c.users[orig.name]:
            if ob.name in c.zero and (z := copies.level0(orig, c.zero[ob.name])) is not None:
                ob.data = z


def _mark(c, what):
    """Time of a phase of write_cache_steps for the console (CACHE_DEBUG)."""
    if CACHE_DEBUG:
        print(f"CACHETIME {what} {time.time() - c.T[0]:.1f} s", flush=True)
    c.T[0] = time.time()


def _level_of(name):
    """The level in the name of a copy ('3001 L2' -> 2), None without one."""
    tail = name.rsplit(" L", 1)[-1] if " L" in name else ""
    return int(tail) if tail.isdigit() else None


def _index(c):
    """Phase 1 of write_cache_steps: reads the scene, changes nothing. Adds copies_of {original name: its
    copies}, origs (the processed originals), users {original name: its objects}, shown {object name: (the
    level it shows now, its stud state)}, want {original name: {'view' / 'render': level}} and vers {original
    name: the versions in use - their stud states, 0 Logo, 1 Plain, 2 Off (logos.py)}, zero {object name: the state
    of the import without logos or studs it shows (copies.level0) - that mesh stays in the scene file}."""
    # indexes: copies and objects per original (local data-blocks; linked ones are references)
    copies_of, local = {}, {}
    libs = set(cache_libraries())
    for m in bpy.data.meshes:
        if m.library is not None and m.library not in libs:     # a linked model's own meshes (is_foreign_copy)
            continue
        name = m.get("rb_original")
        if name:
            if copies.is_subdivided(m):         # the import without logos stays in the scene file: never written,
                copies_of.setdefault(name, []).append(m)    # dropped, carried over or linked
        elif m.library is None:
            local[m.name] = m
    origs = [m for n, m in local.items() if n in copies_of or m.get("rb_view") or m.get("rb_render")]
    users = {orig.name: [] for orig in origs}
    for ob in bpy.data.objects:
        if ob.type == 'MESH' and ob.data is not None and not copies.is_foreign_copy(ob.data):
            key = ob.data.get("rb_original") or ob.data.name
            if key in users and (ob.data.get("rb_original") or ob.data == local.get(key)):
                users[key].append(ob)
    # what every object shows now: its original (0) or a copy of a level - kept as it is
    shown = {ob.name: ((int(ob.data["rb_level"]), copies.stud_state(ob.data)) if ob.data.get("rb_original") else
                       (-1 if ob.get("rb_show_view") else 0, copies.stud_state(ob)))
             for obs in users.values() for ob in obs}
    vers = {}
    for name, obs in users.items():             # the version that serves each object: its state or the next lower
        there = {copies.stud_state(cp) for cp in copies_of.get(name, ())}
        vers[name] = {max((t for t in there if t <= shown[ob.name][1]), default=copies.LOGO) for ob in obs} \
            or {copies.LOGO}
    want = {}
    for orig in origs:
        want[orig.name] = {}
        for w in ("view", "render"):
            cp = copies.copy_of(orig, w)
            lv = int(cp["rb_level"]) if cp is not None else _level_of(orig.get(f"rb_{w}", ""))
            if lv:
                want[orig.name][w] = lv
    c.copies_of, c.origs, c.users, c.shown, c.want, c.vers = copies_of, origs, users, shown, want, vers
    c.zero = {ob.name: copies.stud_state(ob.data) for obs in users.values() for ob in obs
              if copies.is_level0(ob.data)}
    c.before = [(ob, ob.data) for obs in users.values() for ob in obs]          # for _put_back
    c.held = [(orig, k, orig[k]) for orig in origs for k in orig.keys() if k.startswith(CACHE_KEEP)]


def _objects_to_originals(c):
    """Phase 2: every object back on its original with the materials on the mesh, the holds of an earlier
    cache released - from here to _override_steps the scene shows the originals."""
    origs, users = c.origs, c.users
    for orig in origs:
        for ob in users[orig.name]:
            materials_to_mesh(ob, orig)         # also 1.9.0/1.9.1 scenes
            ob.data = orig
        for k in [k for k in orig.keys() if k.startswith(CACHE_KEEP)]:
            del orig[k]


def _sort_copies(c, fresh):
    """Phase 3: which copies go where. Adds new (baked here, to write), drop (local, of a level nobody wants),
    old (overrides and links of an earlier cache), carry {earlier cache file: names of the copies to take
    over}, names (every copy the new cache file holds) and link (those of them this scene links: the versions in
    use). The new copies get their cache name and the placeholders in their material slots."""
    copies_of, want = c.copies_of, c.want
    fresh = set(fresh)
    # new copies (local, baked here) to write; copies of an earlier cache (overrides or linked)
    # to carry over from their file
    new, drop, old = [], [], []
    for name, cps in copies_of.items():
        levels = set(want.get(name, {}).values())
        for cp in cps:
            if cp.library is None and cp.override_library is None:
                (new if int(cp.get("rb_level", 0)) in levels else drop).append(cp)
            else:
                old.append(cp)
    def ver(cp):
        return cp["rb_original"], int(cp["rb_level"]), copies.stud_state(cp)

    have_new = {ver(cp) for cp in new} | {(o, lv, copies.LOGO) for o, lv in fresh}
    carry, keys = {}, set(have_new)
    carried = []
    for cp in old:
        ref = cp.override_library.reference if cp.override_library is not None else cp
        if ref is None or ref.library is None or getattr(ref, "is_missing", False):
            continue
        key = ver(cp)
        if key not in keys and key[1] in set(want.get(key[0], {}).values()):
            keys.add(key)
            carry.setdefault(bpy.path.abspath(ref.library.filepath), []).append(ref.name)
            carried.append((key, ref))
    # a copy with stud logos nobody shows lies in the earlier file only, not linked: it goes along with its version
    # without (both are of one bake) - with the weld method it costs minutes to make again, not seconds
    for (o, lv, st), ref in carried:
        if st and (o, lv, copies.LOGO) not in keys:
            keys.add((o, lv, copies.LOGO))
            carry[bpy.path.abspath(ref.library.filepath)].append(copies.copy_name(o, lv))
    for cp in new:
        cp.name = copies.copy_name(*ver(cp))
    fill_slots(new)                          # the overrides get the materials in this file
    names = ({cp.name for cp in new} | {n for ns in carry.values() for n in ns}
             | {copies.copy_name(o, lv) for o, lv in fresh})
    # linked are the versions in use, and the copy with logos of a part that has no version without
    idle = {copies.copy_name(o, lv, v) for o, lv, v in keys
            if v not in c.vers.get(o, {copies.LOGO})
            and (v or any((o, lv, t) in keys for t in (copies.PLAIN, copies.OFF)))}
    c.new, c.drop, c.old, c.carry, c.names, c.link = new, drop, old, carry, names, names - idle


def _write_file_steps(c):
    """Phase 4 (generator): the cache file at c.tmp. New copies alone are written from this Blender in one
    call; with parts of workers (c.files) or copies to carry over, a helper Blender joins them in the
    background (headless --merge-cache) while this one yields the progress."""
    new, carry, files, tmp = c.new, c.carry, c.files, c.tmp
    # the compressed write is one call without progress (Dungeon 39 s, the text is on screen).
    # Tried in run 69: uncompressed to the temp folder + the helper compressing in the
    # background - progress all the way, but 82 s instead of 65 s: the direct call stays.
    if new and not carry and not files:
        bpy.data.libraries.write(tmp, set(new), fake_user=True, compress=True)   # one call, no progress inside
    elif new or carry or files:
        part = os.path.join(tempfile.gettempdir(), f"rb_cache_new_{os.getpid()}.blend")
        if new:
            bpy.data.libraries.write(part, set(new), fake_user=True, compress=False)
        job = os.path.join(tempfile.gettempdir(), f"rb_cache_job_{os.getpid()}.json")
        sources = ([part] if new else []) + list(files)
        json.dump({"out": tmp, "new": sources, "carry": carry}, open(job, "w", encoding="utf-8"))
        # size of the result, estimated: new parts are written uncompressed (~1/4 when
        # compressed), carried copies are a share of their compressed cache file
        est = 0.25 * sum(os.path.getsize(f) for f in sources if os.path.exists(f))
        for lib_path, ns in carry.items():
            n_lib = sum(1 for m in bpy.data.meshes if m.library is not None
                        and bpy.path.abspath(m.library.filepath) == lib_path) or len(ns)
            est += os.path.getsize(lib_path) * len(ns) / n_lib if os.path.exists(lib_path) else 0
        est = max(est, 1.0)
        n_src = len(sources) + len(carry)
        proc = subprocess.Popen([bpy.app.binary_path, "-b", "--factory-startup", "--python",
                                 config.ENTRY, "--", "--merge-cache", job],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace",
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        q, tail = queue.Queue(), []
        threading.Thread(target=lambda: [q.put(x) for x in proc.stdout], daemon=True).start()
        loaded = 0
        try:
            while proc.poll() is None or not q.empty():
                while not q.empty():
                    line = q.get()
                    tail.append(line)
                    if line.startswith("MERGELOADED"):
                        loaded += 1
                size = max((os.path.getsize(f) for f in (tmp, tmp + "@") if os.path.exists(f)), default=0)
                if size:
                    yield (0.35 + 0.4 * min(0.98, size / est), f"writing the cache file {size / 1e9:.2f} GB", True)
                else:
                    yield (0.05 + 0.3 * loaded / max(1, n_src), f"joining the copies ({loaded}/{n_src} files)", True)
        finally:
            if proc.poll() is None:                 # stopped: the helper would go on without anybody waiting for it
                proc.kill()
                proc.wait()
            for f in (part, job):
                if os.path.exists(f):
                    os.remove(f)
        if not os.path.exists(tmp):
            raise RuntimeError("cache merge failed: " + "".join(tail)[-500:])


def _remove_copies(c):
    """Phase 5: the copies leave this file - they are in the cache file now, or nobody wants them - and with
    them the references and libraries of an earlier cache."""
    new, drop, old = c.new, c.drop, c.old
    refs = [cp.override_library.reference for cp in old if cp.override_library is not None
            and cp.override_library.reference is not None]
    gone = list({*drop, *new, *old, *refs})
    if gone:
        bpy.data.batch_remove(gone)
    drop_placeholders()
    cleanup_libraries()


def _link_steps(c):
    """Phase 6 (generator): the copies of the cache file at c.path linked into this file. Returns the linked
    meshes."""
    path, names = c.path, c.link
    # one call without progress: in portions every call reads the file again (Dungeon: all at
    # once 36 s, 12 portions 63 s, run 70) - instead an estimate from the size and the speed of
    # the last link on this computer
    size = os.path.getsize(path)
    yield (0.78, _link_text(path))
    t_link = time.time()
    with bpy.data.libraries.load(path, link=True, relative=bpy.data.filepath != "") as (src, dst):
        dst.meshes = [n for n in src.meshes if n in names]
    if size > 50e6:
        LINK_RATE[0] = size / max(0.5, time.time() - t_link)
    return [r for r in dst.meshes if r is not None]


def _override(ref):
    """A library override of the linked copy `ref`."""
    ov = ref.override_create(remap_local_usages=False)     # one by one with remap: 192 s (run 65)
    if ov is None:          # 5.3: a linked mesh without a user counts as indirect - a user first (run 71)
        ref.use_fake_user = True
        ov = ref.override_create(remap_local_usages=False)
        ref.use_fake_user = False
    if ov is None:
        raise RuntimeError(f"Blender {bpy.app.version_string} made no override of {ref.name}")
    return ov


def _hold(orig, cp):
    """The override `cp` of a copy gets the materials of its original, which keeps it in the file."""
    for i, mt in enumerate(orig.materials):
        if i < len(cp.materials):
            cp.materials[i] = mt
    orig[keep_key(cp)] = cp                 # keeps the copy nobody shows in the file


def _override_steps(c, refs_new):
    """Phase 7 (generator): a library override per linked copy; every original gets the materials on its
    copies, the hold on them (CACHE_KEEP) and their names (rb_view / rb_render), and its objects show
    again what they showed before (c.shown)."""
    origs, users, shown, want = c.origs, c.users, c.shown, c.want
    by_orig = {}
    for i, ref in enumerate(refs_new):
        ov = _override(ref)
        by_orig.setdefault(ov["rb_original"], {})[int(ov["rb_level"]), copies.stud_state(ov)] = ov
        if i % 200 == 0:
            yield (0.9 + 0.05 * i / len(refs_new), "linking the copies")
    for k, orig in enumerate(origs):
        if k % 200 == 0:
            yield (0.95 + 0.05 * k / max(1, len(origs)), "linking the copies")
        have = by_orig.get(orig.name, {})
        for cp in have.values():
            _hold(orig, cp)
        for w, lv in want[orig.name].items():
            if (lv, copies.LOGO) in have:       # always the copy with logos, also when it stays in the cache file only
                orig[f"rb_{w}"] = have[lv, copies.LOGO].name
        view = want[orig.name].get("view")
        for ob in users[orig.name]:
            lv, st = shown[ob.name]             # -1: new copies from the workers - the view copy
            at = [(x, v) for x in (lv, view) for v in copies.fallback_states(st)] if lv else []
            ob.data = next((have[k] for k in at if k in have),
                           (copies.level0(orig, c.zero[ob.name]) if ob.name in c.zero else None) or orig)
    hold_slots()


def link_parked_steps(names):
    """Generator (fraction, text): copies that lie in this scene's cache file only, not linked (_sort_copies: idle),
    are linked now as _link_steps and _override_steps do it for a whole file. Returns {name: override} of those the
    file has - made together with the version the scene shows, or current when it shows none. A cache file the scene
    does not link (left over after Cache off) is not read."""
    st, names = cache_state(), set(names)
    if not names or st is None or not st[3]:
        return {}
    path = st[1]
    yield (0.0, _link_text(path))
    with bpy.data.libraries.load(path, link=True, relative=bpy.data.filepath != "") as (src, dst):
        dst.meshes = [n for n in src.meshes if n in names]
    out, stale = {}, []
    for ref in [r for r in dst.meshes if r is not None]:
        orig = bpy.data.meshes.get((ref.get("rb_original", ""), None))
        twin = next((m for m in (copies.all_copies(orig) if orig is not None else ()) if m.name not in names), None)
        if orig is None or not (copies.same_bake(ref, twin) if twin is not None
                                else copies.is_current(ref, copies.source_hash(orig))):
            stale.append(ref)
            continue
        ov = _override(ref)
        _hold(orig, ov)
        if copies._COPY_INDEX[0] is not None:
            copies._COPY_INDEX[0].setdefault(orig.name, []).append(ov)
        out[ov.name] = ov
    if stale:
        bpy.data.batch_remove(stale)
    return out


def override_materials():
    """After loading: the overrides of the cache copies get the materials of their original on
    the mesh again: Blender does it by itself only where the cache file has placeholders (SLOT), and
    shows one where the original's slot is empty.
    Returns the number of copies."""
    n = 0
    local = {m.name: m for m in bpy.data.meshes if m.library is None}       # a search per copy: 5 s on Dungeon (#96)
    for me in local.values():
        if me.override_library is None or not me.get("rb_original"):
            continue
        orig = local.get(me["rb_original"])
        if orig is None:
            continue
        for i, mt in enumerate(orig.materials):
            if i < len(me.materials) and me.materials[i] != mt:
                me.materials[i] = mt
        n += 1
    return n


def _merge_cache(job):
    """Helper Blender of write_cache: new copies + the copies carried over from earlier cache
    files -> one cache file (in an empty file appending is fast)."""
    j = json.load(open(job, encoding="utf-8"))
    ids = []
    for f in ([j["new"]] if isinstance(j["new"], str) and j["new"] else j["new"] or []):
        with bpy.data.libraries.load(f, link=False) as (src, dst):
            dst.meshes = list(src.meshes)
        ids += [m for m in dst.meshes if m is not None]
        print("MERGELOADED", f, flush=True)
    for lib_path, names in j["carry"].items():
        with bpy.data.libraries.load(lib_path, link=False) as (src, dst):
            dst.meshes = [n for n in src.meshes if n in set(names)]
        ids += [m for m in dst.meshes if m is not None]
        print("MERGELOADED", lib_path, flush=True)
    fill_slots(ids)         # the workers' files come without materials (run 59), an earlier cache with its own set
    bpy.data.libraries.write(j["out"], set(ids), fake_user=True, compress=True)
    print("MERGED", len(ids), flush=True)


def drop_cache_links(orig, users=None):
    """Remove: the objects take the materials from the mesh again, the cache hold is released. users: the objects
    showing orig or one of its copies when the caller knows them (Remove of many parts: one pass over the objects
    instead of one per part - 2.8 s of Italian Riviera's 26 s)."""
    for ob in (_users_of(orig) if users is None else users):
        materials_to_mesh(ob, orig)
        _release_slots(ob)
    for k in [k for k in orig.keys() if k.startswith(CACHE_KEEP)]:
        del orig[k]


def uncache():
    """Cache off (run 64): objects whose mesh has only local copies take the materials from the
    mesh again (object-level materials stop Cycles from sharing meshes), the cache hold is
    released, unused cache libraries removed. Returns the number of objects changed."""
    cleanup_libraries()                  # references of copies an Apply replaced go first
    copies_of, libs = {}, set(cache_libraries())
    for m in bpy.data.meshes:
        if m.get("rb_original") and (m.library is None or m.library in libs):     # not a linked model's own
            copies_of.setdefault(m["rb_original"], []).append(m)
    n = 0
    for ob in bpy.data.objects:
        if ob.type != 'MESH' or ob.data is None or not any(sl.link == 'OBJECT' for sl in ob.material_slots) \
                or copies.is_foreign_copy(ob.data):
            continue
        name = ob.data.get("rb_original") or ob.data.name
        orig = bpy.data.meshes.get((name, None))
        if orig is None or any(c.library or c.override_library for c in copies_of.get(name, [])):
            continue
        materials_to_mesh(ob, orig)
        n += 1
    for orig in [bpy.data.meshes.get((k, None)) for k in copies_of]:
        if orig is not None and not any(c.library or c.override_library for c in copies_of[orig.name]):
            for k in [k for k in orig.keys() if k.startswith(CACHE_KEEP)]:
                del orig[k]
    cleanup_libraries()
    return n


def _own_meshes(meshes):
    """Generator: (mesh of a cache file or its override, a new mesh of this file with its data and marks) - written by
    a temporary object in a scene of its own (Dungeon's 5,538: 14 s; make_local one by one took 310 s, and copy() of
    an override is an override again)."""
    work = workscene.work_object(meshes[0])
    dg = workscene.depsgraph_of(work)
    try:
        for me in meshes:
            work.data = me
            dg.update()
            cp = bpy.data.meshes.new_from_object(work.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
            for k in me.keys():
                cp[k] = me[k]
            yield me, cp
    finally:
        bpy.data.objects.remove(work)
        workscene.drop_work_scene()


def localize(meshes):
    """Overrides of copies in another scene's cache file (linked.settle_arrivals) become meshes of this file with the
    materials they show; their objects show those. Returns the new meshes."""
    new = {}
    for me, cp in _own_meshes(meshes):
        for i, mt in enumerate(me.materials):
            if i < len(cp.materials):
                cp.materials[i] = mt
        new[me] = cp
    for ob in bpy.data.objects:
        if ob.type == 'MESH' and ob.library is None and ob.data in new:
            ob.data = new[ob.data]
    bpy.data.batch_remove(list(new))        # left in the file
    cleanup_libraries()                     # they would count as copies of an import here of the same name
    return list(new.values())


def embed_cache():
    return run_steps(embed_cache_steps())


def embed_cache_steps():
    """Generator of embed_cache (run 69): yields (fraction, text) after each copy.
    Cache off (run 68): the copies of the cache become ordinary data of this file again -
    each is written into a new mesh by a temporary object in a scene of its own (Dungeon's
    5,538: 14 s; make_local one by one took 310 s, and copy() of an override is an override
    again). Objects and materials as before, references and library removed. Returns the
    number of copies."""
    libs = set(cache_libraries())
    cached = [m for m in bpy.data.meshes if m.get("rb_original")
              and (m.override_library is not None or m.library in libs) and not getattr(m, "is_missing", False)]
    refs = {m.override_library.reference for m in cached if m.override_library is not None} - {None}
    cached = [m for m in cached if m not in refs]       # the overrides stand for their references
    if not cached:
        uncache()
        return 0
    new = {}
    for i, (cm, cp) in enumerate(_own_meshes(cached)):
        orig = bpy.data.meshes.get((cm["rb_original"], None))
        if orig is not None:
            for j, mt in enumerate(orig.materials):
                if j < len(cp.materials):
                    cp.materials[j] = mt
        cp.use_fake_user = True              # a copy no object shows (the render copy) is kept
        new[cm] = (cp, cm.name)
        yield (0.95 * (i + 1) / len(cached), f"taking the copies into the scene {i + 1}/{len(cached)}")
    yield (0.95, "taking the copies into the scene")
    for ob in bpy.data.objects:
        if ob.type == 'MESH' and ob.data in new:
            orig = bpy.data.meshes.get((ob.data["rb_original"], None))
            ob.data = new[ob.data][0]
            if orig is not None:
                materials_to_mesh(ob, orig)            # also 1.9.0/1.9.1 scenes
    for me in [m for m in bpy.data.meshes if m.library is None and not m.get("rb_original")]:
        for k in [k for k in me.keys() if k.startswith(CACHE_KEEP)]:
            del me[k]
    bpy.data.batch_remove(list(new) + list(refs))
    cleanup_libraries()
    for cp, name in new.values():
        cp.name = name
    return len(new)


def cleanup_libraries():
    """Remove linked copies nothing uses and the libraries nothing is linked from any more (the
    user count of a library is not reliable for this, run 64)."""
    orphans = [m for m in bpy.data.meshes if m.library is not None and m.users == 0]
    if orphans:
        bpy.data.batch_remove(orphans)
    libs = {m.library for m in bpy.data.meshes}
    dead = {m for m in bpy.data.materials if m.library is not None and is_placeholder(m) and m.library not in libs}
    if dead:                            # held by objects only (hold_slots): the copies they were for are gone
        for ob in bpy.data.objects:
            if ob.library is None and any(ob.get(k) in dead for k in ob.keys() if k.startswith(SLOT_HOLD)):
                _release_slots(ob)
        bpy.data.batch_remove(dead)
    used = set()
    for name in dir(bpy.data):          # every ID collection: a library may provide only actions (a linked rig)
        coll = getattr(bpy.data, name, None)
        if isinstance(coll, bpy.types.bpy_prop_collection):
            used |= {i.library for i in coll if getattr(i, "library", None) is not None}
    gone = [lib for lib in bpy.data.libraries if lib not in used]
    if gone:
        bpy.data.batch_remove(gone)


def cache_missing_fix():
    """After loading: objects whose linked copy is missing (cache deleted or moved) show their
    original. Returns the number of objects switched back."""
    n = 0
    for ob in bpy.data.objects:
        if ob.type != 'MESH' or ob.data is None:
            continue
        if ob.data.library is not None and not ob.data.library.filepath.lower().endswith(copies.CACHE_TAIL):
            continue                            # a linked model's own mesh: not of the cache
        ovr = ob.data.override_library
        ref_missing = ovr is not None and (ovr.reference is None or getattr(ovr.reference, "is_missing", False))
        if not (getattr(ob.data, "is_missing", False) or ref_missing):
            continue
        base = ob.data.get("rb_original") or ob.data.name.rsplit(" L", 1)[0]
        orig = bpy.data.meshes.get((base, None))
        if orig is not None and orig.library is None:
            ob.data = orig
            n += 1
    return n
