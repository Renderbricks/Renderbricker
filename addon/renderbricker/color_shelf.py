"""The Color Shelf (UPDATES #82; maintainer 09./10.12.2026: „A+B ... aber die Leiste ist einschaltbar.“ – „Nur im
Modus PB“; 11.12.2026: „Wir müssen das Material Shelf unten im Viewport öffnen und die Vorschaubilder müssen halb so
klein sein.“ – „Und Click auf die Vorschau.“ – „A“): a switch below the material buttons; the colours as tiles in an
asset shelf below the 3D view (Blender 5.0 or newer), the controls in a sub-panel of the sidebar.

The tiles are the material assets of color_shelf/colors.json's library colors.blend, which the add-on lists in the
Preferences as the asset library "Renderbricker Colors" while it is enabled (ensure_library / remove_library). Click,
Ctrl + click (pick), drag and the right-click menu as the tooltips describe them (maintainer 16.12.2026: „Same Color“
- "All of This Color" was cut off in the sidebar). The asset is never appended: the operators read the colour from the
asset's name, the work is color_overrides.py's.
The colours are sorted into the website's ten classes plus Unofficial (colors.json's categories;
maintainer 15.12.2026); the sidebar's Group row chooses one and the shelf follows at once. No catalogs (maintainer
16.12.2026: „Kataloge ganz herausnehmen“): an add-on can neither tick nor rename Blender's catalog tabs
(asset_shelf_settings.cc 133-192, asset_shelf.cc 856), so the one tab, All, shows what Group chose.

The tiles run in the website's colour order (its families, then its order in them; maintainer 16.12.2026: „Nur nach
Farbe sortieren ohne Schalter.“): Blender sorts the shelf by asset name, naturally, and the names are "<place> <name>".
Search finds as the website does (matches).

The switch, the target, Show, Group, Search and Recent are window-manager properties: not saved, off by default."""
import collections
import json
import os
import re
import time

import bpy
from bpy_extras import view3d_utils

from . import color_overrides as co
from . import materials_ui

SHELF, TARGET, TAB, SHOW, RECENT, SEARCH = ("mecsub_color_shelf", "mecsub_color_target", "mecsub_color_tab",
                                            "mecsub_color_show", "mecsub_color_recent", "mecsub_color_search")
TABS = [('ALL', "All"), ('SOLID', "Opaque"), ('RUBBER', "Rubber"), ('SPECKLE', "Speckle"),
        ('TRANSPARENT', "Transparent"), ('MILKY', "Milky"), ('OPAL', "Opal"), ('GLITTER', "Glitter"),
        ('PEARLESCENT', "Pearlescent"),
        ('METAL', "Metallic"), ('CHROME', "Chrome"), ('UNOFFICIAL', "Unofficial")]   # = colors.json categories
SHOWS = [('ALL', "All"), ('MODEL', "In Model"), ('RECENT', "Recent")]
TARGETS = [('SELECTION', "Selection", "The selected parts take the color"),
           ('ALL', "Same Color", "Every part in the file with the selected part's color takes it")]
RECENT_KEPT = 24
LIBRARY_NAME = "Renderbricker Colors"
BLEND = "colors.blend"
SHELF_FROM = (5, 0, 0)          # the asset shelf's drag operator: 5.0 (4.5 has none - probe 11.12.2026)
MODEL_GAP = 1.0                 # seconds the model's colours are kept for the shelf's filter
HERE = os.path.dirname(os.path.abspath(__file__))
_DATA = {}          # colors.json read once: 'index', 'by_name', 'category_of', 'blend'
_MODEL = [0.0, None]  # (time, set of colour ids) for Show: In Model
_RECENT = [None, []]  # (the property's text, its colour ids): read once per change, asset_poll asks per tile


def _changed(_self, context):
    redraw(context)


def _shelf_changed(_self, context):
    if getattr(context.window_manager, SHELF, False):
        ensure_library()
    redraw(context)


