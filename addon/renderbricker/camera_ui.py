"""The render camera in the panel: ON/OFF, views, sun, transparency, samples."""
import bpy
from bpy.props import EnumProperty, IntProperty
from . import rbcore as core
from . import common, convert, importer, props, widgets


_VIEW_BEFORE = {}           # 3D viewport -> (view, relationship lines, statistics) before Render Camera ON


_PROPS_BEFORE = {}      # Properties editor: its tab before the render camera was switched on


def properties_output(context, on):
    """Render Camera ON: the Properties editors show the Output tab (resolution, scale, file); OFF: the
    tab they had before (user, 2026-09-28)."""
    screen = context.screen
    if screen is None:
        return
    for area in screen.areas:
        if area.type != 'PROPERTIES':
            continue
        space = area.spaces.active
        key = area.as_pointer()
        try:
            if on:
                _PROPS_BEFORE.setdefault(key, space.context)
                space.context = 'OUTPUT'
            elif key in _PROPS_BEFORE:
                space.context = _PROPS_BEFORE.pop(key)
        except (TypeError, AttributeError):
            pass
        area.tag_redraw()


def viewport_camera(context, on):
    """Render Camera ON (and the view buttons): the 3D viewport of the button looks through the camera,
    relationship lines off, statistics on; OFF: back to how it was before (user, 2026-09-28). Without a
    3D viewport (scripts) nothing."""
    properties_output(context, on)
    area = context.area if context.area and context.area.type == 'VIEW_3D' else None
    if area is None and context.screen:
        area = next((a for a in context.screen.areas if a.type == 'VIEW_3D'), None)
    if area is None:
        return
    space = area.spaces.active
    r3d, ov = space.region_3d, space.overlay
    key = area.as_pointer()
    if on:
        if key not in _VIEW_BEFORE:
            _VIEW_BEFORE[key] = (r3d.view_perspective, ov.show_relationship_lines, ov.show_stats)
        r3d.view_perspective = 'CAMERA'
        ov.show_relationship_lines = False
        ov.show_stats = True
        region = next((r for r in area.regions if r.type == 'WINDOW'), None)
        if region is not None:                  # the camera frame fills the viewport (Frame Camera Bounds)
            try:
                with context.temp_override(area=area, region=region):
                    bpy.ops.view3d.view_center_camera()
            except RuntimeError:
                pass
    else:
        before = _VIEW_BEFORE.pop(key, None)
        if before is None:
            before = ('PERSP', ov.show_relationship_lines, ov.show_stats)
        r3d.view_perspective = before[0]        # a camera view before: now through the scene's own camera
        ov.show_relationship_lines, ov.show_stats = before[1], before[2]
    area.tag_redraw()


class MECSUB_OT_render_camera(bpy.types.Operator):
    bl_idname = "mecsub.render_camera"
    bl_label = "Render Camera"
    bl_description = ("ON: the camera \"Renderbricks\" (framing the whole model) and the world \"Renderbricks Sky\" "
                      "(Physical Sky) become active and the Renderbricks render settings are taken over. OFF: the "
                      "scene's camera, world and render settings from before come back - nothing of your own setup "
                      "is overwritten. ON again brings back the settings you had at the last OFF (samples, "
                      "Transparent, Resolution Scale ...); Shift+click starts fresh from the setup scene")
    bl_options = {'REGISTER', 'UNDO'}
    fresh: bpy.props.BoolProperty(default=False, options={'SKIP_SAVE'})

    def invoke(self, context, event):
        self.fresh = event.shift
        return self.execute(context)

    def execute(self, context):
        common.object_mode(context)
        sc = context.scene
        if core.render_camera_is_on(sc):
            text = core.render_camera_off(sc)
            viewport_camera(context, False)
            viewport_clip(context, False)
        else:
            text = core.render_camera_on(sc, props.setup_blend(), context.evaluated_depsgraph_get(),
                                         props.camera_collections(sc.mecsub), fresh=self.fresh)
            viewport_camera(context, True)
            viewport_clip(context, True)
        context.scene.mecsub.summary = text
        self.report({'INFO'}, "Renderbricker: " + text)
        convert.redraw(context)
        return {'FINISHED'}


