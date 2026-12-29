# SPDX-License-Identifier: GPL-3.0-or-later
"""The user's own nodes at the physical network survive every new build of it (maintainer 18.12.2026; found when an own
group between the plastic and the Material Output was dropped, without a word, by a file opening).

The network is deleted and built again whenever a file in Physical opens, on every switch, when a surface layer
slider leaves 0 and after an import (switch._switch_one). Links of own nodes to it went with it. So the links are
written down before and made again after:

    capture(material)       before the network goes: the links between own nodes and the network or the material
                            outputs, as records (below), those still resting on the material among them
    put(material, records)  after the network is built (as its last host function, before the layout) or removed: every
                            link again; returns the records without a place now. They rest on the material
                            (constants.OWN_LINKS) and are tried again at the next build - an own value into a class
                            group waits in Mecabricks for Physical
    volume_chain(tree)      'through' when the class group's Volume reaches the Cycles output through own nodes, 'own'
                            when the output's Volume is fed by own nodes alone, else None (glass.py asks)
    report(materials, physical)   the one line for the console

Own is a node that is neither the network's (NET) nor the importer's: not one of the importer's nodes by label
(MECABRICKS), not upstream of one, not the material output in use - or any node that reads from the network, which
nothing of the importer's does. The importer's nodes and links are never touched, the own ones never moved or deleted.

A record is [from, to], each end one of
    {'own': node name, 'id': socket identifier}
    {'final': 'SURFACE_CYCLES' | 'SURFACE_EEVEE' | 'VOLUME'}   what the network (or, in Mecabricks, his mix and his
                            Eevee shader) itself gives an output - whatever node that is in the network built now (an
                            Eevee effect or an afterglow may have come after the own nodes were put in)
    {'net': label, 'socket': name, 'id': identifier}     any other socket of the network, found again by its node's
                            label and the socket's name
    {'out': 'CYCLES' | 'EEVEE' | 'ALL', 'socket': name}        an input of the material output in use

When an own node would stand at an output without its source (the glass's Volume in mode Mecabricks), the link to the
output rests too: the output gets what it has without own nodes, never an empty chain.

Part of Physicalbricks (see __init__.py)."""
import json

from .constants import NET, OWN_LINKS

# the importer's nodes the network reads or replaces, by label (readers.py); the bases by 'Base Material #'
MECABRICKS = ('Mix Shader', 'Eevee Shader', 'Scale', 'Normal', 'Decoration', 'Customize', 'Slope Grain')
# his two shaders and the network's counterparts: a link to one is a link to the other after a switch
COUNTERPARTS = {'Mix Shader': 'Physical Mix', 'Eevee Shader': 'Physical Eevee'}
# the shader outputs by which the network's last node gives its result (glitter, opal, speckle in Eevee: Eevee Effect)
RESULTS = ('Shader', 'Eevee Effect')
OUTPUT = 'ShaderNodeOutputMaterial'
OUTPUT_SOCKETS = ('Surface', 'Volume', 'Displacement', 'Thickness')


def has_network(tree):
    return any(n.get(NET) for n in tree.nodes)


def _importers(tree):
    return [n for n in tree.nodes if not n.get(NET)
            and (n.label in MECABRICKS or n.label.startswith('Base Material #'))]


def _output(tree, target):
    """The material output in use for CYCLES or EEVEE: the network's own (Lite) before the importer's; 'ALL': Lite's
    single one."""
    found = [n for n in tree.nodes if n.bl_idname == OUTPUT and n.target == target]
    return next((n for n in found if n.get(NET)), found[0] if found else None)


def _reach(start, links, forward, stop=lambda node: False):
    """The names of every node from `start` (names) along the links, start excluded unless a link returns to it; a
    node `stop` names is neither taken nor passed."""
    step = {}
    for link in links:
        a, b = (link.from_node, link.to_node) if forward else (link.to_node, link.from_node)
        step.setdefault(a.name, []).append(b)
    seen, todo = set(), list(start)
    while todo:
        for node in step.get(todo.pop(), ()):
            if node.name not in seen and not stop(node):
                seen.add(node.name)
                todo.append(node.name)
    return seen