def properties():
    return {
        SHELF: bpy.props.BoolProperty(name="Color Shelf", default=False, options={'SKIP_SAVE'}, update=_shelf_changed,
                                      description="Show the Color Shelf: any Physicalbricks color for the parts"),
        TARGET: bpy.props.EnumProperty(name="Apply to", items=TARGETS, default='SELECTION', options={'SKIP_SAVE'}),
        TAB: bpy.props.EnumProperty(name="Group", items=[(k, n, "") for k, n in TABS], default='ALL',
                                    options={'SKIP_SAVE'}, update=_changed),
        SHOW: bpy.props.EnumProperty(name="Show", default='ALL', options={'SKIP_SAVE'}, update=_changed,
                                     items=[(k, n, t) for (k, n), t in zip(SHOWS, (
                                         "Every color", "The colors of the model's parts",
                                         "The colors used last, in this session"), strict=True)]),
        RECENT: bpy.props.StringProperty(name="Recent", default="[]", options={'SKIP_SAVE', 'HIDDEN'}),
        # maintainer 16.12.2026: „Suchfunktion einbauen.“ - as the website's search; the shelf follows while typing
        SEARCH: bpy.props.StringProperty(name="Search", default="", options={'SKIP_SAVE', 'TEXTEDIT_UPDATE'},
                                         update=_changed,
                                         description="Find colors by their names (Mecabricks, BrickLink, LDraw) or "
                                                     "by the start of a number (Mecabricks, LEGO, LDraw)"),
    }


@bpy.app.handlers.persistent
def on_change(_arg=None, _arg2=None):
    """Undo, Redo, a file loaded: In Model is read again, and the library entry is made sure of while the shelf is
    on (Revert to Saved Preferences re-registers no add-on - addon_utils.reset_all; the switch does it too)."""
    forget_model()
    if getattr(getattr(bpy.context, "window_manager", None), SHELF, False):   # writes only what differs
        ensure_library()


HANDLERS = (bpy.app.handlers.undo_post, bpy.app.handlers.redo_post, bpy.app.handlers.load_post)


def register_properties():
    for name, prop in properties().items():
        setattr(bpy.types.WindowManager, name, prop)
    for handlers in HANDLERS:
        if on_change not in handlers:
            handlers.append(on_change)


def unregister_properties():
    for handlers in HANDLERS:
        if on_change in handlers:
            handlers.remove(on_change)
    for name in properties():
        if hasattr(bpy.types.WindowManager, name):
            delattr(bpy.types.WindowManager, name)


def redraw(context=None):
    """Redraw the 3D views of every window: the shelf is a region of its own."""
    wm = getattr(context or bpy.context, "window_manager", None)
    for window in getattr(wm, "windows", ()):
        for area in window.screen.areas if window.screen else ():
            if area.type == 'VIEW_3D':
                area.tag_redraw()


# ---------------------------------------------------------------- data
def library_folder():
    return os.path.join(HERE, "color_shelf")


def blend_path():
    return os.path.join(library_folder(), BLEND)


def _norm(path):
    return os.path.normcase(os.path.normpath(os.path.abspath(path))) if path else ""


def _load():
    if "index" not in _DATA:
        with open(os.path.join(library_folder(), "colors.json"), encoding="utf-8") as f:
            data = json.load(f)
        _DATA["index"] = data["colors"]
        _DATA["by_name"] = {asset_name(c): c["id"] for c in data["colors"]}
        _DATA["category_of"] = {c["id"]: c["category"].upper() for c in data["colors"]}
        _DATA["by_id"] = {c["id"]: c for c in data["colors"]}
        _DATA["blend"] = _norm(blend_path())
    return _DATA


def index():
    """The colours of colors.json, in its order (the shelf's: colour family, then the website's order in it)."""
    return _load()["index"]


def asset_name(colour):
    """The colour's asset in colors.blend (made once, by build_color_shelf.asset_name)."""
    return colour["asset"]


def colour_of_asset(identifier):
    """The colour id an asset identifier '.../colors.blend/Material/<asset name>' names (either slash); else None."""
    text = (identifier or "").replace("\\", "/")
    marker = f"{BLEND}/Material/"
    at = text.rfind(marker)
    if at < 0 or (at and text[at - 1] != "/"):
        return None
    return _load()["by_name"].get(text[at + len(marker):])


def colour_of(asset):
    """The colour of a shelf asset - a material of our colors.blend - else None (the shelf lists all libraries)."""
    if getattr(asset, "id_type", None) != 'MATERIAL':
        return None
    data = _load()
    cid = data["by_name"].get(asset.name)
    if cid is None or _norm(getattr(asset, "full_library_path", "")) != data["blend"]:
        return None
    return cid


