"""A load bar in place of the button Import from Mecabricks while Nicolas' Mecabricks Lite or Advanced imports
(maintainer 28.11.2026: „Wir brauchen einen Ladebalken.“ – „Den Ladebalken zum Import doch oben in den Import Button
einbauen. Unten links macht er keinen Sinn.“).

Nicolas' import runs as one blocking call, whoever starts it (this add-on's button or File > Import). Without touching
his files, wrap() puts thin wrappers around three methods of his loaders at run time - SceneLoader.read_file (the
amounts of the model file), ConfigurationLoader.load (one per configuration) and PartLoader.load (one per part) - and
counts the work with the weights of Renderbricks Dev's own bar (mecabricks advanced/progress.py). The panel draws
the bar with the stage where the button is (camera_ui.draw_import); as the import blocks, the wrappers redraw the
window at most every REDRAW seconds. On Windows they also take the operating system's messages from the queue:
without it a click into the blocked window made Windows grey it out as not responding (maintainer 28.11.2026: „das
sollte nicht passieren, wenn man währenddessen auf Blender klickt“) - clicks and keys that come during the import are
dropped, so Blender does not act on them after it. A loader
without those methods (another version of his add-on, or Renderbricks Dev with its own bar) is left alone: the import
runs as before, without the bar. A failure inside a wrapper never stops the import.

    active()   an import with the bar runs
    draw(row)  the bar into a row of the panel
    wrap()     wrap the loaders of every Nicolas package loaded now; the number of packages wrapped
    unwrap()   the original methods back
    STATE      the bar of the import that runs (tests read it)"""
import sys
import time

import bpy

REDRAW = 0.15                     # seconds at least between two redraws of the bar while the import blocks
SHARE = 9                         # and after a redraw at least SHARE times its own duration: the bar costs at most
                                  # about 10 % of the import (29.11.2026: NINJAGO City 1213 s with the bar, 198 s
                                  # without - the whole window was redrawn after every part, 0.15 - 0.5 s each)
COST = {'configuration': 6.0, 'part': 1.2, 'shell': 2.0}   # ms per item, as Dev's ImportProgress (Blender 5.2)
PACKAGES = ("mecabricks advanced", "mecabricks lite")
STATE = {'active': False, 'done': 0.0, 'total': 1.0, 'stage': "", 'seen': {}, 'counts': {}, 'stamp': 0.0,
         'redraws': 0}
_ORIGINALS = []                   # (class, method name, original function)


def _count(content):
    return {'configuration': sum(len(v) for v in content.get('configurations', {}).values()),
            'part': len(content.get('parts', [])),
            'shell': sum(len(v) for v in content.get('geometries', {}).values())}


def active():
    return bool(STATE['active'])


def draw(row):
    """The bar in the row of the button Import from Mecabricks."""
    row.progress(factor=min(STATE['done'] / STATE['total'], 0.99), type='BAR',
                 text=f"Importing  {STATE['stage']}" if STATE['stage'] else "Importing")


_WM = {"mouse": (0x0200, 0x020E), "keys": (0x0100, 0x0109), "nc_mouse": (0x00A0, 0x00AD)}   # winuser.h ranges


def _pump():
    """Windows: the input messages of the blocked import dropped, the queue looked at (PeekMessage marks the window
    responsive). Nothing elsewhere."""
    if sys.platform != "win32":
        return
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    msg = wintypes.MSG()
    for first, last in _WM.values():
        while user32.PeekMessageW(ctypes.byref(msg), None, first, last, 1):      # PM_REMOVE
            STATE['dropped'] = STATE.get('dropped', 0) + 1
    # the rest handed to Blender's own window procedure (GHOST queues them as events for after the import): Windows
    # counts a window as responding only while its thread takes messages, a look (PM_NOREMOVE) was not enough
    for _ in range(64):
        if not user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):              # PM_REMOVE
            break
        user32.TranslateMessage(ctypes.byref(msg))
        user32.DispatchMessageW(ctypes.byref(msg))
    STATE['pumped'] = time.perf_counter()


def _no_ghost():
    """Windows: the blocked window is not replaced by its greyed "not responding" copy (DisableProcessWindowsGhosting:
    a look at the queue did not keep Windows 11 from flagging a long import as hung - measured 28.11.2026); Blender goes
    on drawing it, the bar stays visible. Once per session, for this process."""
    if sys.platform == "win32" and not STATE.get('no_ghost'):
        import ctypes
        ctypes.windll.user32.DisableProcessWindowsGhosting()
        STATE['no_ghost'] = True


def _sidebars():
    """(window, area, region) of every 3D view's sidebar - the region that shows the bar."""
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type != 'VIEW_3D':
                continue
            for region in area.regions:
                if region.type == 'UI' and region.width > 1:
                    yield window, area, region


def _redraw_panels():
    for _window, _area, region in _sidebars():
        region.tag_redraw()


def _draw_sidebars():
    """Only the sidebars drawn and the window swapped (redraw_timer DRAW_SWAP tags one region, wm_operators.cc
    3829-3833): the 3D view and the Outliner keep their last picture - DRAW_WIN_SWAP tagged every area (3777-3787),
    and with tens of thousands of parts each redraw took longer than the import step it reported."""
    for window, area, region in list(_sidebars()):
        with bpy.context.temp_override(window=window, area=area, region=region):
            bpy.ops.wm.redraw_timer(type='DRAW_SWAP', iterations=1)


def _show(force=False):
    """The window redrawn - the panel with the bar - when REDRAW seconds have passed (the import blocks the event
    loop)."""
    if bpy.app.background:
        return
    now = time.perf_counter()
    if not force and now < STATE['stamp']:
        return
    try:
        _pump()
        _draw_sidebars()
        STATE['redraws'] += 1
    except Exception:  # noqa: BLE001 the bar must never stop the import
        pass
    end = time.perf_counter()
    STATE['stamp'] = end + max(REDRAW, SHARE * (end - now))       # the next redraw not before this


def _start(content):
    counts = _count(content)
    STATE.update(active=True, counts=counts, seen=dict.fromkeys(counts, 0), stamp=0.0, redraws=0, dropped=0,
                 total=sum(COST[k] * n for k, n in counts.items()) or 1.0,
                 done=COST['shell'] * counts['shell'], stage="Shells")
    if not bpy.app.background:
        _no_ghost()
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
        _pump()
        _redraw_panels()                        # the button is back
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


def _wrap_pump(original):
    """A stage without items (nodes, details, shells, textures): Windows' queue looked at before and after it."""
    def stage(self, *args, **kwargs):
        try:
            if not bpy.app.background:
                _pump()
        except Exception:  # noqa: BLE001 never stop the import
            pass
        try:
            return original(self, *args, **kwargs)
        finally:
            try:
                if not bpy.app.background:
                    _pump()
            except Exception:  # noqa: BLE001 never stop the import
                pass
    stage.rb_load_bar = original
    return stage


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
        stages = [(scene, n, _wrap_pump) for n in ('load_nodes', 'load_details', 'load_shells', 'load_textures',
                                                   'make_empty') if callable(getattr(scene, n, None))]
        for cls, name, make in stages + [(scene, 'read_file', _wrap_read), (scene, 'load', _wrap_scene_load),
                                (config, 'load', lambda f: _wrap_item(f, 'configuration', "Configurations")),
                                (part, 'load', lambda f: _wrap_item(f, 'part', "Parts"))]:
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
