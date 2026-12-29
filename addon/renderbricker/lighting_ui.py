"""Lighting, stage 1: the sub-panel in the sidebar and its buttons (UPDATES #95). The work is lighting.py's.

    MECSUB_LedSettings     Scene.mecsub_led: what the panel shows. With LEDs selected - themselves or by their part - the
                           values are theirs, a change goes to all of them; without one they are the next LED's. On the
                           scene, not on the window manager: Blender makes no undo step for a window manager's property
    MECSUB_OT_led_*        LED in Selected Parts, Select, Remove / Remove All, Show - one undo step each
    MECSUB_OT_led_place    Place by Click: a mode, one undo step per lamp
    MECSUB_PT_lighting     every button is one line high (maintainer 29.12.2026: „Keine gemischten Buttons mit
                           Doppelzeile.“): below NARROW they go below each other. draw() reads the scene's collection of
                           lamps and its line, never the whole file"""
import bpy
from mathutils import Vector

from . import color_shelf, lighting, materials_ui, panels
from .rbcore import leds, night

NARROW = 260                    # pixels at UI scale 1: three buttons side by side are cut below that
KINDS = [('DOT', "Dot", "One LED"),
         ('STRIP', "Strip", "A bar of LEDs, 36 x 6 mm"),
         ('SPOT', "Spot", "A small flood light that shines at something")]
COLORS = [('WARM', "Warm", "Warm white, 3000 K"),
          ('COOL', "Cool", "Cool white, 6500 K"),
          ('CUSTOM', "Custom", "A color of your own")]
ORDER = [key for key, _name, _tip in COLORS]
FOR = " For the next LED; with LEDs or parts with LEDs selected, for those"


# ---------------------------------------------------------------------------------------------------------- the values
def _get(name):
    """The value of the first selected LED, else the next one's."""
    def get(self):
        found = lighting.targets(bpy.context)
        value = leds.read(found[0])[name] if found else None
        if name == "color":
            return ORDER.index(value) if found else self.next_color
        return value if found else getattr(self, "next_" + name)
    return get


def _set(name):
    def set_(self, value):
        found = lighting.targets(bpy.context)
        if not found:
            setattr(self, "next_" + name, value)
            lighting.settle()
            return
        if name == "color":
            value = ORDER[value]
        elif name == "custom":
            value = [round(float(v), 6) for v in value]
        elif name == "brightness":
            value = round(float(value), 6)
        lighting.set_values(found, **{name: value})
    return set_


def _get_flag(name, without):
    def get(_self):
        found = lighting.targets(bpy.context)
        return leds.read(found[0])[name] if found else without
    return get


def _set_flag(name):
    def set_(_self, value):
        lighting.set_values(lighting.targets(bpy.context), **{name: bool(value)})
    return set_


def _hidden(kind, **k):
    return kind(options={'HIDDEN'}, **k)


class MECSUB_LedSettings(bpy.types.PropertyGroup):
    # options=set(): no keyframes. They would act on whatever is selected in that frame; Power of the light can be animated
    kind: bpy.props.EnumProperty(options=set(), name="Kind", items=KINDS, default='DOT', description="The next LED")
    color: bpy.props.EnumProperty(options=set(), name="Color", items=COLORS, get=_get("color"), set=_set("color"),
                                  description="Color of the light." + FOR)
    custom: bpy.props.FloatVectorProperty(options=set(), name="Custom Color", subtype='COLOR', size=3, min=0.0, max=1.0, get=_get("custom"),
                                          set=_set("custom"), description="Color of the light." + FOR)
    brightness: bpy.props.FloatProperty(options=set(), name="Brightness", min=0.0, soft_max=10.0, step=10, precision=2, get=_get("brightness"),
                                        set=_set("brightness"), description="1.00 is one LED of a real light kit." + FOR)
    skin: bpy.props.BoolProperty(options=set(), name="Skin", get=_get("skin"), set=_set("skin"),
                                 description="Softer glow, the part keeps its look in normal light. White turns warmer. "
                                             "For LEDs in solid parts")
    on: bpy.props.BoolProperty(options=set(), name="On", get=_get_flag("on", True), set=_set_flag("on"),
                               description="Switch the selected LEDs off and on; place, color and brightness stay")
    visible: bpy.props.BoolProperty(options=set(), name="LED Visible", get=_get_flag("visible", False), set=_set_flag("visible"),
                                    description="The camera sees the LED itself, also through transparent parts")
    night: bpy.props.BoolProperty(options=set(), name="Night", get=lambda self: night.is_on(self.id_data),
                                  set=lambda self, on: lighting.set_night(self.id_data, on),
                                  description="Dark surroundings and a brighter exposure, so that the LEDs show at their real "
                                              "strength. Off: world and exposure as before")
    # the next LED's values. A property with get and set keeps none of its own, and since Blender 5.0 an add-on cannot
    # put one beside it with self["name"]
    next_color: _hidden(bpy.props.IntProperty, default=0, min=0, max=len(COLORS) - 1)
    next_custom: _hidden(bpy.props.FloatVectorProperty, size=3, default=leds.DEFAULTS["custom"], min=0.0, max=1.0)
    next_brightness: _hidden(bpy.props.FloatProperty, default=leds.DEFAULTS["brightness"], min=0.0)
    next_skin: _hidden(bpy.props.BoolProperty, default=leds.DEFAULTS["skin"])