CLIP_START = 0.001        # 1 mm of the model at real size (a stud is 1.6 mm): not cut when zooming in (UPDATES #19)
CLIP_RANGE = 1e6          # clip end / clip start beyond this: the depth buffer too coarse, z-fighting speckles
CLIP_FAR = 1e5            # clip end in clip starts: 100 m of the model - pulling the view back cuts nothing (maintainer
                          # 28.11.2026: „Far Clipping war noch zu kurz“; Blender's 1000 is 1 m of a model at scale 1);
                          # no further either: an orthographic view starts Cycles' rays at clip end / 2, 5000 m gave
                          # zigzag edges and black specks at real size (UPDATES #76)
CLIP_TOL = 1e-5           # relative: a value stored as float32 is the value (0.001 is 0.0010000000475)
CLIP_KEY = "rb_clip_prev"


def _clip_same(a, b):
    return abs(a - b) <= CLIP_TOL * max(abs(a), abs(b))


def clip_target(scene):
    """Clip Start of 1 mm of the model: 0.001 at real size (scale 0.001), 1.0 for an import at scale 1 (mm units) -
    0.001 there, with clip end 10000, left every Solid view speckled (maintainer 26.11.2026: „das muss sauber
    aussehen“)."""
    from . import rbcore as core
    return CLIP_START * 1000.0 * core.camera.world_unit(scene)     # Mecabricks parts are modelled in mm


def viewport_clip(context, on, keep=True):
    """3D views of all screens: Clip Start down to 1 mm of the model (on) - and up to it where an earlier version left
    it too small for the depth buffer -, Clip End to 100 m of the model (CLIP_FAR, up or down), the values from before
    back (off). keep=False (Apply) sets it without remembering."""
    import json
    sc = context.scene
    if on:
        prev = []
        target = clip_target(sc)
        far = CLIP_FAR * target
        for scr in bpy.data.screens:
            for i, a in enumerate(scr.areas):
                if a.type == 'VIEW_3D':
                    sp = a.spaces.active
                    start, end = sp.clip_start, sp.clip_end
                    larger = start > target and not _clip_same(start, target)
                    coarse = start < target and far / max(start, 1e-12) > CLIP_RANGE
                    if larger or coarse or not _clip_same(end, far):
                        prev.append([scr.name, i, start, end])
                        sp.clip_start = target
                        sp.clip_end = far
        if keep and prev and CLIP_KEY not in sc:
            sc[CLIP_KEY] = json.dumps(prev)
    else:
        prev = json.loads(sc.get(CLIP_KEY, "[]"))
        for name, i, v, *end in prev:                 # files of 1.4.0 before 28.11.2026: no clip end stored
            scr = bpy.data.screens.get(name)
            if scr and i < len(scr.areas) and scr.areas[i].type == 'VIEW_3D':
                scr.areas[i].spaces.active.clip_start = v
                if end:
                    scr.areas[i].spaces.active.clip_end = end[0]
        sc.pop(CLIP_KEY, None)


def clip_follow(scene, factor):
    """The clip values stored for the way back (CLIP_KEY: start, and end where stored) times factor - Real
    Dimensions changed the size of the models."""
    import json
    raw = scene.get(CLIP_KEY)
    if not raw:
        return
    prev = json.loads(raw)
    for entry in prev:
        for i in range(2, len(entry)):
            entry[i] = entry[i] * factor
    scene[CLIP_KEY] = json.dumps(prev)