# ---------------------------------------------------------------- placeholders from the Asset Browser
PLACEHOLDER = "rb_color_placeholder"    # on every material of colors.blend (make_color_library.py) - kept on append
# the assets of 121, 195 and 362 in 1.7.0 to 1.7.2, before these colours had a name of their own (30.12.2026, UPDATES #93)
FORMER_ASSETS = frozenset(("70 Light Orange", "198 Medium Royal Blue", "176 Transparent Blue Opal"))


def placeholder(material):
    """A material of colors.blend in the file: dragged from Blender's Asset Browser, which appends or links the asset
    (asset_import.cc) - the shelf never does. It carries only a viewport colour: grey in renders (a user's report on
    1.7.0). Known by its mark, by its library, or - appended from 1.7.0's colors.blend, which had no mark - by a name
    of colors.json, today's or the former one ("26 Black", Blender's .001 after it), which no Mecabricks or
    Physicalbricks material takes."""
    if material is None:
        return False
    if PLACEHOLDER in material:
        return True
    lib = material.library
    if lib is not None:
        return _norm(bpy.path.abspath(lib.filepath)) == _load()["blend"]
    name = material.name
    if not name[:1].isdigit():
        return False
    name = re.sub(r"\.\d{3}$", "", name)
    return name in _load()["by_name"] or name in FORMER_ASSETS


def placeholder_parts(scene):
    """The scene's objects that show a placeholder in a slot; [] at once when no placeholder is used."""
    if scene is None or not any(m.users and placeholder(m) for m in bpy.data.materials):
        return []
    return [ob for ob in scene.objects if any(placeholder(s.material) for s in getattr(ob, "material_slots", ()))]


def draw_placeholders(col, scene):
    """The hint (maintainer 17.12.2026: „Hinweis in 1.7.1, Abfangen in 1.8.0“): how many parts carry a placeholder,
    what to do, and a button that selects them."""
    parts = placeholder_parts(scene)
    if not parts:
        return
    box = col.column(align=True)
    n = len(parts)
    box.label(text=f"{n} part{'' if n == 1 else 's'} with a placeholder color", icon='ERROR')
    note = box.column(align=True)
    note.scale_y = 0.8
    note.label(text="Asset Browser color: gray in renders", icon='BLANK1')
    note.label(text="Undo, then use the Color Shelf", icon='BLANK1')
    box.operator(MECSUB_OT_select_placeholders.bl_idname, icon='RESTRICT_SELECT_OFF')


def matches(colour, text):
    """Search as the website's colour library (library.js found): every word of the text in one of the names
    (Mecabricks, BrickLink, LDraw - "trans green" finds Transparent Green), or the text the start of one of the
    numbers (Mecabricks, LEGO, LDraw); case ignored, an empty text finds every colour."""
    q = (text or "").strip().lower()
    if not q:
        return True
    names = " ".join((colour.get("name", ""), colour.get("bricklink", ""), colour.get("ldraw_name", ""))).lower()
    numbers = (colour.get("id"), colour.get("lego"), colour.get("ldraw"))
    return all(w in names for w in q.split()) or any(str(n).startswith(q) for n in numbers if n not in (None, ""))


def shows(colour, show, recent, model, tab='ALL', search=""):
    """Whether the shelf shows the colour: Group (tab: a category), Show (All, In Model, Recent) and Search."""
    if tab != 'ALL' and _load()["category_of"].get(colour) != tab:
        return False
    if search and not matches(_load()["by_id"].get(colour, {}), search):
        return False
    if show == 'MODEL':
        return colour in model
    if show == 'RECENT':
        return colour in recent
    return True


def model_colours():
    """The colours of the model's parts (co.in_model), kept MODEL_GAP seconds: the shelf asks once per tile."""
    now = time.monotonic()
    if _MODEL[1] is None or now - _MODEL[0] > MODEL_GAP:
        _MODEL[0], _MODEL[1] = now, set(co.in_model())
    return _MODEL[1]


def forget_model():
    _MODEL[1] = None


def _recent(wm):
    text = getattr(wm, RECENT, "[]")
    if _RECENT[0] != text:
        try:
            values = json.loads(text)
        except ValueError:
            values = []
        _RECENT[0], _RECENT[1] = text, [int(v) for v in values if isinstance(v, (int, float))]
    return _RECENT[1]


