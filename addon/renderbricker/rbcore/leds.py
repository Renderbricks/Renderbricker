"""Lighting, stage 1 (UPDATES #95, idea I-022): the LED lamps of a model - their data, the rules by the place, their
strength. No UI and no Physicalbricks here: Real Dimensions, Render Camera and the headless run obey it without the
add-on; the materials of lit parts are lighting.py's work.

The lamp is the only source. Its part is its parent.

    LED_KEY            on a lamp: JSON, what the user wants (DEFAULTS names the values)
    STATE_KEY          on a lamp: JSON, derived and written by code only - rule (CLEAR | SOLID | FREE | NONE), lit, watts at
                       real size, unit (Blender units per millimetre its sizes are at), part, at, blocked, why
    LIGHTS_TAG         on the collection Renderbricker Lights, one per scene (collection_list.HIDDEN_TAG)
    RECEIVER_TAG       on the collection with the one part an LED in a solid part lights
    INFO_KEY           on a scene: JSON, the last line and the blocked LEDs, for the panel

    read, write, state, set_state      the two properties; broken text reads as the defaults / {}
    info                               what the panel shows of a scene
    lamps(scene), lights_collection    the LEDs of a scene (of the file), their collection
    rule_of_class, flags               the rule of a material class; what camera, reflections and clear parts see
    receiver, tidy_receivers           the collections for the light linking of LEDs in solid parts
    restore_lit                        a part with a library override lit again after opening
    factor, watts, area_mm2            how strong an LED in a solid part must be (led_strength.json, measured)
    new_lamp, stand, derive            a lamp at a place; everything that follows from its data
    unit_of, follow_size               the size of its model; Real Dimensions switched
    is_off                             the switch, brightness 0 or the camera icon
    middle                             the place for an LED inside a part
    Boxes, free_light, nearest_free    is a stud or a brick in the way of the light, and the nearest place without
    strip_axis, strip_height           how a strip lies on a surface

The lamp's world scale is always 1, so its size fields are in the units of the file. A size the user changed by hand
stays: the fields are only multiplied when the model's size changes."""
import collections
import functools
import json
import math
import os

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

from . import camera, colors, scale
from .scale import LED_KEY

STATE_KEY = "rb_led_state"
LIGHTS_TAG = "rb_lights"
LIGHTS_NAME = "Renderbricker Lights"
RECEIVER_TAG = "rb_led_receiver"
INFO_KEY = "rb_led_info"

DEFAULTS = {"kind": "DOT", "place": "ON", "color": "WARM", "custom": [1.0, 0.6, 0.3], "brightness": 1.0,
            "skin": False, "on": True, "visible": False}
CHOICES = {"kind": ("DOT", "STRIP", "SPOT"), "place": ("IN", "ON"), "color": ("WARM", "COOL", "CUSTOM")}
KELVIN = {"WARM": 3000.0, "COOL": 6500.0}

LED = 0.002                                     # watts of one LED of a real kit, at real size
# in normal LEDs. The bars of the kits: 8. A spot: Cycles gives it P / 4 pi on its axis, an area lamp P / pi
# (cycles/scene/light.cpp, kernel/light/area.h), so 16 is as bright in its middle as four dots on a surface
BASE = {"DOT": 1.0, "STRIP": 8.0, "SPOT": 16.0}
# sizes in millimetres: a dot in a part, a dot on a surface, a bar, a small flood light
RADIUS_IN, DISC, BAR, RADIUS_SPOT, SPOT_DEGREES, SPOT_BLEND = 0.9, 1.8, (36.0, 6.0), 1.0, 180.0, 1.0
SIZES = ("shadow_soft_size", "size", "size_y")
FALLBACK_COLOUR = "194"                         # Medium Stone Grey: a colour the table does not know

_CLASSES = {'transparent': 'CLEAR', 'milky': 'CLEAR', 'opal': 'CLEAR', 'glitter': 'CLEAR',
            'solid': 'SOLID', 'rubber': 'SOLID', 'speckle': 'SOLID', 'glitter_opaque': 'SOLID'}
_FLAGS = {'CLEAR': (False, True, True), 'SOLID': (False, False, False), 'FREE': (False, True, False),
          'NONE': (False, False, False)}
_TABLE = {}


# ---------------------------------------------------------------------------------------------------- the two properties
def _json(ob, key):
    text = ob.get(key)
    if not isinstance(text, str):
        return {}
    try:
        data = json.loads(text)
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _valid(key, value):
    if key in CHOICES:
        return value in CHOICES[key]
    if key == "custom":
        return isinstance(value, list) and len(value) == 3 and all(isinstance(v, (int, float)) for v in value)
    if key == "brightness":
        return isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0
    return isinstance(value, bool)


