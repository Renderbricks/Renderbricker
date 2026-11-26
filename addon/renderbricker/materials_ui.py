"""Materials: Mecabricks or Physicalbricks for every Mecabricks material of the file (UPDATES #59).

The row below Import from Mecabricks, its options in mode Physicalbricks and the sub-panels Print and Parts Jitter.
The work is the vendored Physicalbricks library's (renderbricker.physicalbricks): this module calls only its
registry (acting, switch, settings_of), switch.has_import() and reads AVAILABLE and EFFECTS of its own copy. Nothing
switches by itself: only the button does. A panel's draw() reads only the settings object of the scene, AVAILABLE and
scene['rb_phys_skipped']."""
import sys

import bpy

NO_MODEL = "No Mecabricks model in the file"
NEEDS_5 = "Physicalbricks needs Blender 5.0+"
MODES = (("MECABRICKS", "Mecabricks", "The original Mecabricks materials"),
         ("PHYSICAL", "Physicalbricks", "Physically based LEGO materials: ABS with subsurface scattering, glass with "
                                        "absorption in the volume, rubber, pearl, metal, glitter, speckle, opal "
                                        "(Blender 5.0+)"))


def lib():
    """The vendored library, looked up at call time: enabling the add-on again imports it anew."""
    return sys.modules[__package__ + ".physicalbricks"]


def settings(scene):
    """The scene's settings object as the acting copy's host gives it (Dev's when Dev is enabled), or None."""
    try:
        return lib().registry.settings_of(scene)
    except (KeyError, AttributeError):
        return None


def burley_only(scene):
    """Physicalbricks in Renderbricker always uses Burley: the choice Burley | Random Walk is out of the panel for now
    (the maintainer, 15.11.2026: „Vorerst weg“ - Random Walk shows dark rings at the stud feet with Mecabricks' leaning
    custom normals, Renderbricks run 108, and Renderbricker cannot cut the stud feet). The library's setting stays and
    is only set here, so the choice can come back by drawing it again. A Random Walk the scene holds (a Dev file
    opened here) becomes Burley on the switch to Physicalbricks - with no choice shown it would be a hidden state
    with those rings. Only Renderbricker's own settings (scene.rb_phys): with Dev enabled the settings are Dev's
    mb_fx, whose panel offers the choice and which cuts the stud feet itself - left as they are."""
    s = settings(scene)
    own = getattr(scene, "rb_phys", None)
    if s is not None and own is not None and s == own and s.physical_subsurface != 'BURLEY':
        s.physical_subsurface = 'BURLEY'


# the maintainer, 26.11.2026: „2 mm ist unser Standardwert. SSS (mm) ist der Basiswert für alle.“
SSS_DEFAULT_MM = 2.0
SSS_DEFAULT_SET = "renderbricker_sss_default"


def sss_default(scene):
    """The first switch of a scene to Physicalbricks sets SSS (mm) to 2 mm (factor 2 / 3 with the records' 3 mm); the
    scene remembers it, so a value set afterwards - by the factor or the mm field - stays at every later switch."""
    if scene.get(SSS_DEFAULT_SET):
        return
    s = settings(scene)
    groups = sss_groups()
    if s is None or not groups or not hasattr(s, "sss_factor"):
        return
    s.sss_factor = SSS_DEFAULT_MM / groups[0][0]
    scene[SSS_DEFAULT_SET] = True


class MECSUB_OT_material_system(bpy.types.Operator):
    bl_idname = "mecsub.material_system"
    bl_label = "Materials"
    bl_options = {'REGISTER', 'UNDO'}

    mode: bpy.props.EnumProperty(name="Materials", items=MODES)

    @classmethod
    def poll(cls, context):
        L = lib()
        return bool(L.AVAILABLE) and L.registry.acting() is not None and settings(context.scene) is not None

    @classmethod
    def description(cls, context, properties):
        return dict((m[0], m[2]) for m in MODES).get(properties.mode, "")

    def execute(self, context):
        L = lib()
        if not L.switch.has_import():
            self.report({'WARNING'}, NO_MODEL)
            return {'CANCELLED'}
        if self.mode == 'PHYSICAL':
            burley_only(context.scene)
            sss_default(context.scene)
        networks, skipped = L.registry.switch(self.mode)
        if self.mode == 'PHYSICAL':
            text = f"Physicalbricks: {networks} materials"
            if skipped:
                text += f", {skipped} edited materials left as they are"
        else:
            text = "Mecabricks materials"
        self.report({'INFO'}, text)
        return {'FINISHED'}


CLASS_NAMES = {"solid": "Solid", "rubber": "Rubber", "glitter": "Glitter", "speckle": "Speckle", "milky": "Milky",
               "transparent": "Transparent", "pearlescent": "Pearl", "opal": "Opal", "metal": "Metal",
               "chrome": "Chrome"}
_SSS_GROUPS = {}


