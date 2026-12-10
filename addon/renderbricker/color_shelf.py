"""The Color Shelf (UPDATES #82; maintainer 09./10.12.2026: „A+B ... aber die Leiste ist einschaltbar.“ – „Nur im
Modus PB“ – „B“: a sub-panel in the sidebar): a switch below the material buttons, and a panel of tiles - every
Physicalbricks colour of the library with its preview, its LEGO number and its name.

A click on a tile gives the colour to the selected parts (Apply to: Selection) or to every part of the selected
part's Mecabricks colour (Apply to: All of This Color); Ctrl + click, or a click with no part selected, picks: then a
click on a part in the 3D view (an asset shelf would allow dragging, but shows asset data-blocks only - plan
2026-12-09-color-shelf, decision 1). The work is color_overrides.py's; this module is the UI.

The switch, the target, the tab, the search and Recent are window-manager properties: not saved, off by default."""
import json
import os

import bpy
from bpy_extras import view3d_utils

from . import color_overrides as co
from . import materials_ui

SHELF, TARGET, TAB, SEARCH, RECENT = ("mecsub_color_shelf", "mecsub_color_target", "mecsub_color_tab",
                                      "mecsub_color_search", "mecsub_color_recent")
TABS = [('ALL', "All"), ('OPAQUE', "Opaque Plastics"), ('TRANSPARENT', "Transparent Plastics"),
        ('METALLIC', "Metallic Surfaces"), ('MODEL', "In Model"), ('RECENT', "Recent")]
TARGETS = [('SELECTION', "Selection", "The selected parts take the color"),
           ('ALL', "All of This Color", "Every part in the file with the selected part's color takes it")]
RECENT_KEPT = 24
TILE_SCALE = 4.0
HERE = os.path.dirname(os.path.abspath(__file__))
_DATA = {}          # 'index', 'groups': colors.json read once
_PREVIEWS = [None]  # the bpy.utils.previews collection
_SHOWN = [None, []]  # (key, tiles)


def properties():
    return {
        SHELF: bpy.props.BoolProperty(name="Color Shelf", default=False, options={'SKIP_SAVE'},
                                      description="Show the Color Shelf: any Physicalbricks color for the parts"),
        TARGET: bpy.props.EnumProperty(name="Apply to", items=TARGETS, default='SELECTION', options={'SKIP_SAVE'}),
        TAB: bpy.props.EnumProperty(name="Colors", items=[(k, n, "") for k, n in TABS], default='ALL',
                                    options={'SKIP_SAVE'}),
        SEARCH: bpy.props.StringProperty(name="Search", default="", options={'SKIP_SAVE', 'TEXTEDIT_UPDATE'},
                                         description="Part of a color's name or its number"),
        RECENT: bpy.props.StringProperty(name="Recent", default="[]", options={'SKIP_SAVE', 'HIDDEN'}),
    }


def register_properties():
    for name, prop in properties().items():
        setattr(bpy.types.WindowManager, name, prop)


def unregister_properties():
    for name in properties():
        if hasattr(bpy.types.WindowManager, name):
            delattr(bpy.types.WindowManager, name)
    if _PREVIEWS[0] is not None:
        from bpy.utils import previews as bpv
        bpv.remove(_PREVIEWS[0])
        _PREVIEWS[0] = None


# ---------------------------------------------------------------- data
def _load():
    if "index" not in _DATA:
        with open(os.path.join(HERE, "color_shelf", "colors.json"), encoding="utf-8") as f:
            data = json.load(f)
        _DATA["index"] = data["colors"]
        _DATA["groups"] = {name: set(classes) for name, classes in data["groups"]}
    return _DATA


def index():
    """The colours of colors.json, in its order (group, class, id)."""
    return _load()["index"]


def preview_path(colour):
    folder = os.path.join(HERE, "color_shelf", "previews")
    for ext in (".webp", ".jpg"):
        path = os.path.join(folder, f"{int(colour)}{ext}")
        if os.path.isfile(path):
            return path
    return os.path.join(folder, f"{int(colour)}.webp")


class _Previews:
    """The previews collection, each colour loaded on first use."""

    def __getitem__(self, key):
        pc = _PREVIEWS[0]
        if pc is None:
            from bpy.utils import previews as bpv
            pc = _PREVIEWS[0] = bpv.new()
        if key not in pc:
            pc.load(key, preview_path(int(key)), 'IMAGE')
        return pc[key]


def previews():
    return _Previews()


