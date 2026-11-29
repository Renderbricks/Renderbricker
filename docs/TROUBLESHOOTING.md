<div align="justify">

# Troubleshooting

**"Save the scene first".** Apply on larger scenes, the cache file and *Convert Head­less* work with the
scene file on disk. Save the scene (Ctrl+S) and press the button again.

**"Cache Missing: …" – the objects show their orig­i­nal meshes.** The cache file was moved,
renamed or deleted. Put it back next to the scene under `<scene>_rbcache.blend`: when the scene is
opened, the add-on finds it and links it again (save the scene after­wards). Or press **Apply** to
build a new cache.

**"Cache of Another Scene: …".** You saved the scene under another name or in another folder,
and it still links the cache of the old file. Press **Move Cache Here** (one scene, one cache) or
**Copy Cache Here** (both scene files keep a cache).

**"Stopped: … memory" or "SKIPPED for memory".** Blender ran short of memory. The parts con­verted so
far keep their copies. Close other pro­grams and press **Apply** again, or convert the scene in
por­tions with *Selected*. *Convert Head­less* is an alter­na­tive for very large scenes.

**Convert Head­less: "RETIRE worker short of memory …".** One of the back­ground Blenders ran short of memory and
stopped; its remain­ing parts are con­verted at the end by the main process, the result is complete.
The con­ver­sion only takes longer. Closing other pro­grams – or the scene in Blender – leaves more
memory for the next run.

**"Errors in N meshes – left as imported".** These parts could not be con­verted and keep the
orig­i­nal mesh. Please report them with the part number (the mesh name, e.g. `3001.002`) in the
[issues](https://github.com/Renderbricks/Renderbricker/issues).

**Check lists problems.** Click the arrow next to an entry to select and frame the object. Folds
can come from faces that are already broken in the import; at render size they are usually not
visible – render a close-up before you worry. See [Known issues](KNOWN_ISSUES.md).

**The render shows the view­port level.** Render with **F12 / Ctrl+F12** or the *Render* menu
entries *(Ren­der­bricker Levels)*. If you changed the F12 key in your keymap, use the menu entries.

**The panel stays greyed out after a crash.** A progress state was left behind. Open the scene
again – the panel unlocks when a file is loaded.

**Convert Head­less: no ter­mi­nal opens (Linux).** None of the known ter­mi­nals was found. The panel
names the start script; run it in a ter­mi­nal of your choice: `sh <scene>_subdiv_<version>.sh`.

**The view­port is slow.** Set the view­port level to 1 or 0; the render level stays as it is.

**The scene file is large.** Switch on *Cache file next to the scene* – the copies then live in
the cache file.

</div>