def read(lamp):
    """What the user wants of this LED: DEFAULTS with the values the lamp holds; a value that makes no sense is left out."""
    data = _json(lamp, LED_KEY)
    return {k: data[k] if k in data and _valid(k, data[k]) else (list(v) if isinstance(v, list) else v)
            for k, v in DEFAULTS.items()}


def write(lamp, **values):
    """Change values of the LED; True when the lamp's property changed."""
    text = json.dumps({**read(lamp), **values}, sort_keys=True)
    if lamp.get(LED_KEY) == text:
        return False
    lamp[LED_KEY] = text
    return True


def state(lamp):
    return _json(lamp, STATE_KEY)


def set_state(lamp, **values):
    text = json.dumps({**state(lamp), **values}, sort_keys=True)
    if lamp.get(STATE_KEY) == text:
        return False
    lamp[STATE_KEY] = text
    return True


# --------------------------------------------------------------------------------------------------- lamps and collections
def info(scene):
    """{line, blocked, apart} for the panel; apart: the LEDs the user has put into a collection that is none of ours."""
    data = _json(scene, INFO_KEY)
    return {"line": data.get("line", ""), "blocked": data.get("blocked", []), "apart": data.get("apart", [])}


def lamps(scene=None):
    """The LEDs of a scene, of every scene without one; sorted by name. A linked model's own are its file's."""
    found = [o for o in (scene.objects if scene is not None else bpy.data.objects)
             if o.type == 'LIGHT' and LED_KEY in o and o.library is None]
    if found and scene is None:
        there = scenes_of()
        found = [o for o in found if o in there]
    return sorted(found, key=lambda o: o.name)


def scenes_of():
    """{object: its scenes}, read once: users_scene walks through every scene for each object it is asked for."""
    out = {}
    for scene in bpy.data.scenes:
        for ob in scene.objects:
            out.setdefault(ob, []).append(scene)
    return out


def light_collections(scene):
    """The scene's collections for LEDs that belong to this file: more than one when a model was appended with its own."""
    return [c for c in scene.collection.children_recursive if LIGHTS_TAG in c and c.library is None and c.override_library is None]


def lights_collection(scene, create=True):
    """The collection a new LED goes into - the scene's own, also when another scene has one."""
    found = light_collections(scene)
    if found:
        return found[0]
    if not create:
        return None
    c = bpy.data.collections.new(LIGHTS_NAME)
    c[LIGHTS_TAG] = True
    scene.collection.children.link(c)
    return c


# --------------------------------------------------------------------------------------------------------------- rules
def rule_of_class(kind):
    """The rule for an LED inside a part whose material renders as `kind` (physicalbricks.network.render_kind)."""
    return _CLASSES.get(kind, 'NONE')


def flags(rule, visible=False):
    """(seen by the camera, in reflections, through clear parts)."""
    camera, glossy, through = _FLAGS[rule]
    return (True, glossy, True) if visible else (camera, glossy, through)


def table():
    if not _TABLE:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "led_strength.json"), encoding="utf-8") as f:
            _TABLE.update(json.load(f))
    return _TABLE


def area_mm2(mesh):
    """The surface of a mesh in its own units; the parts are modelled in millimetres."""
    values = np.empty(len(mesh.polygons), dtype=np.float32)
    mesh.polygons.foreach_get("area", values)
    return float(values.sum())


def areas_by_material(mesh):
    """{material index: surface}."""
    values = np.empty(len(mesh.polygons), dtype=np.float32)
    index = np.empty(len(mesh.polygons), dtype=np.int32)
    mesh.polygons.foreach_get("area", values)
    mesh.polygons.foreach_get("material_index", index)
    return {int(i): float(values[index == i].sum()) for i in np.unique(index)}


LEAST_CLOSED = 0.2


def factor(colour, method, area, closed):
    """How many normal LEDs make a solid part of this colour glow as wanted: measured on a 1x1 brick, times the part's
    surface against that brick's, and more the more of the light leaves through the open underside (closed: middle()'s
    share; of a plate's half). None: the colour lets no light through."""
    t = table()
    pair = t["colours"].get(str(int(colour))) or t["colours"][FALLBACK_COLOUR]
    value = pair[1 if method == 'SKIN' else 0]
    if value is None or value < t["limit"]:
        return None
    return t["target"] / value * area / t["area"] * t["closed"] / max(closed, LEAST_CLOSED)


