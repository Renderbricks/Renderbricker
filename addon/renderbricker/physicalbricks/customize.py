# SPDX-License-Identifier: GPL-3.0-or-later
"""Nicolas' Customize and Scale reach the Physicalbricks materials (plan 2026-11-27-physicalbricks-material-names,
task 3: the material names): Mecabricks Advanced writes its panel values (Scratches, Dents, Fingerprints, Dirt,
Color Variation, Deformation, Scale) only into materials whose name starts with mb: (mecabricks advanced
__init__.py customize_materials and update_scale, read 28.11.2026). A material in Physicalbricks carries its PB name,
so this module writes the same values into the materials that stored their Mecabricks name (constants.MB_NAME):
after every change of the scene (depsgraph_update_post, the panel's sliders; the last values are kept per scene and
forgotten when a file opens) and, in the background only, before a render (render_pre: with a window it runs in the
render job's thread, render_internal.cc:559 -> pipeline.cc:2034, where no data may be written).
Only an unlinked socket is written - Renderbricks Dev drives its Customize from a settings group and is left alone.

    sync(scene)      the panel's values into every PB material's Customize and Scale node; the number of writes
    install(acts)    the persistent handlers, which do their work only while acts() is true (the acting copy)
    remove()         the handlers go

Part of Physicalbricks (see __init__.py)."""
import bpy

from .constants import MB_NAME
from .constants import NET

# Advanced's panel value -> (node label, input name; None: the node's first output, value as it is)
PANEL = {
    'material_scratches': ('Customize', 'Scratches'),
    'material_dents': ('Customize', 'Dents'),
    'material_fingerprints': ('Customize', 'Fingerprints'),
    'material_dirt': ('Customize', 'Dirt'),
    'material_color_shift': ('Customize', 'Color Variation'),
    'material_deformation': ('Customize', 'Deformation'),
    'material_scale': ('Scale', None),
}
_STATE = {'acts': None, 'last': {}}          # last: scene name -> the panel values synced


def _values(scene):
    panel = getattr(scene, 'mb_settings', None)
    if panel is None:
        return None
    return {prop: getattr(panel, prop) for prop in PANEL if hasattr(panel, prop)}


def sync(scene):
    """Advanced's panel values into every material that stored its Mecabricks name: Customize inputs value / 100 (as
    customize_materials), the Scale node's output as it is (as update_scale). Unlinked sockets only, and only where
    the value differs; returns the number of writes (0 without Advanced's panel)."""
    values = _values(scene)
    if not values:
        return 0
    writes = 0
    labels = {label for label, _name in PANEL.values()}
    for material in bpy.data.materials:
        if not material.get(MB_NAME) or material.node_tree is None:
            continue
        found = {}                                      # the Customize and Scale nodes, one pass over the tree
        for node in material.node_tree.nodes:
            if node.label in labels and node.label not in found and not node.get(NET):
                found[node.label] = node
        for prop, value in values.items():
            label, name = PANEL[prop]
            node = found.get(label)
            if node is None:
                continue
            if name is None:
                socket, want = (node.outputs[0] if node.outputs else None), float(value)
            else:
                socket, want = node.inputs.get(name), value / 100
            if socket is None or socket.is_linked or not hasattr(socket, 'default_value'):
                continue
            if abs(socket.default_value - want) > 1e-9:
                socket.default_value = want
                writes += 1
    return writes


@bpy.app.handlers.persistent
def _on_change(scene, _depsgraph=None):
    acts = _STATE['acts']
    if acts is None or not acts() or scene is None:
        return
    values = _values(scene)
    if values is None or values == _STATE['last'].get(scene.name):
        return
    _STATE['last'][scene.name] = values
    sync(scene)


@bpy.app.handlers.persistent
def _on_render(scene, *_args):
    acts = _STATE['acts']
    if bpy.app.background and acts is not None and acts() and scene is not None:
        sync(scene)


@bpy.app.handlers.persistent
def _on_load(*_args):
    _STATE['last'] = {}


def install(acts):
    """Append the handlers (once); they work while acts() is true."""
    _STATE['acts'], _STATE['last'] = acts, {}
    if _on_load not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_on_load)
    if _on_change not in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.append(_on_change)
    if _on_render not in bpy.app.handlers.render_pre:
        bpy.app.handlers.render_pre.append(_on_render)


def remove():
    while _on_change in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_on_change)
    while _on_render in bpy.app.handlers.render_pre:
        bpy.app.handlers.render_pre.remove(_on_render)
    while _on_load in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_on_load)
    _STATE['acts'], _STATE['last'] = None, {}
