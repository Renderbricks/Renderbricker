<div align="justify">

# Glossary

**Part mesh / link.** Mecabricks imports every element type once as a mesh (e.g. `3001.002`, a
2×4 brick); each brick in the scene is an object that links this mesh. A scene may link one mesh
hun­dreds of times.

**Subdivision.** Blender's sub­di­vi­sion surface (Catmull-Clark, Open­Sub­div): every face is split
and the surface smoothed. Each level mul­ti­plies the faces by three to four (a tri­an­gle becomes three
faces, a quad four).

**Crease.** A weight on an edge (0–1) that keeps the sub­di­vi­sion from round­ing it. Creases are
what makes a smoothed brick keep its sharp edges. Ren­der­bricker sets them by rules
([RULES.md](RULES.md)).

**Copy (`<mesh> L1`, `<mesh> L2`).** The sub­di­vided result for one level, baked into a mesh of its
own. All links of a part use the same copy; the imported mesh stays in the file, unchanged.

**Cache file (`<scene>_rbcache.blend`).** A second file next to the scene that holds the copies.
The scene links them as *library over­rides*, so its own file stays small.

**Custom normals.** The shading direc­tions Mecabricks stores in the import. Variant A carries them
into the sub­di­vided copy, so the parts shade as Mecabricks made them.

**Stud cells.** A plate with many studs repeats one cell – a stud and the piece of plate around it.
When such a plate does not fit into the free memory as a whole, Ren­der­bricker sub­di­vides each kind
of cell once, with a ring of its neigh­bours, and places the result at every posi­tion; the copy is
the same as from the whole plate.

**Headless.** Blender without a window, started from a ter­mi­nal – used by *Convert Head­less* and
by the back­ground Blenders that convert larger scenes.

**Ren­der­bricks Sky / Ren­der­bricks Sun.** The world of the render camera: Blender's phys­i­cal sky (Sky Texture) with a sun at a height and direc­tion set by the sun sliders. Cycles is lit by the sky and its sun disc; EEVEE takes that sun only very weakly, so with EEVEE a sun lamp *Ren­der­bricks Sun* follows the sky, with the strength and colour the sun has in Cycles.

**Import scale 0.001.** Mecabricks parts at their real size in Blender's metric units (a 2×4 brick 3.2 cm long). The Mecabricks importers bring a model in at scale 1, a thou­sand times larger – one mil­lime­tre is one unit. Ren­der­bricker's switch *Real Dimen­sions* (on by default) brings every Mecabricks model of a file to the real size, also the ones imported later.

</div>