def watts(values, rule, factor=1.0):
    """Power at real size, before On / off."""
    return 0.0 if rule == 'NONE' else LED * BASE[values["kind"]] * values["brightness"] * factor


def _curves(data, path):
    """The F-curves of a property in the action in use."""
    anim = data.animation_data
    if anim is None or anim.action is None:
        return []
    return [c for layer in anim.action.layers for strip in layer.strips
            for bag in strip.channelbags if bag.slot_handle == anim.action_slot_handle for c in bag.fcurves if c.data_path == path]


def _animated(data, path):
    """The property has an F-curve or a driver: it is the user's."""
    anim = data.animation_data
    return anim is not None and (any(d.data_path == path for d in anim.drivers) or bool(_curves(data, path)))


def _scale_curves(curves, f):
    for curve in curves:
        for key in curve.keyframe_points:
            key.co.y, key.handle_left.y, key.handle_right.y = key.co.y * f, key.handle_left.y * f, key.handle_right.y * f
        curve.update()


def is_off(lamp):
    """The LED gives no light: switched off, brightness 0 or disabled in renders with the camera icon. Hidden by Render
    Camera with chosen collections is not off; with a keyframed power it counts as on. (The eye icon only hides the
    lamp in the viewport, a render still shows its light.)"""
    if lamp.hide_render and not int(lamp.get(camera.ISOLATE_FLAG, 0)) & 2:
        return True
    if _animated(lamp.data, "energy"):
        return False
    values = read(lamp)
    return not values["on"] or values["brightness"] <= 0


# ------------------------------------------------------------------------------------- an LED that lights its own part only
def receiver(part):
    """The collection with this part alone, for the light linking of the LEDs in it; in no scene."""
    for c in part.users_collection:
        if RECEIVER_TAG in c and len(c.objects) == 1 and not c.children:
            return c
    c = bpy.data.collections.new(f"LED in {part.name}")
    c[RECEIVER_TAG] = True
    c.objects.link(part)
    return c


def restore_lit():
    """A part with a library override loses LIT_KEY when the file is opened, as it loses its colours (colors.restore_entries):
    it comes back from its LED, then the slots. Returns how many parts got it."""
    n = 0
    for lamp in lamps():
        part, how = lamp.parent, state(lamp).get("lit")
        if not how or part is None or part.library is not None or part.override_library is None or colors.LIT_KEY in part:
            continue
        part[colors.LIT_KEY] = how
        colors.apply_slots(part, colors.original_mesh(part))
        n += 1
    return n


def tidy_receivers():
    """Receiver collections no lamp uses, away. Returns how many."""
    used = {c for o in bpy.data.objects if o.type == 'LIGHT' for c in (o.light_linking.receiver_collection, o.light_linking.blocker_collection)}
    gone = [c for c in bpy.data.collections if RECEIVER_TAG in c and c.library is None and c not in used]
    for c in gone:
        bpy.data.collections.remove(c)
    return len(gone)


# ----------------------------------------------------------------------------------------------------- size of the model
def unit_of(lamp):
    """Blender units per millimetre at the lamp: its part's, else the file's."""
    return unit_at(lamp.parent)


def unit_at(part, file_unit=None):
    """Blender units per millimetre at a part, an instanced model or nothing. file_unit: a function that gives the
    file's size, when the caller asks for many lamps."""
    if part is not None and scale._is_part(part):
        return scale.unit([part])
    if part is not None and part.instance_type == 'COLLECTION' and part.instance_collection is not None:
        shown = next((o for o in part.instance_collection.all_objects if scale._is_part(o)), None)
        if shown is not None:                                   # the linked model may have another size than this file
            return scale.unit([shown]) * scale.unit([part])
    return (file_unit or _file_unit)()


def _file_unit():
    real = scale.file_real()
    return scale.target(True if real is None else real)


def _energy(watts_real, unit):
    return watts_real * (unit / scale.REAL) ** 2


def _set(owner, name, value, tol=1e-6):
    """Write only what differs (float32)."""
    old = getattr(owner, name)
    if isinstance(value, float):
        same = abs(old - value) <= tol * max(abs(old), abs(value))
    elif isinstance(value, tuple):
        same = all(abs(a - b) <= tol for a, b in zip(old, value, strict=True))
    else:
        same = old == value
    if not same:
        setattr(owner, name, value)
    return not same