def shown_values(settings):
    """The panel's values as an LED's."""
    return {"kind": settings.kind, "color": settings.color, "custom": [round(v, 6) for v in settings.custom],
            "brightness": round(settings.brightness, 6), "skin": settings.skin}


# --------------------------------------------------------------------------------------------------------- the operators
def _select(context, objects):
    """Only these, as far as the view layer shows them. Returns how many."""
    for ob in list(context.selected_objects):
        ob.select_set(False)
    n = 0
    for ob in objects:
        if ob.name in context.view_layer.objects and ob.visible_get():
            ob.select_set(True)
            context.view_layer.objects.active = ob
            n += 1
    return n


class MECSUB_OT_led_in_parts(bpy.types.Operator):
    """One LED in the middle of every selected part. Transparent parts show it, solid parts glow (Physicalbricks, Cycles). A
    part that has an LED keeps it and takes the color and brightness above"""
    bl_idname = "mecsub.led_in_parts"
    bl_label = "LED in Selected Parts"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        if context.mode != 'OBJECT':
            return False
        if context.scene.mecsub_led.kind != 'DOT':
            cls.poll_message_set("Only a Dot fits into a part")
            return False
        if not any(o.type == 'MESH' or (leds.LED_KEY in o and o.parent is not None) for o in context.selected_objects):
            cls.poll_message_set("Select parts first")
            return False
        return True

    def execute(self, context):
        parts = [o for o in context.selected_objects if o.type == 'MESH']
        parts += [o.parent for o in lighting.targets(context) if o.parent is not None and o.parent not in parts
                  and leds.read(o)["place"] == "IN"]                      # an LED selected stands for its part
        line = lighting.set_in_parts(context.scene, list(dict.fromkeys(parts)), shown_values(context.scene.mecsub_led))
        self.report({'INFO'}, line)
        return {'FINISHED'}


def placing(wm):
    """The window Place by Click runs in, or None."""
    return next((w for w in wm.windows if any(op.bl_idname == "MECSUB_OT_led_place" for op in w.modal_operators)), None)