class MECSUB_OT_frame_camera(bpy.types.Operator):
    bl_idname = "mecsub.frame_camera"
    bl_label = "Frame Camera"
    bl_description = ("Move the camera \"Renderbricks\" so that all visible parts fill the picture again (its "
                      "direction stays), e.g. after adding parts")
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return core.render_camera_is_on(context.scene)

    def execute(self, context):
        common.object_mode(context)
        cam, _made = core.render_camera(context.scene)
        core.picture_orientation(context.scene, context.scene.get("rb_camera_view", "FRONT"))
        ok = core.frame_camera(context.scene, cam, context.evaluated_depsgraph_get())
        self.report({'INFO'}, "Renderbricker: " + ("camera Renderbricks framed" if ok else "no visible parts to frame"))
        return {'FINISHED'}


class MECSUB_OT_camera_view(bpy.types.Operator):
    bl_idname = "mecsub.camera_view"
    bl_label = "Camera View"
    bl_description = ("Turn the camera \"Renderbricks\" around the model and frame it: Front is the view of the "
                      "setup scene, Right / Back / Left go round in 90° steps, Top and Bottom look straight down "
                      "and up. For Bottom the sky is mirrored vertically, so the sun lights the underside (the "
                      "first time the sky is rendered as a panorama, a few seconds)")
    bl_options = {'REGISTER', 'UNDO'}
    view: EnumProperty(items=[(k, label, "") for k, label, _d in core.CAMERA_VIEWS], default="FRONT")

    @classmethod
    def poll(cls, context):
        return core.render_camera_is_on(context.scene)

    def execute(self, context):
        common.object_mode(context)
        ok = core.camera_view(context.scene, self.view, context.evaluated_depsgraph_get())
        viewport_camera(context, True)
        if not ok:
            self.report({'WARNING'}, "Renderbricker: no camera or no visible parts to frame")
        if self.view == "BOTTOM" and context.scene.world and not context.scene.world.get(core.BELOW_TAG)                 and context.scene.world.get(core.SKY_TAG):
            self.report({'WARNING'}, "Renderbricker: mirrored sky not made (see the console)")
        convert.redraw(context)
        return {'FINISHED'}


class MECSUB_OT_sun_follow(bpy.types.Operator):
    bl_idname = "mecsub.sun_follow"
    bl_label = "Sun turns with the camera"
    bl_description = ("Off (default): the sun stays where it is and the views show the model from all sides in the "
                      "same light. On: the sun turns with the camera, so every view is lit as the Front view")
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return core.render_camera_is_on(context.scene)

    def execute(self, context):
        sc = context.scene
        sc[core.SUN_FOLLOW] = not bool(sc.get(core.SUN_FOLLOW))
        note = core.apply_sky(sc, sc.get("rb_camera_view", "FRONT"))
        if note:
            self.report({'WARNING'}, "Renderbricker: " + note)
        convert.redraw(context)
        return {'FINISHED'}


class MECSUB_OT_studio_follow(bpy.types.Operator):
    bl_idname = "mecsub.studio_follow"
    bl_label = "Studio Turns with the Camera"
    bl_description = ("Off (default): the studio stays where it is and the views show the model from all sides in the "
                      "same light. On: the studio turns with the camera, so every view is lit as the Front view")
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return core.render_camera_is_on(context.scene)

    def execute(self, context):
        sc = context.scene
        sc[core.STUDIO_FOLLOW] = not bool(sc.get(core.STUDIO_FOLLOW))
        note = core.apply_sky(sc, sc.get("rb_camera_view", "FRONT"))
        if note:
            self.report({'WARNING'}, "Renderbricker: " + note)
        convert.redraw(context)
        return {'FINISHED'}


SUN_ROWS = (("sun_elevation", "elevation", "Elevation"), ("sun_rotation", "rotation", "Rotation"),
            ("sun_altitude", "altitude", "Altitude (m)"), ("sky_strength", "strength", "Strength"))


def sun_poll(context):
    return core.render_camera_is_on(context.scene) and core.sky_world() is not None


