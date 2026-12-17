"""Scene settings of the panel (mecsub), the levels with their question above 2, the collection list."""
import bpy
from bpy.props import (BoolProperty, EnumProperty, FloatProperty, IntProperty, StringProperty, CollectionProperty,
                       PointerProperty)
from collections import namedtuple

from . import rbcore as core
from . import collection_list, common


# The three stud states, index = the core's state (core.LOGO, core.PLAIN, core.OFF): the operator Studs (its enum
# items: label and short, its tooltips: tip), the buttons of the row Studs, the row icon of the collection list
# (icons/<icon>.png, the built-in fallback when the PNG is missing)
StudState = namedtuple("StudState", "identifier label short icon fallback tip")
STUDS = (
    StudState('LOGO', "Logo", "Studs with their logo, as imported", "stud_logo", 'OUTLINER_OB_FONT',
              "Studs with their logo, as imported"),
    StudState('PLAIN', "Plain", "Studs without the logo", "stud_plain", 'FONT_DATA',
              "Studs without the logo. A large scene needs less memory"),
    StudState('OFF', "Off", "No studs and no logos", "stud_off", 'X',
              "No studs and no logos, for collections in the background. A large scene needs the least memory. A "
              "stud that would leave a hole stays"),
)


# ---------------------------------------------------------------- properties
def _shader_too(context):
    from . import common                    # (props is read before common)
    common.shader_too(context)


def _radius_update(self, context):
    from . import common
    common.radius_at_once(context)


class MECSUB_Problem(bpy.types.PropertyGroup):
    obj: StringProperty()
    part: StringProperty()          # the part the mesh is of (UPDATES #63)
    info: StringProperty()


def _processed_groups(context):
    idx = core.copy_index_begin() if core._COPY_INDEX[0] is None else core._COPY_INDEX[0]
    return [(me, obs) for me, obs in common.by_mesh(common.targets(context)).items() if idx.get(me.name)]


def _start_levels():
    """Run the level operator with its progress bar (from a timer: an update callback
    must not start a modal operator itself)."""
    wm = bpy.context.window_manager
    for win in wm.windows:
        area = next((a for a in win.screen.areas if a.type == 'VIEW_3D'), None)
        if area:
            with bpy.context.temp_override(window=win, area=area):
                bpy.ops.mecsub.levels('INVOKE_DEFAULT')
            return None
    bpy.ops.mecsub.levels()
    return None


_LEVEL_GUARD = [False]      # the update itself resets a level


_LEVEL_OK = [False]         # a level above 2 confirmed in the dialog is being set


def _levels_update(self, context):
    """Viewport / Render changed: switch at once where the copies exist,
    compute missing ones with the progress bar (run 40). Raising a level above 2 asks first
    (user, 2026-09-28): until it is confirmed the old value stays, Cancel keeps it."""
    if self.running or _LEVEL_GUARD[0]:
        return
    for which in ("view", "render"):
        new, old = getattr(self, which + "_level"), getattr(self, "prev_" + which + "_level")
        if new > 2 and new > old and not _LEVEL_OK[0] and not bpy.app.background:
            _LEVEL_GUARD[0] = True
            try:
                setattr(self, which + "_level", old)
            finally:
                _LEVEL_GUARD[0] = False
            _ask_level(which, new)
            return
    self.prev_view_level, self.prev_render_level = self.view_level, self.render_level
    if not any(core.is_subdivided(m) and not core.is_foreign_copy(m) for m in bpy.data.meshes if m.library is None):
        return                                   # nothing applied yet: the values count for Apply
    if not bpy.app.background:              # always with the progress bar (Dungeon: 2,769 meshes, run 72)
        bpy.app.timers.register(_start_levels, first_interval=0.01)
        return
    groups = _processed_groups(context)
    core.copy_index_end()
    core.sync_logo_state([o for _me, obs in groups for o in obs])
    if any(core.missing_levels(me, self.view_level, self.render_level, obs) for me, obs in groups):
        bpy.ops.mecsub.levels()
    else:
        for me, obs in groups:
            core.set_levels(me, self.view_level, self.render_level, obs)


def _ask_level(which, value):
    """The question for a level above 2 (from a timer: an update callback must not open a dialog)."""
    def ask():
        wm = bpy.context.window_manager
        for win in wm.windows:
            area = next((a for a in win.screen.areas if a.type == 'VIEW_3D'), None)
            if area:
                with bpy.context.temp_override(window=win, area=area):
                    bpy.ops.mecsub.level_confirm('INVOKE_DEFAULT', which=which, value=value)
                return None
        return None
    bpy.app.timers.register(ask, first_interval=0.01)


