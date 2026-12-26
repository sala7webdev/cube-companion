# -*- coding: utf-8 -*-
"""Full screen for the game windows: the drawn play areas grow to fill the screen and clicks follow them."""
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk, GLib

FULL, SMALL, MAX_ZOOM = "⛶ ملء الشاشة", "تصغير الشاشة", 3.0

class _At:
    """A pointer event moved back into the game's own coordinates."""
    def __init__(self, e, k): self._e, self.x, self.y = e, e.x / k, e.y / k
    def __getattr__(self, name): return getattr(self._e, name)

def canvas(da, width, height, draw, **events):
    """A drawing area of a fixed own size. `draw(widget, cr)` and the handlers never need to know about the zoom.
    events: click=..., motion=..."""
    da.base = (width, height); da.zoom = 1.0; da.set_size_request(width, height); da.set_halign(Gtk.Align.CENTER)
    def paint(w, cr): cr.scale(w.zoom, w.zoom); draw(w, cr); return False
    da.connect("draw", paint)
    for name, signal in (("click", "button-press-event"), ("motion", "motion-notify-event")):
        if name in events: da.connect(signal, lambda w, e, fn=events[name]: fn(w, _At(e, w.zoom)))
    return da

def _canvases(widget):
    if hasattr(widget, "base"): yield widget
    if isinstance(widget, Gtk.Container):
        for child in widget.get_children(): yield from _canvases(child)

def set_zoom(window, k):
    for da in _canvases(window):
        da.zoom = k; da.set_size_request(int(da.base[0] * k), int(da.base[1] * k)); da.queue_draw()

def fit(window, width, height):
    """The biggest zoom at which the whole window still fits in width x height."""
    child = window.get_child(); k = MAX_ZOOM
    while True:
        set_zoom(window, k); size = child.get_preferred_size()[1]
        if k <= 1.0 or (size.width <= width and size.height <= height): return k
        k = round(k - .05, 2)

def refit(window):
    """Call after the window's content changed."""
    child = window.get_child()
    if not child: return
    on = getattr(window, "full", False)
    child.set_halign(Gtk.Align.CENTER if on else Gtk.Align.FILL); child.set_valign(Gtk.Align.CENTER if on else Gtk.Align.FILL)
    if not on: set_zoom(window, 1.0); return
    display = window.get_display(); gdk = window.get_window()
    monitor = display.get_monitor_at_window(gdk) if gdk else (display.get_primary_monitor() or display.get_monitor(0))
    area = monitor.get_geometry(); fit(window, area.width - 20, area.height - 20)

SETTLE = 150        # ms for the desktop to take in a change before the next one

def _later(window, full, fn):
    """Run fn shortly, unless the window was closed or the user switched back in the meantime."""
    def run():
        if window.get_child() and window.full == full: fn()
        return False
    GLib.timeout_add(SETTLE, run)

def toggle(window):
    window.full = not getattr(window, "full", False)
    if window.full:
        window.was_at = window.get_position()
        window.set_resizable(True)
        def go():                       # asked any sooner, the desktop still thinks the window cannot be resized
            window.fullscreen(); _later(window, True, lambda: refit(window))
        _later(window, True, go)
    else:
        window.unfullscreen(); refit(window); window.resize(1, 1)
        def back():
            window.resize(1, 1); window.set_resizable(False); window.move(*window.was_at)
        _later(window, False, back)
    for b in getattr(window, "full_buttons", []): b.set_label(SMALL if window.full else FULL)

def button(window, style="g-ghost"):
    """The full-screen button. F11 does the same, and leaves full screen again."""
    if not hasattr(window, "full_buttons"):
        window.full = False; window.full_buttons = []
        def keys(w, e):                      # seen before the game's own key handlers, which keep every key
            if e.type == Gdk.EventType.KEY_PRESS and e.keyval == Gdk.KEY_F11: toggle(w); return True
            return False
        window.connect("event", keys)
    b = Gtk.Button(label=SMALL if window.full else FULL); b.get_style_context().add_class(style); b.set_can_focus(False)
    b.connect("clicked", lambda *_: toggle(window))
    window.full_buttons.append(b); b.connect("destroy", lambda w: w in window.full_buttons and window.full_buttons.remove(w))
    return b