class MECSUB_OT_sun_step(bpy.types.Operator):
    bl_idname = "mecsub.sun_step"
    bl_label = "Sun Step"
    bl_options = {'REGISTER', 'UNDO'}
    key: bpy.props.StringProperty(options={'SKIP_SAVE'})
    direction: IntProperty(default=1, options={'SKIP_SAVE'})

    @classmethod
    def description(cls, context, properties):
        size = {"elevation": "10°", "rotation": "10°", "altitude": "1,000 m (10,000 m above 10,000 m)",
                "strength": "0.01"}.get(properties.key, "")
        return f"One step {'up' if properties.direction > 0 else 'down'} ({size})"

    @classmethod
    def poll(cls, context):
        return sun_poll(context)

    def execute(self, context):
        sc = context.scene
        now = core.sun_values(core.sky_world())[self.key]
        props.sun_changed(sc, core.set_sun(sc, self.key, core.sun_step(self.key, now, self.direction)))
        convert.redraw(context)
        return {'FINISHED'}


class MECSUB_OT_sun_reset(bpy.types.Operator):
    bl_idname = "mecsub.sun_reset"
    bl_label = "Back to the standard"
    bl_options = {'REGISTER', 'UNDO'}
    key: bpy.props.StringProperty(options={'SKIP_SAVE'})

    @classmethod
    def description(cls, context, properties):
        v = core.sun_standard(context.scene, properties.key)
        unit = {"elevation": "°", "rotation": "°", "altitude": " m"}.get(properties.key, "")
        return f"Back to the Renderbricks standard: {v:g}{unit}"

    @classmethod
    def poll(cls, context):
        return sun_poll(context)

    def execute(self, context):
        sc = context.scene
        props.sun_changed(sc, core.set_sun(sc, self.key, core.sun_standard(sc, self.key)))
        convert.redraw(context)
        return {'FINISHED'}


# ---------------------------------------------------------------- Sky | Studio (UPDATES #79, maintainer 03.12.2026)
STUDIO_ROWS = (("studio_rotation", "rotation", "Rotation"), ("studio_strength", "strength", "Strength"))


class MECSUB_OT_look(bpy.types.Operator):
    """Sky: the physical sky and its sun light the model. Studio: a white studio (HDRI White Home Studio, Poly Haven,
    CC0) lights it evenly, reflections and glass show the studio and the camera sees a plain grey behind the model"""
    bl_idname = "mecsub.look"
    bl_label = "Sky or Studio"
    bl_options = {'REGISTER', 'UNDO'}
    look: EnumProperty(items=(('SKY', "Sky", ""), ('STUDIO', "Studio", "")), options={'SKIP_SAVE'})

    @classmethod
    def description(cls, context, properties):
        """One sentence per button, not the docstring."""
        if properties.look == 'STUDIO':
            return ("A white studio (HDRI White Home Studio, Poly Haven, CC0) lights the model evenly; reflections and "
                    "glass show it, the camera sees a plain grey behind the model")
        return "The physical sky and its sun light the model"

    @classmethod
    def poll(cls, context):
        return core.render_camera_is_on(context.scene)

    def execute(self, context):
        sc = context.scene
        view = sc.get("rb_camera_view", "FRONT")
        sc.mecsub.look = self.look
        note = core.apply_sky(sc, view)
        if note and self.look == 'STUDIO':
            sc.mecsub.look = 'SKY'
            core.apply_sky(sc, view)
            self.report({'WARNING'}, "Renderbricker: " + note)
            convert.redraw(context)
            return {'CANCELLED'}
        if note:
            self.report({'WARNING'}, "Renderbricker: " + note)
        convert.redraw(context)
        return {'FINISHED'}


def studio_poll(context):
    return core.render_camera_is_on(context.scene) and core.studio_world() is not None


class MECSUB_OT_studio_step(bpy.types.Operator):
    bl_idname = "mecsub.studio_step"
    bl_label = "Studio Step"
    bl_options = {'REGISTER', 'UNDO'}
    key: bpy.props.StringProperty(options={'SKIP_SAVE'})
    direction: IntProperty(default=1, options={'SKIP_SAVE'})

    @classmethod
    def description(cls, context, properties):
        size = {"rotation": "10°", "strength": "0.1"}.get(properties.key, "")
        return f"One step {'up' if properties.direction > 0 else 'down'} ({size})"

    @classmethod
    def poll(cls, context):
        return studio_poll(context)

    def execute(self, context):
        now = core.studio_values(core.studio_world())[self.key]
        core.set_studio(self.key, core.studio_step(self.key, now, self.direction), scene=context.scene)
        convert.redraw(context)
        return {'FINISHED'}


