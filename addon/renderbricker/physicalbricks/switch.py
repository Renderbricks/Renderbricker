# SPDX-License-Identifier: GPL-3.0-or-later
"""Switching every Mecabricks material of the file between Mecabricks and Physical,
after imports and when a file is opened.

Part of Physicalbricks (see __init__.py)."""

import bpy

from . import glass, host, own_nodes
from .constants import (
    AVAILABLE,
    BOUNCES,
    BOUNCES_BEFORE,
    CLAMP_BEFORE,
    FILTER_BEFORE,
    MB_NAME,
    NET,
    OWN_LINKS,
)
from .groups import groups_outdated, load_groups, rename_old_prefix, wire_dispersion
from .layout import NOTE, current
from .names import duplicates, merge_duplicates, name_physical, restore_name
from .network import build_network, remove_network, revert_v1
from .readers import mb_name, read
from .scene import apply_cycles_bounces, forget_eevee_raytracing, set_subsurface_method
from .surface import (
    apply_surface,
    built_with_surface,
    set_built_with_surface,
    surface_active,
    yellowing_default,
    yellowing_viewport,
)


def understood(material):
    """A Mecabricks material one of the readers knows (readers.read; the trees of Renderbricks Dev, and with plan
    part 3 those of Nicolas' Advanced and Lite)."""
    if material.node_tree is None or not mb_name(material).startswith('mb:'):
        return False
    return read(material) is not None



def switchable(material):
    """A Mecabricks material the switch takes: mb_name starts with 'mb:', is not 'mb:nodes', does not start with
    'mb:dust', the material has a tree and is the file's own (a linked one is switched in its own file)."""
    name = mb_name(material)
    return (material.library is None and name.startswith('mb:') and name != 'mb:nodes' and not name.startswith('mb:dust')
            and material.node_tree is not None)


def has_import():
    """The file holds a Mecabricks import the library understands (any understood material)."""
    return any(understood(m) for m in bpy.data.materials)


def _holds_network(material):
    return (mb_name(material).startswith('mb:') and material.node_tree is not None
            and any(n.get(NET) for n in material.node_tree.nodes))


def current_mode():
    """'PHYSICAL' when a material whose mb_name is mb:... holds a node marked NET, else 'MECABRICKS': the file
    decides, not a setting. Stops at the first hit and calls no reader; in mode Mecabricks it looks at every node of
    every such material - for the work on load and for tests, not for a panel's draw()."""
    return 'PHYSICAL' if any(_holds_network(m) for m in bpy.data.materials) else 'MECABRICKS'


def layouts_current():
    """Every own material that holds a network carries the current layout and was built by this library
    (layout.current)."""
    return all(current(m.node_tree) for m in bpy.data.materials if m.library is None and _holds_network(m))


def switch_to(mode):
    """The call a button makes (through registry.switch): mode 'PHYSICAL' or 'MECABRICKS' for the file. Sets
    material_system of the context scene's settings object when it has one - its update switches, and Blender runs
    the update also when the value stays the same (bpy_rna.cc pyrna_py_to_prop: RNA_property_update after every set)
    - else set_material_system(mode). After a switch to Physical the slider Yellowing goes to the record default
    once per scene, Nicolas' names read too (surface.yellowing_default nicolas=True: a model switched through this
    button looks as after Dev's import; maintainer 10.11.2026, question 8) - here, not in set_material_system, so
    Dev's own path stays as it is. A scene whose Yellowing holds a value of its own keeps it (YELLOWING_SET).
    Returns (materials that hold a network afterwards, scene['rb_phys_skipped']).
    Part of the frozen cross-copy contract (registry.py): another copy may call it."""
    if not AVAILABLE:
        return 0, 0
    scene = bpy.context.scene
    settings = host.settings_of(scene)
    if settings is not None and hasattr(settings, 'material_system'):
        settings.material_system = mode
    else:
        set_material_system(mode)
    if mode == 'PHYSICAL':
        yellowing_default(scene, nicolas=True)
    return sum(1 for m in bpy.data.materials if _holds_network(m)), scene.get('rb_phys_skipped', 0)