def derive(lamp):
    """Energy, colour and visibility from the lamp's two properties; a keyframed value is the user's."""
    values, st, data = read(lamp), state(lamp), lamp.data
    rule = st.get("rule", 'FREE')
    if not _animated(data, "energy"):
        _set(data, "energy", 0.0 if is_off(lamp) else _energy(st.get("watts", 0.0), st.get("unit", scale.REAL)))
    if not _animated(data, "color"):
        kelvin = KELVIN.get(values["color"])
        _set(data, "use_temperature", kelvin is not None)
        if kelvin is not None and not _animated(data, "temperature"):
            _set(data, "temperature", kelvin)
        _set(data, "color", (1.0, 1.0, 1.0) if kelvin is not None else tuple(values["custom"]))
    for name, want in zip(("visible_camera", "visible_glossy", "visible_transmission"), flags(rule, values["visible"]), strict=True):
        _set(lamp, name, want)


def follow_size(factor=None):
    """Every LED at the size its model has now (scale.set_size calls this; factor: what it scaled the models by, None
    when nothing changed). Returns the number of lamps changed."""
    found = [o for o in bpy.data.objects if o.type == 'LIGHT' and LED_KEY in o and o.library is None]
    if not found:
        return 0
    n, scaled = 0, set()
    file_unit, tops = functools.cache(_file_unit), functools.cache(scale.roots)      # looked for once, not per lamp
    for lamp in found:
        part = lamp.parent
        unit = unit_at(part, file_unit)
        old = state(lamp).get("unit", unit)
        if abs(unit - old) <= 1e-6 * old:
            continue
        f = unit / old
        for name in SIZES:
            if hasattr(lamp.data, name) and not (name == "shadow_soft_size" and lamp.data.type == 'AREA'):
                setattr(lamp.data, name, getattr(lamp.data, name) * f)
        if part is None:
            if factor is not None:
                lamp.location = lamp.location * factor
        elif scale._is_part(part) or _below_model(part, tops()):
            lamp.scale = [v / f for v in lamp.scale]
        set_state(lamp, unit=unit)
        curves = [c for c in _curves(lamp.data, "energy") if c.as_pointer() not in scaled]      # lamps may share an action
        scaled.update(c.as_pointer() for c in curves)
        _scale_curves(curves, f * f)
        derive(lamp)
        n += 1
    return n


def _below_model(ob, tops=None):
    """An Empty of the import (set_size scales it with the model), not an object of the user. tops: scale.roots()."""
    tops = scale.roots() if tops is None else tops
    while ob is not None and ob not in tops:
        ob = ob.parent
    return ob is not None


# ------------------------------------------------------------------------------------------------------------- a new lamp
def _light(values):
    """The light data at 1 millimetre per unit."""
    kind, inside = values["kind"], values["place"] == "IN"
    if kind == "SPOT":
        d = bpy.data.lights.new("LED Spot", 'SPOT')
        d.shadow_soft_size, d.spot_size, d.spot_blend = RADIUS_SPOT, float(np.radians(SPOT_DEGREES)), SPOT_BLEND
    elif kind == "DOT" and inside:
        d = bpy.data.lights.new("LED", 'POINT')
        d.shadow_soft_size = RADIUS_IN
    else:
        d = bpy.data.lights.new("LED Strip" if kind == "STRIP" else "LED", 'AREA')
        if kind == "STRIP":
            d.shape, d.size, d.size_y = 'RECTANGLE', *BAR
        else:
            d.shape, d.size = 'DISK', DISC
    return d


def new_lamp(scene, values, parent, at, direction=None, along=None, unit=None):
    """An LED at a world place, a child of `parent` (the part, or None). direction: where it shines (area lamps and
    spots; without it straight down), along: the long side of a strip. A dot without a direction is one inside a part.
    unit: Blender units per millimetre, when the caller knows it (the file's size takes most of a second on a large model)."""
    values = {**values}
    if direction is None and values.get("kind", "DOT") == "DOT":
        values.setdefault("place", "IN")
    data = _light({**DEFAULTS, **values})
    lamp = bpy.data.objects.new(data.name, data)
    lights_collection(scene).objects.link(lamp)
    lamp[LED_KEY] = json.dumps({**DEFAULTS, **values}, sort_keys=True)
    z = -(Vector(direction) if direction is not None else Vector((0, 0, -1))).normalized()
    x = Vector(along) if along is not None else z.orthogonal()
    x = (x - z * x.dot(z)).normalized()
    turn = Matrix((x, z.cross(x), z)).transposed().to_4x4()
    want = Matrix.Translation(at) @ turn
    lamp.parent = parent
    if parent is not None and not scale._is_part(parent):       # a user's object may be scaled unevenly: no shear this way
        lamp.matrix_parent_inverse = parent.matrix_world.inverted()
    stand(lamp, want)
    unit = unit or unit_of(lamp)
    for name in SIZES:
        if hasattr(data, name) and not (name == "shadow_soft_size" and data.type == 'AREA'):
            setattr(data, name, getattr(data, name) * unit)
    set_state(lamp, rule='FREE', lit="", unit=unit, watts=watts(read(lamp), 'FREE'), blocked=False, why="")
    derive(lamp)
    return lamp