class MECSUB_OT_studio_reset(bpy.types.Operator):
    bl_idname = "mecsub.studio_reset"
    bl_label = "Studio Back to the Standard"
    bl_options = {'REGISTER', 'UNDO'}
    key: bpy.props.StringProperty(options={'SKIP_SAVE'})

    @classmethod
    def description(cls, context, properties):
        v = core.STUDIO_STANDARD.get(properties.key, 0.0)
        return f"Back to the Renderbricks standard: {v:g}{'°' if properties.key == 'rotation' else ''}"

    @classmethod
    def poll(cls, context):
        return studio_poll(context)

    def execute(self, context):
        core.set_studio(self.key, core.STUDIO_STANDARD[self.key], scene=context.scene)
        convert.redraw(context)
        return {'FINISHED'}


def draw_studio(col, context):
    """The studio's two rows, drawn as the sun's."""
    if core.studio_world() is None:
        return
    s = context.scene.mecsub
    col.separator(factor=0.5)
    for prop, key, label in STUDIO_ROWS:
        row = col.row(align=True)
        op = row.operator("mecsub.studio_step", text="", icon='TRIA_LEFT')
        op.key, op.direction = key, -1
        row.prop(s, prop, text=label, slider=True)
        op = row.operator("mecsub.studio_step", text="", icon='TRIA_RIGHT')
        op.key, op.direction = key, 1
        row.operator("mecsub.studio_reset", text="", icon='LOOP_BACK').key = key
    col.separator(factor=0.5)


PREV_SHADING = "rb_prev_shading"        # scene: the 3D views' shading before a Cycles / EEVEE button


def view3d_spaces(context):
    """The 3D views of the current window."""
    screen = context.window.screen if context.window else context.screen
    return [a.spaces.active for a in screen.areas if a.type == 'VIEW_3D'] if screen else []


def viewport_engine(context):
    """'CYCLES' or 'EEVEE' when a 3D view renders (Rendered) with that engine, else ''."""
    eevee = core.is_eevee(context.scene)
    for sp in view3d_spaces(context):
        if sp.shading.type == 'RENDERED':
            return 'EEVEE' if eevee else 'CYCLES'
    return ''


class MECSUB_OT_render_engine(bpy.types.Operator):
    """Cycles or EEVEE in the viewport, with the Renderbricks sky (user, 2026-09-30/10-01): each button switches
    its engine on or off - pressed, the 3D views show it and F12 renders with it; pressed again, the views go
    back to the shading they had"""
    bl_idname = "mecsub.render_engine"
    bl_label = "Render Engine"
    bl_options = {'REGISTER', 'UNDO'}
    engine: EnumProperty(items=(('CYCLES', "Cycles", ""), ('EEVEE', "EEVEE", "")), options={'SKIP_SAVE'})

    @classmethod
    def description(cls, context, properties):
        if properties.engine == 'EEVEE':
            return ("On: EEVEE in the viewport (Rendered, with the Renderbricks sky and its sun lamp) and "
                    "for rendering, with everything EEVEE can do. The lamp \"Renderbricks Sun\" stands in for the "
                    "sky's sun, linked to the sun sliders. Off: the viewport as before")
        return ("On: Cycles in the viewport (Rendered) and for rendering - the physical sky with its sun disc "
                "lights the model. Off: the viewport as before")

    @classmethod
    def poll(cls, context):
        return core.render_camera_is_on(context.scene)

    def execute(self, context):
        sc = context.scene
        spaces = view3d_spaces(context)
        current = viewport_engine(context)
        if current == self.engine:                  # pressed again: off, the views as before
            prev = sc.get(PREV_SHADING, 'SOLID')
            for sp in spaces:
                sp.shading.type = prev
            convert.redraw(context)
            return {'FINISHED'}
        if not current and spaces:                  # the shading to go back to
            sc[PREV_SHADING] = spaces[0].shading.type
        note = core.set_engine(sc, self.engine)
        for sp in spaces:                           # Rendered: the scene's settings, as F12 renders
            sp.shading.type = 'RENDERED'            # (EEVEE too - user, 2026-10-02: not Material Preview)
            sp.shading.use_scene_world_render = True
            sp.shading.use_scene_lights_render = True
        if note:
            self.report({'WARNING'}, "Renderbricker: " + note)
        convert.redraw(context)
        return {'FINISHED'}