@bpy.app.handlers.persistent
def upgrade_on_load(_dummy=None):
    """A file saved in mode Physical with older physical groups (e.g. 2.1.17.44, v8) gets the current network when it
    opens: otherwise classes added since kept the Mecabricks base output, with its wear,
    until the user switched modes by hand. And the leftovers of the Eevee raytracing switch go (2.1.17.46-.64).
    A network of an older layout (part 4: no LAYOUT on its outer frame; part 4b: layout 2, with its taps and trace
    reroutes) is rebuilt the same way, once: layout 3, the order of part 4c, with its labels, widths and hidden
    inputs, is written only when a network is built. So is a network another library state built
    (constants.BUILT): its colour values may be older. A file whose networks are all of today opens as it is
    (reopening one built every material again until REVISION 9: 95 s with 3298 parts); only what came into it without a
    network gets one (reconcile), and the glass its dispersion when an older Blender saved the file.
    First the old prefix mb_phys_* of groups and keys becomes rb_phys_* - in every mode: a file in mode Mecabricks
    keeps on its nodes what the way back to Physical needs (SAVED). Below Blender 5.0 nothing switches: the 5.x
    groups of physical.blend do not load there (constants.AVAILABLE)."""
    rename_old_prefix()
    forget_eevee_raytracing()
    if not AVAILABLE:
        return
    if not any(getattr(host.settings_of(s), 'material_system', '') == 'PHYSICAL' for s in bpy.data.scenes):
        return
    if not has_import():
        return
    if layouts_current() and not groups_outdated():
        wire_dispersion()
        if reconcilable():
            reconcile()
        return
    set_material_system('PHYSICAL')
    move_fixed_glow()
    for scene in bpy.data.scenes:                  # a file from before the slider Yellowing (group version 38)
        yellowing_default(scene)

def move_fixed_glow():
    """Files until 2.1.17.67: a fluorescent colour carried an Emission of fixed strength in its volume
    ('Physical Glow'), which shone without light. The networks of mb: materials are rebuilt when such a file opens;
    in any other material that still holds one (a copy under another name), its colour and strength move into the
    class group's glow inputs and the emission goes - the fluorescence follows the light there too. A material
    whose volume comes from a group without those inputs (an own copy of an old class group) is left as it is."""
    for material in bpy.data.materials:
        tree = material.node_tree
        if tree is None:
            continue
        adds = [n for n in tree.nodes if n.bl_idname == 'ShaderNodeAddShader' and n.label == 'Physical Volume + Glow']
        for add in adds:
            sources = [link.from_socket for socket in add.inputs for link in socket.links]
            emit = next((s.node for s in sources if s.node.bl_idname == 'ShaderNodeEmission'), None)
            volume = next((s for s in sources if s.node.type == 'GROUP' and 'Glow Strength' in s.node.inputs), None)
            if emit is None or volume is None:
                continue
            volume.node.inputs['Glow Color'].default_value = emit.inputs['Color'].default_value
            volume.node.inputs['Glow Strength'].default_value = emit.inputs['Strength'].default_value
            for target in [link.to_socket for link in add.outputs[0].links]:
                tree.links.new(volume, target)
            tree.nodes.remove(add)
            tree.nodes.remove(emit)

def set_material_system(mode, surface=None, settings=None):
    """mode 'PHYSICAL' or 'MECABRICKS' for every Mecabricks material of the file; returns (built, skipped).
    Physical always rebuilds the networks: recoloured copies and second imports get fresh values.
    surface: build the networks with the surface node (None: as the settings say); settings: the scene's settings
    (host.settings_of) whose surface values go into the groups (None: the context scene's).
    Drains set_material_system_steps: the same work in one call."""
    steps = set_material_system_steps(mode, surface, settings)
    while True:
        try:
            next(steps)
        except StopIteration as stop:
            return stop.value


# while switch_to_steps writes the settings' material_system, from_update hands it the generator instead of switching
_capture = None


def from_update(mode, surface=None, settings=None):
    """What the settings' update of material_system calls: the switch in one call - or, while switch_to_steps sets the
    value, only the generator for it (nothing runs). Not part of the frozen contract."""
    if _capture is not None:
        _capture.append(set_material_system_steps(mode, surface, settings))
        return None
    return set_material_system(mode, surface, settings)


