"""Renderbricker core: the crease rules and the conversion of Mecabricks imports, split by task.

    config    command line options and shared settings (levels, shading, method)
    workscene the temporary work object in a scene of its own
    meshparts a mesh as arrays: its topology, its islands, a mesh of some of its faces and meshes put together
    reparam   textures at their import place: the points of a copy slide back (W14c)
    checks    checks of a result (broken import faces, folded sub-faces)
    creases   the crease rules (islands, corners, logos, T fans, seams)       - docs/RULES.md
    shading   geometric shading (variant B)
    maps      bevel maps for EEVEE: baked from the smooth copies, switched in the importer's material (UPDATES #40)
    edgesupport  support edges: the points a rounding in the normals needs, and the net below (UPDATES #43)
    edgeshape the real bevel: points inside the band of a chosen edge moved onto its profile (UPDATES #50)
    cagegeom  the welded cage as arrays: flat faces, held / surface / chain points (rules 3.16, UPDATES #67)
    outlines  W21: the round outline of a flat face closed, the copy's points on it stay (rules 3.16, UPDATES #67)
    contacts  W24: pieces of a part that touch in the import touch in the copy - their slits closed (rules 3.16)
    shrink    shrink compensation: round surfaces keep their size through the subdivision (UPDATES #51)
    bevel     edges: shader or bevel - rounded edges in the copies themselves, the material's rounding off (UPDATES #43)
    copies    the subdivided copies of a part and the links that use them
    cutting   faces taken out of many finished copies at once (the version without logos, UPDATES #86)
    logos     stud logos per collection: which faces are a logo, the copy without them, the objects' state (UPDATES #84)
    studs     the importer's studs by shape and which can go (state Off, run 327)
    welding   the conversion of one part: weld, creases, repair, bake (process), further levels
    batches   large meshes in batches of islands
    memory    memory estimates and the number of Blender processes
    cache     the cache file next to the scene
    linked    linked originals (library overrides): a local stand-in per linked mesh, and the way back
    renderfile  the render scene: a second file, complete without the add-on and the cache
    workers   several Blender processes (shares, segments, merge)
    camera    the render camera
    engine    Cycles or EEVEE with the Renderbricks sky (EEVEE: sun lamp linked to the sky)
    studio    Render Camera: Studio - the world Renderbricks Studio (HDRI White Home Studio, UPDATES #79)
    scale     Real Dimensions: the size of the file's Mecabricks models, set_size
    headless  the run without a window (run.py)
    colors    which slot of a part keeps which Color Shelf colour (UPDATES #82)
    leds      Lighting: the LED lamps, their data and rules (UPDATES #95)
    night     Lighting: Night - a dark world and more exposure, everything back by day

The modules of the conversion import only modules listed before them in this chain (config - workscene - meshparts -
checks - reparam - creases - shading - maps - edgesupport - edgeshape - bevel - cagegeom - outlines - contacts - shrink
- copies - cutting - linked - studs - logos - welding) and helpers outside it (solve, cover, facets, part_rules), with
three calls back that are imported inside the function that needs them: studs asks logos for the letters, linked asks
logos for the import without logos, logos asks batches, cache, memory and welding when a copy with logos must come
back. The order of MODULES below decides which module a name of rbcore belongs to: the first that binds it.

The package reads and writes like one module: rbcore.NAME finds NAME in the module that holds it, and
rbcore.NAME = value sets it there (the add-on sets the levels and the shading before a run).
Without a window: blender -b scene.blend --python rbcore/run.py -- result.blend [options]
"""
import importlib, sys, types as _types

from . import config, workscene, meshparts, reparam, checks, creases, shading, maps, edgesupport, edgeshape, bevel, cagegeom, outlines, contacts, shrink, copies, cutting, logos, studs, welding, batches, memory, cache, linked, workers, camera, engine, studio, scale, renderfile, headless, colors, leds, night

MODULES = (config, workscene, meshparts, reparam, checks, creases, shading, maps, edgesupport, edgeshape, bevel, cagegeom, outlines, contacts, shrink, copies, cutting, logos, studs, welding, batches, memory, cache, linked, workers, camera, engine, studio, scale, renderfile, headless, colors, leds, night,)

def _owners(modules):
    """name -> module that defines it: everything a module binds itself (functions and classes defined
    there, its constants); names it imported (bpy, other modules, their functions) are left out."""
    out = {}
    for m in modules:
        short = m.__name__.rsplit(".", 1)[1]
        for name, value in vars(m).items():
            if name.startswith("__") or isinstance(value, _types.ModuleType):
                continue
            home = getattr(value, "__module__", None)
            if callable(value) and home is not None and home != m.__name__:
                continue
            out.setdefault(name, short)
    return out


OWNER = _owners(MODULES)


class _Package(_types.ModuleType):
    """Reads and writes of a name go to the module that holds it."""

    def __getattr__(self, name):
        m = OWNER.get(name)
        if m is None:
            raise AttributeError(f"rbcore has no {name!r}")
        return getattr(sys.modules[__name__ + "." + m], name)

    def __setattr__(self, name, value):
        m = OWNER.get(name) if name != "OWNER" else None
        if m is not None and m != name:
            setattr(sys.modules[__name__ + "." + m], name, value)
        else:
            super().__setattr__(name, value)

    def __dir__(self):
        return sorted(set(super().__dir__()) | set(OWNER))


sys.modules[__name__].__class__ = _Package


def reload_all():
    """Reload Scripts / re-enabling the add-on: every module fresh, in the same module objects."""
    for m in MODULES:
        importlib.reload(m)
    OWNER.clear()
    OWNER.update(_owners(MODULES))