class MECSUB_OT_level_confirm(bpy.types.Operator):
    bl_idname = "mecsub.level_confirm"
    bl_label = "Subdivision Level Above 2"
    bl_description = "Confirm a subdivision level above 2"
    bl_options = {'INTERNAL'}
    which: StringProperty(default="render")
    value: IntProperty(default=3)

    def invoke(self, context, event):
        name = "Viewport" if self.which == "view" else "Render"
        return context.window_manager.invoke_confirm(
            self, event, title=f"{name} level {self.value}?",
            message="Each level has 3-4 times the faces: much more memory and time, little visible gain. "
                    "2 is enough for close-ups.",
            confirm_text=f"Use level {self.value}", icon='WARNING')

    def execute(self, context):
        _LEVEL_OK[0] = True
        try:
            setattr(context.scene.mecsub, self.which + "_level", self.value)
        finally:
            _LEVEL_OK[0] = False
        return {'FINISHED'}


_SWITCHING = [False]


def _cache_update(self, context):
    """The cache setting changed (run 68): with converted meshes in the scene the copies move
    into the cache or back into the scene - after a question; until it is confirmed the
    setting keeps its old value, so setting and scene always agree."""
    if _SWITCHING[0] or self.running:
        return
    target = self.use_cache
    if not core.processed_originals():
        return                                   # nothing converted yet: only the setting
    _SWITCHING[0] = True
    try:
        self.use_cache = not target
    finally:
        _SWITCHING[0] = False
    if bpy.app.background:
        return

    def start():
        wm = bpy.context.window_manager
        for win in wm.windows:
            area = next((a for a in win.screen.areas if a.type == 'VIEW_3D'), None)
            if area:
                with bpy.context.temp_override(window=win, area=area):
                    bpy.ops.mecsub.cache_switch('INVOKE_DEFAULT', target=target)
                return None
        return None
    bpy.app.timers.register(start, first_interval=0.01)


def refresh_state(context=None):
    """ON / OFF / MIXED / NONE for the On/Off button (user, run 74): every processed object on a
    copy = ON, every one switched off = OFF. Computed after the operators and on load - not in
    draw(), which runs on every redraw (28,000 objects in Dungeon)."""
    on = off = False
    for ob in (context or bpy.context).scene.objects:
        if ob.type != 'MESH' or ob.data is None:
            continue
        if ob.get("rb_off"):
            off = True
        elif core.is_subdivided(ob.data) and not core.is_foreign_copy(ob.data):
            on = True
        if on and off:
            break
    st = "MIXED" if on and off else "ON" if on else "OFF" if off else "NONE"
    for sc in ([context.scene] if context else bpy.data.scenes):
        if getattr(sc, "mecsub", None) and sc.mecsub.subdiv_state != st:
            sc.mecsub.subdiv_state = st
    return st


def setup_blend():
    """The Renderbricks setup scene (render settings, sky) shipped with the add-on."""
    import os
    return os.path.join(os.path.dirname(__file__), "setup", "renderbricks_setup.blend")


def scope_from_before():
    """After loading: scenes saved with the scope All (up to 1.2.7) get Collection - converted parts stay as they
    are, Apply asks for a collection first. Returns the scenes whose list is empty."""
    todo = []
    for sc in bpy.data.scenes:
        s = getattr(sc, "mecsub", None)
        if s is not None and s.scope not in ('COLLECTION', 'SELECTED'):
            s.scope = 'COLLECTION'
            if not scope_collections(s):
                todo.append(sc)
    return todo


def scope_collections(s):
    """The collections of the list (scenes from before: the single collection)."""
    cols = [it.collection for it in s.collections if it.collection is not None]
    if not cols and s.collection is not None:
        cols = [s.collection]
    return cols


def camera_collections(s):
    """The collections marked for the render camera (only these shown and rendered)."""
    return [it.collection for it in s.collections if it.render and it.collection is not None]


def _collection_render_update(self, context):
    """A collection marked or unmarked for the camera while it is on: show and frame the new choice."""
    sc = context.scene
    if not core.render_camera_is_on(sc):
        return
    core.isolate(sc, camera_collections(sc.mecsub))
    cam, _made = core.render_camera(sc)
    core.picture_orientation(sc, sc.get("rb_camera_view", "FRONT"))
    core.frame_camera(sc, cam, context.evaluated_depsgraph_get())


class MECSUB_CollectionItem(bpy.types.PropertyGroup):
    collection: PointerProperty(type=bpy.types.Collection, name="Collection",
                                description="Apply, Check, On/Off, Levels and Remove work on the parts in this "
                                            "collection and its child collections")
    render: bpy.props.BoolProperty(name="Render Camera", default=False, update=_collection_render_update,
                                   description="With the render camera on, only the collections marked here are "
                                               "shown and rendered (none marked: everything)")