def switch_to_steps(mode):
    """switch_to(mode) in steps: a generator that yields (done, total) - (0, total) once the groups are loaded, then
    one per material - and returns what switch_to returns. None when the library is not available, or when the
    scene's settings object belongs to another add-on (its own update would switch in one call). Closing it midway
    leaves every material whole: with its network or without. Not part of the frozen contract: a caller probes for it
    (registry.switch_steps)."""
    global _capture
    if not AVAILABLE:
        return None
    scene = bpy.context.scene
    settings = host.settings_of(scene)
    if settings is not None and hasattr(settings, 'material_system') and settings != getattr(scene, 'rb_phys', None):
        return None
    _capture = []
    try:
        if settings is not None and hasattr(settings, 'material_system'):
            settings.material_system = mode
        captured = _capture
    finally:
        _capture = None
    steps = captured[0] if captured else set_material_system_steps(mode)
    return _switch_to_rest(steps, mode)


def _switch_to_rest(steps, mode):
    yield from steps
    scene = bpy.context.scene
    if mode == 'PHYSICAL':
        yellowing_default(scene, nicolas=True)
    return sum(1 for m in bpy.data.materials if _holds_network(m)), scene.get('rb_phys_skipped', 0)


def _own_back(material, records):
    """The user's own nodes at the network again (own_nodes.put) - and the glass's Volume | Surface once more, which
    depends on whether its Volume runs through them."""
    own_nodes.put(material, records)
    if own_nodes.volume_chain(material.node_tree) is not None:
        glass.apply(material.node_tree, glass.mode())


def _switch_one(material, physical, with_surface, own=None):
    """One material to Physical or back: 'built' (network built and PB-named), 'skipped' (Physical, no network - it
    keeps or gets back its Mecabricks name) or None (the way back: the network removed, the Mecabricks name back).
    A material whose switch raises is cleaned back to its Mecabricks nodes and name and counts as skipped.
    The user's own nodes at the network are connected again either way (own_nodes.py). own: a list that gets the
    material when it has some."""
    records = []
    try:
        records = own_nodes.capture(material)
        if records and own is not None:
            own.append(material)
        revert_v1(material.node_tree)
        remove_network(material)
        # the hosts' own nodes go in before the layout, which places them in their steps too (layout.py), then the
        # user's
        after = [*host.AFTER_NETWORK, lambda built: _own_back(built, records)]
        if physical and build_network(material, with_surface=with_surface, after=after):
            name_physical(material)
            return 'built'
        own_nodes.put(material, records)
        restore_name(material)                     # a material without a network is a Mecabricks material again
        return 'skipped' if physical else None
    except Exception as exc:  # noqa: BLE001 one material must not leave the file half switched (26.11.2026)
        print(f"Physicalbricks: {material.name} not switched - {type(exc).__name__}: {exc}")
        try:
            remove_network(material)               # back to its Mecabricks nodes
            own_nodes.put(material, records)
            restore_name(material)
        except Exception as exc2:  # noqa: BLE001 reported, the other materials go on
            print(f"Physicalbricks: {material.name} could not be cleaned - {type(exc2).__name__}: {exc2}")
        return 'skipped' if physical else None


def _report_own(materials, physical):
    """The console lines on the materials with own nodes (own_nodes.report)."""
    resting = [m.name for m in materials if m.get(OWN_LINKS)]
    half = [m.name for m in materials if physical and own_nodes.cycles_only(m)]
    own_nodes.report([m.name for m in materials if m.name not in resting], resting, physical, half)