def draw_sun(col, context):
    """The four sun sliders, each with step arrows and a reset button (user, 2026-09-30)."""
    if core.sky_world() is None:
        return
    s = context.scene.mecsub
    col.separator(factor=0.5)
    for prop, key, label in SUN_ROWS:
        row = col.row(align=True)
        op = row.operator("mecsub.sun_step", text="", icon='TRIA_LEFT')
        op.key, op.direction = key, -1
        if key == "altitude":               # the slider shows its position, the name the metres
            label = f"Altitude {core.sun_values(core.sky_world())['altitude']:,.0f} m"
        row.prop(s, prop, text=label, slider=True)
        op = row.operator("mecsub.sun_step", text="", icon='TRIA_RIGHT')
        op.key, op.direction = key, 1
        row.operator("mecsub.sun_reset", text="", icon='LOOP_BACK').key = key
    seen = bool(core.sky_world().get(core.SUN_PICTURE))      # user, 2026-09-30
    col.operator("mecsub.sun_picture", text="Sun in Picture: on" if seen else "Sun in Picture: off",
                 icon='HIDE_OFF' if seen else 'HIDE_ON', depress=seen)
    col.separator(factor=0.5)


class MECSUB_OT_sun_picture(bpy.types.Operator):
    bl_idname = "mecsub.sun_picture"
    bl_label = "Sun in Picture"
    bl_description = ("Off (default): the sun disc is not seen in the picture, but it lights the model as before - "
                      "highlights, sharp shadows and reflections stay. On: the sun disc is seen where the camera "
                      "looks at the sky")
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return sun_poll(context)

    def execute(self, context):
        w = core.sky_world()
        w[core.SUN_PICTURE] = not bool(w.get(core.SUN_PICTURE))
        core.sun_picture_setup(w)
        convert.redraw(context)
        return {'FINISHED'}


def mecabricks_import_available():
    """The import operator of Mecabricks Lite or Advanced is registered."""
    try:
        bpy.ops.import_mecabricks.zmbx.get_rna_type()
        return True
    except (KeyError, AttributeError):
        return False


# Where to get Nicolas' importers - Lite is free, Advanced is paid (maintainer 2026-11-07, UPDATES #58: "idealerweise
# den Lite-Importer, weil er ist umsonst ... und dazu die Links, wo man sie sich runterladen kann").
MECABRICKS_SHOP = (("Mecabricks Lite (free)", "https://www.mecabricks.com/en/shop/product/2"),
                   ("Mecabricks Advanced (paid)", "https://www.mecabricks.com/en/shop/product/4"),
                   ("Mecabricks shop", "https://www.mecabricks.com/en/shop"))