def stand(lamp, world):
    """The lamp at this world matrix, below its parent."""
    above = lamp.parent.matrix_world @ lamp.matrix_parent_inverse if lamp.parent is not None else Matrix.Identity(4)
    lamp.matrix_world = world                       # at once, also for a lamp the view layer does not evaluate
    lamp.matrix_basis = above.inverted() @ world


# --------------------------------------------------------------------------------------------------- the middle of a part
GRID, AIR, WALLS, TRIES = 0.8, 1.2, 17, 2000        # mm, mm, of the 26 directions, grid points
DIRECTIONS = 200
_GOLDEN = math.pi * (3.0 - math.sqrt(5.0))
_AROUND = [Vector((x, y, z)).normalized() for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if (x, y, z) != (0, 0, 0)]


def _is_hollow(tree, p):
    """p lies in air with AIR around it and walls on most sides."""
    walls = 0
    for d in _AROUND:
        _at, normal, _i, distance = tree.ray_cast(p, d)
        if normal is None:
            continue
        if distance < AIR or normal.dot(d) > 0:             # too near, or p is inside the plastic
            return False
        walls += 1
    return walls >= WALLS


def _sphere(n):
    """n directions, evenly spread."""
    out = []
    for i in range(n):
        z = 1 - (2 * i + 1) / n
        r = math.sqrt(1 - z * z)
        out.append(Vector((r * math.cos(i * _GOLDEN), r * math.sin(i * _GOLDEN), z)))
    return out


def _closed(tree, p):
    """The share of the directions from p that meet plastic; 0 with p inside the plastic."""
    met = inside = 0
    for d in _sphere(DIRECTIONS):
        _at, normal, _i, _distance = tree.ray_cast(p, d)
        if normal is not None:
            met += 1
            inside += normal.dot(d) > 0
    return 0.0 if inside * 2 > met else met / DIRECTIONS


def _points(mesh):
    co = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", co)
    return co.reshape(-1, 3)


def _tree(mesh):
    return BVHTree.FromPolygons([tuple(v) for v in _points(mesh).tolist()], [tuple(p.vertices) for p in mesh.polygons])


def _grid(mesh):
    """Places in the box of a mesh, from its centre outwards."""
    co = _points(mesh)
    lo, hi = co.min(axis=0), co.max(axis=0)
    centre = Vector([float(v) for v in (lo + hi) / 2])
    n = [max(1, int(v / 2 / GRID)) for v in (hi - lo)]
    axes = np.meshgrid(*(np.arange(-k, k + 1) for k in n), indexing="ij")
    grid = np.stack([a.ravel() for a in axes], axis=1)
    order = np.argsort((grid ** 2).sum(axis=1), kind="stable")[:TRIES]
    return (centre + Vector(k) * GRID for k in grid[order].tolist())


def _in_plastic(tree, p):
    at, normal, _i, _distance = tree.find_nearest(p)
    return at is not None and (at - p).dot(normal) > 0


def middle(mesh):
    """(place, closed) for an LED inside a part, in the mesh's own millimetres: the hollow nearest to the centre of its
    box; without one the centre itself. closed: the share of the light that meets the part. 0: the place lies in the
    plastic - no room for an LED, a solid part stays dark (measured: bar 30374, slope 15462)."""
    tree, centre = _tree(mesh), None
    for p in _grid(mesh):
        centre = centre or p                            # the first one is the centre of the box
        if _is_hollow(tree, p):
            return p, _closed(tree, p)
    return centre, _closed(tree, centre)


# ------------------------------------------------------------------------------------------------------------- free light
RAYS, QUICK, REACH, NEAR = 200, 24, 8.0, 3.0         # rays, rays of the first look, mm, mm
BLOCKED_NEAR, BLOCKED_INSIDE = 0.5, 0.05             # shares of the rays
SEARCH = 4.0                                         # mm

Light = collections.namedtuple("Light", "near inside blocked")