def shown(tab, search, recent, model):
    """The tiles of a tab in order; search: part of the name or the number, case ignored; Recent newest first."""
    key = (tab, search.strip().lower(), tuple(recent), frozenset(model))
    if _SHOWN[0] == key:
        return _SHOWN[1]
    colours = index()
    by_id = {c["id"]: c for c in colours}
    names = dict(TABS)
    if tab == 'RECENT':
        tiles = [by_id[i] for i in recent if i in by_id]
    elif tab == 'MODEL':
        tiles = [c for c in colours if c["id"] in model]
    elif tab in ('OPAQUE', 'TRANSPARENT', 'METALLIC'):
        classes = _load()["groups"].get(names[tab], set())
        tiles = [c for c in colours if c["class"] in classes]
    else:
        tiles = list(colours)
    text = key[1]
    if text:
        tiles = [c for c in tiles if text in c["name"].lower().replace("_", " ") or text in c["name"].lower()
                 or text == str(c["id"]) or text == str(c.get("lego", ""))]
    _SHOWN[0], _SHOWN[1] = key, tiles
    return tiles


def _recent(wm):
    try:
        values = json.loads(getattr(wm, RECENT, "[]"))
    except ValueError:
        return []
    return [int(v) for v in values if isinstance(v, (int, float))]


def remember_recent(context, colour):
    wm = context.window_manager
    values = [int(colour)] + [v for v in _recent(wm) if v != int(colour)]
    setattr(wm, RECENT, json.dumps(values[:RECENT_KEPT]))


def _colour(colour):
    return next((c for c in index() if c["id"] == int(colour)), None)


def _name(colour):
    c = _colour(colour)
    return c["name"].replace("_", " ") if c else co.colour_name(colour)


# ---------------------------------------------------------------- the row below the material buttons
def row_state(scene):
    """('HIDDEN', '') below 5.0 or without a model outside Physicalbricks; ('OFF', hint) in Mecabricks / MMUA or
    without the library's hooks; ('ON', '')."""
    if scene is None or not getattr(materials_ui.lib(), "AVAILABLE", False):
        return 'HIDDEN', ""
    if materials_ui.settings(scene) is None:
        return 'HIDDEN', ""
    if not co.physical(scene):
        if not materials_ui.model_present():
            return 'HIDDEN', ""
        return 'OFF', "Color Shelf works with Physicalbricks"
    if not co.available():
        return 'OFF', "Color Shelf needs a newer Physicalbricks library"
    return 'ON', ""


def draw_row(col, context):
    state, hint = row_state(context.scene)
    if state == 'HIDDEN':
        return
    row = col.row()
    row.prop(context.window_manager, SHELF)
    if state == 'OFF':
        row.enabled = False
        note = col.row()
        note.scale_y = 0.8
        note.label(text=hint)


def _usable(context):
    return (row_state(context.scene)[0] == 'ON' and not materials_ui.running()
            and not getattr(getattr(context.scene, "mecsub", None), "running", False))


# ---------------------------------------------------------------- picking a part
def inside(region, x, y):
    return region.x <= x < region.x + region.width and region.y <= y < region.y + region.height


def covered(regions, x, y):
    """A region other than the view itself lies over (x, y): the sidebar, the toolbar and the header overlap the 3D
    view's WINDOW region - a click there must not paint the part behind them (the Editor's colour_shelf.py)."""
    return any(region.type != 'WINDOW' and region.width > 1 and region.height > 1 and inside(region, x, y)
               for region in regions)


def _view_at(context, x, y):
    """(area, its WINDOW region) of a 3D view under (x, y) and not covered there, or (None, None)."""
    screen = context.window.screen if context.window else None
    for area in screen.areas if screen else ():
        if area.type != 'VIEW_3D' or covered(area.regions, x, y):
            continue
        for region in area.regions:
            if region.type == 'WINDOW' and inside(region, x, y):
                return area, region
    return None, None


def hit_of(context, x, y):
    """The object under the window position (x, y) in a 3D view, or None."""
    area, region = _view_at(context, x, y)
    if area is None:
        return None
    view = area.spaces.active.region_3d
    point = (x - region.x, y - region.y)
    origin = view3d_utils.region_2d_to_origin_3d(region, view, point)
    direction = view3d_utils.region_2d_to_vector_3d(region, view, point)
    hit, _at, _normal, _index, ob, _matrix = context.scene.ray_cast(context.evaluated_depsgraph_get(), origin,
                                                                   direction)
    return ob.original if hit and ob is not None else None


def targets(context, target):
    """The selection when target is selected, else target alone; [] for None."""
    if target is None:
        return []
    return list(context.selected_objects) if target.select_get() else [target]