def own_names(tree):
    """The names of the user's own nodes in this tree (the module's text)."""
    links = list(tree.links)
    importers = {n.name for n in _importers(tree)}
    outputs = {n.name for n in (_output(tree, t) for t in ('CYCLES', 'EEVEE', 'ALL')) if n is not None}
    theirs = importers | _reach(importers, links, False, lambda n: bool(n.get(NET)))
    readers = _reach([n.name for n in tree.nodes if n.get(NET)], links, True,
                     lambda n: n.name in importers or n.name in outputs or bool(n.get(NET)))
    return {n.name for n in tree.nodes if not n.get(NET) and n.bl_idname != 'NodeFrame' and n.name not in outputs
            and (n.name not in theirs or n.name in readers)}


def _real_source(socket):
    """The socket behind the network's reroutes (the taps of library part 4b), None when nothing feeds them."""
    while socket is not None and socket.node.get(NET) and socket.node.bl_idname == 'NodeReroute':
        feed = socket.node.inputs[0]
        socket = feed.links[0].from_socket if feed.is_linked else None
    return socket


def _real_targets(socket):
    """The sockets behind the network's reroutes that this input passes on to."""
    if not (socket.node.get(NET) and socket.node.bl_idname == 'NodeReroute'):
        return [socket]
    return [t for link in socket.node.outputs[0].links for t in _real_targets(link.to_socket)]


def _final(socket, own):
    """Which of the outputs' own sources this socket is ('SURFACE_CYCLES' ...), None for any other socket."""
    node = socket.node
    if socket.type != 'SHADER':
        return None
    if socket.name == 'Volume' or node.label == 'Physical Volume + Glow':         # the Glow: files before version 18
        return 'VOLUME'
    if socket.name not in RESULTS:                # gone from today's group its link rests, it never gets another source
        return None
    # read by the network itself, at once or through own nodes: a place inside it, not its end
    seen, todo = set(), [socket]
    while todo:
        for target in [t for link in todo.pop().links for t in _real_targets(link.to_socket)]:
            if target.node.name in own:
                if target.node.name not in seen:
                    seen.add(target.node.name)
                    todo.extend(target.node.outputs)
            elif target.node.get(NET) and target.node.bl_idname != OUTPUT:
                return None
    label = COUNTERPARTS.get(node.label, node.label)
    return 'SURFACE_EEVEE' if 'Eevee' in label else 'SURFACE_CYCLES'


def _end_of_source(socket, own):
    node = socket.node
    if node.name in own:
        return {'own': node.name, 'id': socket.identifier}
    final = _final(socket, own)
    if final is not None:
        return {'final': final}
    return {'net': COUNTERPARTS.get(node.label, node.label), 'socket': socket.name, 'id': socket.identifier}


def _end_of_target(tree, socket, own):
    node = socket.node
    if node.name in own:
        return {'own': node.name, 'id': socket.identifier}
    if node.bl_idname == OUTPUT:
        return {'out': node.target, 'socket': socket.name}
    return {'net': node.label, 'socket': socket.name, 'id': socket.identifier}


def _resting(material):
    try:
        return [r for r in json.loads(material.get(OWN_LINKS, '[]')) if len(r) == 2]
    except (TypeError, ValueError):
        return []


