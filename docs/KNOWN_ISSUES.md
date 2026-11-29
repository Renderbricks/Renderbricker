<div align="justify">

# Known issues

## Folds at faces that are broken in the import

A few Mecabricks parts contain faces that are already folded or crossed in the imported mesh. The
sub­di­vided copy follows the import there, and **Check** lists a small number of folded faces. In
18 test scenes this con­cerned two parts (23985 in *Destiny's Bounty*, 93221 in *The LEGO NINJAGO
Movie*); at render size the spots were not visible. The rules never change the imported mesh, so
these faults are kept rather than repaired.

## Blender versions

- **Blender 4.2 cannot open scenes saved in Blender 5.x.** The add-on there­fore needs Blender 4.5
  LTS or newer; 4.5 opens files saved in 5.x.
- **Files saved in Blender 5.3 do not open in Blender 5.2.** Convert with the Blender version you
  work in – with the cache on, both the scene and its cache file are written by that version.

## Variant B and the Mecabricks shading

Variant B (geo­met­ric normals) gives crisper logos but does not keep the custom normals of the
import, so the shading of some sur­faces differs from Mecabricks. Variant A keeps it and is the
default.

## Bevel Maps for EEVEE

- **Some parts get no bevel map.** In a few scenes some parts keep Mecabricks' own map in EEVEE
  after Apply – in *Jestro's Volcano Lair*, for example, 22408, 22395, 22391uv, 24101uv, 24128uv
  and the minifig­ure legs 3817uv3. Cycles rounds their edges as usual; only the EEVEE view lacks the
  clean rounding. To be fixed in the next update.
- **A new Radius does not reach the maps.** With *Edges: Shader* a new Radius takes effect at once
  in Cycles, but bevel maps already baked keep the old round­ing, also after Shift+click on Apply.
  Until the next update: **Remove** the parts and **Apply** again.
- **The size of a map** is the size of the Mecabricks map it replaces, mostly 256 px; it cannot be
  set yet.

## Shading at some joints

A few parts show a shading fault at a joint after Apply – the arm 24101uv of a Nexo Knight, for
example, where it meets the shoulder. Switch that part back to its import with *Selected* and
**Sub­di­vi­sion: ON / OFF** if the spot is visible in the picture. To be fixed in the next update.

## EEVEE: glass and insides

EEVEE refracts only what is already in the picture. Behind a window pane the room is hidden by the pane itself, so EEVEE shows the sky there and the glass looks milky, where Cycles shows the dark room behind it. For the same reason EEVEE lit the insides of arches and rooms brighter than Cycles; since 1.2.7 the EEVEE button lets rays hit back faces (Back­face Hit), and arches and door­ways come out nearly as dark as in Cycles – small insides stay a little lighter. Real trans­parency, thicker panes or a reflec­tion probe did not change the glass in tests; for pic­tures with glass in front, use Cycles.

Trans­par­ent parts look grey in EEVEE: the trans­par­ent water plates around the boat of the Italian Riviera glow turquoise in Cycles, where light passes through them, and look grey in EEVEE, which shows the darker plates beneath without that light – the water looks dull, as if in shadow. The shadows them­selves lie in the same place in both engines. With water or glass in front, render the final picture with Cycles.

</div>
