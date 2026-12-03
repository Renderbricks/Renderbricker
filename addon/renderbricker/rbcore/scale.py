"""Real Dimensions: the size of the Mecabricks models of a file (maintainer 28.11.2026: „Wir dürfen nicht Maße
mischen. Es muss alles einheitlich sein. Sobald wir neue Modelle importieren müssen sie angeglichen werden.“).

Mecabricks parts are modelled in millimetres; Nicolas' importers place them at scale 1 (1 mm = 1 Blender unit), the
real size is scale 0.001. A model is the topmost ancestor of the parts that carry a Mecabricks material (normally the
import Empty; a loose part is its own). set_size brings every model of the file to one size: the root's location and
scale times the factor (about the world origin, so several models keep their arrangement), and the length that the
materials read - Nicolas' *Scale* value node in every Mecabricks material (Lite and Advanced, label 'Scale', found as
his find_node does) and Renderbricks Dev's shared Scale group on the import Empty (empty['mb_scale']). The meshes are
never changed; Renderbricker's copies are children of the root and move with it.

    REAL, MECABRICKS   Blender units per millimetre of a part at the two sizes
    target(real)       REAL or MECABRICKS
    is_real(unit)      a unit below SPLIT counts as real size
    mb_name(m)         the Mecabricks name: the one Physicalbricks stored, else the name (a copy for MMUA: its original's)
    mb_materials()     the Mecabricks materials (not mb:nodes) with a node tree
    scale_nodes(m)     Nicolas' Scale value nodes of a material
    roots()            {root: [its parts]} over all scenes
    unit(parts)        the median world scale of parts
    file_real()        the size of the file's models, None without any
    set_size(real)     every model and its scale lengths to that size; what changed"""
import bpy

from . import workscene

REAL, MECABRICKS = 0.001, 1.0
SPLIT = 0.0316                      # the geometric middle of the two sizes
MB_NAME = "rb_phys_mb_name"         # the Physicalbricks library's file format (a material in Physical)


def target(real):
    return REAL if real else MECABRICKS


def is_real(unit_value):
    return unit_value < SPLIT


def mb_name(material):
    return (material.get(MB_NAME) or material.name).removeprefix("mmua:")     # (mmua.py: FAMILY)


def mb_materials():
    """Local Mecabricks materials (a linked one cannot be written)."""
    return [m for m in bpy.data.materials if m.library is None and m.node_tree is not None
            and mb_name(m).startswith("mb:") and mb_name(m) != "mb:nodes"]


def scale_nodes(material):
    """Nicolas' Scale value nodes (label 'Scale', as loaders/utils.py find_node matches); [] without one."""
    if material.node_tree is None:
        return []
    return [n for n in material.node_tree.nodes if n.label == "Scale" and n.type == "VALUE"]


def _is_part(ob):
    if ob.type != 'MESH' or ob.name == workscene.WORK_NAME:
        return False
    return any(s.material is not None and mb_name(s.material).startswith("mb:") and mb_name(s.material) != "mb:nodes"
               for s in ob.material_slots)


def _model_only(ob, memo):
    """ob and everything below it is a Mecabricks part or an object that carries nothing but parts (the import Empty,
    a sub-assembly Empty) - a user's turntable, rig or lamp holder is not (branch review, finding 1)."""
    key = ob.name
    if key not in memo:
        if ob.type == 'MESH':
            ok = _is_part(ob)
        elif ob.type == 'EMPTY':
            ok = True
        else:
            ok = False
        memo[key] = ok and all(_model_only(c, memo) for c in ob.children)
    return memo[key]


def roots():
    """{model root: [its parts]} - every local object of the file (all scenes), hidden ones included. The root is
    the highest ancestor under which there is nothing but the model; a user's object above it stays out."""
    out = {}
    memo = {}
    for ob in bpy.data.objects:
        if ob.library is not None or not _is_part(ob):
            continue
        top = ob
        while top.parent is not None and top.parent.library is None and _model_only(top.parent, memo):
            top = top.parent
        out.setdefault(top, []).append(ob)
    return out


def _chain_scale(ob):
    """The object's world scale from its parent chain (scale and parent inverse) - fresh without a depsgraph update,
    also for an object of another scene (branch review, finding 2)."""
    s = 1.0
    while ob is not None:
        s *= sum(abs(v) for v in ob.scale) / 3.0
        s *= sum(abs(v) for v in ob.matrix_parent_inverse.to_scale()) / 3.0
        ob = ob.parent
    return s


def unit(parts):
    """The median of the parts' mean absolute world scale, from their parent chains."""
    values = sorted(_chain_scale(p) for p in parts)
    if not values:
        return MECABRICKS
    u = values[len(values) // 2]
    return u if u > 0 else MECABRICKS


def file_real():
    parts = [p for ps in roots().values() for p in ps]
    return None if not parts else is_real(unit(parts))


def _scaled(value, f, other, want):
    """value x f; a value at exactly the other size becomes exactly `want` (no drift over many switches)."""
    if abs(abs(value) - other) <= other * 1e-6:
        return want if value > 0 else -want
    return value * f


def set_size(real):
    """Every model whose size is not `real` scaled by the factor about the world origin; every Scale value node and
    Dev's Scale group set to target(real). Writes nothing where all agree. Returns {"factor", "changed", "models",
    "all", "materials", "roots" (the names of the models scaled)}."""
    if bpy.context.view_layer is not None:
        bpy.context.view_layer.update()
    want, other = target(real), target(not real)
    f = want / other
    found = roots()
    changed = 0
    moved = []
    for top, parts in found.items():
        if is_real(unit(parts)) == real:
            continue
        moved.append(top.name)
        top.location = top.location * f
        top.scale = [_scaled(v, f, other, want) for v in top.scale]
        changed += 1
    written = 0
    for material in mb_materials():
        for node in scale_nodes(material):
            if abs(node.outputs[0].default_value - want) > want * 1e-6:      # float32
                node.outputs[0].default_value = want
                written += 1
    for top in found:                                  # Renderbricks Dev: one Scale group per import (scene_setup.py)
        tree = top.get("mb_scale") if hasattr(top, "get") else None
        node = tree.nodes.get("Scale") if isinstance(tree, bpy.types.NodeTree) else None
        if node is not None and abs(node.outputs[0].default_value - want) > want * 1e-6:
            node.outputs[0].default_value = want
            written += 1
    return {"factor": f if changed else 1.0, "changed": changed, "models": len(found),
            "all": bool(found) and changed == len(found), "materials": written, "roots": moved}
