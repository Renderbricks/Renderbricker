<div align="justify">

# Quick start

The short­est way from a Mecabricks scene to smooth, render-ready parts. Each line is one click or
one deci­sion; the [tuto­rial](TUTORIAL.md) explains every step with pictures. New to the add-on? Press
**Start Guide** at the top of the panel – it leads through the same steps inside Blender.

Ren­der­bricker is an inde­pen­dent add-on, not an offi­cial Mecabricks product, and has no importer of its own: **Import from Mecabricks** starts the Mecabricks add-on by Nicolas 'Scrubs' Jarraud, which must be installed.

| # | In Blender | You see |
|---|---|---|
| 1 | Install Renderbricker from its repository (*Preferences → Get Extensions → Repositories → + → Add Remote Repository*, URL in [Installing and Updating](REFERENCE.md#installing-and-updating)) – or the zip from the [latest release](https://github.com/Renderbricks/Renderbricker/releases/latest) with *Install from Disk*, without updates | Sidebar tab **Renderbricker** (press N) |
| 2 | *In a new file:* **Clear Scene** (removes Blender's start cube, camera and light). Then **Import from Mecabricks** (Mecabricks Lite or Advanced add-on), leave **Real Dimensions: on**, then save the scene (*File → Save As*) | a bar shows the import; the model at the size of the real parts, nothing selected, its collection in the list |
| 3 | *Optional, Blender 5.0 or newer:* **Materials: Physicalbricks** | physically based LEGO materials; **Mecabricks** switches back |
| 4 | Leave **Collection** (the imported model is listed), **A – Mecabricks Normals**, Viewport **1**, Render **2** | – |
| 5 | **Apply** | a progress bar, then the summary with the copies in `<scene>_rbcache.blend`; the button reads *Apply: up to date* |
| 6 | **Subdivision: ON / OFF** to compare with the import | the button shows the state |
| 7 | **Check** | *Check: … meshes, 0 with problems*; a part listed as *not converted* did not fit into memory – press **Apply** again |
| 8 | **Render Camera: ON**, then **Cycles** or **EEVEE** | the viewport shows the model in the Renderbricks sky |
| 9 | **F12** | the render uses the render level |

![In a new file: Clear Scene (1) above Import from Mecabricks – Blender's start scene with its cube, camera and light](images/tutorial/T01b_clear_scene.webp)

Light in the model? Select the trans­par­ent part of a lamp, open **Light­ing** at the foot of the panel, press **LED in
Selected Parts** and switch on **Night** – see [Light­ing](TUTORIAL.md#lighting-leds-in-the-model).

Large scene? Use **Convert Head­less** instead of step 5: the con­ver­sion runs in a ter­mi­nal and
writes `<scene>_subdiv_<version>.blend` next to your scene, which stays unchanged. Its ques­tion has
*Close Blender now and open the result when it is done* ticked: Blender closes, and the result opens
by itself when the con­ver­sion is done.

</div>