def studs_of(item):
    """The stud state of an entry of the collection list: 0 Logo, 1 Plain, 2 Off."""
    return core.stud_state(item.collection)


class MECSUB_UL_collections(bpy.types.UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index=0):
        row = layout.row(align=True)
        if item.collection is not None:     # a name, no field: its x only cleared the entry (user, 2026-09-28)
            row.label(text=item.collection.name, icon='OUTLINER_COLLECTION')
        else:                               # an empty entry: choose a collection
            row.prop(item, "collection", text="", icon='OUTLINER_COLLECTION')
        if item.collection is not None:     # Studs (UPDATES #84): an operator - it needs the bar and one undo step;
            from .panels import stud_icon   # each click steps on: Logo, Plain, Off
            row.operator("mecsub.studs", text="", emboss=False, **stud_icon(studs_of(item))).index = index
        row.prop(item, "render", text="", emboss=False,
                 icon='OUTLINER_OB_CAMERA' if item.render else 'CAMERA_DATA')


# ---------------------------------------------------------------- the collection list (UPDATES #33)
# The rules are in collection_list.py; here the list of this add-on: scene.mecsub.collections.
OWN_COLLECTIONS = (core.MASTER_COLL,)       # made by the add-on (scenes before 1.4): never listed


LOOSE_HINT = ("lies directly in the Scene Collection, which cannot be listed - put the model into a collection "
              "or use Selected")


def _prune(s):
    """Entries whose collection was deleted go (none are made empty any more)."""
    for i in reversed(range(len(s.collections))):
        if s.collections[i].collection is None:
            s.collections.remove(i)


def offered_collections(context):
    """What + offers with nothing selected (rule 2)."""
    s = context.scene.mecsub
    return collection_list.offered(context.scene, {it.collection for it in s.collections}, OWN_COLLECTIONS)


def list_collections(s, cols):
    """Put the collections into the list (those not in it yet); the last one becomes the selected entry.
    Returns the collections added."""
    _prune(s)
    listed = {it.collection for it in s.collections}
    new = [c for c in cols if c not in listed]
    for c in new:
        s.collections.add().collection = c
    if new:
        s.collections_index = len(s.collections) - 1
    return new


class MECSUB_MT_collection_add(bpy.types.Menu):
    bl_label = "Add a collection"

    def draw(self, context):
        for c in offered_collections(context):
            self.layout.operator("mecsub.collection_add", text=c.name, icon='OUTLINER_COLLECTION').name = c.name


class MECSUB_MT_collection_remove(bpy.types.Menu):
    bl_label = "Remove a collection from the list"

    def draw(self, context):
        for it in context.scene.mecsub.collections:
            if it.collection is not None:
                self.layout.operator("mecsub.collection_remove", text=it.collection.name,
                                     icon='OUTLINER_COLLECTION').name = it.collection.name


class MECSUB_OT_collection_add(bpy.types.Operator):
    bl_idname = "mecsub.collection_add"
    bl_label = "Add Collection"
    bl_description = ("With a part selected: add the collection of that part to the list (one part of the model is "
                      "enough). With nothing selected: choose from the collections that hold parts. Every mesh in "
                      "a listed collection is treated as a Mecabricks part - Renderbricker does not tell LEGO "
                      "parts from other meshes")
    bl_options = {'REGISTER', 'UNDO'}
    name: StringProperty(default="", options={'SKIP_SAVE'})        # the choice from the menu

    def invoke(self, context, event):
        if not self.name and not context.selected_objects and offered_collections(context):
            bpy.ops.wm.call_menu(name="MECSUB_MT_collection_add")
            return {'INTERFACE'}
        return self.execute(context)

    def _stop(self, context, text, level='INFO'):
        context.scene.mecsub.summary = text
        self.report({level}, "Renderbricker: " + text)
        return {'CANCELLED'}

    def execute(self, context):
        sc = context.scene
        s = sc.mecsub
        loose = []
        if self.name:                                   # from the menu (rule 2)
            cols = [c for c in offered_collections(context) if c.name == self.name]
            if not cols:
                return self._stop(context, f"{self.name} cannot be added to the list", 'WARNING')
        else:                                           # the collections of the selected objects (rule 1)
            sel = list(context.selected_objects)
            if not sel:
                if offered_collections(context):
                    return self._stop(context, "Select a part of the model first - then press +")
                if collection_list.loose_meshes(sc):
                    return self._stop(context, "The parts lie directly in the Scene Collection which cannot be "
                                               "listed - put the model into a collection or use Selected")
                return self._stop(context, "No collection with parts to add")
            cols, loose = collection_list.of_objects(sc, sel, OWN_COLLECTIONS)
            if not cols:                                # rule 4: a hint, no error
                return self._stop(context, f"{sel[0].name} {LOOSE_HINT}")
        new = list_collections(s, cols)
        if not new:
            return self._stop(context, f"{' and '.join(c.name for c in cols)}: already in the list")
        if not self.name and loose:                     # some of the selected parts cannot be listed
            s.summary = (f"{' and '.join(c.name for c in new)} added to the list, {len(loose)} selected "
                         f"object{'s' if len(loose) != 1 else ''} directly in the Scene Collection left out")
        _collection_render_update(None, context)
        return {'FINISHED'}