def remember_recent(context, colour):
    wm = context.window_manager
    values = [int(colour)] + [v for v in _recent(wm) if v != int(colour)]
    setattr(wm, RECENT, json.dumps(values[:RECENT_KEPT]))
    redraw(context)


def _colour(colour):
    return _load()["by_id"].get(int(colour))


def _name(colour):
    c = _colour(colour)
    return c["name"].replace("_", " ") if c else co.colour_name(colour)


# ---------------------------------------------------------------- the library entry in the Preferences
def shelf_supported():
    return bpy.app.version >= SHELF_FROM


def _ours(entry):
    return entry.name == LIBRARY_NAME or _norm(entry.path) == _norm(library_folder())


def ensure_library(prefs=None):
    """One entry "Renderbricker Colors" on the add-on's color_shelf folder: made, corrected where it differs, never
    twice (the first by name is kept). Nothing below 5.0 or without colors.blend. Whether anything was written - a
    write tags the Preferences dirty (rna_userdef.cc USERDEF_TAG_DIRTY), so an entry that is right is left alone."""
    if not shelf_supported() or not os.path.isfile(blend_path()):
        return False
    libs = (prefs or bpy.context.preferences).filepaths.asset_libraries
    ours = [entry for entry in libs if _ours(entry)]
    folder = library_folder()
    if not ours:
        libs.new(name=LIBRARY_NAME, directory=folder)
        return True
    keep = next((entry for entry in ours if entry.name == LIBRARY_NAME), ours[0])
    wrote = False
    for entry in ours:
        if entry != keep:
            libs.remove(entry)
            wrote = True
    if keep.name != LIBRARY_NAME:
        keep.name = LIBRARY_NAME
        wrote = True
    if _norm(keep.path) != _norm(folder):
        keep.path = folder
        wrote = True
    if not getattr(keep, "enabled", True):         # unchecked, the shelf would stay empty without a word
        keep.enabled = True
        wrote = True
    return wrote


def remove_library(prefs=None):
    """Every entry of ours out of the Preferences (disable, uninstall); the number removed."""
    try:
        libs = (prefs or bpy.context.preferences).filepaths.asset_libraries
    except AttributeError:
        return 0
    ours = [entry for entry in libs if _ours(entry)]
    for entry in ours:
        libs.remove(entry)
    return len(ours)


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
    draw_placeholders(col, context.scene)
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
    view's WINDOW region - a click there must not paint the part behind them."""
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


Hit = collections.namedtuple("Hit", "object at normal matrix")     # the original object; world place, normal towards the viewer


def hit_along(context, origin, direction):
    """What a world ray meets in the scene, or None. In an instance: the object as it is seen there (matrix)."""
    hit, at, normal, _index, ob, matrix = context.scene.ray_cast(context.evaluated_depsgraph_get(), origin, direction)
    if not hit or ob is None:
        return None
    normal = normal.normalized()
    return Hit(ob.original, at.copy(), -normal if normal.dot(direction) > 0 else normal, matrix.copy())


def hit_at(context, x, y):
    """What lies under the window position (x, y) in a 3D view, or None."""
    area, region = _view_at(context, x, y)
    if area is None:
        return None
    view = area.spaces.active.region_3d
    point = (x - region.x, y - region.y)
    return hit_along(context, view3d_utils.region_2d_to_origin_3d(region, view, point),
                     view3d_utils.region_2d_to_vector_3d(region, view, point))


def hit_of(context, x, y):
    """The object under the window position (x, y) in a 3D view, or None."""
    hit = hit_at(context, x, y)
    return hit.object if hit is not None else None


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
    """The part Same Color reads the colour of: the active object when selected, else the first selected."""
    ob = context.active_object
    if ob is not None and ob.select_get():
        return ob
    return next(iter(context.selected_objects), None)


def drag_event(context, kind, value, x, y):
    """What an event means while a tile is dragged: ('DROP', object or None) on the release, ('CANCEL', None) on a
    right click or Esc, ('LOST', None) on a new press - the release went elsewhere (Alt+Tab): the press is the user's
    next click, not a drop -, else ('HOLD', None)."""
    if kind == 'LEFTMOUSE' and value == 'RELEASE':
        return 'DROP', hit_of(context, x, y)
    if kind == 'LEFTMOUSE' and value == 'PRESS':
        return 'LOST', None
    if value == 'PRESS' and kind in ('RIGHTMOUSE', 'ESC'):
        return 'CANCEL', None
    return 'HOLD', None


