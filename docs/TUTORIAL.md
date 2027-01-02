<div align="justify">

# Tutorial – from a Mecabricks scene to smooth, render-ready parts

<!-- Pictures: Blender 5.3.1, the Italian Riviera, yellow numbered markers, 1896 px wide (the text
column at 2x); made with the scripts in _CLAUDE_/scripts/tutorial (local). -->

[![The life ring on the boat: imported (right) and after Renderbricker (left)](images/tutorial/T07_compare.webp)](images/tutorial/T07_compare.webp?raw=true)

> **Built on Mecabricks.** [Mecabricks](https://www.mecabricks.com) by **Nicolas 'Scrubs' Jarraud**
> is where the models are built: a con­struc­tion kit for digital LEGO® models in the web browser,
> with a library of thou­sands of parts. His Blender add-ons **Mecabricks Advanced** and **Mecabricks Lite** bring a
> model into Blender with its materials. Ren­der­bricker starts where the import ends: it makes the
> imported parts smooth for ren­der­ing, without chang­ing them.

**What you will learn:** con­vert­ing a Mecabricks scene so that round shapes render round and sharp
edges stay sharp; check­ing and com­par­ing the result; ren­der­ing it with your own camera or the
render camera; keeping the cache file with the scene; con­vert­ing large scenes in the back­ground;
going back to the plain import; and, in *Going further*, new mate­ri­als and colours and LEDs in the model.

**You need:** Blender 4.5 LTS or newer, the Mecabricks Lite or Advanced add-on and Ren­der­bricker ([Step 0](#step-0-install-renderbricker)). The example is the
[*Italian Riviera*](https://www.mecabricks.com/en/models/qxv4E8VdadJ) by Nicolas 'Scrubs' Jarraud:
3297 parts of 810 dif­fer­ent kinds.

**Time:** about 15 minutes; the con­ver­sion itself takes about two minutes for this scene.

**The times in this tuto­rial** were mea­sured on this com­puter – yours will differ:

| Component | Tutorial computer |
|---|---|
| Computer | XMG NEO (E25) laptop |
| Processor | Intel Core Ultra 9 275HX, 24 cores |
| Memory | 96 GB DDR5-5600 |
| Graphics | NVIDIA GeForce RTX 5090 Laptop GPU, 24 GB (renders with OptiX) |
| System | Windows 11 Pro, Blender 5.3.1 |
| Scene files | on an external USB hard disk (WD Elements) – loading and saving are faster on an SSD |

The con­ver­sion runs on the pro­ces­sor: Ren­der­bricker starts one Blender process per two cores, as many
as the free memory allows – here twelve. The graph­ics card only matters for rendering.

**Four words used below:**

| Word | Meaning |
|---|---|
| *part* | one kind of LEGO® element in the scene – its **mesh** (the 3D shape) |
| *link* | a brick in the scene: an object that shows a part; the Riviera has 3297 links of 810 parts |
| *copy* | the smoothed version of a part that Renderbricker bakes; all links of the part use it |
| *crease* | how sharp an edge stays when the surface is smoothed |

More in the [Glos­sary](GLOSSARY.md).

**How it works:** Mecabricks parts are very well made and hold up in renders. They are mod­elled at a
fixed res­o­lu­tion – round shapes with a set number of seg­ments – and are well suited to be refined
further, the way a Sub­di­vi­sion Surface mod­i­fier does. Without guid­ance, however, sub­di­vi­sion rounds
every edge alike. Ren­der­bricker first decides for every edge whether the real part is sharp or round
there, fol­low­ing a rule set that was checked part by part against photos of the real ele­ments, and
sets a crease on the sharp ones. Then it bakes the smoothed result into a copy of each part. The
imported mesh stays untouched in the file.

**Every step** has the same parts: **what it is for**, the **actions** (num­bered like the yellow
markers in the picture), a **check** that tells you it worked, and some­times a **why**.

Steps: [0 Install](#step-0-install-renderbricker) · [1 Import](#step-1-import-from-mecabricks-and-save) ·
[2 Set­tings](#step-2-the-settings-at-a-glance) · [3 Apply](#step-3-apply) ·
[4 Compare](#step-4-compare-with-the-import) · [5 Check](#step-5-check) · [6 Render](#step-6-render-with-f12) ·
[7 Render Camera](#step-7-the-render-camera) · [8 Save As](#step-8-save-as-and-the-cache-file) ·
[9 Large scenes](#step-9-large-scenes) · [10 Edit a part](#step-10-edit-a-part) · [11 Remove](#step-11-remove) ·
[Going further](#going-further) · [Summary](#summary)

---

## Step 0: Install Renderbricker

**What it is for:** the add-on adds the panel *Ren­der­bricker* to the sidebar of the 3D viewport.

![Preferences, Get Extensions: Repositories (1) and the dialog Add Remote Repository with the URL (2), Check for Updates on Startup (3) and Create (4)](images/tutorial/T01_install.webp)

Ren­der­bricker comes from its own repos­i­tory, so Blender finds every new version itself:

1. *Edit → Pref­er­ences → Get Exten­sions*, open **Repos­i­to­ries** (1) at the top right, **+** →
   **Add Remote Repos­i­tory**, enter the URL below (2), tick **Check for Updates on Startup** (3) and click
   **Create** (4).

   ```
   https://github.com/Renderbricks/Renderbricker/releases/latest/download/index.json
   ```

2. Search for *Ren­der­bricker* in the list (1) and click **Install** (2). Open the entry to see its version.

   ![Get Extensions: the search Renderbricker (1) and Install (2) on the entry from the repository, opened: Version 1.7.0](images/tutorial/T01c_install_list.webp)

Without the repos­i­tory: **[⬇ Down­load renderbricker-*version*.zip](https://github.com/Renderbricks/Renderbricker/releases/latest)**
(latest release), open the menu at the top right of *Get Exten­sions* and choose **Install from Disk…**, then pick
the zip – this gets no updates. Coming from Ren­der­bricker 1.5.0 or older: remove the old one first
(*Pref­er­ences → Add-ons*), restart Blender, then install.

**Check:** in the 3D view­port, press **N** – the sidebar has a tab **Ren­der­bricker**.

---

## Step 1: Import from Mecabricks and save

**What it is for:** Ren­der­bricker works on a scene imported from Mecabricks and writes its copies
into a cache file next to the scene – so the scene needs a file first.

Ren­der­bricker is an inde­pen­dent add-on, not an offi­cial Mecabricks product, and has no importer of its own: **Import from Mecabricks** starts the Mecabricks add-on by Nicolas 'Scrubs' Jarraud, which must be installed.

![File → Import with Mecabricks (.zmbx) (1)](images/tutorial/T02a_import.webp)

1. In [Mecabricks](https://www.mecabricks.com), export the model for Blender – a `.zmbx` file.
   In a new Blender file, **Clear Scene** at the top of the Ren­der­bricker panel removes Blender's start
   cube, camera and light first; the button is there only while they are as Blender made them.

   ![In a new file: Clear Scene (1) above Import from Mecabricks – Blender's start scene with its cube, camera and light](images/tutorial/T01b_clear_scene.webp)

2. In Blender: *File → Import → **Mecabricks (.zmbx)*** (1) – or **Import from Mecabricks** at the top
   of the Ren­der­bricker panel (Mecabricks add-on [Lite](https://www.mecabricks.com/en/shop/product/2), free, or [Advanced](https://www.mecabricks.com/en/shop/product/4), paid) – and pick the file. Either way the
   col­lec­tion of the model is put into Ren­der­bricker's col­lec­tion list. While the import runs, a
   bar in place of the button shows how far it is; the 3D view shows the model once the import is done,
   with nothing selected.
   **Real Dimen­sions** directly under the button (on) gives the model the size of the real LEGO
   parts – a 2 x 4 brick 32 mm long; leave it on. Every model imported later gets the same size.

   ![During the import: the load bar in place of Import from Mecabricks (1), Real Dimensions directly below (2)](images/tutorial/T02c_import_bar.webp)

3. Save the scene (*File → Save As*). Ren­der­bricker offers the name of the imported model; the cache
   file will carry the same name:

   ```
   Italian_Riviera_Tutorial.blend  →  Italian_Riviera_Tutorial_rbcache.blend
   ```

![The Italian Riviera with the sidebar tab Renderbricker (1) and Start Guide (2)](images/tutorial/T02_open.webp)

4. Press **N** in the 3D view­port and click the tab **Ren­der­bricker** (1).

**Check:** the title bar of the Blender window shows the file name.

> **Start Guide** (2) leads through the same steps inside Blender, one at a time, and shows when a
> step is done – here with the saved file name (3):
>
> ![Guide step 1 of 8: Import and save, with the saved file name (3)](images/tutorial/T02b_guide_step1.webp)

---

## Step 2: The settings at a glance

**What it is for:** knowing what the defaults do. They suit most scenes – for the Italian Riviera
all of them stay as they are.

![The panel with its default settings (1–8)](images/tutorial/T03_settings.webp)

| | Setting | Default | In short |
|---|---|---|---|
| 1 | Collection / Selected | **Collection** | which parts: the ones in the collections of the list – the imported model is in it already – or the selected ones |
| 2 | Studs | **Logo** | the studs of the selected collection with their logo, as imported; *Plain* without the logo, *Off* not at all – see [Going further](#the-collection-list) |
| 3 | Variant | **A – Mecabricks Normals** | keeps the shading of the import; *B* gives crisper logos on the studs |
| 4 | Levels | **Viewport 1 / Render 2** | smooth enough to work with, full quality in the render |
| 5 | Edges | **Shader** | the importer's material rounds the sharp edges; *Bevel* gives the smooth copies real rounded edges – see [Going further](#edges-shader-or-bevel) |
| 6 | Radius (mm) | **0.1** | how far the rounding of an edge reaches, for both *Shader* and *Bevel* |
| 7 | Low Memory | **Auto** | only for very large parts or little memory – see [Going further](#low-memory) |
| 8 | Cache File Next to the Scene | **on** | the copies go into a file of their own, the scene file stays small |

Every mesh in the listed col­lec­tions is treated as a Mecabricks part: Ren­der­bricker does not tell LEGO parts
from other meshes. Keep your own models out of these collections.

**Why two levels:** level 2 has three to four times the faces of level 1. The view­port stays fast
with level 1, and F12 switches to level 2 only while it renders.

---

## Step 3: Apply

**What it is for:** Apply sets the creases and bakes the smoothed copy of every part.

1. Press **Apply**.

![Apply running: progress bar (1) and Esc to cancel (2)](images/tutorial/T04_apply_progress.webp)

A progress bar shows the parts done and the time left (1); **Esc** cancels (2). Blenders in the
back­ground share the work – for the Italian Riviera twelve of them con­verted the 810 parts in
123 seconds. At the end the scene is saved.

![After Apply: the summary (1), Subdivision: ON (2) and the cache file (3)](images/tutorial/T05_apply_result.webp)

**Check:** the summary lists what was done (1): 810 meshes for 3297 objects, the time, the set­tings
and the copies written into the cache file. **Sub­di­vi­sion: ON** (2) shows that the links use the
copies, and the panel names the cache file (3). *Apply* now reads **Apply: up to date**.

**Why a copy:** the imported mesh is never changed. Each part is smoothed once, not once per brick –
the Riviera's 3297 links share 810 copies.

---

## Step 4: Compare with the import

**What it is for:** seeing what Ren­der­bricker changed – and that the import is still there.

1. Press **Sub­di­vi­sion: ON** – it switches to **OFF** and every link shows the import.
2. Press it again to switch back.

![The life ring on the boat with subdivision on and off](images/tutorial/T07_compare.webp)

**Check:** round shapes become round – the life ring, the rim of the boat, the studs – while the
edges that are sharp on the real parts stay sharp: the corners of the plates, the edges of the tiles.

---

## Step 5: Check

**What it is for:** finding faces that folded over or seams that opened – before you render.

1. Press **Check** (1).

![Check and its result (1, 2)](images/tutorial/T06_check.webp)

**Check:** the result reads *810 meshes, 0 with prob­lems* (2). If a part is listed, the arrow next
to it selects and frames it – see [Trou­bleshoot­ing](TROUBLESHOOTING.md) and
[Known issues](KNOWN_ISSUES.md). A part listed as *not con­verted* did not fit into the free memory
during Apply and stays as imported: close other pro­grams and press **Apply** again.

---

## Step 6: Render with F12

**What it is for:** ren­der­ing with your own camera, world and set­tings – in full quality.

1. Press **F12** (or *Render → Render Image (Ren­der­bricker Levels)*). The render window opens – also when
   Blender is set to *Keep User Inter­face* (*Pref­er­ences → Inter­face → Render In*).

**Check:** the render shows the smooth level 2; the view­port stays at level 1 – the parts switch
only while the render runs.

---

## Step 7: The render camera

**What it is for:** a quick picture of the model from six sides – with a camera, a sky and render
set­tings of its own, without touch­ing yours.

![The render camera: ON and its buttons (1–8)](images/tutorial/T08_render_camera.webp)

1. **Render Camera: ON** creates the camera *Ren­der­bricks* framing the whole model and the world
   *Ren­der­bricks Sky*. **OFF** brings back your camera, world and set­tings exactly as they were.
   Right below, **Cycles** and **EEVEE** switch the view­port to that engine (*Ren­dered*, with the sky) and F12 renders with it; pressed again, the view is as before. EEVEE gets a
   sun lamp that follows the sky, so it comes close to Cycles. In Blender 5.0 and newer the camera
   also switches the view to **ACES 2.0** with gamut com­pres­sion (Blender 4.5 keeps AgX); **OFF**
   brings back your own view and look. Below them, **Sky | Studio** chooses the light: *Sky* is the
   sun and sky described in 3; *Studio* lights the model with a white studio and shows an even grey
   behind it, with only **Rota­tion** and **Strength** to set.
2. **Front … Bottom** turn the camera around the model and frame it again.
3. **Sun: fixed** keeps the sun in place; *turns with the camera* lights every view like Front.
   Below it, four sliders set the sky: **Ele­va­tion** (−15° to 195°, over the top to the other side),
   **Rota­tion** (0° to 360°), **Alti­tude** (0 to 10,000 m on the first half of the slider, up to
   100,000 m on the second) and **Strength** (0.01 to 0.1; it starts at 0.06 under ACES 2.0, 0.03 under
   AgX – ACES 2.0 renders darker). The arrows beside a slider go one step
   (10°, 1,000 m, 0.01), the round arrow sets it back to the standard. **Sun in Picture:** *off* (the start) hides the sun disc
   from the camera – it still gives the high­lights and sharp shadows.
4. **Trans­par­ent** leaves the sky out of the picture, glass included.
5. **Res­o­lu­tion Scale** – e.g. 50 % for quick tests.
6. **Samples:** *Low* 128 (the start), *Medium* 256, *Good* 512, *High* 1024.
7. **Render (F12)** renders the current view into its own slot of the Render window.
8. **All Views** renders the six views one after the other; **Esc** stops the chain.

In *Studio* the sun's set­tings make way for **Studio: fixed** (as *Sun: fixed*), **Rota­tion** and **Strength**:

![The render camera in Studio: Sky | Studio (1), Studio: fixed (2), Rotation (3) and Strength (4)](images/tutorial/T08s_render_camera_studio.webp)

![Render of the Front view, 128 samples](images/tutorial/T08a_render_front.webp)

> **Tip – a Blender feature for every slider:** hold **Shift** while drag­ging for fine control,
> **Ctrl** for coarse steps. A double-click lets you type an exact value.

**Check:** the Front view at *Low* (1920 × 1080, 10 seconds on an RTX 5090 includ­ing the switch to
level 2). *All Views* at 50 % gives the six slots below in about half a minute.

![All Views: the six slots of the Render window](images/tutorial/T08b_all_views.webp)

**Cycles or EEVEE:** the same view with both engines, imported with the current Mecabricks add-on,
con­verted with Ren­der­bricker 1.3.0 and ren­dered in Blender 5.3 at 256 samples each. EEVEE comes close in
light and shadow – its sun lamp follows the sky, the shadows lie in the same place, arches and door­ways are
dark as in Cycles – but glass looks milky where Cycles shows the room behind it, small insides are a little
lighter, and trans­par­ent parts such as the water around the boat look grey where Cycles lets
light through them (see [Known issues](KNOWN_ISSUES.md#eevee-glass-and-insides)). EEVEE is the quick
preview; for the final picture, and always with glass or water in front, use Cycles.

[![Cycles left, EEVEE right of the moving bar – the same view at 256 samples](images/tutorial/T08e_compare_anim.webp)](https://renderbricks.github.io/Renderbricker/compare/)

**[Compare inter­ac­tively →](https://renderbricks.github.io/Renderbricker/compare/)** – drag the bar
across the picture yourself. The detail below is the square and the boat at twice the size:

![Detail: Cycles (left) and EEVEE (right), the square and the boat at 2x](images/tutorial/T08f_detail_cycles_eevee.webp)

### The quality in detail

The same view at 8K (7680 × 4320) with 512 samples – about five minutes on an RTX 5090 – and four
parts of it at full size. Click a detail for a 4K section around it; the over­view down­loads the
whole 8K render (1.5 MB):

[![The 8K render with the four details (1–4)](images/tutorial/T08c_overview.webp)](https://github.com/Renderbricks/Renderbricker/releases/download/v1.3.0/Italian_Riviera_8K_512_samples.webp)

[![Detail 1: the roof tiles](images/tutorial/T08c_crop1.webp)](https://raw.githubusercontent.com/Renderbricks/Renderbricker/main/docs/images/tutorial/T08c_crop1_4k.webp)

[![Detail 2: the balcony](images/tutorial/T08c_crop2.webp)](https://raw.githubusercontent.com/Renderbricks/Renderbricker/main/docs/images/tutorial/T08c_crop2_4k.webp)

[![Detail 3: the square](images/tutorial/T08c_crop3.webp)](https://raw.githubusercontent.com/Renderbricks/Renderbricker/main/docs/images/tutorial/T08c_crop3_4k.webp)

[![Detail 4: the boat](images/tutorial/T08c_crop4.webp)](https://raw.githubusercontent.com/Renderbricks/Renderbricker/main/docs/images/tutorial/T08c_crop4_4k.webp)

---

## Step 8: Save As and the cache file

**What it is for:** the copies live in `<scene>_rbcache.blend`. A scene saved under another name or
in another folder still links the old cache – here you decide where it belongs.

![Right after Save As: the question about the cache file (1–3)](images/tutorial/T09a_cache_question.webp)

Right after *Save As* under another name or in another folder, Ren­der­bricker asks what to do with the cache file:

1. **Move Cache Here** takes the cache along – the scene it was before then shows its orig­i­nal meshes.
2. **Copy Cache Here** keeps one cache for each file – it needs the disk space twice.
3. **Not now** leaves every­thing as it is. Confirm with **OK**.

![After Not now: the cache of another scene (1) with Move and Copy (2, 3)](images/tutorial/T09_save_as.webp)

After *Not now* the panel keeps saying **Cache of Another Scene** (1) and offers **Move Cache Here** (2) and
**Copy Cache Here** (3) until you decide. *File → Save Copy* asks nothing: the open scene keeps its cache.

**Check:** the panel shows *Cache File:* with the new name, e.g.
`Italian_Riviera_Tutorial_SaveAs_rbcache.blend`.

---

## Step 9: Large scenes

**What it is for:** Convert Head­less does the same as Apply, but outside Blender in a console window – for large scenes. It writes a new scene file with the con­verted parts; the open scene stays as it is. It does not render. Blender stays free
meanwhile.

1. Press **Convert Head­less** and confirm with **Con­tinue**. The scene is saved first. **Close Blender now and open the result when it is done** is ticked in the ques­tion: Blender closes, the ter­mi­nal con­verts, and the result opens by itself. Untick it to keep working in Blender meanwhile.

![The question of Convert Headless](images/tutorial/T10_headless_question.webp)

A ter­mi­nal shows the progress; the result is written next to the scene as a new file:

```
Italian_Riviera_Headless.blend  →  Italian_Riviera_Headless_subdiv_1-3-0.blend
```

The name carries the version of the add-on. The end of the ter­mi­nal for the Italian Riviera, here with version 1.3.0:

```
PROGRESS [##############################] 810/810 meshes  100.0 %  elapsed 1:15  left ~0:00  3036.003
PEAK worker 8: 2.79 GB (scene loaded 0.33 GB, 68 meshes)
MERGE copies of the workers (bake 76 s)
CACHE 1620 copies in …\Italian_Riviera_Headless_subdiv_1-3-0_rbcache.blend (15 s)
MERGE loaded and linked 15 s
MERGE cleaned 0 s
SAVED …\Italian_Riviera_Headless_subdiv_1-3-0.blend (1 s)

Done: "…\Italian_Riviera_Headless_subdiv_1-3-0.blend"
```

**Check:** the ter­mi­nal ends with *Done* and the name of the result. Open that file – it is con­verted
like after Apply, with its own cache file.

---

## Step 10: Edit a part

**What it is for:** chang­ing the geom­e­try of a con­verted part. The smoothed copy is rebuilt on every
Apply, so edits belong on the imported mesh – Ren­der­bricker switches to it for you.

1. Select the part – here the life ring on the boat – and press **Tab**. All its links switch to the
   imported mesh (*Sub­di­vi­sion OFF* for them) and Blender enters **Edit Mode** (1) on it: the
   header names the imported mesh *30340.002* (2), not its copy, and the wire­frame (3) shows its
   orig­i­nal faces.

![Tab on a converted part: Edit Mode on the imported mesh (1–3)](images/tutorial/T12_edit.webp)

2. Edit as usual.
3. Press **Tab** again. The part is con­verted again from your edit and switched back on (1) – only
   this part, in a second or less.

![Back in Object Mode: converted again (1), not in the cache yet (2), the summary (3)](images/tutorial/T12b_converted.webp)

**Check:** the summary reads *Edited: 30340.002: con­verted again* (3). With the cache file the new
copy is still in the scene file – the panel says so below the edge set­tings (2). **Save** the scene: the edited
parts go into the cache by them­selves (the other copies are carried over, nothing is con­verted
again), and the note disappears. **Update Cache** does it at once.

**Why only Tab:** an add-on can take over a key, but not Blender's own *Mode* menu in the header.
From that menu, parts from the cache file refuse Edit Mode (*error chang­ing modes*) – use Tab.

---

## Step 11: Remove

**What it is for:** going back to the plain import – nothing Ren­der­bricker did stays in the scene.

1. Press **Remove** (1).

![After Remove: the plain import again (1, 2)](images/tutorial/T11_removed.webp)

**Check:** the summary (2) names the objects and the copies removed, and the button reads
**Sub­di­vi­sion: -**. The cache file stays on the disk until you delete it.

**Remove** works on the parts of the list (or the selected ones). **Remove All** next to it takes every
con­verted part of the file back to its import – all models, every scene – after a question.

---

## Going further

### The collection list

Apply, Check, ON/OFF and Remove work on the col­lec­tions of the list. A large scene can be con­verted piece by
piece, and other models in the scene are never con­verted by accident.

![Collection, the list, the stud icon, the camera icon and the row Studs (1–5)](images/tutorial/T03b_collection.webp)

1. **Col­lec­tion** works on the col­lec­tions of the list, **Selected** on the objects selected in the view­port or
   the Out­liner instead.
2. The list: an imported model is in it already. **+** beside it adds the col­lec­tion of the selected part – one
   part of the model is enough; with nothing selected, **+** offers the col­lec­tions that hold parts. **−** takes
   the selected entry out, the trash empties the list.
3. The **stud icon** shows how the studs of that col­lec­tion's parts appear: with their logo, plain, or not at
   all. A click steps on – Logo, Plain, Off.
4. The **camera icon** marks a col­lec­tion for the render camera: with the camera on, only the marked
   col­lec­tions are shown and rendered.
5. The row **Studs** sets the selected col­lec­tion directly: *Logo*, *Plain* or *Off*.

Put the parts far from the camera into a col­lec­tion of their own and set it to *Plain* or *Off*: the scene needs
less memory and the view­port gets faster. A stud that would leave a hole stays. All details:
[Ref­er­ence – Studs](REFERENCE.md#studs).

Parts outside the choice stay as imported; Apply con­verts only what is not up to date.

### Physicalbricks materials

Below *Import from Mecabricks*, **Mate­ri­als** switches every Mecabricks mate­rial of the file between the orig­i­nal
Mecabricks mate­ri­als and Phys­i­cal­bricks – phys­i­cally based LEGO mate­ri­als, matched to photos of real parts
(Blender 5.0 or newer). Nothing switches by itself; Apply works in either mode, and a file saved in Phys­i­cal­bricks
opens in Physicalbricks.

![Materials: Mecabricks | Physicalbricks (1) with Dispersion (2), Glass: Volume | Surface (3), Glow in the dark (4), Yellowing (5), SSS Factor (6), SSS (mm) (7) and the distances of the material groups (8)](images/tutorial/TM_materials_physicalbricks.webp)

1. **Mecabricks | Phys­i­cal­bricks** – the button of the current mode is pressed.
2. **Dis­per­sion** – glass splits light into its colours; off renders glass faster (Blender 5.3 or newer).
3. **Glass: Volume | Surface** – the colour of trans­par­ent parts from their thick­ness, as in real glass, or on their surface: faster, but without the darker thick places.
4. **Glow in the dark** and its **Strength** – the after­glow of the phos­pho­res­cent colours.
5. **Yel­low­ing** – how yellow uncoloured plastic has turned with age.
6. **SSS Factor** – how far light travels inside the plastic, for every colour at once (0.67 at the start; 1 is the colour's record).
7. **SSS (mm)** – the same as a dis­tance in mil­lime­tres: type one in, and the SSS Factor follows.
8. Every group of colours with its dis­tance at the current factor – solid, rubber, glitter and speckle, Phos­pho­res­cent White, the neon colours.

The same model with Mecabricks mate­ri­als (left) and Phys­i­cal­bricks (right), whole and in detail:

![Italian Riviera rendered with Mecabricks materials (left) and Physicalbricks (right)](images/tutorial/TM_render_mecabricks_physicalbricks.webp)

![Detail of the square: Mecabricks materials (left) and Physicalbricks (right)](images/tutorial/TM_detail_mecabricks_physicalbricks.webp)

On a large model the switch takes a few seconds. Mean­while a bar stands in place of the two buttons (1) and counts the mate­ri­als, and the options below are greyed out (2). One undo takes the whole switch back.

![The switch to Physicalbricks half-way: the bar in place of the buttons (1), the options greyed out (2)](images/tutorial/TM_switch_bar.webp)

**SSS (mm)** changes how far light travels inside the plastic. At 0 mm the parts look hard and dry, at 2 mm – the start value – the light softens their edges, at 6 mm thin parts and edges glow:

![The yellow house in side light with SSS 0 mm, 2 mm and 6 mm](images/tutorial/TM_sss_mm.webp)

**Glow in the dark** lets the phos­pho­res­cent colours shine with their afterglow. In day­light it is a faint tint; at night a ghost in White Glow lights up its sur­round­ings:

![A ghost in White Glow at night: Glow in the dark off (left) and on (right)](images/tutorial/TM_glow_in_the_dark.webp)

The sub-panel **Print** sets the ink of printed parts. All set­tings: [Ref­er­ence – Mate­ri­als](REFERENCE.md#materials-mecabricks-or-physicalbricks).

### MMUA materials (optional)

MMUA (Meca­MatUp­grader Advanced) is an inde­pen­dent, paid add-on by Brick­sane and LegoCrow. It is not part of Ren­der­bricker and must be installed and enabled; Ren­der­bricker ships nothing of it and only starts it. As long as it is not installed, a link below the buttons leads to [MMUA's shop page](https://crowwobs.gumroad.com/l/mmua).

Press **MMUA** below *Mate­ri­als*. When the bar has fin­ished, set the look in MMUA's own tab. **Mecabricks** brings the model back as it was imported.

![Materials with MMUA pressed (1) and its SSS Depth (2)](images/tutorial/TM_mmua.webp)

The Italian Riviera with Mecabricks mate­ri­als (left) and MMUA (right), both with Phys­i­cal­bricks Colors and the wear set in MMUA's tab, whole and in detail:

![Italian Riviera rendered with Mecabricks materials (left) and MMUA (right)](images/tutorial/TM_render_mecabricks_mmua.webp)

![Detail of the yellow house: Mecabricks materials (left) and MMUA (right)](images/tutorial/TM_render_mecabricks_mmua_close.webp)

### Physicalbricks Colors (optional)

In *Mecabricks* and *MMUA*, **Phys­i­cal­bricks Colors** below the buttons puts the colours mea­sured for Phys­i­cal­bricks into the mate­ri­als: the Mecabricks or MMUA look with the colours of real parts. Off brings back Mecabricks' colours. All details: [Ref­er­ence – Phys­i­cal­bricks Colors](REFERENCE.md#physicalbricks-colors).

Mecabricks mate­ri­als without (left) and with Phys­i­cal­bricks Colors (right) – the yellow of the house changes most:

![Italian Riviera with Mecabricks materials: without (left) and with Physicalbricks Colors (right)](images/tutorial/TM_pb_colors.webp)

![Detail of the yellow house: without (left) and with Physicalbricks Colors (right)](images/tutorial/TM_pb_colors_close.webp)

### Color Shelf

In *Phys­i­cal­bricks*, **Color Shelf** below the mate­rial buttons opens a shelf below the 3D view with every colour
of the Phys­i­cal­bricks library – 246 colours, also those Mecabricks does not have. A click on a tile gives parts a
new colour; nothing has to be con­verted again.

![The Color Shelf: the switch (1), the tiles below the 3D view (2), the yellow house in Medium Azur (3)](images/tutorial/TC_color_shelf.webp)

1. **Color Shelf** opens the shelf, and its sub-panel at the foot of the panel; the ✕ in the sub-panel's header
   closes both.
2. The tiles, in the order of the colour library on the Ren­der­bricks website. Select a part and click a tile, or
   drag a tile onto a part. The same colours are in Blender's Asset Browser, library *Ren­der­bricker Colors*, and can
   be dragged from there too.
3. Here a part of the yellow house was selected and *Medium Azur* clicked with **Apply to: Same Color**: every
   part of that colour took it – the whole house.

![The sub-panel Color Shelf: Apply to (1), Reset Color (2), Show (3), Group (4), Search (5), the shelf following the search (6)](images/tutorial/TC_color_shelf_search.webp)

1. **Apply to** – *Selec­tion* colours only the selected parts, *Same Color* every part of the file with the
   selected part's colour.
2. **Reset Color** gives the parts their own colour back.
3. **Show** – *All*, *In Model* (the colours of the file) or *Recent* (used in this session).
4. **Group** – *All* or one of eleven cat­e­gories, such as *Trans­par­ent* or *Metal­lic*.
5. **Search** finds colours by name or number: "trans" leaves the trans­par­ent colours in the shelf (6).

A right click on a tile offers the same for that colour:

![Right click on a tile: Apply to Same Color (1), Reset Color (2)](images/tutorial/TC_color_shelf_menu.webp)

Each click is one undo step. The colours stay through Apply, the cache file, *Convert Head­less* and *Save Render
Scene*; *Mecabricks* and *MMUA* show the imported colours. Blender 5.0 or newer. All details:
[Ref­er­ence – Color Shelf](REFERENCE.md#color-shelf).

### Lighting: LEDs in the model

The sub-panel **Light­ing** at the foot of the panel puts LEDs into the model, as the makers of light kits do with real
sets: into lamps and lanterns, under ceil­ings, beside things that should be lit. Solid parts need *Phys­i­cal­bricks*
and Cycles to glow (Blender 5.0 or newer), so switch **Mate­ri­als** first.

![The Italian Riviera by day and with twelve LEDs at night, the same camera](images/tutorial/TI_lighting_day_night.webp)

**Light a lamp**

![A lamp to be lit: its transparent part selected (1), Dot and Warm (2), Brightness (3), LED in Selected Parts (4), Place by Click (5), Night (6)](images/tutorial/TI_lighting_select.webp)

1. Select the trans­par­ent part of a lamp or lantern (1). Several parts can be selected at once.
2. Open **Light­ing**. Leave **Dot** and **Warm** (2) and **Bright­ness** (3) at 1.00 – one LED of a real light kit.
3. Press **LED in Selected Parts** (4). The LED sits in the middle of the part.
4. Switch on **Night** (6). The sur­round­ings get dark and the expo­sure rises; by day an LED is hardly seen, as in
   reality.
5. Look at it with **Cycles** in the view­port, or press F12.

![The lantern in the boat: a Dot in a transparent orange part](images/tutorial/TI_lighting_boat.webp)

**Light a room**

1. Choose **Strip** and press **Place by Click** (5 in the picture above).
2. Turn the view until you see the ceiling from below and click on it. The bar lies along the longer free way. Every
   click sets one more.
3. **Esc** or a right click ends it.

**Light a wall or a sign**

1. Choose **Spot** and press **Place by Click**.
2. The first click sets where the light stands, the second what it shines at.

**Change, switch off, remove**

![Seven LEDs at Night in the Cycles viewport: Brightness (1), On (2) and LED Visible (3) of the selected one, Night (4), the number of LEDs (5), Select, Remove and Remove All (6)](images/tutorial/TI_lighting_panel.webp)

- Select an LED, or the part it sits in: colour, **Bright­ness** (1) and **Skin** now show and change this one. **On**
  (2) switches it off and keeps its place; **LED Visible** (3) shows the LED itself to the camera.
- **Remove** takes the selected ones out, **Remove All** in this sub-panel all of them (6); the parts have their normal
  mate­rial again. Every action is one undo step.
- **Night** (4) off brings your world and your expo­sure back.

**Check:** the sub-panel counts the LEDs (5). If it says that one is blocked – a stud or a brick is in front of it –,
**Show** selects it: move it by hand or click beside it.

**Solid parts** can glow too: in a white or yellow part the light shines through the plastic, and **Skin** makes the
glow softer. Black, metal and pearl let no light through; the panel says so.

**Noise at night:** the noise thresh­old of Cycles does not know how bright *Night* shows the picture, so dark areas
can stay grainy. Use a lower thresh­old or more samples for the final picture – the night pic­tures here have 2048 samples.

All details: [Ref­er­ence – Light­ing](REFERENCE.md#lighting).

### Edges: Shader or Bevel

The importer rounds the sharp edges of a part in its mate­rial: with a Bevel node in Cycles and a baked map in EEVEE. That is **Edges: Shader**, the default. With **Edges: Bevel**, Apply gives these edges a real bevel in the smooth copies: the outline of the part is round too, and the edges look the same in Cycles and EEVEE, also on parts without a map. **Seg­ments** sets its facets, 1 to 3, start 2 (3 rounds the outline most). **Radius (mm)** sets the round­ing for both, in mil­lime­tres of the real part: 0.08 to 0.2, start 0.1 – finer than the importer shows by itself (about 0.2). Studs, logos and the cham­fers Mecabricks mod­elled keep their own rounding. Chang­ing the switch makes Apply convert the parts again; a bev­elled copy has about a fifth more faces.

### Rendering on another computer

**Save Render Scene** writes `<scene>_render.blend` next to the scene: every con­verted part at the render level,
parts and mate­ri­als inside the file. It renders without Ren­der­bricker and without the cache file – on a render
farm, for example.

### Levels above 2

![The question for a render level above 2 (1, 2)](images/tutorial/T03c_level_question.webp)

Every level has three to four times the faces of the one below. A level above 2 is asked first:
**Use level 3** (1) sets it, **Cancel** (2) keeps the level you had.

### Low Memory

Apply con­verts larger scenes in several Blenders in the back­ground, as many as the pro­ces­sor and the
free memory allow – the largest parts first, and on a 16 GB com­puter several too. Low Memory sets how
they share the parts. *Off* gives each its share at once – the fastest way.
*On* cuts the parts into small seg­ments, each done by a Blender that ends after­wards and frees its
memory – slower, but safe on com­put­ers with 16 or 32 GB or with very large parts. *Auto* switches it
on only when a single part is so large that oth­er­wise just a few Blenders could run. A part that does
not fit into the free memory at all is skipped and listed by **Check** – except a large plate with many
studs, which is then con­verted stud cell by stud cell.

### Log File

**Log File** writes the results of Apply, Check and Convert Head­less, with the full list of
prob­lems, into `<scene>_Renderbricker.log` next to the scene.

### Linked models

A model linked from another file – a rig, for example – is con­verted like local parts when it has a library
over­ride (*Object → Library Over­ride → Make*): Apply, *Convert Head­less*, the levels, F12 and the cache file work,
and *Remove All* puts the parts back on their linked meshes. The linked file is not changed. Linked parts without
a library over­ride stay as they are; the summary counts them. All details:
[Ref­er­ence – Linked Models](REFERENCE.md#linked-models).

### A converted model in another scene

*File → Append* and *File → Link* bring a con­verted model into another scene, with its mate­ri­als – also into a
Blender without Renderbricker. It counts as fin­ished there: Apply leaves it as it is. A scene con­verted with
Ren­der­bricker 1.7.2 or older needs **Apply** and a save once before, see [Trou­bleshoot­ing](TROUBLESHOOTING.md).

---

## Summary

- The **col­lec­tion list** says which models Ren­der­bricker works on; an imported model is in it by itself.
- The **stud icon** in the list shows a col­lec­tion's studs with their logo, plain or not at all – a back­ground
  without studs needs less memory.
- In *Phys­i­cal­bricks*, the **Color Shelf** gives parts any of 246 colours with a click.
- **Light­ing** puts LEDs into parts or onto the model; **Night** shows them in the dark.
- **Apply** smooths every part once; all bricks of that part share the copy.
- **Sub­di­vi­sion ON/OFF** com­pares with the import, **Check** finds prob­lems before you render.
- **F12** renders at the render level; the **render camera** gives quick pic­tures without touch­ing
  your setup.
- The copies live in the **cache file** next to the scene – after *Save As*, Ren­der­bricker asks whether to move or copy it.
- **Tab** on a con­verted part edits its import; leaving Edit Mode con­verts it again, saving puts it into the cache.
- **Convert Head­less** handles large scenes in the back­ground; **Remove** goes back to the import.

Next: all set­tings in the [Ref­er­ence](REFERENCE.md); the rules and where each comes from in
[RULES.md](RULES.md).

---

## Credits and trademarks

- [Mecabricks](https://www.mecabricks.com) and the Blender add-ons Mecabricks Advanced and
  Mecabricks Lite: devel­oper and creator Nicolas 'Scrubs' Jarraud.
- Example scene: [Italian Riviera](https://www.mecabricks.com/en/models/qxv4E8VdadJ) by Nicolas
  'Scrubs' Jarraud – used with his kind permission. Thank you!
- Ren­der­bricks® is a reg­is­tered word mark in Germany.

Trans­parency note: the author is not a pro­gram­mer but has worked in CGI since 1987. Ren­der­bricker was devel­oped with AI assis­tance – code, tests and doc­u­men­ta­tion – directed, tested and approved by the author, who is respon­si­ble for the content. The train­ing options of the AI ser­vices used are switched off.

LEGO® is a trade­mark of the LEGO Group; all other names and marks men­tioned here belong to their owners, none of whom spon­sors, autho­rizes or endorses this project.

</div>