def set_material_system_steps(mode, surface=None, settings=None):
    """set_material_system as a generator: yields (0, total) once the groups are loaded, then (done, total) after each
    material; returns (built, skipped). Without an import, or when the groups cannot be loaded, it returns (0, 0)
    without a yield."""
    physical = mode == 'PHYSICAL'
    if not has_import():
        # no import yet: nothing to switch. Loading physical.blend now would bring its own mb_base_* first and the
        # import's node library would arrive as .001 copies; finish_import applies the mode after the import
        return 0, 0
    if physical and not load_groups():
        return 0, 0
    if physical:                                       # the panel's subsurface choice (freshly appended groups: Burley)
        if settings is None:                           # a caller's settings are used (until 26.11.2026 overwritten)
            settings = host.settings_of(bpy.context.scene)
        set_subsurface_method(getattr(settings, 'physical_subsurface', 'BURLEY'))
    # the networks carry the surface node while a layer slider is above 0; the file remembers how they were built
    with_surface = physical and (surface_active(settings) if surface is None else bool(surface))
    set_built_with_surface(with_surface)
    built = skipped = 0
    surfaced = False
    for function in list(host.BEFORE_SWITCH):         # a host's own work before (host.py)
        function(mode)
    # an importer's duplicates of PB materials first, in both directions: the way back never meets a holder of the
    # name it restores (names.py)
    merge_duplicates()
    # the materials of the start, taken before the loop: a host hook that adds a material changes no iteration
    materials = [m for m in bpy.data.materials if switchable(m)]
    linked = sum(1 for m in bpy.data.materials if m.library is not None and mb_name(m).startswith('mb:')
                 and _holds_network(m) != physical and understood(m))
    if linked:
        print(f"Physicalbricks: {linked} linked material{'s stay as they are' if linked > 1 else ' stays as it is'} - "
              "switched in the file of the model")
    total = len(materials)
    own = []
    yield 0, total
    for done, material in enumerate(materials, 1):
        state = _switch_one(material, physical, with_surface, own)
        if state == 'built':
            built += 1
            surfaced = surfaced or (with_surface and any(n.label == 'Physical Surface'
                                                         for n in material.node_tree.nodes))
        elif state == 'skipped':
            skipped += 1
        yield done, total
    _report_own(own, physical)
    # the step frames' notes are texts with a fake user (text.cc:289-292): those no frame uses any more go
    for text in [t for t in bpy.data.texts if t.name.startswith(NOTE) and t.users == int(t.use_fake_user)]:
        bpy.data.texts.remove(text)
    if with_surface and built and not surfaced:
        # the host built no surface (Dev's layer file missing - a packaging error, final review of plan 2): the file
        # must not remember the networks as built with it, or the next slider move would not rebuild them
        set_built_with_surface(False)
        print("Physicalbricks: the surface layers could not be loaded - the networks are built without them")
    if physical:                                       # freshly loaded groups stand at 0: the panel's values go in
        apply_surface(settings)
        yellowing_viewport()                           # the Solid view colour at the slider's value (group v38)
    bpy.context.scene['rb_phys_skipped'] = skipped
    apply_cycles_bounces(physical)
    for function in list(host.AFTER_SWITCH):          # a host's own work after (host.py)
        function(mode)
    return built, skipped


def rebuild_steps(materials):
    """In a file in Physical: each of `materials` built again (_switch_one with the file's surface state), then the
    panel's values and the Solid view colour once - for a host whose COLOUR_IDS changed what they read. A generator of
    (done, total); returns (built, skipped). Mode Mecabricks or no groups: (0, 0) without a yield. No BEFORE_SWITCH /
    AFTER_SWITCH: the mode stays."""
    if current_mode() != 'PHYSICAL' or not load_groups():
        return 0, 0
    materials = [m for m in materials if m is not None]
    with_surface = built_with_surface()
    built = skipped = 0
    own = []
    yield 0, len(materials)
    for done, material in enumerate(materials, 1):
        state = _switch_one(material, True, with_surface, own)
        built += state == 'built'
        skipped += state == 'skipped'
        yield done, len(materials)
    _report_own(own, True)
    apply_surface(host.settings_of(bpy.context.scene))
    yellowing_viewport()
    return built, skipped


def rebuild(materials):
    """rebuild_steps drained: (built, skipped)."""
    steps = rebuild_steps(materials)
    while True:
        try:
            next(steps)
        except StopIteration as stop:
            return stop.value

def _new_material(material):
    """Switchable, without a network and without a stored name: a material an import brought."""
    return (switchable(material) and not material.get(MB_NAME)
            and not any(n.get(NET) for n in material.node_tree.nodes))


def reconcilable(names=None):
    """In mode Physical: the names among the candidates (None: every material) that a reconciliation would touch -
    duplicates of PB materials and new Mecabricks materials. [] in mode Mecabricks or below Blender 5.0."""
    if not AVAILABLE or current_mode() != 'PHYSICAL':
        return []
    twins = {m.name for m, _target in duplicates(names)}
    pool = bpy.data.materials if names is None else [bpy.data.materials.get(n) for n in names]
    return [m.name for m in pool if m is not None and (m.name in twins or _new_material(m))]