class MECSUB_OT_import_mecabricks(bpy.types.Operator):
    bl_idname = "mecsub.import_mecabricks"
    bl_label = "Import from Mecabricks"

    @classmethod
    def description(cls, context, properties):
        if mecabricks_import_available():
            # (UPDATES #42, maintainer 2026-10-11: "... es muss klar sein, dass die Import Funktion nicht als
            #  eingebauter Importer missverstanden wird.")
            return ("Starts the Mecabricks add-on by Nicolas 'Scrubs' Jarraud to import a Mecabricks scene (.zmbx) - "
                    "the same as File > Import > Mecabricks (.zmbx). Renderbricker is an independent add-on, not an "
                    "official Mecabricks product, and has no importer of its own. The collection of an imported "
                    "model is put into the collection list, whichever way it is imported")
        return ("Needs the Mecabricks Lite (free) or Advanced (paid) add-on by Nicolas 'Scrubs' Jarraud, "
                "installed and enabled - both in the Mecabricks shop (links below the button)")

    @classmethod
    def poll(cls, context):
        return mecabricks_import_available()

    def execute(self, context):
        from . import import_watch, load_bar
        import_watch.no_relationship_lines()                # before the import too (maintainer 29.11.2026)
        load_bar.wrap()                                     # the load bar in the status bar (load_bar.py)
        bpy.ops.import_mecabricks.zmbx('INVOKE_DEFAULT')    # the model's collection goes into the list by itself:
        return {'FINISHED'}                                 # import_watch.py, whoever imports (UPDATES #41)


def draw_import(L, context, depress=False):
    """Import from Mecabricks at the top of the panel; greyed out with a note while no Mecabricks
    add-on is enabled (user, 2026-09-30). depress: drawn as the next thing to do (the guide's first step)."""
    ok = mecabricks_import_available()
    from . import operators
    if operators.start_collection(context.scene) is not None:     # only while Blender's start collection is there
        L.operator("mecsub.clear_scene", icon='X')     # (maintainer 30.11.2026: „Ja, Clear Scene so umbauen.“)
    row = L.row()
    row.scale_y = 1.3
    from . import load_bar
    if load_bar.active():                                    # an import runs: its bar in place of the button
        load_bar.draw(row)
    else:
        row.operator("mecsub.import_mecabricks", icon='IMPORT', depress=depress and ok)
    from . import scale_ui
    scale_ui.draw(L, context)                                # Real Dimensions directly under the button
    if not ok:
        col = L.column(align=True)
        col.scale_y = 0.8
        col.label(text="Needs the Mecabricks add-on", icon='INFO')
        col.label(text="(Lite or Advanced), enabled", icon='BLANK1')
        links = L.column(align=True)
        for text, url in MECABRICKS_SHOP:
            links.operator("wm.url_open", text=text, icon='URL').url = url
    else:                               # which importer it is (UPDATES #34); red when two are enabled
        line = importer.importer_line()
        if line:
            box = L.column(align=True)
            box.alert = line[1]
            widgets.bullets(box, (line[0],), context, prefix="")


def is_transparent(scene):
    cyc = getattr(scene, "cycles", None)
    return scene.render.film_transparent and (cyc is None or getattr(cyc, "film_transparent_glass", True))


class MECSUB_OT_transparent(bpy.types.Operator):
    bl_idname = "mecsub.transparent"
    bl_label = "Transparent"
    bl_description = ("Film Transparent together with Transparent Glass: the sky is left out of the picture "
                      "(alpha), and glass shows what lies behind it in the final image. The sky still lights "
                      "the model. Render Camera OFF brings back your own setting")
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return core.render_camera_is_on(context.scene)

    def execute(self, context):
        sc = context.scene
        on = not is_transparent(sc)
        sc.render.film_transparent = on
        cyc = getattr(sc, "cycles", None)
        if cyc is not None and hasattr(cyc, "film_transparent_glass"):
            cyc.film_transparent_glass = on
        convert.redraw(context)
        return {'FINISHED'}


SAMPLE_LEVELS = (("Low", 128), ("Medium", 256), ("Good", 512), ("High", 1024))   # user, 2026-09-28


def render_samples(sc):
    return sc.eevee.taa_render_samples if sc.render.engine.startswith("BLENDER_EEVEE") else sc.cycles.samples