def pick_event(context, kind, value, x, y):
    """What an event means while picking: ('PAINT', object), ('CANCEL', None), ('LEAVE', None) or ('PASS', None)."""
    if value == 'PRESS' and kind in ('RIGHTMOUSE', 'ESC'):
        return 'CANCEL', None
    if kind == 'LEFTMOUSE' and value == 'PRESS':
        area, _region = _view_at(context, x, y)
        if area is None:
            return 'LEAVE', None
        ob = hit_of(context, x, y)
        return ('PAINT', ob) if ob is not None else ('CANCEL', None)
    return 'PASS', None


def _part(context):
    """The part All of This Color reads the colour of: the active object when selected, else the first selected."""
    ob = context.active_object
    if ob is not None and ob.select_get():
        return ob
    return next(iter(context.selected_objects), None)


# ---------------------------------------------------------------- operators
class MECSUB_OT_color_apply(materials_ui._Stepwise, bpy.types.Operator):
    """Give the parts a Physicalbricks color"""
    bl_idname = "mecsub.color_apply"
    bl_label = "Apply Color"
    bl_options = {'REGISTER', 'UNDO'}

    colour: bpy.props.IntProperty(name="Color", default=1)
    target: bpy.props.EnumProperty(name="Apply to", items=TARGETS, default='SELECTION')

    @classmethod
    def poll(cls, context):
        return _usable(context)

    @classmethod
    def description(cls, context, properties):
        c = _colour(properties.colour)
        if c is None:
            return "Give the parts a Physicalbricks color"
        return (f"{c['name'].replace('_', ' ')} (LEGO {c['lego']}). Click: the selected parts take it. "
                "Ctrl + click: then click the part that takes it")

    def _apply(self, context, objects):
        name = _name(self.colour)
        if self.target == 'ALL':
            ob = objects[0] if objects else None
            if ob is None:
                self.report({'WARNING'}, "Select a part first")
                return {'CANCELLED'}
            source = co._first_source(ob)
            why = co.paintable(source, self.colour) if source is not None else ""
            x, parts, mats = co.map_colour(ob, self.colour)
            if x is None:
                self.report({'WARNING'}, f"{ob.name} is not a Mecabricks part – nothing changed")
                return {'CANCELLED'}
            if not mats:
                self.report({'WARNING'}, f"{why} – {ob.name} left as it is" if why else f"{ob.name} is {name} already")
                return {'CANCELLED'}
            remember_recent(context, self.colour)
            self.report({'INFO'}, co.map_text(x, self.colour, parts, mats))
            return {'FINISHED'}
        parts, why = co.recolour(objects, self.colour)
        if not parts:
            self.report({'WARNING'}, why or "Select a part first")
            return {'CANCELLED'}
        remember_recent(context, self.colour)
        self.report({'INFO'}, f"{name}: {len(parts)} part(s)")
        return {'FINISHED'}

    def execute(self, context):
        objects = [_part(context)] if self.target == 'ALL' else list(context.selected_objects)
        return self._apply(context, [o for o in objects if o is not None])

    def invoke(self, context, event):
        if bpy.app.background or context.window is None:
            return self.execute(context)
        if event.ctrl or not context.selected_objects:
            self._picking = True
            context.window.cursor_modal_set('EYEDROPPER')
            context.workspace.status_text_set(f"{_name(self.colour)}: click a part   right click / Esc: back")
            context.window_manager.modal_handler_add(self)
            return {'RUNNING_MODAL'}
        self._picking = False
        if self.target == 'ALL':
            ob = _part(context)
            source = co._first_source(ob) if ob is not None else None
            if source is None or co.paintable(source, self.colour):
                return self.execute(context)             # its one line, without a bar
            self._ob = ob
            materials_ui.begin('COLORS', co.map_colour_steps(ob, self.colour))
            self._timer = context.window_manager.event_timer_add(materials_ui.TIMER, window=context.window)
            context.window_manager.modal_handler_add(self)
            materials_ui._redraw(context)
            return {'RUNNING_MODAL'}
        return self.execute(context)

    def _end_pick(self, context):
        context.window.cursor_modal_restore()
        context.workspace.status_text_set(None)

    def modal(self, context, event):
        if not getattr(self, "_picking", False):
            return super().modal(context, event)
        what, ob = pick_event(context, event.type, event.value, event.mouse_x, event.mouse_y)
        if what == 'PASS':
            return {'PASS_THROUGH'}
        self._end_pick(context)
        if what == 'CANCEL':
            return {'CANCELLED'}
        if what == 'LEAVE':
            return {'CANCELLED', 'PASS_THROUGH'}
        return self._apply(context, [ob] if self.target == 'ALL' else targets(context, ob))

    def cancel(self, context):
        if getattr(self, "_picking", False):
            self._end_pick(context)
            return
        super().cancel(context)

    def _report(self, result):
        x, parts, mats = result if result else (None, 0, 0)
        if x is None or not mats:
            self.report({'WARNING'}, f"{getattr(self, '_ob', None) and self._ob.name} is {_name(self.colour)} already")
            return
        remember_recent(bpy.context, self.colour)
        self.report({'INFO'}, co.map_text(x, self.colour, parts, mats))


