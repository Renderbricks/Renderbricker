"""Shared helpers of the add-on: the meshes in scope, object mode, the version."""
import bpy
from . import rbcore as core
from . import props


# ---------------------------------------------------------------- helpers
def plural(n, one, many=None):
    """'1 part', '3 parts': `many` where the plural is not `one` + s."""
    return f"{n} {one if n == 1 else many or one + 's'}"


def progress_in(L, s, where):
    """The bar of a running operation in the row of its button, in place of the button (maintainer 2026-11-15: „Der
    Balken kann ja im jeweiligen Button sein?“). True when drawn."""
    if not (s.running and s.progress_where == where):
        return False
    if hasattr(L, "progress"):
        L.progress(factor=s.progress, type='BAR', text=s.progress_text)
    else:
        L.label(text=f"{s.progress * 100:.0f} %  {s.progress_text}")
    return True


def targets(context):
    """The parts in scope."""
    return split_targets(context)[0]


def split_targets(context):
    """(the parts in scope, those of them that were subdivided in another scene and appended (linked.py) - no run of
    the add-on takes them)."""
    s = context.scene.mecsub
    if s.scope == 'SELECTED':
        obs = context.selected_objects
    else:                                   # the collections and their child collections, objects of this scene;
        seen, obs = set(), []               # never the whole scene: other models lie in it (UPDATES #33)
        for c in props.scope_collections(s):
            for o in c.all_objects:
                if o not in seen and context.scene.objects.get(o.name) is o:
                    seen.add(o)
                    obs.append(o)
    out = ([], [])
    for o in obs:
        if o.type == 'MESH' and o.data.polygons and not core.is_master(o) and o.name != core.WORK_NAME:
            out[core.is_finished(o.data)].append(o)
    return out


def object_mode(context):
    """Mesh data in Edit Mode is empty from Python (attributes of length 0: 'foreach_set ...
    needed 0', run 39) - leave it before working on meshes."""
    if context.mode != 'OBJECT' and context.object:
        bpy.ops.object.mode_set(mode='OBJECT')


def by_mesh(obs):
    """Objects grouped by their original mesh (links of one mesh together)."""
    out = {}
    for o in obs:
        out.setdefault(core.original_of(o.data), []).append(o)
    return out


def seam_gaps(me, ev, level):
    """Largest distance between subdivided points that must coincide: at shared boundary
    vertices and along shared boundary edges (same check as verify_part). me: original,
    ev: its subdivided copy."""
    import bmesh
    bm = bmesh.new(); bm.from_mesh(me)
    P = lambda co: tuple(round(c, 4) for c in co)
    gv = 0.0
    groups = {}
    for v in bm.verts:
        if v.is_boundary:
            groups.setdefault(P(v.co), []).append(v.index)
    for g in groups.values():
        if len(g) > 1:
            pts = [ev.vertices[i].co for i in g]
            gv = max(gv, max((a - b).length for a in pts for b in pts))
    ge = 0.0
    inner, nv = 2 ** level - 1, len(me.vertices)
    if len(ev.vertices) >= nv + inner * len(me.edges):
        pairs = {}
        for e in bm.edges:
            if e.is_boundary:
                pairs.setdefault(frozenset((P(e.verts[0].co), P(e.verts[1].co))), []).append((e.index, P(e.verts[0].co)))
        for es in pairs.values():
            if len(es) < 2:
                continue
            i0, a0 = es[0]
            ref = [ev.vertices[nv + inner * i0 + k].co for k in range(inner)]
            for i1, a1 in es[1:]:
                pts = [ev.vertices[nv + inner * i1 + k].co for k in range(inner)]
                if a1 != a0:
                    pts = pts[::-1]
                ge = max(ge, max((p - q).length for p, q in zip(ref, pts)))
    bm.free()
    return gv, ge


def edge_settings(s):
    """The panel's Edges settings in the core (UPDATES #43) - before a run and before a part is edited."""
    core.EDGES = "bevel" if s.edges == 'BEVEL' else "shader"
    core.EDGE_RADIUS, core.BEVEL_SEGMENTS = s.edge_radius, s.bevel_segments
    core.SHADER_TOO = s.edges == 'BEVEL' and s.edge_shader_too