def capture(material):
    """The records of this material (the module's text); [] for a tree without own nodes at the network."""
    tree = material.node_tree
    own = own_names(tree)
    physical = has_network(tree)
    used = [n for n in (_output(tree, t) for t in ('CYCLES', 'EEVEE', 'ALL')) if n is not None]
    records, taken = [], set()
    for link in list(tree.links) if own or physical else ():
        source = _real_source(link.from_socket)
        if source is None:
            continue
        a = source.node
        of_net = bool(a.get(NET)) or (not physical and a.label in COUNTERPARTS and a.name not in own)
        if a.name not in own and not of_net:
            continue
        for target in _real_targets(link.to_socket):
            b = target.node
            if b.name in own:
                wanted = of_net
            elif b in used:
                # from the network itself only what it never links: a displacement the user took from it
                wanted = a.name in own or (bool(a.get(NET)) and target.name == 'Displacement')
            else:
                wanted = a.name in own and bool(b.get(NET))
            if wanted:
                record = [_end_of_source(source, own), _end_of_target(tree, target, own)]
                if record not in records:
                    records.append(record)
                    taken.add(json.dumps(record[1], sort_keys=True))
    for record in _resting(material):                       # what found no place before; a newer link goes first
        names = [end['own'] for end in record if 'own' in end]
        if all(tree.nodes.get(n) is not None for n in names) \
                and json.dumps(record[1], sort_keys=True) not in taken and not _linked(tree, record[1]):
            records.append(record)
    return records


def _linked(tree, end):
    """An own node's input that something feeds already (the user linked it while the record rested)."""
    node = tree.nodes.get(end['own']) if 'own' in end else None
    socket = _by_id(node.inputs, end['id']) if node is not None else None
    return socket is not None and socket.is_linked


def _by_id(sockets, identifier):
    return next((s for s in sockets if s.identifier == identifier), None)


def _by_label(tree, label, physical):
    """The network's node with this label - or with the same beginning when it is the only one ('Physical #1: Grey',
    'Colour #1 (...)' of older files); in Mecabricks his shader for the two counterparts."""
    if not physical:
        his = next((k for k, v in COUNTERPARTS.items() if v == label), None)
        return next((n for n in _importers(tree) if n.label == his), None) if his else None
    nodes = [n for n in tree.nodes if n.get(NET) and n.bl_idname not in ('NodeFrame', 'NodeReroute')]
    found = [n for n in nodes if n.label == label]
    if not found:
        head = label.split(':')[0].split(' (')[0]
        found = [n for n in nodes if n.label.split(':')[0].split(' (')[0] == head]
    return found[0] if len(found) == 1 else None


def _by_name(sockets, end):
    """The socket of that name; of several with one name (a Math node's) the one with the identifier."""
    found = [s for s in sockets if s.name == end['socket']]
    return found[0] if len(found) == 1 else _by_id(found, end['id'])


def _finals(tree, physical):
    """{final: socket} of the tree as it stands: what the network (his nodes) gives the outputs."""
    if not physical:
        his = {n.label: n for n in _importers(tree) if n.label in COUNTERPARTS}
        return {final: his[label].outputs.get('Shader') for label, final
                in (('Mix Shader', 'SURFACE_CYCLES'), ('Eevee Shader', 'SURFACE_EEVEE')) if label in his}
    finals = {}
    for target in ('CYCLES', 'EEVEE'):
        output = _output(tree, target)
        feed = output.inputs['Surface'] if output is not None else None
        if feed is not None and feed.is_linked and feed.links[0].from_node.get(NET):
            finals['SURFACE_' + target] = feed.links[0].from_socket
    glass = next((n for n in tree.nodes if n.get(NET) and n.label.startswith('Physical #') and 'Volume' in n.outputs),
                 None)
    if glass is not None:
        finals['VOLUME'] = glass.outputs['Volume']
    return finals


def _source(tree, end, finals, physical):
    if 'own' in end:
        node = tree.nodes.get(end['own'])
        return _by_id(node.outputs, end['id']) if node is not None else None
    if 'final' in end:
        return finals.get(end['final'])
    node = _by_label(tree, end['net'], physical)
    return _by_name(node.outputs, end) if node is not None else None


