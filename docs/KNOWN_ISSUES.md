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

## Shading at joints and seam lines

The shading faults at joints and along sharp seam lines that some parts showed after Apply – the
arm 24101uv of a Nexo Knight, the minifig­ure torso 3814 and others – are fixed. If you still see a
shading fault at a joint or along a seam, please report it in the
[issues](https://github.com/Renderbricks/Renderbricker/issues) with the part number (the start of
the mesh name, e.g. `3814`) and a screen­shot of the spot. Until it is fixed, switch that part back
to its import with *Selected* and **Sub­di­vi­sion: ON / OFF** if the spot is visible in the picture.

## EEVEE: hard edges on some parts

In EEVEE the round edges of a part come from a normal map that the Mecabricks add-on brings with
the part. Parts of Mecabricks' older format have none – many minifig­ure parts, the printed *uv*
parts, some Technic and special parts – so their edges look hard in EEVEE, after Apply too. Cycles
rounds every edge and is not affected. A fix is being worked on; for a close-up of such parts,
render with Cycles.

## EEVEE: glass and insides

EEVEE refracts only what is already in the picture. Behind a window pane the room is hidden by the pane itself, so EEVEE shows the sky there and the glass looks milky, where Cycles shows the dark room behind it. For the same reason EEVEE lit the insides of arches and rooms brighter than Cycles; since 1.2.7 the EEVEE button lets rays hit back faces (Back­face Hit), and arches and door­ways come out nearly as dark as in Cycles – small insides stay a little lighter. Real trans­parency, thicker panes or a reflec­tion probe did not change the glass in tests; for pic­tures with glass in front, use Cycles.

Trans­par­ent parts look grey in EEVEE: the trans­par­ent water plates around the boat of the Italian Riviera glow turquoise in Cycles, where light passes through them, and look grey in EEVEE, which shows the darker plates beneath without that light – the water looks dull, as if in shadow. The shadows them­selves lie in the same place in both engines. With water or glass in front, render the final picture with Cycles.

</div>
