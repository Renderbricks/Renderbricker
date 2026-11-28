"""A load bar in the status bar for imports with Nicolas' Mecabricks Lite or Advanced (maintainer 28.11.2026: „Wir
brauchen einen Ladebalken.“ – „Der Balken ist unten wie bei Dev.“).

Nicolas' import runs as one blocking call, whoever starts it (this add-on's button or File > Import). Without touching
his files, wrap() puts thin wrappers around three methods of his loaders at run time - SceneLoader.read_file (the
amounts of the model file), ConfigurationLoader.load (one per configuration) and PartLoader.load (one per part) - and
counts the work with the weights of Renderbricks Dev's own bar (mecabricks advanced/progress.py). The status bar shows
the stage and the bar; as the import blocks, the wrappers redraw the window at most every REDRAW seconds. A loader
without those methods (another version of his add-on, or Renderbricks Dev with its own bar) is left alone: the import
runs as before, without the bar. A failure inside a wrapper never stops the import.

    wrap()     wrap the loaders of every Nicolas package loaded now; the number of packages wrapped
    unwrap()   the original methods back
    STATE      the bar of the import that runs (tests read it)"""
import sys
import time

import bpy

REDRAW = 0.15                     # seconds between two redraws of the window while the import blocks
COST = {'configuration': 6.0, 'part': 1.2, 'shell': 2.0}   # ms per item, as Dev's ImportProgress (Blender 5.2)
PACKAGES = ("mecabricks advanced", "mecabricks lite")
STATE = {'active': False, 'done': 0.0, 'total': 1.0, 'stage': "", 'seen': {}, 'counts': {}, 'stamp': 0.0,
         'redraws': 0}
_ORIGINALS = []                   # (class, method name, original function)


def _count(content):
    return {'configuration': sum(len(v) for v in content.get('configurations', {}).values()),
            'part': len(content.get('parts', [])),
            'shell': sum(len(v) for v in content.get('geometries', {}).values())}


def _draw(self, context):
    row = self.layout.row(align=True)
    row.label(text="Mecabricks import", icon='IMPORT')
    row.progress(factor=min(STATE['done'] / STATE['total'], 0.99), type='BAR', text=STATE['stage'])


def _show(force=False):
    """The status bar text; the window redrawn when REDRAW seconds have passed (the import blocks the event loop)."""
    if bpy.app.background:
        return
    now = time.perf_counter()
    if not force and now - STATE['stamp'] < REDRAW:
        return
    STATE['stamp'] = now
    try:
        workspace = bpy.context.workspace
        if workspace is not None:
            workspace.status_text_set(_draw)
        bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=1)
        STATE['redraws'] += 1
    except Exception:  # noqa: BLE001 the bar must never stop the import
        pass


def _start(content):
    counts = _count(content)
    STATE.update(active=True, counts=counts, seen=dict.fromkeys(counts, 0), stamp=0.0, redraws=0,
                 total=sum(COST[k] * n for k, n in counts.items()) or 1.0,
                 done=COST['shell'] * counts['shell'], stage="Shells")
    _show(force=True)


def _step(kind, label):
    if not STATE['active']:
        return
    STATE['seen'][kind] = STATE['seen'].get(kind, 0) + 1
    STATE['done'] += COST[kind]
    STATE['stage'] = f"{label} {STATE['seen'][kind]:,} / {STATE['counts'].get(kind, 0):,}"
    _show()


def finish():
    """The bar goes (end of an import; also called when an import fails)."""
    STATE['active'] = False
    if bpy.app.background:
        return
    try:
        workspace = bpy.context.workspace
        if workspace is not None:
            workspace.status_text_set(None)
    except Exception:  # noqa: BLE001 nothing to clean
        pass


def _wrap_read(original):
    def read_file(self, *args, **kwargs):
        content = original(self, *args, **kwargs)
        try:
            _start(content)
        except Exception:  # noqa: BLE001 the bar must never stop the import
            pass
        return content
    read_file.rb_load_bar = original
    return read_file


def _wrap_item(original, kind, label):
    def load(self, *args, **kwargs):
        result = original(self, *args, **kwargs)
        try:
            _step(kind, label)
        except Exception:  # noqa: BLE001 the bar must never stop the import
            pass
        return result
    load.rb_load_bar = original
    return load


def _wrap_scene_load(original):
    def load(self, *args, **kwargs):
        try:
            return original(self, *args, **kwargs)
        finally:
            finish()
    load.rb_load_bar = original
    return load


def _loaders(package):
    """(SceneLoader, ConfigurationLoader, PartLoader) of a Nicolas package loaded now, or None (not loaded, Dev's own
    loaders, another version without the methods)."""
    scene = sys.modules.get(package + ".loaders.SceneLoader")
    config = sys.modules.get(package + ".loaders.parts.ConfigurationLoader")
    part = sys.modules.get(package + ".loaders.parts.PartLoader")
    classes = (getattr(scene, 'SceneLoader', None), getattr(config, 'ConfigurationLoader', None),
               getattr(part, 'PartLoader', None))
    if None in classes:
        return None
    if not (callable(getattr(classes[0], 'read_file', None)) and callable(getattr(classes[0], 'load', None))
            and callable(getattr(classes[1], 'load', None)) and callable(getattr(classes[2], 'load', None))):
        return None
    return classes


def wrap():
    """Wrap the loaders of every Nicolas package loaded now (once); the number of packages wrapped."""
    wrapped = 0
    for package in PACKAGES:
        found = _loaders(package)
        if found is None:
            continue
        scene, config, part = found
        if hasattr(scene.read_file, 'rb_load_bar'):
            wrapped += 1
            continue
        for cls, name, make in ((scene, 'read_file', _wrap_read), (scene, 'load', _wrap_scene_load),
                                (config, 'load', lambda f: _wrap_item(f, 'configuration', "Configurations")),
                                (part, 'load', lambda f: _wrap_item(f, 'part', "Parts"))):
            original = getattr(cls, name)
            _ORIGINALS.append((cls, name, original))
            setattr(cls, name, make(original))
        wrapped += 1
    return wrapped


def unwrap():
    """The original methods back."""
    while _ORIGINALS:
        cls, name, original = _ORIGINALS.pop()
        setattr(cls, name, original)
    finish()
