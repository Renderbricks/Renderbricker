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
    children_map()     {object: its children} of the file, in one pass
    roots()            {root: [its parts]} over all scenes
    unit(parts)        the median world scale of parts
    file_real()        the size of the file's models, None without any
    mmua_lengths(want) the lengths in MMUA's node groups at that size
    set_size(real)     every model and its scale lengths to that size; what changed"""
import bpy

from . import workscene

REAL, MECABRICKS = 0.001, 1.0
SPLIT = 0.0316                      # the geometric middle of the two sizes
LED_KEY = "rb_led"                  # a lamp of the Lighting area (leds.py)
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


# MMUA's shaders hold lengths made for Mecabricks' import size and none of them reads the Scale node (0.0.2, run 316):
# at real size the light went a thousand times too deep. {node type: its inputs that are lengths}
LENGTHS = {'BSDF_PRINCIPLED': ("Subsurface Scale",), 'SUBSURFACE_SCATTERING': ("Scale",), 'BEVEL': ("Radius",),
           'AMBIENT_OCCLUSION': ("Distance",), 'BUMP': ("Distance",)}
LENGTH_AT = "rb_mmua_unit"          # on a node: the size its lengths are at now
LENGTH_NODE = "rb_mmua_length"      # a Multiply behind a length that is computed
# Cycles divides by the fifth power of a Bevel radius (kernel/svm/bevel.h): the near-zero radii of MMUA's Edge Chipping
# noise run out of a float at real size and the edges fill with white dots - below a micrometre the radius is 0
SMALLEST_RADIUS = 1e-6
# A Bevel normal straight into a Bump's Normal (Edge Chipping again) gives glaring edges at real size; at Mecabricks' size
# its radius changes nothing in the picture (0, 1 and 3 mm alike, run 316). It is 0 at real size; the value waits here
RADIUS_WAITS = "rb_mmua_radius"


def _mmua_groups():
    """The node groups MMUA brought: those below its copies (mmua.py) that are no copy of a Mecabricks group."""
    seen = set()

    def walk(tree):
        for n in tree.nodes:
            if n.type == 'GROUP' and n.node_tree is not None and n.node_tree not in seen:
                seen.add(n.node_tree)
                walk(n.node_tree)
    for m in bpy.data.materials:
        if m.library is None and m.node_tree is not None and str(m.get(MB_NAME) or "").startswith("mmua:"):
            walk(m.node_tree)
    return [g for g in seen if g.library is None and "rb_mmua_group_of" not in g]


def _reads_scale(sock, depth=0):
    """The value comes from a group input named Scale - a later MMUA that follows Mecabricks' size by itself."""
    if depth > 16:
        return False
    for link in sock.links:
        if link.from_node.type == 'GROUP_INPUT':
            if link.from_socket.name == "Scale":
                return True
        elif any(_reads_scale(s, depth + 1) for s in link.from_node.inputs if s.is_linked):
            return True
    return False


