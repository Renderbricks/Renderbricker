<div align="justify">

# Renderbricker

Smooth, render-ready LEGO® parts from Mecabricks imports – without touch­ing the imported meshes.

Ren­der­bricker is a Blender add-on and a batch pipe­line for scenes built in [Mecabricks](https://www.mecabricks.com) by Nicolas 'Scrubs' Jarraud and imported with his Mecabricks Lite or Advanced add-on. Each part mesh is pro­cessed once: seams are welded in a tem­po­rary copy, edges get creases by a tested rule set, and the sub­di­vided result is baked into a copy that every link of that part uses. The orig­i­nal import stays unchanged, so the con­ver­sion can always be undone.

Ren­der­bricker is an inde­pen­dent add-on, not an offi­cial Mecabricks product, and has no importer of its own: **Import from Mecabricks** starts the Mecabricks add-on by Nicolas 'Scrubs' Jarraud, which must be installed.

## Features

- **Rule-based creases** – sharp where the real part is sharp, round where it is round; the rules are doc­u­mented with the part and finding they come from in [docs/RULES.md](docs/RULES.md).
- **One copy per part** – thou­sands of links share one sub­di­vided mesh; view­port and render level can differ (the render level is switched in for F12 and back after­wards).
- **Cache File Next to the Scene** – the copies can live in `<scene>_rbcache.blend` next to the scene, linked as library over­rides, so the scene file stays small; move or copy the cache with the scene, switch it off to take the copies back into the scene.
- **Several Blender Pro­cesses** – Apply and the head­less con­ver­sion share the parts among several Blenders in the back­ground, the largest part first; how many depends on the pro­ces­sor and the free memory – a 16 GB com­puter runs several too. A part that does not fit into the memory is skipped and listed instead of stop­ping the con­ver­sion, and a large plate with many studs is con­verted stud cell by stud cell first.
- **Checks** – the orig­i­nal is ver­i­fied untouched, folds and seam gaps are mea­sured after every conversion.
- **Render Camera** – a camera, a phys­i­cal sky and render set­tings of their own, switched on and off without touch­ing yours: six views around the model, sun sliders, trans­par­ent back­ground, sample levels, all views in one go.
- **Sky | Studio** – the phys­i­cal sky with its sun, or a white studio (HDRI *White Home Studio*, Poly Haven, CC0) with an even grey behind the model; the studio is turned and bright­ened with two sliders.
- **Cycles | EEVEE** – either engine in the view­port and for ren­der­ing; EEVEE gets a sun lamp that follows the sky and comes close to Cycles.
- **Edges: Shader or Bevel** – the sharp edges of the parts rounded by the importer's mate­rial, or with a real bevel in the smooth copies: a round outline, the same in Cycles and EEVEE, clean in close-ups; one radius for both.
- **Studs** – one click in the col­lec­tion list shows and renders a col­lec­tion's studs with their logo, plain, or not at all. In a large scene the logos are close to half of all faces and the studs many more: a back­ground without them needs less memory.
- **Phys­i­cal­bricks Mate­ri­als** – one button switches every Mecabricks mate­rial of the file to Phys­i­cal­bricks, phys­i­cally based LEGO mate­ri­als (ABS with sub­sur­face scat­ter­ing, glass with absorp­tion in the volume, rubber, pearl, metal, glitter, speckle, opal), and back to the orig­i­nal mate­ri­als exactly as imported; Cycles and EEVEE, Blender 5.0 or newer. With it: **Parts Jitter**, every part moved and turned a little.

  ![Materials: Mecabricks | Physicalbricks (1) with Dispersion (2), Glass: Volume | Surface (3), Glow in the dark (4), Yellowing (5), SSS Factor (6), SSS (mm) (7) and the distances of the material groups (8)](docs/images/tutorial/TM_materials_physicalbricks.webp)

- **Phys­i­cal­bricks Colors** – the mea­sured colours of Phys­i­cal­bricks in the Mecabricks and MMUA mate­ri­als, with one switch; off brings back Mecabricks' own.
- **Color Shelf** – in *Phys­i­cal­bricks*, a shelf below the 3D view with the 246 colours of the Phys­i­cal­bricks library in eleven cat­e­gories: a click or a drag gives a colour to the selected parts or to every part of one colour in the file, also colours Mecabricks does not have; *Reset Color* brings back the part's own.
- **Light­ing** – LEDs as in real light kits: into selected parts or by click onto the model, as a dot, a bar or a small flood light. Trans­par­ent parts show the LED, solid parts glow in the strength their colour needs, and *Night* shows it all in the dark.
- **Linked Models** – a model linked from another file with a library over­ride, a linked rig for example, is con­verted like local parts; the linked file stays unchanged, and *Remove All* puts the parts back on their linked meshes.
- **MMUA** – puts your installed Meca­MatUp­grader Advanced on the whole model and switches back at any time. MMUA (Meca­MatUp­grader Advanced) is an inde­pen­dent, paid add-on by Brick­sane and LegoCrow. It is not part of Ren­der­bricker and must be installed and enabled; Ren­der­bricker ships nothing of it and only starts it.
- **Real Dimen­sions** – a switch under *Import from Mecabricks*, on by default: the Mecabricks models of a file get the size of the real LEGO parts (a 2 x 4 brick 32 mm long instead of 32 m). A model imported later is brought to the same size, so a file never holds two sizes; the render camera and the view follow.
- **Load bar for imports** – while the Mecabricks add-on imports, a bar in place of *Import from Mecabricks* shows how far it is.
- **Clear Scene** – in a new file, one button above *Import from Mecabricks* removes Blender's start cube, camera and light; it never touches a model or your own objects.

## Requirements

- Blender 4.5 LTS or newer (devel­oped with 5.2 LTS and 5.3)
- Windows, Linux or macOS
- Scenes from [www.mecabricks.com](https://www.mecabricks.com), imported with the Mecabricks add-on – [Lite](https://www.mecabricks.com/en/shop/product/2) (free) or [Advanced](https://www.mecabricks.com/en/shop/product/4) (paid), from the [Mecabricks shop](https://www.mecabricks.com/en/shop); Ren­der­bricker has no importer of its own

## Installation

Ren­der­bricker is a Blender exten­sion (Blender 4.5 LTS or newer).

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

The panel: 3D View­port → Sidebar (N) → Renderbricker.

To build the package from the source instead: `python scripts/core/build_addon.py` → `addon/dist/renderbricker-<version>.zip` and the repos­i­tory index `addon/dist/index.json`

## Documentation

- [Quick start](docs/QUICKSTART.md) – the work­flow in nine steps
- [Tuto­rial](docs/TUTORIAL.md) – every step with pic­tures
- [Ref­er­ence](docs/REFERENCE.md) – all set­tings and buttons
- [Trou­bleshoot­ing](docs/TROUBLESHOOTING.md) · [Known issues](docs/KNOWN_ISSUES.md) · [Glos­sary](docs/GLOSSARY.md)
- [Rules](docs/RULES.md) – the rule set with the origin of every rule

## Usage

- **Apply** con­verts the parts in the col­lec­tions of the list (or the selec­tion): select a part of the model and press **+** to list its col­lec­tion – an imported model is listed already, which­ever way it was imported. Choose view­port and render level first; with "Cache File Next to the Scene" the scene is saved auto­mat­i­cally once the cache is written.
- **Sub­di­vi­sion: ON / OFF** switches every link between the sub­di­vided copy and the original.
- **F12 / Ctrl+F12** render with the render level.
- **Convert Head­less** does the same as Apply, but outside Blender in a console window – for large scenes. It writes a new scene file with the con­verted parts; the open scene stays as it is. It does not render. *Close Blender now and open the result when it is done* is ticked in its ques­tion: Blender closes, and the result opens by itself.
- **Save Render Scene** writes `<scene>_render.blend` for com­put­ers without Ren­der­bricker (render farms): all parts at the render level, parts and mate­ri­als inside the file. A scene with a cache file needs the add-on to show its mate­ri­als and to render the render level – the render scene does not.

Batch con­ver­sion of many models (system Python):

```
python scripts/core/convert_models.py [--models NAME ...] [--stale] [--force] [--jobs N]
```

It expects `01_Sources/<model>.zmbx` beside the code, writes `02_Imports/` and `03_Results/<model>_subdiv_A_mecabricks_<version>.blend` and checks every result. Blender is taken from `RENDERBRICKER_BLENDER`, a path in `_CLAUDE_/blender_path.txt` or `blender` on the PATH; `--blender PATH` over­rides all.

## Feedback

- **Ideas and sug­ges­tions:** [Dis­cus­sions → Ideas](https://github.com/Renderbricks/Renderbricker/discussions/categories/ideas) – others can comment and vote.
- **Ques­tions:** [Dis­cus­sions → Q&A](https://github.com/Renderbricks/Renderbricker/discussions/categories/q-a)
- **Your renders:** [Dis­cus­sions → Show and tell](https://github.com/Renderbricks/Renderbricker/discussions/categories/show-and-tell)
- **Bugs:** [Issues](https://github.com/Renderbricks/Renderbricker/issues/new/choose) – with the Ren­der­bricker and Blender version and, if you can, the log file (option *Log File* in the panel).

## Repository layout

```
addon/renderbricker/       Blender add-on: registration and UI modules
addon/renderbricker/rbcore/  the core: crease rules, conversion, copies, cache, workers, render camera
scripts/core/              batch conversion, import, verification
docs/RULES.md              the rule set with the origin of every rule
```

Model files, results and the devel­op­ment journal are kept locally beside the code and are not part of the repository.

## Author

© 2026 Ren­der­bricks® – Prof. Michael Klein.

Trans­parency note: the author is not a pro­gram­mer but has worked in CGI since 1987. Ren­der­bricker was devel­oped with AI assis­tance – code, tests and doc­u­men­ta­tion – directed, tested and approved by the author, who is respon­si­ble for the content. The train­ing options of the AI ser­vices used are switched off.

[renderbricks.virtualrepublic.org](https://renderbricks.virtualrepublic.org/) · [vr.renderbricks.com](http://vr.renderbricks.com/RB0156_Large_Luxury_Yacht/) · [Face­book](https://www.facebook.com/renderbricks) · [Insta­gram](https://www.instagram.com/renderbricks/) · [YouTube](https://www.youtube.com/@renderbricks)

Ren­der­bricks® is a reg­is­tered word mark in Germany.

## Credits

Ren­der­bricker is built on [Mecabricks](https://www.mecabricks.com) and its Blender add-ons Mecabricks
Lite and Mecabricks Advanced – their devel­oper and creator is **Nicolas 'Scrubs' Jarraud**.

The example scene of the [Tuto­rial](docs/TUTORIAL.md) is the
[Italian Riviera](https://www.mecabricks.com/en/models/qxv4E8VdadJ) by Nicolas 'Scrubs' Jarraud,
used with his kind per­mis­sion – thank you for the model.

## License

GPL-3.0-or-later, see [LICENSE](LICENSE).

LEGO® is a trade­mark of the LEGO Group; all other names and marks men­tioned here belong to their owners, none of whom spon­sors, autho­rizes or endorses this project.

</div>