class MECSUB_OT_samples(bpy.types.Operator):
    bl_idname = "mecsub.samples"
    bl_label = "Render Samples"
    bl_options = {'REGISTER', 'UNDO'}
    samples: IntProperty(default=1024, min=1)

    @classmethod
    def description(cls, context, properties):
        name = next((n for n, v in SAMPLE_LEVELS if v == properties.samples), "")
        return (f"{name}: {properties.samples} render samples (Cycles and EEVEE). Render Camera OFF brings "
                f"your own samples back")

    def execute(self, context):
        sc = context.scene
        sc.cycles.samples = self.samples
        sc.eevee.taa_render_samples = self.samples
        return {'FINISHED'}


def draw_render_camera(L, context, render_button=True):
    sc = context.scene
    on = core.render_camera_is_on(sc)
    col = L.column(align=True)
    row = col.row(align=True)
    row.operator("mecsub.render_camera", text=f"Render Camera: {'ON' if on else 'OFF'}",
                 icon='OUTLINER_OB_CAMERA' if on else 'CAMERA_DATA', depress=on)
    row.operator("mecsub.frame_camera", text="", icon='VIEW_CAMERA')
    if on:
        # the engine right under the camera button (user, 2026-09-30)
        shown = viewport_engine(context)         # both off until one is pressed (user, 2026-10-01)
        row = col.row(align=True)
        row.operator("mecsub.render_engine", text="Cycles", icon='SHADING_RENDERED',     # the viewport's icons:
                     depress=shown == 'CYCLES').engine = 'CYCLES'                   # Rendered, Material Preview
        row.operator("mecsub.render_engine", text="EEVEE", icon='MATERIAL', depress=shown == 'EEVEE').engine = 'EEVEE'
        look = sc.mecsub.look                    # Sky | Studio (UPDATES #79)
        row = col.row(align=True)
        row.operator("mecsub.look", text="Sky", icon='LIGHT_SUN', depress=look == 'SKY').look = 'SKY'
        row.operator("mecsub.look", text="Studio", icon='LIGHT_AREA', depress=look == 'STUDIO').look = 'STUDIO'
        only = props.camera_collections(sc.mecsub)
        if only:
            col.label(text="Only: " + ", ".join(c.name for c in only), icon='HIDE_OFF')
        current = sc.get("rb_camera_view", "")
        for keys in (core.CAMERA_VIEWS[0:2], core.CAMERA_VIEWS[2:4], core.CAMERA_VIEWS[4:6]):   # in pairs
            row = col.row(align=True)
            for k, label, _d in keys:
                row.operator("mecsub.camera_view", text=label, depress=(k == current)).view = k
        if look == 'STUDIO':                    # only Rotation and Strength (maintainer 03.12.2026)
            follow = bool(sc.get(core.STUDIO_FOLLOW))   # as the sun (maintainer 06.12.2026)
            col.operator("mecsub.studio_follow", text="Studio: turns with the camera" if follow else "Studio: fixed",
                         icon='LIGHT_AREA', depress=follow)
            draw_studio(col, context)
        else:
            follow = bool(sc.get(core.SUN_FOLLOW))  # sun fixed or turning with the camera (user, 2026-09-28)
            col.operator("mecsub.sun_follow", text="Sun: turns with the camera" if follow else "Sun: fixed",
                         icon='LIGHT_SUN', depress=follow)
            draw_sun(col, context)
        clear = is_transparent(sc)            # background and glass transparent (user, 2026-09-28)
        col.operator("mecsub.transparent", text="Transparent: on" if clear else "Transparent: off",
                     icon='TEXTURE' if clear else 'WORLD', depress=clear)
        col.prop(sc.render, "resolution_percentage", text="Resolution Scale")
        n = render_samples(sc)
        col.label(text=f"Samples: {n}", icon='RENDER_STILL')
        row = col.row(align=True)
        for name, value in SAMPLE_LEVELS:
            row.operator("mecsub.samples", text=name, depress=(n == value)).samples = value
    if on and render_button:
        row = col.row(align=True)             # render through the camera (user, 2026-09-28)
        row.scale_y = 1.3
        op = row.operator("mecsub.render", text="Render (F12)", icon='RENDER_STILL')
        op.use_viewport = True
        row.operator("mecsub.render_views", text="All Views", icon='RENDERLAYERS')