# ---------------------------------------------------------------- operators
class AssetName:
    """The three operator properties Blender's shelf sets to the asset clicked or dragged
    (editors/asset/intern/asset_menu_utils.cc, operator_asset_reference_props_set)."""
    asset_library_type: bpy.props.EnumProperty(
        name="Asset Library Type", options={'HIDDEN', 'SKIP_SAVE'}, default='LOCAL',
        items=[('LOCAL', "Current File", "", 1), ('ALL', "All Libraries", "", 2), ('ESSENTIALS', "Essentials", "", 3),
               ('CUSTOM', "Custom", "", 100)])
    asset_library_identifier: bpy.props.StringProperty(name="Asset Library Identifier", options={'HIDDEN', 'SKIP_SAVE'})
    relative_asset_identifier: bpy.props.StringProperty(
        name="Relative Asset Identifier", options={'HIDDEN', 'SKIP_SAVE'})

    def _from_asset(self, context):
        """Called from the shelf: the asset names the colour, Apply to comes from the sidebar. None: not from the
        shelf; False: an asset that is not a shelf colour."""
        if not self.relative_asset_identifier:
            return None
        cid = colour_of_asset(self.relative_asset_identifier)
        if cid is None:
            return False
        self.colour = cid
        self.target = getattr(context.window_manager, TARGET, 'SELECTION')
        self.relative_asset_identifier = ""       # read once: Adjust Last Operation keeps colour and target
        return True


class _Applies:
    """The recolouring of a click, a pick and a drop (color_overrides does the work)."""

    def _apply(self, context, objects):
        if self.target == 'ALL':
            ob = objects[0] if objects else None
            if ob is None:
                self.report({'WARNING'}, "Select a part first")
                return {'CANCELLED'}
            why = _why_not(ob, self.colour)
            return self._report_map(context, ob, *co.map_colour(ob, self.colour), why)
        parts, why = co.recolour(objects, self.colour)
        if not parts:
            self.report({'WARNING'}, why or "Select a part first")
            return {'CANCELLED'}
        self._done(context)
        self.report({'INFO'}, f"{_name(self.colour)}: {len(parts)} part(s)")
        return {'FINISHED'}

    def _report_map(self, context, ob, x, parts, mats, why):
        """The end of Apply to Same Color: x None - no Mecabricks part; no materials changed - why (taken before the
        work), else the colour was there already."""
        if x is None:
            self.report({'WARNING'}, f"{ob.name} is not a Mecabricks part – nothing changed")
            return {'CANCELLED'}
        if not mats:
            self.report({'WARNING'}, f"{why} – {ob.name} left as it is" if why
                        else f"{ob.name} is {_name(self.colour)} already")
            return {'CANCELLED'}
        self._done(context)
        self.report({'INFO'}, co.map_text(x, self.colour, parts, mats))
        return {'FINISHED'}

    def _done(self, context):
        forget_model()
        remember_recent(context, self.colour)

    def _end(self, context):
        """A pick or a drag ends: the cursor back, the status text off."""
        context.window.cursor_modal_restore()
        context.workspace.status_text_set(None)


def _why_not(ob, colour):
    """Why the part's main colour cannot show `colour` ('' when it can or the part has no source)."""
    source = co._first_source(ob)
    return co.paintable(source, colour) if source is not None else ""


