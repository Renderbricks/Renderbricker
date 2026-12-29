# SPDX-License-Identifier: GPL-3.0-or-later
"""Glass Volume | Surface: how transparent parts get their colour in Cycles (the maintainer 27.11.2026: „Einen Schalter
für Volumen möglich?“ - „Bauen wir von Dir empfohlen.“).

Volume (the default) is the glass as measured: the colour comes from the absorption in the part's volume, thick places
darker. Surface renders without that volume and tints the glass's transmission on its surface instead - faster, the
thickness no longer counts. Every single-colour glass network of a class in SURFACE_CLASSES carries both, always wired
(network.build_network): 'Wall Tint #<i>' (Gamma, marked WALL_TINT) raises the 4 mm transmittance to wall_exponent(),
'Glass Tint #<i>' (Mix, MULTIPLY, marked GLASS_TINT) multiplies the record's Surface Tint by it into the class group's
Surface Tint. The mode is the Mix's Factor (0 Volume, 1 Surface) and the class node's Volume link to the Cycles output
(the node marked GLASS_VOLUME names that output). The tint formula is switched in one place: GLASS_SURFACE_WALLS
(constants.py), read by wall_exponent() alone.

    wall_exponent()   EEVEE_WALL_MM / 4 x GLASS_SURFACE_WALLS; the environment variable RB_PHYS_GLASS_WALLS replaces
                      the walls (sheets of the R&D only, as groups.NO_DISPERSION)
    follows(kind)     whether glass of this class follows the switch (SURFACE_CLASSES; milky never)
    mode()            the settings group's glass_mode, 'VOLUME' where the settings lack it
    apply(tree, mode) one node tree in that mode; False for a tree without a Glass Tint; never raises for a missing
                      output or node
    set_mode(mode)    apply() on every local material; the number of trees set
    mode_of_file()    'SURFACE' / 'VOLUME' from the file's first Glass Tint, None without one

Part of Physicalbricks (see __init__.py)."""
import os

import bpy

from . import host, own_nodes
from .constants import (
    EEVEE_WALL_MM,
    GLASS_SURFACE_WALLS,
    GLASS_TINT,
    GLASS_VOLUME,
    SURFACE_CLASSES,
    WALL_TINT,
)

WALLS_ENV = 'RB_PHYS_GLASS_WALLS'


def wall_exponent():
    """The exponent of the 4 mm transmittance for the surface tint: T_wall = T_4mm ** (EEVEE_WALL_MM / 4) per wall,
    GLASS_SURFACE_WALLS walls (RB_PHYS_GLASS_WALLS in the environment replaces them, for the R&D's sheets)."""
    walls = GLASS_SURFACE_WALLS
    value = os.environ.get(WALLS_ENV)
    if value:
        try:
            walls = float(value)
        except ValueError:
            pass
    return EEVEE_WALL_MM / 4.0 * walls


def follows(kind):
    """Glass of render kind `kind` follows the switch (SURFACE_CLASSES)."""
    return kind in SURFACE_CLASSES


def mode():
    """The context scene's glass_mode (host.settings_of); 'VOLUME' where the settings lack it."""
    settings = host.settings_of(bpy.context.scene)
    return getattr(settings, 'glass_mode', 'VOLUME')


def apply(tree, mode):
    """One node tree in `mode`: every Glass Tint's Factor 1 (SURFACE) or 0, every Wall Tint's Gamma wall_exponent(),
    the Volume of the node marked GLASS_VOLUME linked to (VOLUME) or unlinked from (SURFACE) the Volume input of the
    output it names. False for a tree without a Glass Tint (it stays as it is); a missing output or node is skipped.
    Own nodes of the user's at that Volume input are never unlinked (own_nodes.volume_chain): where the class group's
    Volume runs through them, the material stays in Volume, or its colour would count twice."""
    nodes = tree.nodes
    tints = [n for n in nodes if n.get(GLASS_TINT)]
    if not tints:
        return False
    chain = own_nodes.volume_chain(tree)
    surface = mode == 'SURFACE' and chain != 'through'
    for tint in tints:
        tint.inputs[0].default_value = 1.0 if surface else 0.0
    exponent = wall_exponent()
    for wall in [n for n in nodes if n.get(WALL_TINT) and 'Gamma' in n.inputs]:
        wall.inputs['Gamma'].default_value = exponent
    for phys in [n for n in nodes if n.get(GLASS_VOLUME) is not None and chain is None]:
        out = nodes.get(str(phys[GLASS_VOLUME]))
        if out is None or 'Volume' not in out.inputs or 'Volume' not in phys.outputs:
            continue
        target = out.inputs['Volume']
        if surface:
            for link in [l for l in target.links if l.from_node == phys]:
                tree.links.remove(link)
        elif not any(l.from_socket == phys.outputs['Volume'] for l in target.links):
            tree.links.new(phys.outputs['Volume'], target)
    return True


def set_mode(mode):
    """apply(tree, mode) on every local material with a node tree; returns the number of trees set."""
    return sum(1 for m in bpy.data.materials
               if m.library is None and m.node_tree is not None and apply(m.node_tree, mode))


def mode_of_file():
    """'SURFACE' when the file's first Glass Tint has its Factor above 0.5, 'VOLUME' below; None without one. A material
    that own nodes hold in Volume (apply) is asked only when there is no other."""
    held = None
    for material in bpy.data.materials:
        if material.node_tree is None:
            continue
        tint = next((n for n in material.node_tree.nodes if n.get(GLASS_TINT)), None)
        if tint is not None and own_nodes.volume_chain(material.node_tree) == 'through':
            held = 'VOLUME'
        elif tint is not None:
            return 'SURFACE' if tint.inputs[0].default_value > 0.5 else 'VOLUME'
    return held