class MECSUB_OT_led_place(bpy.types.Operator):
    """Every click in the 3D view sets one LED: a Dot goes into a transparent part, or onto the surface clicked - with Shift \
into a solid part too. A Strip lies on the surface. A Spot takes two clicks: where it stands, what it shines at. \
Esc, a right click or a second press ends it"""
    bl_idname = "mecsub.led_place"
    bl_label = "Place by Click"
    bl_options = {'REGISTER'}                   # every lamp is an undo step of its own (undo_push), the mode is none

    stop = False                                # the second press asks the running mode to end

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    def invoke(self, context, event):
        cls = MECSUB_OT_led_place
        if placing(context.window_manager) is not None:
            cls.stop = True
            return {'CANCELLED'}
        if context.window is None:
            return {'CANCELLED'}
        cls.stop = False
        self._stands, self._held = None, False  # a Spot's first click: (object's name, place, normal, matrix) - never the
        context.window.cursor_modal_set('CROSSHAIR')        # object itself, Undo exchanges it
        self._say(context)
        context.window_manager.modal_handler_add(self)
        self._redraw(context)
        return {'RUNNING_MODAL'}

    def _say(self, context):
        kind = context.scene.mecsub_led.kind
        text = {'DOT': "LED: click a part or a surface   Shift: into a solid part", 'STRIP': "LED Strip: click a surface",
                'SPOT': "LED Spot: click where it stands"}[kind]
        if self._stands is not None:
            text = "LED Spot: click what it shines at"
        context.workspace.status_text_set(text + "   right click / Esc: end")

    @staticmethod
    def _redraw(context):
        for window in context.window_manager.windows:
            for area in window.screen.areas:
                if area.type == 'VIEW_3D':
                    area.tag_redraw()

    def _end(self, context):
        MECSUB_OT_led_place.stop = False
        context.window.cursor_modal_restore()
        context.workspace.status_text_set(None)
        self._redraw(context)
        return {'FINISHED'}

    def modal(self, context, event):
        if MECSUB_OT_led_place.stop or context.mode != 'OBJECT':
            self._end(context)
            return {'FINISHED', 'PASS_THROUGH'}
        if event.type in ('RIGHTMOUSE', 'ESC') and event.value == 'PRESS':
            return self._end(context)
        if event.type != 'LEFTMOUSE':
            return {'PASS_THROUGH'}
        if event.value != 'PRESS':              # what belongs to a click of ours: its release, a double click in one place
            held = self._held
            if event.value == 'RELEASE':
                self._held = False
            return {'RUNNING_MODAL'} if held or (event.value == 'DOUBLE_CLICK' and self._in_view(context, event)) else {'PASS_THROUGH'}
        if event.alt or not self._in_view(context, event):  # Alt: the view, with Emulate 3 Button Mouse
            return {'PASS_THROUGH'}
        self._held = True
        self._click(context, event)
        self._say(context)
        self._redraw(context)
        return {'RUNNING_MODAL'}

    @staticmethod
    def _in_view(context, event):
        return color_shelf._view_at(context, event.mouse_x, event.mouse_y)[0] is not None

    def _click(self, context, event):
        hit = color_shelf.hit_at(context, event.mouse_x, event.mouse_y)
        if hit is None:
            return
        values, target = shown_values(context.scene.mecsub_led), None
        if values["kind"] != 'SPOT':
            self._stands = None
        elif self._stands is None:
            self._stands = (hit.object.name_full, tuple(hit.at), tuple(hit.normal), [tuple(row) for row in hit.matrix])
            return
        else:
            name, at, normal, matrix = self._stands
            self._stands, target = None, hit.at
            ob = next((o for o in bpy.data.objects if o.name_full == name), None)
            if ob is None:                      # undone or deleted between the clicks
                self.report({'WARNING'}, "The object under the Spot is gone – click again")
                return
            hit = color_shelf.Hit(ob, Vector(at), Vector(normal), type(hit.matrix)(matrix))
        lamp, line = lighting.place(context.scene, values, hit, shift=event.shift, target=target)
        self.report({'INFO'}, line)
        if lamp is not None:
            bpy.ops.ed.undo_push(message="LED")

    def cancel(self, context):
        self._end(context)


class MECSUB_OT_led_select(bpy.types.Operator):
    """Select the LEDs in the selected parts; with no such part selected, all LEDs"""
    bl_idname = "mecsub.led_select"
    bl_label = "Select"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    def execute(self, context):
        lighting.settle()
        found = [o for o in lighting.targets(context) if not o.select_get()] or leds.lamps(context.scene)
        if not found:
            self.report({'INFO'}, "No LEDs in the scene")
            return {'FINISHED'}
        if not _select(context, found):
            self.report({'WARNING'}, "The LEDs are hidden in the viewport")
            return {'CANCELLED'}
        return {'FINISHED'}