def reconcile_steps(names=None):
    """A model imported into a file in Physical brought in line, as a generator of (done, total) -> (built, skipped,
    merged): duplicates merged, networks of an older library named, then only the new materials among `names` (None:
    every material) switched and named. Mode Mecabricks, no groups or below 5.0: (0, 0, 0) without a yield. The
    Cycles settings are not touched - the file is in Physical already."""
    if not AVAILABLE or current_mode() != 'PHYSICAL' or not load_groups():
        return 0, 0, 0
    merged = merge_duplicates(names)
    for material in list(bpy.data.materials):          # an older library's file: named, nothing rebuilt; a list:
                                                       # a rename re-sorts bpy.data.materials (lib_id.cc:1888)
        if (not material.get(MB_NAME) and switchable(material)
                and any(n.get(NET) for n in material.node_tree.nodes)):
            name_physical(material)
    pool = bpy.data.materials if names is None else [bpy.data.materials.get(n) for n in names]
    new = [m for m in pool if m is not None and _new_material(m)]
    with_surface = built_with_surface()
    built = skipped = 0
    own = []
    yield 0, len(new)
    for done, material in enumerate(new, 1):
        state = _switch_one(material, True, with_surface, own)
        built += state == 'built'
        skipped += state == 'skipped'
        yield done, len(new)
    _report_own(own, True)
    if built:
        apply_surface(host.settings_of(bpy.context.scene))
        yellowing_viewport()
    scene = bpy.context.scene
    scene['rb_phys_skipped'] = scene.get('rb_phys_skipped', 0) + skipped
    return built, skipped, merged


def reconcile(names=None):
    """reconcile_steps drained -> (built, skipped, merged)."""
    gen = reconcile_steps(names)
    while True:
        try:
            next(gen)
        except StopIteration as stop:
            return stop.value if stop.value is not None else (0, 0, 0)


def _older_models(scene, state):
    """Whether the scene already holds a model of an earlier import (a mesh outside this import's collection with an
    mb: material) - an older file, in Mecabricks mode unless someone switched it. The import's objects are taken
    once from its collection: Object.users_collection tests every collection of the file per object
    (_bpy_types.py:279-295), quadratic in the parts (speed profile run 261115: 0.21 s on 2710 parts)."""
    new = state.get('collection')
    ours = set(new.objects) if new is not None else set()
    for obj in scene.objects:
        if obj.type != 'MESH' or obj in ours:
            continue
        if any(s.material and mb_name(s.material).startswith('mb:') for s in obj.material_slots):
            return True
    return False


def after_import(scene, state):
    """Hook (hooks.AFTER_IMPORT): the new materials physical when the file is in that mode; returns the seconds.

    Physicalbricks is the default of an import (user 31.10.2026: „Physicalbricks muss absofort Standard für den Import
    sein.“): a scene where no material system was ever chosen (no mb_switch_to) and without an older model switches
    to Physical here, through the panel's switch (it converts the file and remembers the choice). A chosen Mecabricks
    stays, and so does an older file that holds Mecabricks models. The subsurface stays Burley unless the import's
    Studs for Random Walk asks for it (knob_cut.choose_subsurface).

    An import leaves the scene's Cycles bounces as they are: the importer's render settings step comes after this hook
    and sets them for a scene it sets up (camera and sky); a scene of the user's own (own camera or world, Camera and
    Sky off) keeps its settings untouched (run52 render settings). Switching in the panel raises them as before."""
    import time
    if not AVAILABLE:
        return None
    start = time.perf_counter()
    cycles = getattr(scene, 'cycles', None)
    bounces = [getattr(cycles, name) for name in BOUNCES] if cycles is not None else None
    clamp = (cycles.sample_clamp_indirect, cycles.blur_glossy) if cycles is not None else None
    had_before = BOUNCES_BEFORE in scene
    had_clamp = CLAMP_BEFORE in scene
    had_filter = FILTER_BEFORE in scene
    settings = host.settings_of(scene)
    if settings.material_system != 'PHYSICAL':
        if 'mb_switch_to' in scene or _older_models(scene, state):
            return None
        settings.material_system = 'PHYSICAL'                   # the update switches every mb: material of the file
    else:
        set_material_system('PHYSICAL')
    if bounces is not None:                                    # the import changes no render setting of its own
        for name, value in zip(BOUNCES, bounces, strict=True):
            setattr(cycles, name, value)
        if not had_before:
            scene.pop(BOUNCES_BEFORE, None)
    if clamp is not None:                                      # Clamp Indirect and Filter Glossy alike
        cycles.sample_clamp_indirect, cycles.blur_glossy = clamp
        if not had_clamp:
            scene.pop(CLAMP_BEFORE, None)
        if not had_filter:
            scene.pop(FILTER_BEFORE, None)
    return time.perf_counter() - start