class Boxes:
    """The world boxes of everything that is rendered, instances too: which meshes are near a place."""

    def __init__(self, depsgraph):
        self.depsgraph = depsgraph
        self.items, lo, hi, shown = [], [], [], {}
        for inst in depsgraph.object_instances:
            ob = inst.object
            if ob.type != 'MESH' or not ob.data.polygons:
                continue
            name = ob.name_full
            if name not in shown:
                shown[name] = (ob.original, np.array([tuple(c) for c in ob.bound_box]), ob.original.hide_render)
            original, corners, hidden = shown[name]
            if hidden:
                continue
            m = inst.matrix_world.copy()
            if abs(m.determinant()) < 1e-30:
                continue
            a = np.array(m)
            world = corners @ a[:3, :3].T + a[:3, 3]
            lo.append(world.min(axis=0))
            hi.append(world.max(axis=0))
            self.items.append((original, m))
        self.lo = np.array(lo).reshape(-1, 3)
        self.hi = np.array(hi).reshape(-1, 3)

    def near(self, point, reach):
        """[(evaluated object, matrix, inverse)] of the meshes whose box is within reach of the point."""
        p = np.array(point)
        gap = np.maximum(np.maximum(self.lo - p, p - self.hi), 0.0)
        found = np.nonzero((gap ** 2).sum(axis=1) <= reach * reach)[0]
        out = []
        for i in found.tolist():
            ob, m = self.items[i]
            out.append((ob.evaluated_get(self.depsgraph), m, m.inverted()))
        return out


def _cast(objects, p, d, reach):
    """(distance, evaluated object, face, met from inside) of the first face along a world ray, or None."""
    best = None
    for ob, m, inv in objects:
        o, v = inv @ p, inv.to_3x3() @ d
        stretch = v.length                           # local length of one world unit
        limit = (best[0] if best is not None else reach) * stretch
        ok, at, normal, face = ob.ray_cast(o, v / stretch, distance=limit)
        if ok:
            t = (at - o).length / stretch
            if best is None or t < best[0]:
                best = (t, ob, face, normal.dot(v) > 0)
    return best


def _material_at(ob, face):
    slots = ob.material_slots
    if not slots:
        return None
    material = slots[min(ob.data.polygons[face].material_index, len(slots) - 1)].material
    return material.original if material is not None else None


def _rays(lamp, n, matrix=None):
    """n rays as the lamp sends them, evenly spread and the same every time: [(start, direction)] in the world.
    matrix: as if the lamp stood there."""
    d = lamp.data
    m = matrix if matrix is not None else lamp.matrix_world
    turn = m.to_3x3().normalized()
    centre = m.translation
    out = []
    for i in range(n):
        u, a = (i + 0.5) / n, i * _GOLDEN
        s, t = (i * 0.7548776662466927 + 0.5) % 1.0, (i * 0.5698402909980532 + 0.5) % 1.0     # spots on the lamp
        if d.type == 'AREA':                         # as a surface shines: most of it straight ahead
            r = math.sqrt(u)
            v = turn @ Vector((r * math.cos(a), r * math.sin(a), -math.sqrt(1 - u)))
            if d.shape in ('DISK', 'ELLIPSE'):
                q = d.size / 2 * math.sqrt(s)
                spot = Vector((q * math.cos(2 * math.pi * t), q * math.sin(2 * math.pi * t), 0))
            else:
                spot = Vector(((s - 0.5) * d.size, (t - 0.5) * (d.size if d.shape == 'SQUARE' else d.size_y), 0))
            out.append((centre + turn @ spot, v))
            continue
        z = 1 - 2 * u if d.type != 'SPOT' else 1 - (1 - math.sqrt(1 - u)) * (1 - math.cos(d.spot_size / 2))
        r = math.sqrt(max(0.0, 1 - z * z))
        v = turn @ Vector((r * math.cos(a), r * math.sin(a), -z))
        out.append((centre + v * d.shadow_soft_size, v))
    return out


def _first_opaque(objects, p, v, reach, clear, skin, known):
    """(distance, met from inside) of the first face along a ray that light does not pass, or None."""
    gone = 0.0
    while gone < reach:
        hit = _cast(objects, p + v * gone, v, reach - gone)
        if hit is None:
            return None
        t, ob, face, from_inside = hit
        key = (ob.name_full, face)
        if key not in known:
            known[key] = clear(_material_at(ob, face))
        if not known[key]:
            return gone + t, from_inside
        gone += t + skin
    return None


def _look(lamp, objects, clear, unit, n, matrix=None):
    """(near, inside, met): the shares of n rays that end on an opaque face within NEAR, that leave a part from inside,
    and that end on an opaque face within REACH."""
    near = inside = met = 0
    known = {}
    for p, v in _rays(lamp, n, matrix):
        hit = _first_opaque(objects, p, v, REACH * unit, clear, 1e-3 * unit, known)
        if hit is not None:
            met += 1
            near += hit[0] < NEAR * unit
            inside += hit[1]
    return near / n, inside / n, met / n