def mmua_lengths(want):
    """Every length in MMUA's node groups of this file to the size `want` (REAL or MECABRICKS). The add-on MMUA and its
    sliders stay as they are. Returns the number of lengths changed."""
    changed = 0
    for tree in _mmua_groups():
        for node in list(tree.nodes):
            for name in LENGTHS.get(node.type, ()):
                sock = node.inputs.get(name)
                if sock is None:
                    continue
                if sock.is_linked:
                    mul = sock.links[0].from_node
                    if mul.name.startswith(LENGTH_NODE) and mul.operation == 'SNAP':
                        if not mul.inputs[0].is_linked:     # our Multiply taken out by hand: left alone
                            continue
                        mul = mul.inputs[0].links[0].from_node
                    if not mul.name.startswith(LENGTH_NODE):
                        if want == MECABRICKS or _reads_scale(sock):
                            continue
                        mul = tree.nodes.new("ShaderNodeMath")
                        mul.name, mul.label, mul.operation = LENGTH_NODE, "x Real Dimensions", 'MULTIPLY'
                        mul.parent, mul.hide = node.parent, True
                        mul.location = (node.location.x - 170.0, node.location.y - node.height - 20.0)
                        tree.links.new(sock.links[0].from_socket, mul.inputs[0])
                        last = mul
                        if node.type == 'BEVEL':
                            last = tree.nodes.new("ShaderNodeMath")
                            last.name, last.label, last.operation = LENGTH_NODE + " floor", "0 below 1 micrometre", 'SNAP'
                            last.inputs[1].default_value = SMALLEST_RADIUS
                            last.parent, last.hide = node.parent, True
                            last.location = (mul.location.x, mul.location.y - 40.0)
                            tree.links.new(mul.outputs[0], last.inputs[0])
                        tree.links.new(last.outputs[0], sock)
                        mul.inputs[1].default_value = 1.0
                    if abs(mul.inputs[1].default_value - want) > want * 1e-6:
                        mul.inputs[1].default_value = want
                        changed += 1
                else:
                    at = node.get(LENGTH_AT, MECABRICKS)
                    if at != want and node.type == 'BEVEL' and any(k.to_node.type == 'BUMP' and k.to_socket.name == "Normal"
                                                                   for k in node.outputs[0].links):
                        if want == MECABRICKS:
                            sock.default_value = node.get(RADIUS_WAITS, sock.default_value)
                        else:
                            node[RADIUS_WAITS], sock.default_value = sock.default_value, 0.0
                        node[LENGTH_AT] = want
                        changed += 1
                    elif at != want:
                        sock.default_value = float(f"{sock.default_value * want / at:.6g}")      # no drift
                        node[LENGTH_AT] = want
                        changed += 1
    return changed


def _is_part(ob):
    if ob.type != 'MESH' or ob.name == workscene.WORK_NAME:
        return False
    return any(s.material is not None and mb_name(s.material).startswith("mb:") and mb_name(s.material) != "mb:nodes"
               for s in ob.material_slots)


def children_map():
    """{object: [its children]} of the whole file. Object.children looks through every object of the file for each
    object asked: Dungeon with 28,261 objects took three minutes to open, and as long for an Undo (UPDATES #96)."""
    out = {}
    for ob in bpy.data.objects:
        if ob.parent is not None:
            out.setdefault(ob.parent, []).append(ob)
    return out


def _model_only(ob, memo, below):
    """ob and everything below it is a Mecabricks part or an object that carries nothing but parts (the import Empty,
    a sub-assembly Empty) - a user's turntable, rig or lamp holder is not (branch review, finding 1). Renderbricker's
    own LEDs (leds.py) hang below their parts and are passed over. below: children_map()."""
    key = ob.name
    if key not in memo:
        if ob.type == 'MESH':
            ok = _is_part(ob)
        elif ob.type == 'EMPTY':
            ok = True
        else:
            ok = False
        memo[key] = ok and all(_model_only(c, memo, below) for c in below.get(ob, ()) if LED_KEY not in c)
    return memo[key]


def roots():
    """{model root: [its parts]} - every local object of the file (all scenes), hidden ones included. The root is
    the highest ancestor under which there is nothing but the model; a user's object above it stays out."""
    out = {}
    memo, below = {}, children_map()
    for ob in bpy.data.objects:
        if ob.library is not None or not _is_part(ob):
            continue
        top = ob
        while top.parent is not None and top.parent.library is None and _model_only(top.parent, memo, below):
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
    mmua_lengths(want)
    for top in found:                                  # Renderbricks Dev: one Scale group per import (scene_setup.py)
        tree = top.get("mb_scale") if hasattr(top, "get") else None
        node = tree.nodes.get("Scale") if isinstance(tree, bpy.types.NodeTree) else None
        if node is not None and abs(node.outputs[0].default_value - want) > want * 1e-6:
            node.outputs[0].default_value = want
            written += 1
    from . import leds                                 # leds builds on this module
    leds.follow_size(f if changed else None)
    return {"factor": f if changed else 1.0, "changed": changed, "models": len(found),
            "all": bool(found) and changed == len(found), "materials": written, "roots": moved}
