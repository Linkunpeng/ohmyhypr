"""Freeze one grim frame in memory, then crop slurp's logical selection for Satty."""

import fcntl
import os
import subprocess
import sys
from pathlib import Path


def pixel_box(bounds, size, selection):
    """Map both edges from global logical coordinates into the combined grim image."""
    left, top, width, height = bounds
    x, y, w, h = selection
    pw, ph = size

    def edge(value, origin, extent, pixels):
        return max(0, min(pixels, round((value - origin) * pixels / extent)))

    x1, x2 = (edge(v, left, width, pw) for v in (x, x + w))
    y1, y2 = (edge(v, top, height, ph) for v in (y, y + h))
    if x2 <= x1 or y2 <= y1:
        raise ValueError("Selection outside the captured desktop")
    return x1, y1, x2 - x1, y2 - y1


def select(frame):
    import cairo
    import gi

    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    gi.require_version("GtkLayerShell", "0.1")
    from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, GtkLayerShell as Layer

    loader = GdkPixbuf.PixbufLoader.new_with_type("pnm")
    loader.write(frame)
    loader.close()
    image = loader.get_pixbuf()
    size = image.get_width(), image.get_height()
    display = Gdk.Display.get_default()
    monitors = [display.get_monitor(i) for i in range(display.get_n_monitors())]
    rects = [m.get_geometry() for m in monitors]
    left, top = min(r.x for r in rects), min(r.y for r in rects)
    bounds = (left, top, max(r.x + r.width for r in rects) - left,
              max(r.y + r.height for r in rects) - top)

    windows = []
    painted = set()
    picker = None

    def draw(window, ctx, tile):
        ctx.scale(window.get_allocated_width() / tile.get_width(),
                  window.get_allocated_height() / tile.get_height())
        Gdk.cairo_set_source_pixbuf(ctx, tile, 0, 0)
        ctx.get_source().set_extend(cairo.EXTEND_PAD)
        ctx.paint()
        painted.add(window)
        return True

    for monitor, rect in zip(monitors, rects, strict=True):
        tile = image.new_subpixbuf(*pixel_box(bounds, size, (rect.x, rect.y, rect.width, rect.height)))
        window = Gtk.Window()
        Layer.init_for_window(window)
        Layer.set_namespace(window, "omh-screenshot")
        Layer.set_monitor(window, monitor)
        Layer.set_layer(window, Layer.Layer.OVERLAY)
        Layer.set_keyboard_mode(window, Layer.KeyboardMode.NONE)
        Layer.set_exclusive_zone(window, -1)
        for edge in (Layer.Edge.TOP, Layer.Edge.BOTTOM, Layer.Edge.LEFT, Layer.Edge.RIGHT):
            Layer.set_anchor(window, edge, True)
        window.connect("draw", draw, tile)
        windows.append(window)
        window.show_all()

    # Map slurp last so that its selection outline stays above the frozen surfaces.
    def tick():
        nonlocal picker
        if picker is None and len(painted) == len(windows):
            display.flush()
            picker = subprocess.Popen(
                ["/usr/bin/slurp", "-d", "-f", "%x %y %w %h"], stdout=subprocess.PIPE,
            )
        if picker is not None and picker.poll() is not None:
            Gtk.main_quit()
            return False
        return True

    def stop(*_):
        Gtk.main_quit()
        return False

    handlers = [display.connect(event, stop) for event in ("monitor-added", "monitor-removed")]
    sources = [
        GLib.timeout_add(16, tick),
        GLib.timeout_add_seconds(3, lambda: stop() if picker is None else False),
        GLib.timeout_add_seconds(120, stop),
    ]
    try:
        Gtk.main()
    finally:
        for handler in handlers:
            display.disconnect(handler)
        for source in sources:
            if GLib.MainContext.default().find_source_by_id(source):
                GLib.source_remove(source)
        for window in windows:
            window.destroy()
        display.flush()
        if picker is not None and picker.poll() is None:
            picker.kill()
            picker.wait()
    if picker is None:
        raise RuntimeError("Screenshot overlay did not initialize")
    if picker.returncode:
        return None
    selection = tuple(map(int, picker.communicate()[0].split()))
    crop = image.new_subpixbuf(*pixel_box(bounds, size, selection))
    return crop.save_to_bufferv("png", [], [])[1]


def main():
    with (Path(os.environ["XDG_RUNTIME_DIR"]) / "omh-screenshot.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        frame = subprocess.check_output(["/usr/bin/grim", "-t", "ppm", "-"], timeout=8)
        png = select(frame)
        del frame
    if png:
        subprocess.run(["/usr/bin/satty", "--filename", "-", *sys.argv[1:]], input=png, check=True)


if __name__ == "__main__":
    main()
