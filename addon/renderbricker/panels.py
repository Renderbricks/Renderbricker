"""The sidebar panel Renderbricker and its sub-panel About (logo, links, legal text)."""
import bpy
from . import rbcore as core
from . import camera_ui, common, edit, guide, logfile, materials_ui, props, updates, widgets


_icons = {}                     # the Renderbricks logo (bpy.utils.previews), loaded in register()


def logo_icon(name="logo"):
    pc = _icons.get("main")
    return pc[name].icon_id if pc and name in pc else 0


STUD_ICONS = ("stud_logo", "stud_plain", "stud_off")          # icons/<name>.png, by stud state
STUD_FALLBACK = ('OUTLINER_OB_FONT', 'FONT_DATA', 'X')         # built-in icons when a PNG is missing


def stud_icon(state):
    """The icon of a stud state (0 Logo, 1 Plain, 2 Off) as keyword arguments of a layout call."""
    icon = logo_icon(STUD_ICONS[state])
    return {"icon_value": icon} if icon else {"icon": STUD_FALLBACK[state]}


class MECSUB_PT_panel(bpy.types.Panel):
    bl_label = ""                           # the name is drawn in draw_header, beside the logo; version in the header (runs 41/42); the rules version stays internal (user, 2026-09-28)
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Renderbricker"

    def draw_header(self, context):         # the Renderbricks logo in front of the name (user, 2026-09-29)
        # 15 % larger than an icon (user, 2026-09-29). Its top hangs at the top of the header row - it
        # cannot be moved up; a larger logo only reaches further below the baseline of the name
        icon = logo_icon()
        row = self.layout.row(align=True)   # align: the name close to the logo (user, 2026-09-29)
        if icon:
            row.template_icon(icon_value=icon, scale=HEADER_LOGO_SCALE)
        # the name drawn here, not by Blender: a taller label box sets its baseline on the foot of the logo
        col = row.column()
        col.scale_y = NAME_DROP
        col.label(text=f"Renderbricker {common.VERSION}")

    def draw(self, context):
        s = context.scene.mecsub
        L = self.layout
        updates.draw_rows(L, context)              # an update, or an install without updates (UPDATES #80)
        if s.running and not s.progress_where:     # Apply, Check, levels, cache: on top; the others in their row
            box = L.box()
            if hasattr(box, "progress"):
                box.progress(factor=s.progress, type='BAR', text=s.progress_text)
            else:
                box.label(text=f"{s.progress * 100:.0f} %  {s.progress_text}")
            if s.progress_esc:
                box.label(text="Esc: cancel", icon='CANCEL')
        if s.wt_active:
            guide.draw_guide(L, context)
            return
        # the order of the work, the sections parted by lines (maintainer 29.11.2026: „Startguide müsste aus meiner
        # Sicht ganz oben sitzen“ - „Bereiche von der Logik … optisch voneinander trennt“ - „Apply oben darüber und da
        # drunter kann man dann hier die Sachen einstellen“)
        row = L.row()
        row.scale_y = 1.3
        row.operator("mecsub.guide_start", icon='HELP')
        line(L)
        camera_ui.draw_import(L, context)       # Import from Mecabricks and Real Dimensions (user, 2026-09-30)
        materials_ui.draw_materials(L, context)     # Mecabricks | Physicalbricks, right after an import (#59)
        line(L)
        body = L.column()
        body.enabled = not s.running
        source = context.scene.get(core.RENDER_SCENE_MARK)
        if source:                              # a file written by "Save Render Scene" (UPDATES #25)
            col = body.box().column(align=True)
            col.label(text="Render scene of", icon='INFO')
            col.label(text=str(source), icon='BLANK1')
        props.draw_scope(body, s)
        widgets.apply_button(body, context)     # Apply over the settings it uses
        body.prop(s, "variant", text="")
        widgets.draw_levels(body, s, context)
        widgets.draw_edges(body, s)
        left = edit.uncached(context)            # parts edited and converted again, still in the scene file (#18)
        if left:
            box = body.box()
            col = box.column(align=True)
            n = len(left)
            col.label(text=f"{n} {edit.uncached_word()} part{'s' if n != 1 else ''} not in the cache", icon='INFO')
            col.operator("mecsub.cache_switch", text="Update Cache", icon='FILE_REFRESH').target = True
        if props.CORES_OFFERED:
            body.prop(s, "use_cores")
        widgets.draw_low_memory(body, s)
        body.prop(s, "use_cache")
        logfile.draw_log(body, s)
        line(body)
        camera_ui.draw_render_camera(body, context)
        line(L)
        # from here the rows that can hold a bar: drawn outside the greyed body, each enabled only for its own bar
        draw_cache_box(L.column())
        row = L.row(align=True)
        check = row.row(align=True)
        check.enabled = not s.running
        check.operator("mecsub.check", icon='VIEWZOOM')
        state = s.subdiv_state
        label, icon = {"ON": ("Subdivision: ON", 'CHECKBOX_HLT'), "OFF": ("Subdivision: OFF", 'CHECKBOX_DEHLT'),
                       "MIXED": ("Subdivision: partly on", 'CHECKBOX_HLT')}.get(state, ("Subdivision: -", 'CHECKBOX_DEHLT'))
        if not progress_in(row, s, "toggle"):
            row.operator("mecsub.toggle", icon=icon, text=label, depress=(state == "ON"))
            row.enabled = not s.running
        row = L.row(align=True)                 # Remove: the scope; Remove All: the whole file (UPDATES #33)
        row.enabled = not s.running or s.progress_where == "remove"
        if not progress_in(row, s, "remove"):
            row.operator("mecsub.remove", icon='X')
            row.operator("mecsub.remove", text="Remove All", icon='TRASH').whole = True
        line(L)
        body = L.column()
        body.enabled = not s.running
        body.operator("mecsub.headless", icon='CONSOLE')
        body.operator("mecsub.render_scene", icon='RENDER_STILL')
        draw_help_links(body)
        draw_support_link(L)
        widgets.draw_summary(L, s)
        wrapped(L, COPYRIGHT, context, center=True)     # centred under Documentation (user, 2026-09-29)