def radius_at_once(context):
    """Edges: Shader - a new Radius goes into the importer's Bevel value of the converted parts in scope at once, with
    no Apply (the maintainer, 2026-11-15: „Der Wechsel des Radius für den Bevel-Shader muss nicht mit einer Abfrage
    erfolgen.“), and the last Apply counts as made with it. Only after an Apply in mode Shader: before it Apply sets
    the Radius, and parts never converted keep the importer's value (Remove gives back only theirs). With Bevel a new
    Radius needs new copies: Apply. Returns the number of nodes changed."""
    from . import widgets                   # (widgets reads common)
    sc = context.scene
    s = sc.mecsub
    key = sc.get(widgets.APPLIED_KEY)
    applied = widgets._edges_of(key)
    if s.running or s.edges != 'SHADER' or not applied or len(applied) != 3 or applied[0] != 'SHADER':
        return 0
    edge_settings(s)
    began = core._COPY_INDEX[0] is None
    idx = core.copy_index_begin() if began else core._COPY_INDEX[0]
    try:
        # the meshes of the scope without targets()' checks per object: they took half the time on Italian Riviera
        # (3298 objects: 0.27 of 0.54 s); a mesh not converted has no copy in the index and is left out anyway
        if s.scope == 'SELECTED':
            obs = context.selected_objects
        else:
            obs = (o for c in props.scope_collections(s) for o in c.all_objects)
        meshes = {o.data for o in obs if o.type == 'MESH' and o.data is not None}
        origs = [me for me in {core.original_of(m) for m in meshes} if idx.get(me.name)]
    finally:
        if began:
            core.copy_index_end()
    changed = core.set_shader_radius_of(origs, core.shader_radius())
    fields = key.split("|")
    fields[-2] = f"{s.edge_radius:.3f}"
    sc[widgets.APPLIED_KEY] = "|".join(fields)
    return changed


def shader_too(context):
    """Bevel shader too (a test switch, UPDATES #52): every bevelled copy tells the material to keep its own rounding
    (0) or to leave it off (1); with it on, the importer's Bevel value of these parts is the Radius, as with Shader.
    At once, no Apply. Returns the number of copies set."""
    s = context.scene.mecsub
    edge_settings(s)
    keep = 0.0 if core.SHADER_TOO else 1.0
    changed, origs = 0, set()
    for m in bpy.data.meshes:
        if m.get(core.EDGE_MARK):
            if m.get(core.EDGE_ATTR) != keep:
                m[core.EDGE_ATTR] = keep
                changed += 1
            orig = core.original_of(m)
            if orig is not None:
                origs.add(orig)
    if core.SHADER_TOO:
        for orig in origs:
            core.set_shader_radius(orig, core.shader_radius())
    if changed:
        for ob in context.scene.objects:
            if ob.type == 'MESH' and ob.data is not None and ob.data.get(core.EDGE_MARK):
                ob.update_tag()
    return changed


# ---------------------------------------------------------------- the problem list
# A row names the part as well (UPDATES #63): Nicolas' importers name every object `part` and Blender counts them up,
# so `part.7236` is the 7236th object of a scene, not a part number; the part is in the name of its mesh (2452.002).
def part_name(me):
    """The part a mesh is of: the name of its import without Blender's counter (2452.002 -> 2452)."""
    import re
    orig = core.original_of(me) or me
    return re.sub(r"\.\d{3}$", "", orig.name)


def add_problem(s, ob, me, info):
    p = s.problems.add()
    p.obj, p.part, p.info = ob.name, part_name(me), info
    return p


def problem_text(p):
    """`part.7236 (2452): 2 folded faces left`; the part only when the object's name does not say it already."""
    named = p.part and p.part != p.obj and not p.obj.startswith(p.part + ".")
    return f"{p.obj} ({p.part}): {p.info}" if named else f"{p.obj}: {p.info}"


# ---------------------------------------------------------------- what Convert Headless does
# One wording at every place - tooltip, the question before it starts, the guide, the console, the reference
# (UPDATES #41: the maintainer had read "headless" as rendering without an open Blender; 2026-10-11: "Es muss
# klarer sein, was headless genau macht." - "Satz passt, Name bleibt Convert Headless").
HEADLESS_ABOUT = ("Convert Headless does the same as Apply, but outside Blender in a console window – for large "
                  "scenes.",
                  "It writes a new scene file with the converted parts; the open scene stays as it is.",
                  "It does not render.")
# UPDATES #68 (maintainer 2026-11-12): the tick in its dialog, the sentence below it and its tooltip - one wording
HEADLESS_CLOSE = "Close Blender now and open the result when it is done"
HEADLESS_CLOSE_WHY = ("The open scene leaves its memory to the conversion, and the result opens by itself when it "
                      "is done. Untick it to keep working in Blender meanwhile.")
# the memory stop of Apply in the window names the way out (UPDATES #68)
MEMORY_WAY_OUT = ", or use Convert Headless and let it close Blender"


# ---------------------------------------------------------------- panel
def manifest():
    """The extension's blender_manifest.toml beside this module - the one source of the version (UPDATES #80)."""
    import os
    import tomllib
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "blender_manifest.toml"), "rb") as f:
        return tomllib.load(f)


VERSION = manifest()["version"]