class MECSUB_OT_color_apply(AssetName, _Applies, materials_ui._Stepwise, bpy.types.Operator):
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
        cid = colour_of_asset(properties.relative_asset_identifier) if properties.relative_asset_identifier \
            else properties.colour
        c = _colour(cid) if cid is not None else None
        if c is None:
            return "Give the parts a Physicalbricks color"
        return (f"{c['name'].replace('_', ' ')} (LEGO {c['lego']}). Click: the selected parts take it. "
                "Ctrl + click: then click the part that takes it. Drag: onto a part")

    def execute(self, context):
        if self._from_asset(context) is False:
            return {'CANCELLED'}
        objects = [_part(context)] if self.target == 'ALL' else list(context.selected_objects)
        return self._apply(context, [o for o in objects if o is not None])

    def invoke(self, context, event):
        if self._from_asset(context) is False:
            return {'CANCELLED'}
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
            self._ob, self._why = ob, _why_not(ob, self.colour)
            materials_ui.begin('COLORS', co.map_colour_steps(ob, self.colour))
            self._timer = context.window_manager.event_timer_add(materials_ui.TIMER, window=context.window)
            context.window_manager.modal_handler_add(self)
            materials_ui._redraw(context)
            return {'RUNNING_MODAL'}
        return self.execute(context)

    def modal(self, context, event):
        if not getattr(self, "_picking", False):
            return super().modal(context, event)
        what, ob = pick_event(context, event.type, event.value, event.mouse_x, event.mouse_y)
        if what == 'PASS':
            return {'PASS_THROUGH'}
        self._end(context)
        if what == 'CANCEL':
            return {'CANCELLED'}
        if what == 'LEAVE':
            return {'CANCELLED', 'PASS_THROUGH'}
        return self._apply(context, [ob] if self.target == 'ALL' else targets(context, ob))

    def cancel(self, context):
        if getattr(self, "_picking", False):
            self._end(context)
            return
        super().cancel(context)

    def _report(self, result):
        x, parts, mats = result if result else (None, 0, 0)
        self._report_map(bpy.context, self._ob, x, parts, mats, self._why)