class MECSUB_OT_collection_remove(bpy.types.Operator):
    bl_idname = "mecsub.collection_remove"
    bl_label = "Remove Collection"
    bl_description = ("Remove the selected collection from the list; with no entry selected, choose which one "
                      "(the collection itself stays in the scene)")
    bl_options = {'REGISTER', 'UNDO'}
    name: StringProperty(default="", options={'SKIP_SAVE'})        # the choice from the popup

    @classmethod
    def poll(cls, context):
        return len(context.scene.mecsub.collections) > 0

    def _index(self, s):
        """The entry to remove, or None when it has to be chosen (rule 3)."""
        if self.name:
            return next((i for i, it in enumerate(s.collections)
                         if it.collection is not None and it.collection.name == self.name), None)
        if 0 <= s.collections_index < len(s.collections):
            return s.collections_index
        return 0 if len(s.collections) == 1 else None

    def invoke(self, context, event):
        s = context.scene.mecsub
        _prune(s)
        if len(s.collections) and not self.name and self._index(s) is None:
            bpy.ops.wm.call_menu(name="MECSUB_MT_collection_remove")
            return {'INTERFACE'}
        return self.execute(context)

    def execute(self, context):
        s = context.scene.mecsub
        _prune(s)
        i = self._index(s)
        if i is None:
            self.report({'INFO'}, "Renderbricker: choose the collection to remove")
            return {'CANCELLED'}
        s.collections.remove(i)
        s.collections_index = -1                        # none selected: the next - asks (rule 3)
        _collection_render_update(None, context)
        return {'FINISHED'}


class MECSUB_OT_collection_clear(bpy.types.Operator):
    bl_idname = "mecsub.collection_clear"
    bl_label = "Remove all collections from the list"
    bl_description = "Empty the list (the collections themselves stay in the scene)"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return len(context.scene.mecsub.collections) > 0

    def execute(self, context):
        s = context.scene.mecsub
        s.collections.clear()
        s.collections_index = -1
        _collection_render_update(None, context)
        return {'FINISHED'}


def draw_scope(L, s):
    """Collection / Selected, the list and the row Studs. Each row is greyed while an operation runs, the row Studs
    instead shows the bar of a stud switch (a disabled layout greys every row inside it - interface_layout.cc
    item_flag - so the panel draws this part outside its disabled body)."""
    idle = not s.running
    row = L.row(align=True)
    row.enabled = idle
    row.prop(s, "scope", expand=True)
    if s.scope != 'SELECTED':
        row = L.row()
        row.enabled = idle
        row.template_list("MECSUB_UL_collections", "", s, "collections", s, "collections_index", rows=3)
        sub = row.column(align=True)
        sub.operator("mecsub.collection_add", text="", icon='ADD')
        sub.operator("mecsub.collection_remove", text="", icon='REMOVE')
        sub.operator("mecsub.collection_clear", text="", icon='TRASH')
        i = s.collections_index
        if common.progress_in(L.row(), s, "studs"):
            if s.progress_esc:
                L.label(text="Esc: cancel", icon='CANCEL')
        elif 0 <= i < len(s.collections) and s.collections[i].collection is not None:
            st = studs_of(s.collections[i])            # Studs of the selected row, set directly (run 326, variant C)
            row = L.row(align=True)
            row.enabled = idle
            row.label(text="Studs")
            for value, state in enumerate(STUDS):
                op = row.operator("mecsub.studs", text=state.label, depress=st == value)
                op.index, op.state = i, state.identifier
        if not scope_collections(s):                    # what to do with an empty list
            col = L.column(align=True)
            col.enabled = idle
            col.scale_y = 0.8
            col.label(text="Select a part of the model, then +", icon='INFO')
            if collection_list.loose_meshes(s.id_data):
                col.label(text="Parts directly in the Scene Collection:", icon='BLANK1')
                col.label(text="put them into a collection or use Selected", icon='BLANK1')


