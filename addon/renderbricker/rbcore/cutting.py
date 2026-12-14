"""Faces taken out of many finished copies at once (UPDATES #86, run 321): Blender's own Delete Geometry node cuts them,
all meshes of a batch side by side on the processor's cores. The result is that of meshparts.sub_mesh, value for value;
for one mesh that way is as fast, and it steps in where the node gives something else."""
import bpy
import numpy as np

from . import meshparts, workscene

DROP = "rb_drop"                                    # face attribute of the temporary copies: the faces to take out
BATCH, BATCH_FACES = 128, 4_000_000                 # meshes and faces evaluated at once (memory)


def without_faces(jobs):
    """New local meshes of `jobs` [(mesh, mask of the faces to take out, name)], in their order: the rest of each mesh
    with every attribute, the UV roles, the materials and the custom properties."""
    out, batch, faces = [], [], 0
    for job in jobs:
        n = len(job[0].polygons)
        if batch and (len(batch) == BATCH or faces + n > BATCH_FACES):
            out += _cut(batch)
            batch, faces = [], 0
        batch.append(job)
        faces += n
    return out + _cut(batch)


def _cut(jobs):
    if len(jobs) < 2:
        return [_from_arrays(*job) for job in jobs]
    tree, obs, temp, out = _node_tree(), [], [], []
    try:
        for me, mask, _name in jobs:
            t = _plain_copy(me)
            temp.append(t)
            t.attributes.new(DROP, 'BOOLEAN', 'FACE').data.foreach_set("value", np.ascontiguousarray(mask, bool))
            ob = workscene.work_object(t)
            obs.append(ob)
            ob.modifiers.new("cut", 'NODES').node_group = tree
        dg = workscene.depsgraph_of(obs[0])
        for ob, (me, mask, name) in zip(obs, jobs, strict=True):
            cut = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
            if DROP not in cut.attributes or len(cut.polygons) != len(mask) - int(np.count_nonzero(mask)):
                bpy.data.meshes.remove(cut)
                out.append(_from_arrays(me, mask, name))
                continue
            cut.attributes.remove(cut.attributes[DROP])
            cut.name = name
            for k in me.keys():
                cut[k] = me[k]
            out.append(cut)
    finally:
        bpy.data.batch_remove(obs)
        bpy.data.batch_remove(temp)
        bpy.data.node_groups.remove(tree)
        workscene.drop_work_scene()
    return out


def _plain_copy(me):
    """A local copy of `me` that shares its arrays until one is written. Of a copy in the cache file (an override) the
    linked mesh is copied, with the materials of the override: make_local on a copied override searches the whole file
    - 17 ms per mesh on Italian Riviera against 0.07 ms (run 321)."""
    over = me.override_library
    if over is None:
        return me.copy()
    t = over.reference.copy()
    for i, m in enumerate(me.materials):
        if i == len(t.materials):
            t.materials.append(m)
        elif t.materials[i] != m:
            t.materials[i] = m
    return t


def _from_arrays(me, mask, name):
    return meshparts.sub_mesh(me, np.flatnonzero(~np.asarray(mask, bool)), name)[0]


def _node_tree():
    """Group Input -> Delete Geometry (the faces whose attribute DROP is set) -> Group Output."""
    tree = bpy.data.node_groups.new("RB cut", 'GeometryNodeTree')
    tree.is_modifier = True
    for way in ('INPUT', 'OUTPUT'):
        tree.interface.new_socket("Geometry", in_out=way, socket_type='NodeSocketGeometry')
    nodes = {}
    for key, kind, at in (("in", 'NodeGroupInput', (-400, 0)),
                          ("drop", 'GeometryNodeInputNamedAttribute', (-400, -120)),
                          ("cut", 'GeometryNodeDeleteGeometry', (-160, 0)), ("out", 'NodeGroupOutput', (80, 0))):
        nodes[key] = tree.nodes.new(kind)
        nodes[key].location = at
    nodes["drop"].data_type = 'BOOLEAN'
    nodes["drop"].inputs["Name"].default_value = DROP
    nodes["cut"].domain, nodes["cut"].mode = 'FACE', 'ALL'
    selected = next(s for s in nodes["drop"].outputs if s.name == "Attribute" and s.enabled)
    tree.links.new(nodes["in"].outputs[0], nodes["cut"].inputs["Geometry"])
    tree.links.new(selected, nodes["cut"].inputs["Selection"])
    tree.links.new(nodes["cut"].outputs[0], nodes["out"].inputs[0])
    return tree