class MECSUB_OT_color_drag(AssetName, _Applies, bpy.types.Operator):
    """Drag the color onto a part: a selected part colors the selection, another part only itself"""
    bl_idname = "mecsub.color_drag"
    bl_label = "Drag Color"
    bl_options = {'REGISTER', 'UNDO'}

    colour: bpy.props.IntProperty(name="Color", default=1, options={'HIDDEN', 'SKIP_SAVE'})
    target: bpy.props.EnumProperty(name="Apply to", items=TARGETS, default='SELECTION', options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return _usable(context)

    def invoke(self, context, event):
        if not self._from_asset(context) or context.window is None:
            return {'CANCELLED'}
        context.window.cursor_modal_set('PAINT_BRUSH')
        context.workspace.status_text_set(f"{_name(self.colour)}: release over a part   right click / Esc: back")
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        what, ob = drag_event(context, event.type, event.value, event.mouse_x, event.mouse_y)
        if what == 'HOLD':
            return {'RUNNING_MODAL'}
        self._end(context)
        if what == 'LOST':
            return {'CANCELLED', 'PASS_THROUGH'}
        if what == 'CANCEL' or ob is None:
            return {'CANCELLED'}
        return self._apply(context, [ob] if self.target == 'ALL' else targets(context, ob))

    def cancel(self, context):
        self._end(context)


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
            forget_model()
            redraw(context)
            self.report({'INFO'}, f"Reset {name}: {parts} parts in {mats} materials")
            return {'FINISHED'}
        n = co.reset(list(context.selected_objects))
        if not n:
            self.report({'WARNING'}, "No changed color on the selected parts")
            return {'CANCELLED'}
        forget_model()
        redraw(context)
        self.report({'INFO'}, f"Reset Color: {n} part(s)")
        return {'FINISHED'}


class MECSUB_OT_select_placeholders(bpy.types.Operator):
    """Select the parts that show a color dragged from Blender's Asset Browser: only a placeholder without its
    material, gray in renders. Undo the drag, then give the parts a color in the Color Shelf"""
    bl_idname = "mecsub.select_placeholders"
    bl_label = "Select These Parts"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        parts = [ob for ob in placeholder_parts(context.scene) if ob.visible_get()]
        if not parts:
            self.report({'WARNING'}, "No visible part shows a color from the Asset Browser")
            return {'CANCELLED'}
        for ob in context.view_layer.objects:
            if ob.select_get():
                ob.select_set(False)
        for ob in parts:
            ob.select_set(True)
        context.view_layer.objects.active = parts[0]
        self.report({'INFO'}, f"Selected {len(parts)} part(s) with a color from the Asset Browser")
        return {'FINISHED'}


# ---------------------------------------------------------------- the panel and the shelf
def draw_group(col, wm):
    """Group: All and the eleven categories as a grid of three even columns (maintainer 16.12.2026: „B: Raster“ - three
    rows of four cut „Chrome“ at the sidebar's default width)."""
    grid = col.grid_flow(row_major=True, columns=3, even_columns=True, align=True)
    for key, _name in TABS:
        grid.prop_enum(wm, TAB, key)


def nothing_shown(wm):
    """Group and Show together leave the shelf empty although the Show set itself is not."""
    tab, show = getattr(wm, TAB, 'ALL'), getattr(wm, SHOW, 'ALL')
    if tab == 'ALL' or show == 'ALL':
        return False
    pool = _recent(wm) if show == 'RECENT' else model_colours()
    return bool(pool) and not any(shows(c, show, pool, pool, tab) for c in pool)


def search_finds_nothing(wm):
    """A search that leaves nothing of what Group and Show offer (an empty Show set has its own hint)."""
    text = getattr(wm, SEARCH, "")
    if not text.strip():
        return False
    show, tab = getattr(wm, SHOW, 'ALL'), getattr(wm, TAB, 'ALL')
    pool = _recent(wm) if show == 'RECENT' else model_colours() if show == 'MODEL' else ()
    return not any(shows(c["id"], show, pool, pool, tab, text) for c in index())


class MECSUB_PT_color_shelf(materials_ui._Sub, bpy.types.Panel):
    """The Color Shelf's controls (mode Physicalbricks, the switch below the material buttons on); the tiles are the
    asset shelf below the 3D view."""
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
        col = self.layout.column()
        row = col.row(align=True)
        row.label(text="Apply to")
        row.prop(wm, TARGET, expand=True)
        col.operator(MECSUB_OT_color_reset.bl_idname, icon='LOOP_BACK').target = getattr(wm, TARGET)
        row = col.row(align=True)
        row.label(text="Show")
        row.prop(wm, SHOW, expand=True)
        draw_group(col, wm)
        col.prop(wm, SEARCH, text="", icon='VIEWZOOM')     # full width, no word before it (maintainer 16.12.2026)
        show = getattr(wm, SHOW)
        if show == 'RECENT' and not _recent(wm):
            col.label(text="No color used in this session yet")
        elif show == 'MODEL' and not model_colours():
            col.label(text="No colors in the model")
        elif nothing_shown(wm):
            col.label(text="No color of this group in the model" if show == 'MODEL'
                      else "No color of this group used in this session yet")
        elif search_finds_nothing(wm):
            col.label(text="No color matches the search")


class MECSUB_AST_color_shelf(bpy.types.AssetShelf):
    """The Physicalbricks colours below the 3D view: a click colors (Apply to), Ctrl + click picks, a drag colors the
    part it is dropped on"""
    bl_space_type = 'VIEW_3D'
    bl_idname = "MECSUB_AST_color_shelf"
    bl_activate_operator = "MECSUB_OT_color_apply"
    bl_drag_operator = "MECSUB_OT_color_drag"
    bl_default_preview_size = 40            # half of the sidebar's 80 px tiles (maintainer 11.12.2026)
    bl_options = {'DEFAULT_VISIBLE'}
    filter_material = True                  # Blender leaves out other id types before asset_poll (rna_ui.cc 2468-2476)

    @classmethod
    def poll(cls, context):
        return (bool(getattr(context.window_manager, SHELF, False)) and context.mode == 'OBJECT'
                and row_state(context.scene)[0] == 'ON')

    @classmethod
    def asset_poll(cls, asset):
        cid = colour_of(asset)
        if cid is None:
            return False
        wm = bpy.context.window_manager
        show = getattr(wm, SHOW, 'ALL')
        return shows(cid, show, _recent(wm) if show == 'RECENT' else (),
                     model_colours() if show == 'MODEL' else (), getattr(wm, TAB, 'ALL'), getattr(wm, SEARCH, ""))

    @classmethod
    def draw_context_menu(cls, context, asset, layout):
        cid = colour_of(asset)
        if cid is None:
            return
        op = layout.operator(MECSUB_OT_color_apply.bl_idname, text="Apply to Same Color")
        op.colour = cid
        op.target = 'ALL'
        layout.operator(MECSUB_OT_color_reset.bl_idname, text="Reset Color").target = \
            getattr(context.window_manager, TARGET, 'SELECTION')


CLASSES = (MECSUB_OT_color_apply, MECSUB_OT_color_drag, MECSUB_OT_color_reset, MECSUB_OT_select_placeholders,
           MECSUB_PT_color_shelf) + (
    (MECSUB_AST_color_shelf,) if bpy.app.version >= SHELF_FROM else ())