def _blocked(near, inside, _met=0.0):
    return near > BLOCKED_NEAR or inside > BLOCKED_INSIDE


def _reach_of(lamp, unit):
    d = lamp.data
    return REACH * unit + (math.hypot(d.size, d.size_y if d.shape in ('RECTANGLE', 'ELLIPSE') else d.size) / 2
                           if d.type == 'AREA' else d.shadow_soft_size)


def free_light(lamp, boxes, clear, unit=None):
    """Is the light of a free LED free? clear(material): light passes. The lamp's world matrix must be up to date."""
    unit = unit or state(lamp).get("unit") or unit_of(lamp)
    objects = boxes.near(lamp.matrix_world.translation, _reach_of(lamp, unit))
    near, inside, _met = _look(lamp, objects, clear, unit, RAYS)
    return Light(near, inside, _blocked(near, inside))


def _steps():
    """Offsets in millimetres, nearest first: half a millimetre up to 1, whole ones up to SEARCH."""
    fine = [(x / 2, y / 2, z / 2) for x in range(-2, 3) for y in range(-2, 3) for z in range(-2, 3)]
    n = int(SEARCH)
    coarse = [(float(x), float(y), float(z)) for x in range(-n, n + 1) for y in range(-n, n + 1) for z in range(-n, n + 1)]
    found = {p for p in fine if math.hypot(*p) <= 1} | {p for p in coarse if math.hypot(*p) <= SEARCH}
    return sorted(found - {(0.0, 0.0, 0.0)}, key=lambda p: (p[0] ** 2 + p[1] ** 2 + p[2] ** 2, p))


def nearest_free(lamp, boxes, clear, unit=None):
    """The nearest world place within SEARCH where the lamp's light is free, turned as it is; None without one. Never
    through a wall: out of a part the lamp may come, into one it may not."""
    unit = unit or state(lamp).get("unit") or unit_of(lamp)
    m = lamp.matrix_world
    centre, known = m.translation.copy(), {}
    objects = boxes.near(centre, _reach_of(lamp, unit) + SEARCH * unit)
    for step in _steps():
        offset = Vector(step) * unit
        there = Matrix.Translation(offset) @ m
        if _blocked(*_look(lamp, objects, clear, unit, QUICK, there)):
            continue
        wall = _first_opaque(objects, centre, offset.normalized(), offset.length, clear, 1e-3 * unit, known)
        if wall is not None and not wall[1]:
            continue
        if not _blocked(*_look(lamp, objects, clear, unit, RAYS, there)):
            return centre + offset
    return None


# --------------------------------------------------------------------------------------- out of a hollow: the lamp shade
OUT, STEP, WALK = 12.0, 0.5, 100                     # mm: how far out, in which steps; rays per step
GAIN, ENOUGH, WIDE = 0.15, 0.9, 0.6                  # shares of the light: worth moving, near enough to the best, open


def _way_out(objects, at, unit, clear, known):
    """The mean direction of everything that is open around a place, or None."""
    total = Vector()
    for v in _sphere(WALK):
        if _first_opaque(objects, at, v, 2 * REACH * unit, clear, 1e-3 * unit, known) is None:
            total += v
    return total.normalized() if total.length > 1e-6 else None


def _walk(lamp, objects, clear, unit, way, turn, known):
    """[(open share, world matrix)] of the lamp step by step along `way` up to the first opaque face; `turn`: its rotation."""
    start = lamp.matrix_world.translation
    wall = _first_opaque(objects, start, way, OUT * unit, clear, 1e-3 * unit, known)
    far = min(OUT, wall[0] / unit - 1.0) if wall is not None else OUT
    out = []
    for k in range(int(max(far, 0.0) / STEP) + 1):
        there = Matrix.Translation(start + way * k * STEP * unit) @ turn
        out.append((1.0 - _look(lamp, objects, clear, unit, WALK, there)[2], there))
        if out[-1][0] > 0.97:
            break
    return out