def scope_empty_text(context):
    s = context.scene.mecsub
    if s.scope != 'SELECTED' and not scope_collections(s):
        return "Add a collection first: select a part of the model and press +"
    return "No mesh objects in scope"


# ---------------------------------------------------------------- sun sliders (user, 2026-09-30)
_BELOW_DUE = [0.0, None]        # when the mirrored sky of Bottom is made again, for which scene


def _below_tick():
    """Make the mirrored sky of Bottom again once the sliders have rested for a moment (every slider
    change would otherwise start a panorama render)."""
    import time
    if time.monotonic() < _BELOW_DUE[0]:
        return 0.25
    sc = bpy.data.scenes.get(_BELOW_DUE[1] or "")
    _BELOW_DUE[1] = None
    if sc is not None and sc.world is not None and sc.world.get(core.BELOW_TAG):
        core.apply_sky(sc, "BOTTOM")
        for win in bpy.context.window_manager.windows:
            for area in win.screen.areas:
                area.tag_redraw()
    return None


def sun_changed(scene, below):
    """After a slider change: the mirrored sky of Bottom is made again a little later."""
    if not below:
        return
    import time
    _BELOW_DUE[0], _BELOW_DUE[1] = time.monotonic() + 0.8, scene.name
    if bpy.app.background:
        _BELOW_DUE[0] = 0.0
        _below_tick()
    elif not bpy.app.timers.is_registered(_below_tick):
        bpy.app.timers.register(_below_tick, first_interval=0.3)


def _altitude_get(self):
    return 100.0 * core.altitude_position(core.sun_values(core.sky_world())["altitude"])


def _altitude_set(self, value):
    """Dragged or typed up to 100: a position on the slider (%); typed above 100: metres, as they are."""
    m = value if value > 100.0 else core.altitude_from_position(value / 100.0)
    sc = self.id_data
    sun_changed(sc, core.set_sun(sc, "altitude", m))


def _studio_prop(key, angle=False):
    """Render Camera: Studio (UPDATES #79) - the values live on the studio world, nothing is baked."""
    import math

    def get(self):
        v = core.studio_values(core.studio_world())[key]
        return math.radians(v) if angle else v

    def set(self, value):
        core.set_studio(key, math.degrees(value) if angle else value, scene=self.id_data)
    return get, set


def _sun_prop(key, angle=False):
    import math

    def get(self):
        v = core.sun_values(core.sky_world())[key]
        return math.radians(v) if angle else v

    def set(self, value):
        sc = self.id_data
        sun_changed(sc, core.set_sun(sc, key, math.degrees(value) if angle else value))
    return get, set


def _ink_seed_get(self):
    """Ink Seed of the Print sub-panel, read from the library's settings (candidate 1.4.0): the library's own tooltip
    names a Seed below that only Renderbricks Dev's panel has, and the vendored library stays byte for byte."""
    from .materials_ui import settings
    s = settings(self.id_data)
    return s.surface_ink_seed if s is not None else 0


def _ink_seed_set(self, value):
    from .materials_ui import settings
    s = settings(self.id_data)
    if s is not None:
        s.surface_ink_seed = value          # the library's update rebuilds the print's ink


def _sss_base():
    """The most common subsurface distance of the acting library's colours (3 mm in Physicalbricks 1.4.6), or None."""
    from .materials_ui import sss_groups
    groups = sss_groups()
    return groups[0][0] if groups else None


def _sss_mm_get(self):
    """SSS (mm) below SSS Factor: the library's factor times the most common distance - no value of its own."""
    from .materials_ui import settings
    s, base = settings(self.id_data), _sss_base()
    return s.sss_factor * base if s is not None and base and hasattr(s, "sss_factor") else 0.0


def _sss_mm_set(self, value):
    from .materials_ui import settings
    s, base = settings(self.id_data), _sss_base()
    if s is not None and base and hasattr(s, "sss_factor"):
        s.sss_factor = value / base            # the library's update writes its settings group


def _mmua_sss_get(self):
    from . import mmua
    return mmua.sss_depth(self.id_data)


def _mmua_sss_set(self, value):
    from . import mmua
    mmua.set_sss_depth(value)


def _pb_colors_get(self):
    from . import mb_colors
    return mb_colors.is_on()


def _pb_colors_set(self, value):
    from . import mb_colors
    mb_colors.set_on(value)


def _pb_colors_ui_set(self, value):
    from . import materials_ui
    materials_ui.colors_from_panel(value)