def line(L):
    """A horizontal line between two sections of the panel (Blender 4.2 and newer; a gap before)."""
    try:
        L.separator(type='LINE')
    except TypeError:
        L.separator()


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


def draw_cache_box(L, only_trouble=False):
    """The cache file of the scene: its name, or what is wrong with it - missing, or the cache of another scene
    (after Save As elsewhere) with Move / Copy. only_trouble: nothing while all is well (the guide's last step)."""
    st = core.cache_state()
    if st is None:
        return
    import os
    ok = st[3] and st[1] == st[2]
    if ok and only_trouble:
        return
    box = L.box()
    running = bpy.context.scene.mecsub.running
    box.enabled = not running or bpy.context.scene.mecsub.progress_where == "move_cache"
    col = box.column(align=True)        # two lines: at the default sidebar width one line was cut
    name = os.path.basename(st[1])      # (tutorial pictures, 2026-09-29)
    if not st[3]:
        col.label(text="Cache Missing:", icon='ERROR')
        col.label(text=name, icon='BLANK1')
    elif st[1] != st[2]:
        col.label(text="Cache of Another Scene:", icon='ERROR')
        col.label(text=name, icon='BLANK1')
        sub = box.column(align=True)
        if not progress_in(sub, bpy.context.scene.mecsub, "move_cache"):
            sub.operator("mecsub.move_cache", icon='FILE_FOLDER', text="Move Cache Here")
        sub.operator("mecsub.copy_cache", icon='DUPLICATE', text="Copy Cache Here")
    else:
        col.label(text="Cache File:", icon='FILE_BLEND')
        col.label(text=name, icon='BLANK1')


def draw_help_links(L):
    """Tutorial and Documentation side by side (maintainer 2026-10-11: "Nebeneinander in einer Zeile", Tutorial
    first) - at the foot of the panel and in the guide's last step."""
    row = L.row(align=True)
    row.operator("wm.url_open", text="Tutorial", icon='IMAGE_DATA').url = TUTORIAL_URL
    row.operator("wm.url_open", text="Documentation", icon='HELP').url = DOCUMENTATION_URL


def draw_support_link(L):
    """Support Renderbricks, a full row under Tutorial | Documentation (maintainer 06.12.2026: „Auch sichtbar im
    Panel.“). It stays usable while a job runs."""
    L.operator(MECSUB_OT_support.bl_idname, text="Support Renderbricks", icon='FUND')


class MECSUB_OT_support(bpy.types.Operator):
    """Opens Renderbricks' Stripe payment link for a tip directly (maintainer 07.12.2026: „Nein, ich meinte einen
    direkten Link zu https://buy.stripe.com/...“). A new payment link needs a new add-on version. Labelled
    "Support", not "Donate": Stripe takes donations only for charities."""
    bl_idname = "mecsub.support"
    bl_label = "Support Renderbricks"
    bl_description = "Support the work on Renderbricks with a tip (opens the payment page of Stripe)"

    def execute(self, context):
        bpy.ops.wm.url_open(url=SUPPORT_URL)
        return {'FINISHED'}