def out_of_hollow(lamp, boxes, clear, unit=None):
    """Clicked into a lamp shade or a tube, an LED stands at the bottom of the hollow and most of its light ends there
    (maintainer 30.12.2026). The world matrix at the mouth, or None where the light gets out as it is: straight ahead
    first, else towards the opening, turned to shine out of it."""
    unit = unit or state(lamp).get("unit") or unit_of(lamp)
    m, known = lamp.matrix_world, {}
    objects = boxes.near(m.translation, _reach_of(lamp, unit) + (OUT + REACH) * unit)
    if _look(lamp, objects, clear, unit, WALK)[1] > BLOCKED_INSIDE:
        return None                                     # half in a brick: no hollow, nearest_free looks for a place
    turn = m.to_3x3().to_4x4()
    ahead = (turn @ Vector((0, 0, -1))).normalized()
    steps = _walk(lamp, objects, clear, unit, ahead, turn, known)
    first, best = steps[0][0], max(s for s, _there in steps)
    if best < WIDE:
        way = _way_out(objects, m.translation, unit, clear, known)
        if way is not None and way.angle(ahead) > 0.2:
            turned = ahead.rotation_difference(way).to_matrix().to_4x4() @ turn
            other = _walk(lamp, objects, clear, unit, way, turned, known)
            if max(s for s, _there in other) > max(best + GAIN, WIDE):
                steps, best = other, max(s for s, _there in other)
                k = next(i for i, (s, _there) in enumerate(steps) if s >= ENOUGH * best)
                at = steps[k][1].translation
                clearer = _way_out(objects, at, unit, clear, known) or way
                return Matrix.Translation(at) @ ahead.rotation_difference(clearer).to_matrix().to_4x4() @ turn
    if best < first + GAIN:
        return None
    return next(there for s, there in steps if s >= ENOUGH * best)


# -------------------------------------------------------------------------------------- another part inside the lit one
BURIED = 0.25                                        # share of the rays that leave a foreign part from inside


def buried(lamp, boxes, clear, unit=None, matrix=None, n=QUICK):
    """Does an LED in a part stand inside another one, a bar through it or a stud? Its own part does not count."""
    unit = unit or state(lamp).get("unit") or unit_of(lamp)
    m = matrix if matrix is not None else lamp.matrix_world
    own = lamp.parent.original if lamp.parent is not None else None
    around = [o for o in boxes.near(m.translation, 0.0) if o[0].original != own]
    return bool(around) and _look(lamp, around, clear, unit, n, m)[1] > BURIED


def beside(lamp, mesh, world, boxes, clear, unit=None):
    """The place nearest to the middle of the transparent part (mesh at `world`), in its air or its plastic, where the LED is
    in no other part, or None."""
    unit = unit or state(lamp).get("unit") or unit_of(lamp)
    tree, turn = _tree(mesh), lamp.matrix_world.to_3x3().to_4x4()
    objects = [o for o in boxes.near(lamp.matrix_world.translation, 40 * unit) if o[0].original != lamp.parent.original]
    for p in _grid(mesh):
        if not (_in_plastic(tree, p) or _is_hollow(tree, p)):
            continue
        there = Matrix.Translation(world @ p) @ turn
        if any(_look(lamp, objects, clear, unit, n, there)[1] > BURIED / 5 for n in (QUICK, RAYS)):
            continue
        return there
    return None


# --------------------------------------------------------------------------------------------------- a strip on a surface
WAY, GAP = 40.0, 1.0                                 # mm: how far to look along the surface; the strip's distance to it


def strip_axis(at, normal, axes, boxes, unit):
    """The one of the two tangent axes with the longer free way, both sides added; the first when they are equal."""
    normal = Vector(normal).normalized()
    start = Vector(at) + normal * GAP * unit
    objects = boxes.near(start, WAY * unit)
    ways = []
    for axis in axes:
        d = Vector(axis).normalized()
        hits = [_cast(objects, start, v, WAY * unit) for v in (d, -d)]
        ways.append(sum(h[0] if h is not None else WAY * unit for h in hits))
    return Vector(axes[1] if ways[1] > ways[0] * 1.001 else axes[0]).normalized()


def strip_height(at, normal, along, boxes, unit):
    """How far from the surface at `at` a strip must lie so that no beam sticks through it: rays over the whole bar, the
    point furthest into the room, plus GAP."""
    n, x = Vector(normal).normalized(), Vector(along).normalized()
    y = n.cross(x)
    at = Vector(at)
    objects = boxes.near(at, 60 * unit)
    way = _cast(objects, at + n * 0.1 * unit, n, WAY * unit)
    room = (way[0] if way is not None else WAY * unit) - 0.1 * unit
    highest = 0.0
    for start in (12.0, 24.0, WAY):                  # from as near as possible: what stands in the room is no beam
        start = min(start * unit, room)
        highest, buried = 0.0, False
        for a in range(-18, 19, 3):
            for b in (-3, 0, 3):
                hit = _cast(objects, at + n * start + (x * a + y * b) * unit, -n, start + unit)
                if hit is not None:
                    buried |= hit[3]
                    highest = max(highest, start - hit[0])
        if not buried or start >= room:
            break
    return highest + GAP * unit