def _target(tree, end, physical):
    if 'own' in end:
        node = tree.nodes.get(end['own'])
        return _by_id(node.inputs, end['id']) if node is not None else None
    if 'out' in end:
        node = _output(tree, end['out'])
        if end['out'] == 'ALL' and physical:                 # Lite: in Physical the network's own Cycles output
            node = _output(tree, 'CYCLES') or node
        elif node is None and end['out'] == 'CYCLES':        # ... and back in Mecabricks his single one
            node = _output(tree, 'ALL')
        return node.inputs.get(end['socket']) if node is not None else None
    node = _by_label(tree, end['net'], physical)
    return _by_name(node.inputs, end) if node is not None else None


def put(material, records):
    """Every record's link again in the tree as it stands, with the network or without; the records that have no place
    rest on the material and are returned."""
    tree = material.node_tree
    if OWN_LINKS in material:
        del material[OWN_LINKS]
    if not records:
        return []
    physical = has_network(tree)
    finals = _finals(tree, physical)
    ends = [(r, _source(tree, r[0], finals, physical), _target(tree, r[1], physical)) for r in records]
    resting = [r for r, source, target in ends if source is None or target is None]
    # own nodes that miss a source now, and everything own behind them: their link to an output rests as well
    own = own_names(tree)
    starved = {r[1]['own'] for r in resting if 'own' in r[1]}
    starved |= _reach(starved, list(tree.links), True, lambda n: n.name not in own)
    for record, source, target in ends:
        if record in resting:
            continue
        if 'out' in record[1] and source.node.name in starved:
            resting.append(record)
            for link in [l for l in target.links if l.from_node.name in own]:
                tree.links.remove(link)
            final = finals.get({'CYCLES': 'SURFACE_CYCLES', 'EEVEE': 'SURFACE_EEVEE', 'ALL': 'SURFACE_CYCLES'}
                               [record[1]['out']]) if target.name == 'Surface' else None
            if final is not None and not target.is_linked:
                tree.links.new(final, target)
            continue
        if any(l.from_socket == source for l in target.links):
            continue
        source.hide = target.hide = False
        tree.links.new(source, target)
    if resting:
        material[OWN_LINKS] = json.dumps(resting)
    return resting


def volume_chain(tree):
    """How own nodes stand at the Cycles output's Volume: 'through', 'own' or None (the module's text)."""
    output = _output(tree, 'CYCLES')
    feed = output.inputs.get('Volume') if output is not None else None
    if feed is None or not feed.is_linked or feed.links[0].from_node.get(NET):
        return None
    first = feed.links[0].from_node
    behind = {first.name} | _reach([first.name], list(tree.links), False)
    return 'through' if any(tree.nodes[name].get(NET) for name in behind) else 'own'


def cycles_only(material):
    """Lite has one output for both engines, the network one for each: own nodes put in before the switch go to the
    Cycles output alone (one chain cannot carry both engines' shaders). True when that is so here."""
    tree = material.node_tree
    outputs = [_output(tree, target) for target in ('ALL', 'CYCLES', 'EEVEE')]
    if None in outputs or not outputs[1].get(NET):
        return False
    feeds = [o.inputs['Surface'].links[0].from_node if o.inputs['Surface'].is_linked else None for o in outputs]
    return None not in feeds and feeds[0] == feeds[1] and not feeds[1].get(NET) and bool(feeds[2].get(NET))


def report(kept, resting, physical, half=()):
    """One line for what was connected again, one that names the materials whose own nodes found no place, one for
    those where they act in Cycles alone (half, cycles_only). All three are material names; in Mecabricks resting links
    are expected and wait for Physical."""
    if kept:
        print(f"Physicalbricks: own nodes connected again in {len(kept)} material(s)", flush=True)
    if resting and physical:
        print(f"Physicalbricks: own nodes that could not be connected again, please look at them - {len(resting)} "
              f"material(s): {', '.join(sorted(resting))}", flush=True)
    elif resting:
        print(f"Physicalbricks: own nodes of {len(resting)} material(s) wait for the switch back to Physicalbricks",
              flush=True)
    if half:
        print(f"Physicalbricks: own nodes that act in Cycles only, not in Eevee - {len(half)} material(s): "
              f"{', '.join(sorted(half))}", flush=True)