COPYRIGHT = "© 2026 Renderbricks®"                     # centred under Documentation (user, 2026-09-29)


DOCUMENTATION_URL = "https://github.com/Renderbricks/Renderbricker#documentation"
TUTORIAL_URL = "https://github.com/Renderbricks/Renderbricker/blob/main/docs/TUTORIAL.md"
SUPPORT_URL = "https://buy.stripe.com/4gMaEPfL108bcCXfyMcZa00"


NAME_DROP = 1.15                        # header: height of the name's box - the logo's B between cap line and baseline (user's mock-up)


HEADER_LOGO_SCALE = 1.15               # header: the logo 15 % larger than an icon


LOGO_SCALE = 4.37                       # About: the logo as wide as "Renderbricks®" below it (icon units)


TRADEMARK = ("Renderbricks®", "is a registered word mark in Germany.")   # the name alone under the logo (user)


DISCLAIMER = ("Au|thor: Prof. Mi|chael Klein – Me|di|a|de|sign Uni|ver|si|ty of Ap|plied Sci|ences. "
              "Ren|der|bricks is about ren|der|ing dig|i|tal LEGO®. LEGO® is a trade|mark of the LEGO Group of "
              "com|pa|nies which does not spon|sor, au|tho|rize or en|dorse this add-on. "
              "Ren|der|brick|er is an in|de|pen|dent add-on, not an of|fi|cial Me|ca|bricks prod|uct, and has no "
              "im|port|er of its own: Im|port from Me|ca|bricks starts the Me|ca|bricks add-on by "
              "Nico|las 'Scrubs' Jar|raud, which must be in|stalled. "
              "Trans|par|en|cy note: de|vel|oped with AI as|sis|tance – code, tests and doc|u|men|ta|tion – "
              "di|rect|ed, test|ed and ap|proved by the au|thor, who is re|spon|si|ble for the con|tent. "
              "The train|ing op|tions of the AI ser|vic|es used are switched off.")
# | = hyphenation point; the sentence on the importer: #42; the transparency note: maintainer 08.12.2026


# vr.renderbricks.com is http: that web space has no certificate yet (checked 2026-10-11), https does not answer.
LINKS = (("renderbricks.virtualrepublic.org", "https://renderbricks.virtualrepublic.org/", 'WORLD'),   # the website
         ("vr.renderbricks.com", "http://vr.renderbricks.com/RB0156_Large_Luxury_Yacht/", 'URL'),
         ("Facebook", "https://www.facebook.com/renderbricks", 'COMMUNITY'),
         ("Instagram", "https://www.instagram.com/renderbricks/", 'IMAGE_DATA'),
         ("YouTube", "https://www.youtube.com/@renderbricks", 'PLAY'),
         ("Renderbricker on GitHub", "https://github.com/Renderbricks/Renderbricker", 'HELP'),
         ("Digital Film Design – Animation/VFX",
          "https://www.mediadesign.de/de/bachelor/digital-film-design-animation-vfx-ba",
          'FILE_MOVIE'))                    # the film strip: the study programme Digital Film Design


def wrapped(layout, text, context, center=False):
    """Label lines that fit the sidebar width (a label does not wrap by itself). text: a string, or a
    tuple of strings that each start a new line; center: every line centred."""
    import textwrap
    width = context.region.width if context.region else 300
    chars = max(20, int(width / (7.5 * (context.preferences.system.ui_scale or 1.0))))   # 0 without a window
    col = layout.column(align=True)
    col.scale_y = 0.8
    for part in ((text,) if isinstance(text, str) else text):
        for line in textwrap.wrap(part, chars):
            row = col.row()
            if center:
                row.alignment = 'CENTER'
            row.label(text=line)


class MECSUB_PT_about(bpy.types.Panel):
    bl_label = "About"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Renderbricker"
    bl_parent_id = "MECSUB_PT_panel"
    bl_options = {'DEFAULT_CLOSED'}
    bl_order = 3                            # last, after Print and Parts Jitter (materials_ui)

    def draw(self, context):
        L = self.layout
        icon = logo_icon()
        if icon:
            row = L.row()                   # flush with "Renderbricks®" below it (user, 2026-09-29)
            row.alignment = 'CENTER'
            row.template_icon(icon_value=icon, scale=LOGO_SCALE)
        wrapped(L, TRADEMARK, context, center=True)
        col = L.column(align=True)
        for text, url, icon in LINKS:
            col.operator("wm.url_open", text=text, icon=icon).url = url
        widgets.justified(L, DISCLAIMER, context)