class MECSUB_OT_color_reset(bpy.types.Operator):
    """The parts' own color back"""
    bl_idname = "mecsub.color_reset"
    bl_label = "Reset Color"
    bl_options = {'REGISTER', 'UNDO'}

    target: bpy.props.EnumProperty(name="Apply to", items=TARGETS, default='SELECTION')

    @classmethod
    def poll(cls, context):
        return _usable(context)

    def execute(self, context):
        if self.target == 'ALL':
            ob = _part(context)
            source = co._first_source(ob) if ob is not None else None
            ids = co.raw_ids(source) if source is not None else []
            if not ids:
                self.report({'WARNING'}, "Select a part first")
                return {'CANCELLED'}
            name = co.colour_name(ids[0])
            _x, parts, mats = co.reset_map(ob)
            if not mats:
                self.report({'WARNING'}, f"{name} is not replaced in this file")
                return {'CANCELLED'}
            self.report({'INFO'}, f"Reset {name}: {parts} parts in {mats} materials")
            return {'FINISHED'}
        n = co.reset(list(context.selected_objects))
        if not n:
            self.report({'WARNING'}, "No changed color on the selected parts")
            return {'CANCELLED'}
        self.report({'INFO'}, f"Reset Color: {n} part(s)")
        return {'FINISHED'}


# ---------------------------------------------------------------- the panel
def _cells(row, labels):
    """One cell per label, as wide as the label needs (materials_ui._button_cells)."""
    weights = [len(text) + 3 for text in labels]
    cells, rest = [], row
    for k in range(len(weights) - 1):
        split = rest.split(factor=weights[k] / sum(weights[k:]), align=True)
        cells.append(split.row(align=True))
        rest = split.row(align=True)
    return cells + [rest]


class MECSUB_PT_color_shelf(materials_ui._Sub, bpy.types.Panel):
    """Every Physicalbricks color as a tile (mode Physicalbricks, the switch below the material buttons on)."""
    bl_label = "Color Shelf"
    bl_order = 0
    bl_options = set()

    @classmethod
    def poll(cls, context):
        return bool(getattr(context.window_manager, SHELF, False)) and row_state(context.scene)[0] == 'ON'

    def draw_header_preset(self, context):
        op = self.layout.operator("wm.context_toggle", text="", icon='X', emboss=False)
        op.data_path = "window_manager." + SHELF

    def draw(self, context):
        wm = context.window_manager
        layout = self.layout
        col = layout.column()
        row = col.row(align=True)
        row.label(text="Apply to")
        row.prop(wm, TARGET, expand=True)
        target = getattr(wm, TARGET)
        col.operator(MECSUB_OT_color_reset.bl_idname, icon='LOOP_BACK').target = target
        col.prop(wm, SEARCH, text="", icon='VIEWZOOM')
        names = dict(TABS)
        for keys in (('ALL', 'MODEL', 'RECENT'), ('OPAQUE', 'TRANSPARENT', 'METALLIC')):
            for key, cell in zip(keys, _cells(col.row(align=True), [names[k] for k in keys]), strict=True):
                cell.prop_enum(wm, TAB, key)
        tab = getattr(wm, TAB)
        tiles = shown(tab, getattr(wm, SEARCH), _recent(wm), co.in_model() if tab == 'MODEL' else set())
        if not tiles:
            empty = {"RECENT": "No color used in this session yet", "MODEL": "No colors in the model"}
            col.label(text="No color matches" if getattr(wm, SEARCH).strip() else empty.get(tab, "No color matches"))
            return
        grid = col.grid_flow(row_major=True, columns=0, even_columns=True)
        pv = previews()
        for c in tiles:
            cell = grid.column(align=True)
            cell.template_icon(icon_value=pv[str(c["id"])].icon_id, scale=TILE_SCALE)
            op = cell.operator(MECSUB_OT_color_apply.bl_idname, text=f"{c['lego']} {c['name'].replace('_', ' ')}")
            op.colour = c["id"]
            op.target = target


CLASSES = (MECSUB_OT_color_apply, MECSUB_OT_color_reset, MECSUB_PT_color_shelf)
