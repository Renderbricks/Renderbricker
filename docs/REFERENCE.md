<div align="justify">

# Reference – all settings

The panel is in the 3D View­port sidebar (press N), tab **Ren­der­bricker**. Its header shows the
add-on version. Defaults in brackets. The
tooltips in Blender say the same in short.

## Installing and Updating

**Once: add Ren­der­bricker's repos­i­tory, then install from it** – Blender then finds every new version itself.

1. Blender: *Edit → Pref­er­ences → Get Exten­sions*, open **Repos­i­to­ries** at the top right, **+** → **Add Remote Repos­i­tory**.
2. As URL enter:

   ```
   https://github.com/Renderbricks/Renderbricker/releases/latest/download/index.json
   ```

   Tick **Check for Updates on Startup**, then **Create**.
3. Search for *Ren­der­bricker* in the list and click **Install**.

Updates need *Allow Online Access* (*Pref­er­ences → System → Network*). A new version then shows in Blender's status bar and at the top of Ren­der­bricker's panel with **Update**.

**By hand:** down­load `renderbricker-<version>.zip` from the [latest release](https://github.com/Renderbricks/Renderbricker/releases/latest) and choose *Get Exten­sions → Install from Disk*. This works, but gets no updates – the panel then offers **Add Update Repos­i­tory**.

**Coming from Ren­der­bricker 1.5.0 or older:** remove the old Ren­der­bricker first (*Pref­er­ences → Add-ons*, or **Remove Old Ren­der­bricker** in the panel), restart Blender, then install as above. As long as the old add-on is there, the new one only shows that notice.

At the top of the panel stands, when it applies, one of these rows:

- **Ren­der­bricker X.Y.Z is avail­able** with **Update** – Blender's own install of the new version from the repos­i­tory; the scene keeps its set­tings and its copies.
- **This instal­la­tion gets no updates** with **Add Update Repos­i­tory** – Ren­der­bricker was installed from a zip. The button adds the repos­i­tory (with *Check for Updates on Startup*); install Ren­der­bricker from it once under *Get Exten­sions*. With *Allow Online Access* off, the row says so.
- **Install Ren­der­bricker from the update repos­i­tory** with **Open Exten­sions** – the repos­i­tory is there, but this copy came from elsewhere.

When an old Ren­der­bricker (1.5.0 or older) is installed, the panel shows only a notice with **Remove Old Ren­der­bricker**; then restart Blender. When Ren­der­bricker is installed twice, in two repos­i­to­ries, the copy that started second waits with a notice: from the update repos­i­tory it offers **Remove Other Ren­der­bricker**, oth­er­wise **Open Exten­sions**, where one of the two is removed.

## Clear Scene

In a new file, **Clear Scene** above *Import from Mecabricks* deletes Blender's start col­lec­tion – the cube, the camera
and the light – so that the scene is clean for the import. The button is only there while that col­lec­tion is exactly
as Blender made it: a cube you changed, a fourth object in it or a renamed col­lec­tion and it does not appear. Models
and your own objects are never touched; Ctrl+Z brings the three objects back.

![In a new file: Clear Scene (1) above Import from Mecabricks – Blender's start scene with its cube, camera and light](images/tutorial/T01b_clear_scene.webp)

## Import from Mecabricks

Ren­der­bricker is an inde­pen­dent add-on, not an offi­cial Mecabricks product, and has no importer of its own: **Import from Mecabricks** starts the Mecabricks add-on by Nicolas 'Scrubs' Jarraud, which must be installed.

The button at the top of the panel, under *Start Guide*, starts that add-on's import of a Mecabricks scene (`.zmbx`) – the same
as *File > Import > Mecabricks (.zmbx)*. Without the Mecabricks Lite or Advanced add-on, installed and enabled,
the button is greyed out, with a note and links below it to [Mecabricks Lite](https://www.mecabricks.com/en/shop/product/2) (free),
[Mecabricks Advanced](https://www.mecabricks.com/en/shop/product/4) (paid) and the [Mecabricks shop](https://www.mecabricks.com/en/shop). The col­lec­tion of an imported model is put
into the col­lec­tion list (see *Col­lec­tion / Selected* below), so Apply works right after the import –
which­ever way the model is imported: this button, *File > Import* or the importer's own panel. The 3D views switch
off their Rela­tion­ship Lines – before the import when it starts from this button, and after every import – so the
dashed lines from every part to its Empty do not fill the view.
While the import runs, a bar in place of the button shows how far it is – *Import­ing Con­fig­u­ra­tions n /
total*, then *Import­ing Parts n / total*; the button comes back when the model is there. The 3D view shows the model once the import is done – drawing
it part by part made large imports several times slower. Clicks into Blender
during the import are ignored. The import cannot be stopped there.

![During the import: the load bar in place of Import from Mecabricks (1), Real Dimensions directly below (2)](images/tutorial/T02c_import_bar.webp)

**Real Dimen­sions** (on), directly under the button, is the size of the Mecabricks models in this file. On: the
size of the real LEGO parts – a 2 x 4 brick is 32 mm long. Off: the size Mecabricks imports them in, a thou­sand
times larger – the same brick is 32 m long. Switch­ing changes every Mecabricks model of the file with its
mate­ri­als, the Ren­der­bricks camera and the view; a model imported later is brought to the same size, which­ever way
it is imported, so a file never holds two sizes. Rounded edges, sub­sur­face scat­ter­ing and print relief look the
same at both sizes. The scene's length unit follows the switch: cen­time­tres when it is on, metres when it is off. Your own lights, cameras and objects stay as they are. A file opened shows the size its
models have.

Below the button the panel names the importer that is enabled – Mecabricks Advanced, Mecabricks Lite or
Ren­der­bricks – with its version; the log file names it too. If two importers are enabled at the same
time, the line turns red and says which one imports.

## Materials: Mecabricks or Physicalbricks

![Materials: Mecabricks | Physicalbricks (1); in Physicalbricks Dispersion (2), Glass: Volume | Surface (3), Glow in the dark with its Strength (4), Yellowing (5), SSS Factor (6), SSS (mm) (7) and the distances of the material groups (8)](images/tutorial/TM_materials_physicalbricks.webp)

Below *Import from Mecabricks* stands **Mate­ri­als**, and below it, in a row of their own, two buttons that switch
every Mecabricks mate­rial of the file: **Mecabricks** – the orig­i­nal Mecabricks mate­ri­als – and **Phys­i­cal­bricks** –
phys­i­cally based LEGO mate­ri­als (Phys­i­cal­bricks 1.4.6): ABS with sub­sur­face scat­ter­ing, glass with absorp­tion in the volume,
rubber, pearl, metal, glitter, speckle, opal. The button of the current mode is pressed. Phys­i­cal­bricks works for
models imported with Mecabricks Lite or Advanced, in Cycles and EEVEE, and needs Blender 5.0 or newer.
Ren­der­bricker itself runs from Blender 4.5 LTS; there the two buttons are greyed out with the note
*Phys­i­cal­bricks needs Blender 5.0+*. Nothing switches by itself – after an import the mate­ri­als
are Mecabricks' until the button is pressed – except in a file that is in Phys­i­cal­bricks already, see below. A file
without a Mecabricks model stays at Mecabricks, with the message *No Mecabricks model in the file*.

Phys­i­cal­bricks adds its own nodes to each mate­rial and leaves the Mecabricks nodes as they are; **Mecabricks** takes
its nodes out again, so the mate­ri­als come back exactly as imported – bevel maps
Ren­der­bricker baked with an earlier version included. Apply works in either mode. A file saved in Phys­i­cal­bricks opens in Physicalbricks. A Mecabricks
mate­rial that Phys­i­cal­bricks cannot read – one edited by hand, or of a colour it has no record of – is left as it
is; the panel then says *N edited mate­ri­als left as they are*. A mate­rial whose con­ver­sion fails is left as it is
too, and the switch goes on with the others.

Your own nodes between a Phys­i­cal­bricks mate­rial and its *Mate­rial Output*, or at one of its inputs, stay con­nected when
you switch, open the file again or change a colour with the Color Shelf. Links that have no place in mode *Mecabricks* wait
in the file and return with *Phys­i­cal­bricks*; if one finds no place there either, the console names the material. In a
model imported with Mecabricks Lite, nodes added in mode *Mecabricks* act in Cycles only after the switch.

Phys­i­cal­bricks mate­ri­als have their own names: switch­ing to Phys­i­cal­bricks names every mate­rial
PB_*colour number*_*colour*_*part*, the LEGO colour number first with four digits, for example
PB_0043_Transparent_Blue_3001; switch­ing back to Mecabricks gives each its Mecabricks
name again. A name you give a Phys­i­cal­bricks mate­rial your­self stays until you switch back to Mecabricks. A model
imported into a file that is in Phys­i­cal­bricks is brought in line by itself: mate­ri­als the file already has are
reused, new ones are switched and named, with the bar.

While the switch runs, a bar stands in place of the two buttons – *Loading Phys­i­cal­bricks*, then *Phys­i­cal­bricks
n / total* – and the options below are greyed out; it moves on about once a second. One undo takes the whole switch
back. An Undo pressed while it runs stops it; press the button again. A script or Blender in the back­ground switches in
one call, without the bar.

The solid plastic scat­ters light below its surface with Burley – dif­fu­sion, clean on Mecabricks parts. A scene
that holds Random Walk from another add-on is switched with Burley.

*Phys­i­cal­bricks* and *Render Camera* set the Cycles values *Clamp Indi­rect* 10 and *Filter Glossy* 0.5, so that small
trans­par­ent parts flicker less in animations. What you set your­self after­wards stays; **Mecabricks** and
*Render Camera: OFF* bring back the values the scene had before.

In Phys­i­cal­bricks, below the two buttons:

- **Dis­per­sion** (on) – glass splits light into its colours, the rainbow fringes of real glass. Off renders the glass
  faster. Blender 5.3 or newer; greyed out before.
- **Glass: Volume | Surface** (Volume) – how trans­par­ent parts get their colour in Cycles. Volume: from the thick­ness
  of the part, as in real glass – thick places are darker. Surface: the colour sits on the surface and renders much
  faster; thick places do not get darker, the faint haze of the glass is missing and flu­o­res­cent colours do not
  glow.
- **Glow in the dark** (on) – phos­pho­res­cent colours (Phos­pho­res­cent White, Phos­pho­res­cent Green, White Glow) shine
  with their after­glow: visible in dark scenes, a faint tint in daylight. Off: their plain day­light look.
  **Strength** (0.1) – bright­ness of the after­glow: 1 is the strength of the mate­rial record.
- **Yel­low­ing** (0) – how yellow uncoloured plastic has turned with age and light (20 Nature): 0 the cast of a fresh
  part, 1 an old one. A model with a 20 Nature part starts at the record's value (0.38) the first time it is
  switched; a value set by hand stays.
- **SSS Factor** (0.67) – how far light travels inside the plastic, for every colour at once: 1 as the colour's
  record has it, 2 twice as far – thin parts glow more in back light and the shading gets softer.
- **SSS (mm)** (2.00) – the base value for every colour, as a dis­tance: how far light travels in the solid, rubber,
  glitter and speckle colours, in mil­lime­tres; the other colours follow in proportion. Chang­ing it changes the SSS
  Factor, and the factor changes it (3 mm is factor 1). The first switch of a scene to Phys­i­cal­bricks sets 2 mm; a
  value set after­wards stays.
- Below it, every group of colours with its dis­tance at the current factor – at 2 mm: solid, rubber, glitter and
  speckle 2 mm, Phos­pho­res­cent White 3.33 mm, Neon Orange and Neon Green 5.33 mm.

The sub-panel **Print** (closed at first, only in Phys­i­cal­bricks) sets the ink of printed parts:

- **Ink Relief** (1) – how far a print stands out of the surface, as applied ink does: a factor on the ink film's
  height (1: 0.01 mm). The film rises from the outline of the print inwards.
- **Ink Grain** (0) – a fine grain in the surface of a print's ink, as a pad print has it (0: smooth).
- **Ink Contour** (0) – a bead of ink along the outline of a print, as a stamp leaves it (1: 0.01 mm high).
- **Ink Seed** (0) – another random pattern of the ink.

The sub-panel **Parts Jitter** (closed at first) moves and turns every part a little, so a model looks built by
hand. It moves the objects, not the mate­ri­als: it works in both modes and in Blender 4.5 too.

- **Trans­late** (0 %) – move every part a little off its place (100 % = up to 0.4 mm along each axis); the field
  beside it is its **Seed** (0) – another draw of the offsets.
- **Rotate** (0 %) – turn every part a little (100 % = up to 2 degrees about each axis); beside it its **Seed** (0) –
  another draw of the turns.
- **Mute** (off) – every part back on its imported place; the set­tings stay.

Limits: EEVEE glass stays at the mate­ri­als' own settings. A model imported with Mecabricks Lite shows no part
normal maps in Phys­i­cal­bricks – Lite leaves them out of the file.

### MMUA

**MMUA** puts Meca­MatUp­grader Advanced on the model. MMUA (Meca­MatUp­grader Advanced) is an inde­pen­dent, paid add-on by Brick­sane and LegoCrow. It is not part of Ren­der­bricker and must be installed and enabled; Ren­der­bricker ships nothing of it and only starts it. Without it the button is greyed out, and a link below the buttons leads to [MMUA's shop page](https://crowwobs.gumroad.com/l/mmua).

![Materials with MMUA pressed (1) and its SSS Depth (2)](images/tutorial/TM_mmua.webp)

The Mecabricks mate­ri­als stay as they are: Ren­der­bricker makes a copy of every mate­rial of the model (named `…:MMUA`), starts MMUA on the copies and shows them on the parts. MMUA's sliders and presets stay in MMUA's own tab, and at first all of its wear is at 0. **Mecabricks** and **Phys­i­cal­bricks** switch back at any time, also in a Blender without MMUA; the copies stay in the file with every­thing set in them, so the next switch to MMUA is immediate.

- The first switch takes a while – about a minute for 400 mate­ri­als – and shows a bar; Undo takes it back in one step.
- MMUA works with the mate­ri­als of Mecabricks Advanced, also those imported with Ren­der­bricks Dev. Mate­ri­als it does not take, such as those of Mecabricks Lite, stay as they are and are counted below the buttons.
- **Real Dimen­sions:** MMUA 0.0.2 is made for the size Mecabricks imports in. Ren­der­bricker sets the lengths in the scene's MMUA nodes – sub­sur­face depth, bevel radii, dis­tances – to the size of the model, so it looks the same with the switch on and off. MMUA's sliders and the add-on itself stay as they are.
- **SSS Depth** below the buttons: MMUA's *Sss Depth* for all solid mate­ri­als at once, without a selec­tion; models imported later get it too. It starts at 10 % – MMUA itself starts at 20 %, which lets light deeper into the plastic than in real parts – and over­writes values set on single parts. For single parts use MMUA's tab, *Minifig > All*: click a part first, its sliders follow the active object.
- The file grows by MMUA's tex­tures, by about 130 MB.
- A model imported into a file in MMUA is brought to MMUA too. Apply and the cache work as with the other materials.

### Physicalbricks Colors

**Phys­i­cal­bricks Colors** (off) below the buttons, in *Mecabricks* and *MMUA*: the colours mea­sured for Phys­i­cal­bricks – matched to photos of real parts – in the Mecabricks and MMUA materials. The mate­ri­als keep their own shaders; only the colour changes.

- Every colour goes into the mate­rial so that the mate­rial shows it: Mecabricks' pearl shader darkens its colour and its chrome shader bright­ens it, so these colours are written lighter or darker by the same amount. Chrome colours are the colour of the lacquer on the metal.
- Trans­par­ent, glitter and opal colours get the tint Phys­i­cal­bricks uses for its surface glass, made from the mea­sured light through 4 mm of the plastic.
- Colours without a mea­sure­ment – some opal, speckle and milky colours – stay as Mecabricks has them.
- The Solid view shows the mea­sured colours too, as in Physicalbricks.
- Off brings back Mecabricks' colours exactly. Models imported later and mate­ri­als put on MMUA later get the colours too.
- While it switches, a progress bar stands above it in place of the mate­rial buttons; one undo takes the switch back.
- MMUA recog­nises white and skin colours by their Mecabricks value and treats them in its own way; it keeps getting that value.
- Needs Blender 5.0 or newer, like Physicalbricks.

### Color Shelf

**Color Shelf** (off) below the buttons, in *Phys­i­cal­bricks*: opens the Color Shelf. Every colour of the Phys­i­cal­bricks library – 246 colours, also those Mecabricks does not have – lies as a tile with its preview in a shelf below the 3D view; the sub-panel *Color Shelf* in the sidebar holds its settings. The ✕ in the sub-panel's header closes both again. In *Mecabricks* and *MMUA* the switch is greyed out. The tooltip of a tile names the colour and its LEGO number; the shelf's own search field finds a colour by its name or LEGO number, and its menu sets the size of the tiles and shows the names.

![The sub-panel Color Shelf: Apply to (1), Reset Color (2), Show (3), Group (4), Search (5), the shelf following the search (6)](images/tutorial/TC_color_shelf_search.webp)

- **Apply to: Selec­tion** – a click on a tile gives the selected parts that colour. Only these parts change: every other part with the same mate­rial keeps its own. A part gets a copy of its mate­rial in the new colour; parts with the same mate­rial and colour share one copy.
- **Apply to: Same Color** – a click on a tile gives the colour to every part in the file that has the selected part's colour, and to models imported later. No copy is made: the mate­ri­als them­selves are built again. A colour chosen with *Selec­tion* stays on its part.
- **Ctrl + click** on a tile, or a click with no part selected: then click the part in the 3D view that takes the colour (right click or Esc goes back). The view can be turned meanwhile.
- **Drag** a tile onto a part: that part takes the colour – or the whole selec­tion, when the part is selected. With *Same Color*, every part of that part's colour.
- **Right click** on a tile: *Apply to Same Color* and *Reset Color*.
- **Reset Color** – the selected parts get their own colour back; with *Same Color*, the file's colour of the selected part comes back everywhere.
- **Show** – *All*, *In Model* (the colours of the file), *Recent* (this session). **Group** – *All* and the eleven cat­e­gories of the Ren­der­bricks website's colour library, in its order: *Opaque*, *Rubber*, *Speckle*, *Trans­par­ent*, *Milky*, *Opal*, *Glitter*, *Pearles­cent*, *Metal­lic*, *Chrome*, *Unof­fi­cial*. Both limit the tiles in the shelf. When the two together leave nothing to show, the sub-panel says so: "No color of this group in the model" or "No color of this group used in this session yet".
- **Search** – finds colours as the Ren­der­bricks website does: every word in one of the names (Mecabricks, Brick­Link, LDraw), so "trans green" finds *Trans­par­ent Green*, or the start of a Mecabricks, LEGO or LDraw number. The shelf follows while you type, together with *Show* and *Group*; when nothing is found, the sub-panel says "No color matches the search". Blender's own search field at the right end of the shelf's tab row finds a part of the name only.
- **Order** – the tiles run in the order of the website's colour library: by colour family (white, grey and black first, then red, orange, brown and beige, yellow, green, turquoise, blue, violet, pink), and in the website's order within each family. With *Names* on in the shelf's *Display Set­tings* (the grid button beside its search field) each tile shows its place and name, e.g. "1 Met­al­ized Silver".
- **Unof­fi­cial** holds the colours no LEGO set has – today eleven rubber colours. Every colour is in exactly one cat­e­gory, so these are not under *Rubber*.
- **The shelf's tab** – the shelf has one tab, *All*, and it shows what *Group* and *Show* in the sidebar choose. Blender names that tab itself, so it reads *All* also when *Group* is set to a category. The library has no cat­a­logs: Blender's *Catalog Selec­tor* at the left end of the tab row has nothing to tick for the colours.
- A trans­par­ent colour needs a part of one colour. A printed or two-coloured part keeps its look, and the panel says so.
- The colours stay through *Apply* with the cache, Sub­di­vi­sion off and on, *Convert Head­less*, *Save Render Scene* and reopen­ing the file. *Mecabricks* and *MMUA* show the colours as imported; back in *Phys­i­cal­bricks* the chosen colours return.
- Each click and each drag is one undo step. Needs Blender 5.0 or newer, like Physicalbricks.
- While Ren­der­bricker is enabled, *Pref­er­ences › File Paths › Asset Libraries* lists the library *Ren­der­bricker Colors*, the shelf's colours; it goes again when the add-on is dis­abled or uninstalled. Blender may write the entry into its saved pref­er­ences; the add-on then uses it again and adds no second one. Nothing of it is added to your file.
- Blender's **Asset Browser** lists the library *Ren­der­bricker Colors* too. A colour dragged from there onto a part works like a tile dragged from the shelf: the part takes it, or the selec­tion when the part is selected, in one undo step. Dropped on a mate­rial slot in the Prop­er­ties editor, it colours the part's main colour, as the shelf does. In *Mecabricks* and *MMUA* the part keeps its mate­rial, and a line in the status bar says that these colours need *Phys­i­cal­bricks*. With Blender's *Global Undo* switched off, on an object that is no Mecabricks part, or in a file from an earlier version, a dragged colour stays a place­holder: it colours the view­port, and the part is grey in renders. The panel then says how many parts carry one, below the switch *Color Shelf*, and **Select These Parts** selects them.

## Start Guide

**Start Guide** at the top of the panel replaces the panel by a guide through the work­flow in eight
steps: import and save the scene, choose the parts, set­tings, Apply, compare with the import, Check, render,
and what next. Every step explains its func­tions in bullet points and shows only its own con­trols; a
status line says what is still open (red) or done (green, with a tick), the action of the step is
high­lighted, and **Next** is high­lighted once the step is done. In the first step one thing is high­lighted at a time: **Import from Mecabricks** while no model is in the col­lec­tion list, then **Save As** until the scene has a file, then **Next**. **Back** and the **×** in the step
header work any time.

## Settings

| Setting | Default | What it does |
|---|---|---|
| **Collection / Selected** | Collection | Which mesh objects Apply, Check, On/Off, Levels, Remove and Convert Headless work on: the ones in the collections of a list and their child collections, or the selected ones. There is no "all" – other models in the scene are never converted by accident. The list starts empty: **+** with a part selected adds the collection of that part (one part of the model is enough; a part in several collections brings all of them), with nothing selected it offers the collections that hold parts. **−** removes the selected entry, or asks which one when none is selected; the trash empties the list. The Scene Collection cannot be listed – put parts that lie directly in it into a collection, or use *Selected*. An imported model is put into the list by itself, whichever way it is imported: a collection that arrives in the scene with mesh objects of its own is listed, and the line below the panel says so. A collection you make from parts that were already there is not – add it with **+**. **Every mesh in the listed collections, or selected, is treated as a Mecabricks part:** Renderbricker does not tell LEGO parts from other meshes, so keep your own models out of the choice. Only the links in scope switch to the copy; other links of the same part keep the original until they are converted too. Scenes saved with *All* (up to 1.2.7) open with *Collection* and an empty list; their converted parts stay converted. |
| **Variant** | A – Mecabricks Normals | **A:** the subdivision interpolates the custom normals of the import – the shading stays as Mecabricks made it, logos on studs look soft. **B – Geometric Normals:** normals of the smoothed surface, creased edges sharp – crisper logos, but the shading of the import is not kept. |
| **Viewport** level | 1 | Subdivision shown in the viewport. 0 shows the original mesh (no viewport copy is stored – the file gets about a fifth smaller). Levels already baked switch at once, others are computed the first time (with a progress bar). |
| **Render** level | 2 | Subdivision used for rendering; the checks use this level. 2 is enough even for close-ups. Raising a level above 2 asks first – *Cancel* (or Esc) keeps the old level – and the panel shows a warning while it is above 2: every level multiplies the faces by three to four, so memory, file size and conversion time grow a lot for a small visible gain. |
| **Edges: Shader / Bevel** | Shader | How the sharp edges of the parts are rounded. *Shader*: the importer's material rounds them, as in every version before – a Bevel node in Cycles, a baked map in EEVEE (only on parts that have one). *Bevel*: Apply gives the part's own sharp edges a real bevel in the smooth copies, after the subdivision – the same in Cycles and EEVEE, on every part. Rounded are all borders between the faces of the part, at one width, the Radius; the outline of the part is round too. The points beside an edge are moved onto the bevel's profile, so the faces are not doubled; where three edges meet the rounding closes like a ball, and where a detail is smaller than the bevel it stays flatter there instead of folding the faces. The studs, the logos and the chamfers Mecabricks modelled keep their own rounding. The material's own rounding is off for the bevelled copies by itself; the import and parts outside the scope keep it. Changing the switch makes Apply convert the parts again. Check gives its verdict on the smoothed part before the bevel. |
| **Bevel Shader Too** | off | Only with *Bevel*, for testing: the importer's bevel shader rounds the edges on top of the real bevel (Cycles: the Bevel node, EEVEE: its map), at the Radius. Takes effect at once, without Apply. |
| **Segments** | 2 | Only with *Bevel*: the facets of the bevel across an edge, 1 to 3 – 1 is a flat chamfer, 3 rounds the outline. The shading is round with any number; 3 costs a second row of points beside every edge. |
| **Radius (mm)** | 0.1 | The radius of the rounded edges in millimetres of the real part, 0.08 to 0.2: how far the rounding reaches on each face from the edge – the same for the bevel and for the shader. The start value, 0.1, holds for both and is finer than the importer shows by itself (about 0.2); smaller values give finer edges. With *Shader* the importer's Bevel value of the parts in scope is set at the next Apply to the value that looks that size (the Radius divided by 0.595: the importer's own 0.35 is an edge radius of 0.21 mm), without converting anything; **Remove** puts the importer's own value back. |
| **Low Memory** | Auto | Apply on larger scenes (about 40 meshes and more) starts several Blenders in the background that share the parts, and loads the result into this scene; the scene is saved first. How many: at most one per two processor cores, and only as many as fit into the free memory – estimated per scene from its parts; each of them uses several processor cores itself. Low Memory sets how they share the parts. Every process takes its parts largest first. **Off:** every process gets its share at once and books large parts in a shared memory ledger before it bakes them – the fastest way when there is memory enough; on a computer with up to 24 GB every part over 2 GB is booked, so the many small parts still run in several processes. **On:** the parts are cut into small segments (every large part a segment of its own), each baked by a fresh Blender that ends afterwards and gives its memory back; a segment starts only when the free memory has room for it – slower, for computers with 16 or 32 GB or very large parts. **Auto:** on only when a single part needs so much memory that otherwise less than half the processes could run (NINJAGO City with a 27 GB part: 229 s instead of 674 s). In every mode a part that does not fit into the free memory is not baked: a large plate with many studs is converted stud cell by stud cell instead – each kind of cell once, then placed, with the same result – and any other part is skipped, left as imported and listed (see **Check**). Headless: `--low-memory auto\|on\|off`. |
| **Log File** | off | Appends the results of Apply, Check and Convert Headless to `<scene>_Renderbricker.log` next to the scene: date, add-on and Blender version, settings, the summary and the full problem list (the panel shows the first 12 problems). Needs a saved scene. The icon next to the option opens the log file. |
| **Cache File Next to the Scene** | on | The subdivided copies are kept in `<scene>_rbcache.blend` next to the scene and linked into it, so the scene file stays about as large as the import. Needs a saved scene. Switching it off takes the copies back into the scene file; switching it on writes them out again. |

## Buttons

| Button | What it does |
|---|---|
| **Apply** | Sets the creases of each part mesh once and bakes the subdivision into a copy of it (`<mesh> L<level>`) that all its links use. The original mesh stays in the file, unchanged. Parts whose copies already match the settings (levels, variant), the current rules and their import (an import edited since is converted again) are skipped – after adding or editing parts, Apply converts only those. **Shift+click** converts all parts again. The parts are converted largest first. A part that does not fit into the free memory is skipped and stays as imported – a large plate with many studs is first tried stud cell by stud cell –, Apply converts the rest; the summary names the skipped parts and the problem list shows them, and the button is not *up to date* until they are converted. When nothing has changed since the last Apply, the button reads *Apply: up to date*; pressing it anyway says so at the mouse. With the cache on, the copies are written into the cache file and the scene is saved. Esc cancels; the parts converted so far keep their copies. Parts of a model linked from another file with a library override – a linked rig, for example – are converted like local parts; the linked file is not changed. Linked parts without a library override are left as they are and counted in the summary. The copies carry neither vertex weights nor shape keys: a part deformed by an *Armature* modifier or by shape keys stands still while it is converted – the summary names such parts, *Remove* brings their deformation back; parts moved as a whole (keyframes, parents, constraints) are not affected. |
| **Check** | Looks for folded faces and seam gaps in the render copies and lists the objects with problems, and every part in scope that is *not converted* (skipped for memory, or added after the last Apply); the arrow button next to an entry selects and frames that object. |
| **Subdivision: ON / OFF** | Switches every link between the subdivided copy and the original mesh (viewport and render). The button shows the state: *ON* (pressed), *OFF*, or *partly on* when objects differ. |
| **Update Cache** | Shown below the edge settings when parts were edited and converted again while the scene uses a cache file: their new copies are still in the scene file. Writes them into the cache – the other copies are carried over unchanged, nothing is converted again. Saving the scene does the same by itself. |
| **Studs** (stud icon in a row of the collection list, and the row *Studs* below the list) | Shows and renders the studs of that collection's parts with their logo, plain, or not at all, see *Studs* below. |
| **Remove** / **Remove All** | *Remove* points the links of the parts in scope back to the original meshes and removes their copies – these parts are the plain import again; parts of a linked model go back to their linked meshes. *Remove All* does the same for the whole file, after a question: every model in every scene, and copies of parts deleted in the meantime. |
| **Convert Headless** | Convert Headless does the same as Apply, but outside Blender in a console window – for large scenes. It writes a new scene file with the converted parts; the open scene stays as it is. It does not render. In detail: the button saves the scene, writes a start script next to it (`.bat` on Windows, `.command` on macOS, `.sh` on Linux) and runs it in a terminal. There Blender converts the parts in scope without a window, on several cores, and saves the result as `<scene>_subdiv_<version>.blend`. If no terminal is found (Linux), the panel names the script to start by hand. **Close Blender now and open the result when it is done** (a tick in its question): Blender saves and quits, the terminal waits until it has closed, converts, and opens the result in the same Blender; after a failure the terminal keeps the message and nothing is opened. The tick is set by default: the open scene leaves its memory to the conversion, and the result opens by itself. Untick it to keep working in Blender meanwhile. |
| **Move Cache Here / Copy Cache Here** | Right after *Save As* under another name or in another folder, Renderbricker asks what to do with the cache file: **Move Cache Here**, **Copy Cache Here** or **Not now** (*Save Copy* asks nothing – the open scene keeps its cache). The two buttons stay in the panel, and in the last step of the Start Guide, as long as the scene still links the cache of the old scene file. *Move* renames the cache to belong to this scene (the old scene file then shows its original meshes); *Copy* gives this scene a cache of its own. |
| **Support Renderbricks** | The last row of the panel, under *Tutorial* and *Documentation*: opens Stripe's payment page in your web browser, where you can support the work on Renderbricks with a tip – any amount. |

## Studs

The stud icon in each row of the col­lec­tion list shows how the studs of the parts in that col­lec­tion and its child col­lec­tions are shown and ren­dered:

| Icon | State | What the parts show |
|---|---|---|
| a stud with its logo | **Logo** | the studs with their logo, as imported |
| a plain stud | **Plain** | the studs without the logo |
| a dashed ring | **Off** | no studs and no logos – for collections in the background |

Each click on the icon steps on: Logo, Plain, Off, then Logo again. The row **Studs** below the list sets the state of the selected col­lec­tion directly with its buttons *Logo*, *Plain* and *Off*. While it switches, a bar stands in place of that row; Esc stops it. The view­port and the render follow, and no new import is needed. The switch works at once, also on parts that are not con­verted yet and at view­port level 0 – no Apply is needed first.

![One model in three collections: studs with their logo (1), Plain (2), Off (3)](images/tutorial/TL_studs.webp)

In a large scene the logos are close to half of all faces, and the studs with them many more. Put the parts far from the camera into a col­lec­tion of their own and set it to *Plain* or *Off*: the scene needs less memory and the view­port gets faster. The render time changes little.

- A part that also lies in a col­lec­tion that shows more of its studs keeps them. Links of the same part can differ: with logos in the fore­ground, plain or without studs in the background.
- A child col­lec­tion shows at most what its parent shows: under a parent set to *Off* it is *Off* as well.
- The state belongs to the col­lec­tion and is saved with the scene. Apply, the levels, the cache file, *Convert Head­less* and *Save Render Scene* follow it. Each click is one undo step. A scene saved with the earlier switch opens with *Plain*.
- With the cache file the new ver­sions stay in the scene file until you save, as after *Editing a part*; **Update Cache** writes them at once.
- Only raised letters on studs are left out. Prints and other let­ter­ing stay.
- A part whose import has no surface under its letters keeps its logos, because its studs would have holes without them. The message after the click names the number of these parts.
- *Off* never opens a part: a stud stays where the part has no closed surface under it, and the message after the click says how many studs stay.

## Lighting

The sub-panel **Light­ing** puts LEDs into the model, as the makers of light kits do with real sets: into lamps, lanterns and signs, under ceil­ings, beside things that should be lit. An LED is an ordi­nary Blender light in the col­lec­tion *Ren­der­bricker Lights*. It belongs to the part it sits in or on and moves with it; you can select, move and turn it by hand. Its strength comes from *Bright­ness*: a *Power* typed into the light's own prop­er­ties is replaced by the next action. To animate an LED, set keyframes on *Power* – Ren­der­bricker then leaves it alone.

![Seventeen LEDs in the Jazz Club, set with Lighting: Night on, rendered with Cycles](images/tutorial/TI_lighting.webp)

*Sev­en­teen LEDs, placed as a light kit places them, with* Night *on. Model: Jazz Club by stephan3321 on Mecabricks.*

![The Italian Riviera by day and with twelve LEDs at night, the same camera](images/tutorial/TI_lighting_day_night.webp)

*The same view by day and with twelve LEDs, placed after the guide of a light kit for the real set: lamps, rooms, shops and the lantern in the boat.*

![The lantern in the boat: a Dot in a transparent orange part](images/tutorial/TI_lighting_boat.webp)

*A* Dot *in a trans­par­ent orange part: the LED lights the boat and the fisherman. Model:* [Italian Riviera](https://www.mecabricks.com/en/models/qxv4E8VdadJ) *by Nicolas 'Scrubs' Jarraud on Mecabricks.*

| Setting | What it does |
|---|---|
| **Dot, Strip, Spot** | The next LED: one LED, a bar of 36 x 6 mm, or a small flood light. |
| **Warm, Cool, Custom** | The colour of the light: 3000 K, 6500 K or a colour of your own. |
| **Brightness** | 1.00 is one LED of a real light kit. |
| **Skin** (off) | For LEDs in solid parts: a softer glow, and the part keeps its look in normal light. White turns warmer. |
| **On** | Switches the selected LEDs off and on again; place, colour and brightness stay. |
| **LED Visible** | Shown for selected LEDs: the camera sees the LED itself, also through transparent parts. |
| **LED in Selected Parts** | One Dot in the middle of every selected part. A part that has an LED keeps it and takes the colour and brightness shown. |
| **Place by Click** | Every click in the 3D view sets one LED, see below. |
| **Night** | Dark surroundings and a brighter exposure. Off brings back world and exposure as before; what you changed meanwhile stays. |
| **Select, Remove, Remove All** | Selects or removes the LEDs of the selected parts; the parts take their normal material again. |

Colour, *Bright­ness* and *Skin* count for the next LED. While LEDs, or parts with LEDs, are selected, they show and change those.

**Place by Click:** a *Dot* goes into the middle of a trans­par­ent part, or onto the surface of any other object; with **Shift** it goes into a solid part too. A *Strip* lies on the surface you click, along the longer free way – a click on a ceiling lights the room. A *Spot* takes two clicks: where it stands and what it shines at. It shines 120° wide as a bare LED does, half as bright at 60° beside its axis; *Spot Size* in the light's own prop­er­ties makes it narrower. Each LED is one undo step. **Esc**, a right click or a second press of the button ends it.

What Ren­der­bricker decides by the place:

| Place | What happens |
|---|---|
| In a transparent part | The LED is seen in the glass. The part has less haze and fewer fingerprints while the LED is on, so that the light looks clear. |
| In a solid part | The part glows by itself: its plastic lets the light through (Random Walk), as strong as its colour and size need, and the LED lights this part only. Off or removed, the part has its normal material again. |
| On a surface | The LED itself is not seen, only its light and its reflections. |

- **Is the light free?** An LED on a surface can end up behind a stud or inside a brick. Ren­der­bricker checks it and moves the LED to the nearest free place within 4 mm, never through a wall. If there is none, the panel says that an LED is blocked, and **Show** selects it: move it by hand, or click beside it. An LED you moved is not moved back. **Show** also checks again what you have moved or deleted.
- **In a lamp shade or a tube** a *Dot* stands at the opening, wher­ever inside you click, so that its light gets out. In a trans­par­ent part with a bar through it the LED stands beside the bar.
- **Solid parts** glow in *Phys­i­cal­bricks* with Blender 5.0 or newer, and in Cycles only. Dark colours such as Black or Reddish Brown, metal, chrome and pearl let no light through; a part without a hollow has no room for an LED. The panel says so. At most 60 solid parts per scene can have an LED.
- **Night:** at their real strength LEDs are far weaker than studio light. After the first LED the panel there­fore points to *Night*. Its weak white light falls on the model; the camera sees the sur­round­ings dark, in Cycles also straight through trans­par­ent parts (EEVEE shows that light in them). A floor or a back wall of your own is lit as the model is. The noise thresh­old of Cycles does not know the higher expo­sure: dark areas can stay grainy, a lower thresh­old or more samples help.
- **Linked models:** trans­par­ent parts take an LED; solid parts need a library override. LEDs the linked model brings along stay as they are; change them in its own file.
- *Real Dimen­sions* brings the LEDs to the new size with the model. *Remove* and *Remove All* below the panel's set­tings concern the con­verted parts and leave the LEDs alone.

## Render Camera

**Render Camera: ON / OFF** below the set­tings switches between your own render setup and the
Ren­der­bricks one – nothing of yours is over­writ­ten:

- **ON** keeps the scene's camera, world and render set­tings, then makes the camera *Ren­der­bricks*
  and a world *Ren­der­bricks Sky* (Phys­i­cal Sky) of its own active and takes over the render set­tings
  of the Ren­der­bricks setup scene (Cycles, 1920 × 1080, Phys­i­cal Sky); the samples start on *Low*
  (128). In Blender 5.x the view becomes **ACES 2.0** with the look *ACES 2.0 - Ref­er­ence Gamut
  Com­pres­sion* (Blender 4.5: AgX Base Con­trast). The file's working colour space is left as it is;
  the summary notes when it is not **ACEScg**, in which ACES 2.0 works best – set it before import­ing,
  or convert later with Blender's own colour man­age­ment setting, which con­verts the colours.
  The first time, the camera is created with the direc­tion and lens of the setup scene's camera and
  moved so that all visible parts fill the picture with a small margin (clip end 1000, more for very
  large scenes). Your world stays in the file even while it is not used.
  The picture is land­scape 16:9, or por­trait 9:16 when the model is taller than its widest side
  (the res­o­lu­tion of the setup scene is turned; *Top* and *Bottom* are always land­scape).
  The 3D view­port switches to the camera view, the camera frame filling it (also with the view
  buttons below), with rela­tion­ship lines off and sta­tis­tics on. The Prop­er­ties editor shows the
  *Output* tab (res­o­lu­tion, scale, file); OFF brings back the tab it had.
- **OFF** brings back your camera, world and render set­tings exactly as they were, and the view­port
  its view and over­lays from before. The camera
  *Ren­der­bricks* and the sky world stay in the file, so ON is quick the next time; a camera you moved
  stays where you put it.
- **ON again** brings back the Ren­der­bricks set­tings you had at the last OFF (samples, Trans­par­ent,
  Res­o­lu­tion Scale, the view, the sun …) – they are kept in the scene, also after saving.
  **Shift+click** on ON starts fresh from the setup scene (samples on *Low*).
- The **camera button** next to it frames the camera *Ren­der­bricks* again, e.g. after adding parts.
- **Cycles | EEVEE** right below: two switches, both off at the start. **Cycles** on: the 3D views
  render with Cycles (*Ren­dered*) and F12 renders with Cycles – the phys­i­cal sky with its sun disc
  lights the model. **EEVEE** on: the 3D views render with EEVEE (*Ren­dered*) and F12 renders with
  EEVEE. Pressed again, the views go back to the shading they had;
  the engine for F12 stays the last one chosen. EEVEE takes the sky's sun only very weakly, so with
  EEVEE the sky lights without its disc and the lamp *Ren­der­bricks Sun* stands in for the sun: it
  follows the sun sliders, *Sun: turns with the camera*, *Bottom* and direct edits of the Sky node,
  with the strength and colour the sun has in Cycles (mea­sured over ele­va­tion and alti­tude). EEVEE is
  set to every­thing it can do: ray tracing and global illu­mi­na­tion at full res­o­lu­tion, soft shadows
  with the most rays and steps, also in the view­port, a sharp world probe. In Cycles, and with the
  render camera off, the lamp is hidden.
- **Sky | Studio** below *Cycles | EEVEE*: what lights the model. **Sky** (the default) is the phys­i­cal
  sky with its sun, as described below. **Studio** lights the model with a white studio – the HDRI
  *White Home Studio* by Poly Haven (CC0), the same one Ren­der­bricks Dev and its Editor use; reflec­tions
  and glass show the studio, the camera sees an even light grey behind the model. In *Studio* only *Studio: fixed*,
  **Rota­tion** (0°, turns the studio around the model, arrows in 10° steps) and **Strength** (1, arrows in
  steps of 0.1) are shown, each with its reset button; the sun's buttons and sliders are hidden and keep
  their values for *Sky*. EEVEE needs no sun lamp in the studio, and *Bottom* turns the studio upside
  down as it does the sky. The picture is packed into the file, so the scene renders on other com­put­ers
  too; a file that already holds Dev's studio uses that picture. *Render Camera: OFF* brings your own
  world back. **Studio: fixed / Studio: turns with the camera** works as for the sun (below): fixed (the
  default) keeps the studio in place, so the views show the model from all sides in the same light; turning,
  it turns with the camera, so every view is lit as *Front*.

  ![The render camera in Studio: Sky | Studio (1), Studio: fixed (2), Rotation (3) and Strength (4)](images/tutorial/T08s_render_camera_studio.webp)

- **Models at real size** (*Real Dimen­sions* on, see *Import from Mecabricks*): EEVEE's shadow and
  ray-tracing sizes follow the size of the parts, and when the size changes – with *Real Dimen­sions*
  or the scale in the Mecabricks panel – the camera *Ren­der­bricks* moves with the model; the picture
  stays as it was.
- **Samples:** Low 128, Medium 256, Good 512, High 1024 set the render samples (Cycles and EEVEE)
  while the render camera is on; the current level is high­lighted, ON starts on *Low*. OFF brings
  your own samples back.
- **Trans­par­ent: on / off** switches Film > Trans­par­ent together with Trans­par­ent Glass: the sky is
  left out of the picture (alpha) and glass shows what lies behind it; the sky still lights the model.
- **Res­o­lu­tion Scale** is the render res­o­lu­tion in percent (Output > Format), e.g. 25 % for quick
  tests. OFF brings both back as you had them.
- **Render (F12)** below renders through the camera *Ren­der­bricks* with the render level, into the slot of the current view: Slot 1 Front, 2 Right, 3 Back, 4 Left, 5 Top, 6 Bottom (the slots of the Render window carry the names of the views, so earlier views stay there to compare).
- **All Views** renders the six views one after the other, each into its slot; the camera then returns to the view it had. Esc in the Render window stops the running view and the chain; closing the Render window stops only the running view, the chain goes on with the next.
- **Only some col­lec­tions:** the camera icon of a col­lec­tion in the *Col­lec­tion* list marks it for the
  render camera (one or several). With the camera on, only the marked col­lec­tions are shown and
  ren­dered, and the camera frames them; marking or unmark­ing while it is on updates at once. OFF
  gives every object its vis­i­bil­ity back – what you had hidden your­self stays hidden.
- **Front, Right, Back, Left, Top, Bottom** (shown in pairs while the render camera is on) turn the camera
  around the model and frame it: *Front* is the view of the render setup, *Right*, *Back* and *Left* go
  round the model in 90° steps at the same tilt, *Top* and *Bottom* look straight down and up, square
  to the model with its longer side across the picture and its front at the bottom. The
  current view is highlighted. For *Bottom* the sky is mir­rored ver­ti­cally: the sun and the bright
  sky are below the model and light its under­side as they light the top from above. The phys­i­cal
  sky cannot be turned upside down (a sun below the horizon is night), so the add-on renders it once
  as a panorama (a few seconds, in a Blender of its own) and shows it mir­rored in a world
  *Ren­der­bricks Sky Below*; it is made again only when the sky is changed.
- **Sun: fixed / Sun: turns with the camera** – fixed (the default): the sun stays where it is, and
  the views show the model from every side in the same light. Turning: the sun goes round with the
  camera, so every view is lit like *Front*. Switch­ing back puts the sun back to its place.
- **Ele­va­tion, Rota­tion, Alti­tude, Strength** (shown below the sun button while the render camera is
  on) set the sky *Ren­der­bricks Sky*. *Ele­va­tion* (60°) is the height of the sun from 15° below the
  horizon over the top (90°) to the other side (195°); *Rota­tion* (120°) its direc­tion, 0° to 360° –
  with *Sun: turns with the camera* the direc­tion for *Front*; *Alti­tude* (3,000 m) the height of the
  viewer, 0 to 100,000 m – the first half of the slider covers 0 to 10,000 m, the slider shows its
  posi­tion and the name the metres, a typed number above 100 is taken as metres; *Strength* (0.06 under ACES 2.0, 0.03 under AgX)
  the bright­ness of the sky, 0.01 to 0.1 on the slider, any value typed. The arrows beside a slider go
  one step (10°; 1,000 m up to 10,000 m, 10,000 m above; 0.01), the round arrow sets it back to the
  stan­dard in brackets. The values are kept with the sky in the file. With
  *Bottom* the mir­rored sky is made again a moment after the last change.
- **Sun in Picture: off / on** (off) – off: the sun disc is not seen where the camera looks at the sky,
  but it lights the model exactly as before – high­lights, the sharp­ness of the shadows and
  reflec­tions stay. The sky has a second Sky Texture without the disc for the camera rays (Light
  Path > *Is Camera Ray*, node *Sun in Picture*); the sliders set both. On: the disc is seen. EEVEE
  never shows the disc in the background.
- **Drag­ging a slider** (a Blender feature): **Shift** for fine control, **Ctrl** for coarse steps;
  a double-click types an exact value.

Apply and Convert Head­less never change the camera, world or render settings.

## Rendering

**F12** and **Ctrl+F12** render with the render level: the links are switched to the render copies
before the render starts and back to the view­port level afterwards. The same is in the *Render*
menu as *Render Image / Render Ani­ma­tion (Ren­der­bricker Levels)*. These renders open the render window also when Blender is set to keep the inter­face (*Pref­er­ences > Inter­face > Render In: Keep User Inter­face*), where Blender itself would only show the progress in the status bar. The pref­er­ence is not changed. If an Image Editor already shows the *Render Result*, the picture appears there and no window is opened. Renders started from the command
line (`blender -b … -f`) switch the level as well.

## Files

| File | What it is |
|---|---|
| `<scene>.blend` | Your scene; with the cache on it links the copies and stays small. |
| `<scene>_rbcache.blend` | The subdivided copies. Keep it next to the scene; when you move or rename the scene, move or rename the cache with it, or use *Move Cache Here* after *Save As*. |
| `<scene>_Renderbricker.log` | The log of Apply, Check and Convert Headless (option *Log File*); new entries are appended. |
| `<scene>_subdiv_<version>.blend` | Result of *Convert Headless* (plus its own `_rbcache.blend`). Earlier results are never overwritten. |
| `<scene>_subdiv_<version>.bat / .sh / .command` | The start script of *Convert Headless*; it can be run again by hand. |

## Converting again

- **Apply on a con­verted scene** con­verts only the parts that are not up to date: new parts, parts
  con­verted with another variant or levels, or with an older version of the rules. When every­thing is
  up to date it says so and changes nothing (links switched off with *Sub­di­vi­sion: OFF* are switched
  back on). **Shift+click** on Apply con­verts all parts again; the result is the same (same copies, no
  dupli­cates, the cache file is rewrit­ten and the scene saved). To change only the smooth­ness, change
  the view­port or render level: that switches or com­putes copies without running the rules.
- **Convert Head­less on a con­verted scene** opens the saved scene in the back­ground, goes back from
  the copies to the imported meshes and con­verts them again. It writes a new file
  `<scene>_subdiv_<version>.blend` with its own cache file; the open scene and its cache stay
  unchanged, and earlier results are never over­writ­ten (a number is added).

## Editing a part

A con­verted part shows its sub­di­vided copy; edits belong on the imported mesh (the copy is rebuilt on every Apply,
and with the cache file Blender does not even allow Edit Mode on it).

1. Select the part and press **Tab**: all its links switch to the imported mesh (*Sub­di­vi­sion OFF* for them) and
   Edit Mode starts on it.
2. Edit as usual.
3. Leave Edit Mode (**Tab**, or any other way): the part is con­verted again from the edited mesh and its links switch
   back on. If nothing was changed, it only switches back.
4. With the cache file the new copy stays in the scene file until you save: saving writes the edited parts into the
   cache by them­selves (the other copies are carried over unchanged) and saves the scene once more. Until then the
   panel names them below the edge set­tings; **Update Cache** does it at once.

An imported mesh edited with *Sub­di­vi­sion OFF* is con­verted again as well when you leave Edit Mode – its links stay
off. Apply also notices an edited import and con­verts it again.

Only the **Tab** key can be taken over by the add-on – the *Mode* menu in the header calls Blender's own operator.
From that menu, Edit Mode works on parts whose copies are in the scene file (the add-on then switches to the import as
well), not on parts from the cache file: use Tab there.

## Linked Models

Parts of a model linked from another file (*File → Link*) are con­verted when the model has a library over­ride
(*Object → Library Over­ride → Make*), a linked rig for example: Apply, *Convert Head­less*, the levels, F12 and the
cache file work as for local parts. The copies go into the scene or its cache file; the linked file is not
changed. *Remove* and *Remove All* put the parts back on their linked meshes. Linked parts without a library
over­ride are left as they are and counted in the summary.

## About

The sub-panel **About** shows the copy­right, the trade­mark notes and links to the website
[renderbricks.virtualrepublic.org](https://renderbricks.virtualrepublic.org/),
[vr.renderbricks.com](http://vr.renderbricks.com/RB0156_Large_Luxury_Yacht/), Face­book, Insta­gram, YouTube and this repository. Below the panel's buttons, **Tuto­rial** and **Doc­u­men­ta­tion** open the two pages on GitHub.

</div>