def sss_groups():
    """The subsurface distances of the acting library's colour records: [(depth mm, text)], the most common depth
    first, then by mm. A depth that many colours share names their material groups (Solid, Rubber ...), one of a few
    colours names the colours (Neon Orange, Neon Green). Colour 0, the stand-in for unknown colours, is left out.
    Read once per library."""
    package = lib().registry.acting()
    if package is None:
        return []
    key = (package.__name__, getattr(package, "VERSION", None))
    if key not in _SSS_GROUPS:
        by_depth = {}
        for colour_id, record in package.records.load().items():
            depth = (record.get("sss") or {}).get("depth_mm")
            if colour_id and depth:
                by_depth.setdefault(float(depth), []).append(record)
        groups = []
        main = max(by_depth, key=lambda d: len(by_depth[d])) if by_depth else None
        for depth, recs in sorted(by_depth.items(), key=lambda kv: (kv[0] != main, kv[0])):   # main, then by mm
            if len(recs) > 3:
                count = {}
                for r in recs:
                    name = CLASS_NAMES.get(r.get("class"), str(r.get("class", "")).title())
                    count[name] = count.get(name, 0) + 1
                text = ", ".join(sorted(count, key=lambda n: -count[n]))                # most colours first
            else:
                text = ", ".join(r.get("name", "").replace("_", " ") for r in recs)
            groups.append((depth, text))
        _SSS_GROUPS[key] = groups
    return _SSS_GROUPS[key]


def _mm(value):
    return f"{round(value, 2):g} mm"


def draw_sss_mm(col, scene, factor):
    """Below SSS Factor: the distance of the most common depth as a number to type in (it sets the factor), then
    every group's distance at the current factor (the maintainer, 26.11.2026: „unter dem SSS-Slider die verschiedenen
    SSS in mm angeben und dort kann man eine Zahl eintragen. Dann ändert sich der Slider.“ - „Dazu die Info welche
    Materialgruppen es betrifft. Solid/Rubber usw.“)."""
    groups = sss_groups()
    if not groups:
        return
    col.row().prop(scene.mecsub, "sss_mm")
    info = col.column(align=True)
    info.scale_y = 0.8
    for depth, text in groups:
        info.label(text=f"{_mm(depth * factor)}: {text}")


def draw_materials(L, context):
    """The label Materials, below it Mecabricks | Physicalbricks in a row of the full width (the maintainer,
    15.11.2026: „Eigene Zeile für die beiden Knöpfe“ - beside the label Physicalbricks was cut off), and the options
    of mode Physicalbricks below them."""
    s = settings(context.scene)
    if s is None:
        return
    available = lib().AVAILABLE
    col = L.column()
    head = col.row()
    head.label(text="Materials")
    buttons = col.row(align=True)
    for mode, text, _tip in MODES:
        buttons.operator(MECSUB_OT_material_system.bl_idname, text=text,
                         depress=s.material_system == mode).mode = mode
    head.enabled = buttons.enabled = bool(available)
    if not available:
        col.label(text=NEEDS_5, icon='INFO')
        return
    if s.material_system != 'PHYSICAL':
        return
    # no Burley | Random Walk choice for now (burley_only)
    glow = col.row(align=True)
    glow.prop(s, "glow_in_dark")
    strength = glow.row(align=True)
    strength.prop(s, "glow_strength", text="Strength")
    strength.enabled = s.glow_in_dark
    col.row().prop(s, "yellowing")
    if hasattr(s, "sss_factor"):        # the library's SSS Factor (Physicalbricks 1.4.4): its label, tooltip, range
        col.row().prop(s, "sss_factor")
        draw_sss_mm(col, context.scene, s.sss_factor)
    skipped = context.scene.get("rb_phys_skipped", 0)
    if skipped:
        col.label(text=f"{skipped} edited materials left as they are", icon='ERROR')


class _Sub:
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Renderbricker"
    bl_parent_id = "MECSUB_PT_panel"
    bl_options = {'DEFAULT_CLOSED'}


class MECSUB_PT_print(_Sub, bpy.types.Panel):
    """The print's ink in mode Physicalbricks (Ink Wear and Ink Rim Wear only with the library's EFFECTS)."""
    bl_label = "Print"
    bl_order = 1

    @classmethod
    def poll(cls, context):
        s = settings(context.scene)
        return bool(lib().AVAILABLE) and s is not None and s.material_system == 'PHYSICAL'

    def draw(self, context):
        s = settings(context.scene)
        col = self.layout.column()
        names = ["surface_ink_relief", "surface_ink_grain", "surface_ink_contour"]
        if lib().EFFECTS:
            names += ["surface_ink_wear", "surface_ink_wear_rims"]
        for name in names:
            col.prop(s, name)
        col.prop(context.scene.mecsub, "ink_seed")      # the library's own tooltip points to Dev's panel


class MECSUB_PT_parts_jitter(_Sub, bpy.types.Panel):
    """Every part a little moved and turned - in both modes and below Blender 5.0 too (it moves objects)."""
    bl_label = "Parts Jitter"
    bl_order = 2

    @classmethod
    def poll(cls, context):
        return settings(context.scene) is not None

    def draw(self, context):
        s = settings(context.scene)
        L = self.layout
        note = L.row()
        note.scale_y = 0.7
        note.label(text="Moves and turns every part a little")
        for value, seed in (("parts_translate", "parts_translate_seed"), ("parts_rotate", "parts_rotate_seed")):
            split = L.row().split(factor=0.72, align=True)
            split.row(align=True).prop(s, value)
            split.row(align=True).prop(s, seed, text="")
        L.row().prop(s, "parts_mute")