# Bevel Maps for EEVEE and Use Several Blender Processes left out of 1.4.0 (maintainer 29.11.2026: „Bevel Map und Use
# Several Blender Processes erst mal weglassen. Die Funktion macht aktuell wenig Sinn und muss überarbeitet werden.“):
# not in the panel; no maps are baked whatever a scene stored. Apply keeps its standard, several processes.
MAPS_OFFERED = False
CORES_OFFERED = False


def maps_on(s):
    """The bevel maps for EEVEE are baked: offered, the option on and the edges rounded by the shader."""
    return MAPS_OFFERED and bool(s.smooth_maps) and s.edges != 'BEVEL'


class MECSUB_Settings(bpy.types.PropertyGroup):
    # No "All" since 1.2.8 (maintainer, 2026-10-10: it converted other models in the scene by accident). The
    # numbers are those 1.2.7 stored (All 0, Selected 1, Collection 2): a scene saved with All reads as "" and
    # is set to Collection when it is loaded (scope_from_before).
    scope: EnumProperty(name="Scope", items=[
        ('COLLECTION', "Collection", "Mesh objects in the collections of the list and their child collections. "
                                     "Every mesh in them is treated as a Mecabricks part", 2),
        ('SELECTED', "Selected", "Selected mesh objects only. Every selected mesh is treated as a Mecabricks "
                                 "part", 1)],
        default='COLLECTION')     # the list starts empty (user, 2026-09-28)
    collections: CollectionProperty(type=MECSUB_CollectionItem)
    collections_index: IntProperty(default=0)
    ink_seed: IntProperty(name="Ink Seed", description="Another pattern of the print's ink (0 = the first one)",
                          min=0, max=9999, get=_ink_seed_get, set=_ink_seed_set)
    mmua_sss_depth: FloatProperty(
        name="SSS Depth", description="MMUA's Sss Depth for all solid materials at once, also of models imported later - "
        "how deep the light goes into the plastic (10 % at first; MMUA itself starts with 20 %). Overwrites values set on single "
        "parts in MMUA's own tab (Minifig > All)",
        min=0.0, max=100.0, step=100, precision=1, subtype='PERCENTAGE', get=_mmua_sss_get, set=_mmua_sss_set)
    pb_colors: BoolProperty(
        name="Physicalbricks Colors", description="The measured colours of Physicalbricks in the Mecabricks and MMUA "
        "materials, also of models imported later - off brings back Mecabricks' own. Needs Blender 5.0+",
        get=_pb_colors_get, set=_pb_colors_set, options=set())     # not animatable: a key would switch every frame
    # the panel's tick box: the same switch, run by the operator with the bar (maintainer 06.12.2026: a button with a
    # tick icon showed an outline, not the filled box of Blender's own tick boxes); pb_colors stays at once for scripts
    pb_colors_ui: BoolProperty(
        name="Physicalbricks Colors", description="The measured colours of Physicalbricks in the Mecabricks and MMUA "
        "materials, also of models imported later - off brings back Mecabricks' own. Needs Blender 5.0+",
        get=_pb_colors_get, set=_pb_colors_ui_set, options=set())
    sss_mm: FloatProperty(
        name="SSS (mm)",
        description="The base distance light travels inside the plastic, for every colour: the solid, rubber, glitter "
                    "and speckle colours have it, the others in proportion (lines below). 2 mm at first; changing it "
                    "changes the SSS Factor, and the factor changes it",
        min=0.0, soft_min=2.0, soft_max=6.0, step=10, precision=2, get=_sss_mm_get, set=_sss_mm_set)
    collection: PointerProperty(type=bpy.types.Collection, name="Collection",       # scenes from before: taken over
                                description="Apply, Check, On/Off, Levels and Remove work on the parts in this "
                                            "collection and its child collections")
    variant: EnumProperty(name="Variant", items=[
        ('A', "A - Mecabricks Normals", "Subdivision interpolates the imported custom normals (soft logo)"),
        ('B', "B - Geometric Normals", "Normals of the smoothed surface, creased edges sharp (crisp logo)")], default='A')
    view_level: IntProperty(name="Viewport", default=1, min=0, max=4, update=_levels_update,
                            description="Subdivision shown in the viewport (0: the original mesh - no viewport copy "
                                        "is stored, the file gets about a fifth smaller). Levels already baked "
                                        "switch at once, others are computed the first time. Above 2 rarely makes sense")
    render_level: IntProperty(name="Render", default=2, min=1, max=4, update=_levels_update,
                              description="Subdivision used for rendering (the checks use this level). 2 is enough even for "
                                          "close-ups; every further level multiplies the faces by three to four")
    prev_view_level: IntProperty(default=1)     # the confirmed levels (question above 2)
    prev_render_level: IntProperty(default=2)
    use_cores: bpy.props.BoolProperty(
        name="Use Several Blender Processes", default=True,
        description="Apply on larger scenes (about 40 meshes and more) starts several Blenders in the "
                    "background that share the parts, and loads the result into this scene - the scene is saved "
                    "first. How many depends on the processor and the free memory; every one of them uses "
                    "several processor cores itself")
    low_memory: bpy.props.EnumProperty(
        name="Low Memory", default='AUTO',
        items=[('AUTO', "Auto", "On only when a single part needs so much memory that otherwise less than half "
                                "the Blender processes could run (a part of many GB, like NINJAGO City's)"),
               ('OFF', "Off", "Every Blender process gets its share of the parts at once and books large parts "
                              "in a shared memory ledger - the fastest way when there is memory enough"),
               ('ON', "On", "The parts are cut into small segments, each baked by a fresh Blender that ends "
                            "afterwards and gives its memory back; a segment starts only when there is room - "
                            "slower, for computers with little memory (16 or 32 GB) or very large parts")],
        description="How the Blender processes share the parts: all at once (fastest) or in small segments "
                    "that need less memory")
    # Edges (UPDATES #43, maintainer 2026-10-13): the Radius in millimetres, the limits are his - "mm so machen 0.08
    # bis 0.2" (asked whether the field should end at 0.21, the importer's own 0.35 being an edge radius of
    # 0.208 mm, 2026-10-14: "Radius-Feld bleibt bei 0,2 mm"); the start is the size he found right on the model -
    # 2026-10-14: "Die Standardeinstellung für Bevel ist 0.15 mm", "0,15 gilt für beide, Shader und Bevel", then,
    # looking at the rounded corners of 18747: "Bevel Radius kannst Du Standard 0.1 setzen." (the shader gets 0.168)
    edges: EnumProperty(
        name="Edges",
        items=[('SHADER', "Shader", "The importer's material rounds the edges, as before: a Bevel node in Cycles, "
                                    "a baked map in EEVEE", 0),
               ('BEVEL', "Bevel", "Apply rounds the part's own sharp edges in the smooth copies - real geometry, "
                                  "the same in Cycles and EEVEE, also on parts without a map. Studs and logos "
                                  "keep the rounding Mecabricks modelled. The material's own rounding is off "
                                  "for these copies", 1)],
        default='SHADER',
        description="How the sharp edges of the parts are rounded. Changing it makes Apply convert the parts again")
    edge_radius: bpy.props.FloatProperty(
        name="Radius (mm)", default=0.1, min=0.001, max=10.0, step=1, precision=3,   # open for the test (2026-10-14)
        update=_radius_update,
        description="Radius of the rounded edges in millimetres of the real part: how far the rounding reaches on "
                    "each face from the edge. The same for the shader and for the bevel. 0.2 is close to the size "
                    "the importer shows; smaller values give finer edges. With Shader it takes effect at once on "
                    "the converted parts, with Bevel Apply makes the copies again")
    bevel_segments: bpy.props.IntProperty(
        name="Segments", default=2, min=1, max=3,      # maintainer 2026-10-14: "Standard für Segments auf 2 setzen."
        description="Facets of the bevel across an edge: 1 is a flat chamfer, 3 rounds the outline. The shading "
                    "is round with any number")
    edge_shader_too: bpy.props.BoolProperty(
        name="Bevel Shader Too", default=False,
        update=lambda self, context: _shader_too(context),
        description="For a test: the importer's bevel shader rounds the edges on top of the real bevel (Cycles: "
                    "Bevel node, EEVEE: its map), at the Radius. Takes effect at once, no Apply")
    smooth_maps: bpy.props.BoolProperty(
        name="Bevel Maps for EEVEE", default=False,
        description="EEVEE has no bevel shader; the importer shows a small baked map there, made for the coarse "
                    "import. With this on, Apply bakes the rounded edges of every converted part from its smooth "
                    "copy into a new map of the same size, so round rims come out clean in EEVEE. About a second "
                    "per part. The import mesh keeps its map, Remove takes the new maps out again")
    use_cache: bpy.props.BoolProperty(
        name="Cache File Next to the Scene", default=True, update=_cache_update,
        description="The subdivided copies are kept in <scene>_rbcache.blend next to the scene and "
                    "linked into it (as library overrides that carry the scene's materials): the scene file "
                    "stays about as large as the import. Needs a saved scene")
    use_log: bpy.props.BoolProperty(
        name="Log File", default=False,
        description="Write the results of Apply, Check and Convert Headless into <scene>_Renderbricker.log "
                    "next to the scene (appended, with date, settings and the full problem list). "
                    "Needs a saved scene")
    # Real Dimensions (scale_ui.py; maintainer 28.11.2026): the size of the file's Mecabricks models - no update
    # callback, only the operator and the handlers act on it
    real_dimensions: bpy.props.BoolProperty(
        name="Real Dimensions", default=True,
        description="On: Mecabricks models have the size of the real LEGO parts. Off: Mecabricks' size, a thousand "
                    "times larger")
    summary: StringProperty(default="")
    problems: CollectionProperty(type=MECSUB_Problem)
    running: bpy.props.BoolProperty(default=False)
    subdiv_state: StringProperty(default="NONE")         # refresh_state(): ON / OFF / MIXED / NONE
    progress: bpy.props.FloatProperty(default=0.0, min=0.0, max=1.0, subtype='FACTOR')
    progress_text: StringProperty(default="")
    progress_esc: bpy.props.BoolProperty(default=True)     # the running operation stops with Esc (the panel says so)
    progress_where: StringProperty(default="")      # the bar in this button's row (toggle, remove, move_cache), else on top
    # guide for new users (user, 2026-09-28): step card instead of the full panel
    wt_active: bpy.props.BoolProperty(default=False)
    wt_step: IntProperty(default=0, min=0)
    wt_checked: bpy.props.BoolProperty(default=False)      # Check ran after the last Apply
    wt_bad: IntProperty(default=0)                         # parts with problems in that Check
    wt_compared: bpy.props.BoolProperty(default=False)     # switched OFF and back ON
    wt_rendered: bpy.props.BoolProperty(default=False)     # rendered through the add-on
    # the sun of the add-on's sky, while the render camera is on (user, 2026-09-30): the values live on the
    # sky world, these only show them; the arrows beside them step in 10 deg / 1,000 m / 0.01
    sun_elevation: bpy.props.FloatProperty(
        name="Elevation", subtype='ANGLE', min=-0.2618, max=3.4034, precision=0,
        get=_sun_prop("elevation", True)[0], set=_sun_prop("elevation", True)[1],
        description="Height of the sun above the horizon: from 15° below it over the top (90°) to the other "
                    "side (195°). The arrows go in 10° steps, a typed value stays as it is")
    sun_rotation: bpy.props.FloatProperty(
        name="Rotation", subtype='ANGLE', min=0.0, max=6.2832, precision=0,
        get=_sun_prop("rotation", True)[0], set=_sun_prop("rotation", True)[1],
        description="Direction of the sun around the model. The arrows go in 10° steps, a typed value "
                    "stays as it is. With \"Sun turns with the camera\" this is the direction for the Front view")
    sun_altitude: bpy.props.FloatProperty(       # the slider's position; 0 ... 10,000 m on its first half
        name="Altitude", subtype='PERCENTAGE', min=0.0, max=100000.0, soft_min=0.0, soft_max=100.0, precision=0,
        get=_altitude_get, set=_altitude_set,
        description="Height of the viewer above the ground - the higher, the clearer and darker the sky. The "
                    "first half of the slider covers 0 to 10,000 m, the second 10,000 to 100,000 m. A typed "
                    "number above 100 is taken as metres. The arrows go in steps of 1,000 m up to 10,000 m and "
                    "of 10,000 m above")
    sky_strength: bpy.props.FloatProperty(
        name="Strength", min=0.0, max=10.0, soft_min=0.01, soft_max=0.1, precision=3,
        get=_sun_prop("strength")[0], set=_sun_prop("strength")[1],
        description="Brightness of the sky (Strength of the Background node): the slider goes from 0.01 to "
                    "0.1, a typed value can lie outside. The arrows go in steps of 0.01")
    # Render Camera: Sky | Studio (UPDATES #79, maintainer 03.12.2026); the studio's values live on its world
    look: bpy.props.EnumProperty(
        name="Look", default='SKY',
        items=(('SKY', "Sky", "The physical sky and its sun light the model"),
               ('STUDIO', "Studio", "A white studio lights the model evenly; the camera sees a plain grey behind it")))
    studio_rotation: bpy.props.FloatProperty(
        name="Rotation", subtype='ANGLE', min=0.0, max=6.2832, precision=0,
        get=_studio_prop("rotation", True)[0], set=_studio_prop("rotation", True)[1],
        description="Turns the studio around the model. The arrows go in 10° steps, a typed value stays as it is")
    studio_strength: bpy.props.FloatProperty(
        name="Strength", min=0.0, max=10.0, soft_min=0.1, soft_max=2.0, precision=2,
        get=_studio_prop("strength")[0], set=_studio_prop("strength")[1],
        description="Brightness of the studio (Strength of the Background node): the slider goes from 0.1 to 2, "
                    "a typed value can lie outside. The arrows go in steps of 0.1")