class MECSUB_OT_led_remove(bpy.types.Operator):
    """Remove LEDs; their parts take their normal material again"""
    bl_idname = "mecsub.led_remove"
    bl_label = "Remove"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    whole: bpy.props.BoolProperty(name="All", options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def description(cls, _context, properties):
        return (("Remove all LEDs of the scene" if properties.whole else "Remove the selected LEDs and those in the selected parts")
                + "; the parts take their normal material again")

    def execute(self, context):
        found = leds.lamps(context.scene) if self.whole else lighting.targets(context)
        if not found:
            self.report({'WARNING'}, "Select an LED or its part first")
            return {'CANCELLED'}
        lighting.remove(found)
        return {'FINISHED'}


class MECSUB_OT_led_show(bpy.types.Operator):
    """Select the LEDs whose light a stud or a brick blocks"""
    bl_idname = "mecsub.led_show"
    bl_label = "Show"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    def execute(self, context):
        lighting.settle()                           # moved free or deleted by hand since
        names = set(leds.info(context.scene)["blocked"])
        if not names:
            self.report({'INFO'}, "No LED is blocked any more")
            return {'FINISHED'}
        if not _select(context, [o for o in leds.lamps(context.scene) if o.name in names]):
            self.report({'WARNING'}, "The LEDs are hidden in the viewport")
            return {'CANCELLED'}
        return {'FINISHED'}


# ------------------------------------------------------------------------------------------------------------- the panel
def _line(layout, context):
    """A row, in a narrow sidebar a column."""
    width = context.region.width / (context.preferences.system.ui_scale or 1.0) if context.region else NARROW
    return layout.row(align=True) if width >= NARROW else layout.column(align=True)


def _buttons(layout, context, draws):
    """Buttons side by side, below each other in a narrow sidebar. draws: (operator, text, enabled, {property: value})."""
    line = _line(layout, context)
    for name, text, enabled, values in draws:
        cell = line.column(align=True)
        cell.enabled = enabled
        op = cell.operator(name, text=text) if text else cell.operator(name)
        for key, value in values.items():
            setattr(op, key, value)


class MECSUB_PT_lighting(materials_ui._Sub, bpy.types.Panel):
    """LEDs in the model."""
    bl_label = "Lighting"
    bl_order = 3

    def draw(self, context):
        scene, s = context.scene, context.scene.mecsub_led
        found = lighting.targets(context)
        rules = [leds.state(o).get("rule") for o in found if leds.read(o)["place"] == "IN"]
        col = self.layout.column()
        col.row(align=True).prop(s, "kind", expand=True)
        row = _line(col, context)
        row.label(text="Color")
        row.row(align=True).prop(s, "color", expand=True)
        if s.color == 'CUSTOM':
            col.prop(s, "custom", text="")
        col.prop(s, "brightness")
        row = col.row()
        row.enabled = any(r in ('SOLID', 'NONE') for r in rules) if found else s.kind == 'DOT'
        row.prop(s, "skin")
        row = col.row()
        row.enabled = bool(found)
        row.prop(s, "on")
        if found:
            col.prop(s, "visible")
        col.operator(MECSUB_OT_led_in_parts.bl_idname)
        col.operator(MECSUB_OT_led_place.bl_idname, depress=placing(bpy.context.window_manager) is not None)
        col.separator()
        col.prop(s, "night")

        info = leds.info(scene)
        if info["line"]:
            panels.wrapped(col, info["line"], context)
        n = len(lighting.in_scene(scene))
        if not n:
            return
        col.separator()
        col.label(text=f"{n} LED" if n == 1 else f"{n} LEDs")
        _buttons(col, context, ((MECSUB_OT_led_select.bl_idname, "", True, {}),
                                (MECSUB_OT_led_remove.bl_idname, "", bool(found), {}),
                                (MECSUB_OT_led_remove.bl_idname, "Remove All", True, {"whole": True})))
        blocked = len(info["blocked"])
        if blocked:
            col.label(text="1 LED is blocked" if blocked == 1 else f"{blocked} LEDs are blocked", icon='ERROR')
            col.operator(MECSUB_OT_led_show.bl_idname)


CLASSES = (MECSUB_LedSettings, MECSUB_OT_led_in_parts, MECSUB_OT_led_place, MECSUB_OT_led_select, MECSUB_OT_led_remove, MECSUB_OT_led_show,
           MECSUB_PT_lighting)
