#!/usr/bin/env python3
"""Temporary GTK3 Wayland backdrop; never touches wallpaper config or other processes."""
import argparse
import json
import shutil
import subprocess
from pathlib import Path
import signal
import sys
import time

def monitor_for(display, requested):
    monitors=[display.get_monitor(i) for i in range(display.get_n_monitors())]
    if len(monitors)==1 and not requested:return monitors[0]
    ctl=shutil.which("hyprctl")
    if not ctl:raise RuntimeError("Couldn't identify the target monitor.")
    try: outputs=json.loads(subprocess.check_output([ctl,"monitors","-j"],text=True,timeout=3))
    except (OSError,subprocess.SubprocessError,ValueError) as e:
        raise RuntimeError("Couldn't identify the target monitor.") from e
    targets=[o for o in outputs if o.get("name")==requested] if requested else [
        o for o in outputs if o.get("name","").startswith(("eDP-","LVDS-","DSI-"))]
    if len(targets)!=1:raise RuntimeError("Choose one monitor with --output. Nothing changed.")
    o=targets[0]
    matched=[m for m in monitors if (m.get_geometry().x,m.get_geometry().y)==(o.get("x"),o.get("y"))]
    if len(matched)!=1:raise RuntimeError("Couldn't uniquely match the output.")
    return matched[0]

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--probe",action="store_true")
    parser.add_argument("--output")
    a=parser.parse_args()
    try:
        import cairo
        import gi
        gi.require_version("Gtk","3.0")
        gi.require_version("GtkLayerShell","0.1")
        from gi.repository import Gtk, Gdk, GdkPixbuf, GLib, GtkLayerShell as Layer
        ok,_=Gtk.init_check()
        display=Gdk.Display.get_default()
        if not ok or display is None or not Layer.is_supported():
            raise RuntimeError("The desktop doesn't expose GTK Wayland background layers.")
        monitor=monitor_for(display,a.output)
        screen=Gdk.Screen.get_default()
        visual=screen.get_rgba_visual()
        if visual is None:
            raise RuntimeError("The display doesn't expose transparency.")
        if a.probe:
            print("GTK Wayland fade available.")
            return 0
        image=GdkPixbuf.Pixbuf.new_from_file(str(Path(__file__).resolve().with_name("signal-black.png")))
    except (ImportError,ValueError,RuntimeError) as exc:
        print(str(exc),file=sys.stderr)
        return 1

    window=Gtk.Window()
    window.set_visual(visual)
    window.set_app_paintable(True)
    provider=Gtk.CssProvider()
    provider.load_from_data(b"window {background: transparent;} drawingarea {background: transparent;}")
    window.get_style_context().add_provider(provider,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    Layer.init_for_window(window)
    Layer.set_monitor(window,monitor)
    Layer.set_layer(window,Layer.Layer.BOTTOM)
    Layer.set_keyboard_mode(window,Layer.KeyboardMode.NONE)
    Layer.set_exclusive_zone(window,-1)
    for side in (Layer.Edge.TOP,Layer.Edge.RIGHT,Layer.Edge.BOTTOM,Layer.Edge.LEFT):
        Layer.set_anchor(window,side,True)
    view=Gtk.DrawingArea()
    view.get_style_context().add_provider(provider,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    window.add(view)
    began=time.monotonic()
    ending=None

    def leave(*_):
        nonlocal ending
        if ending is None:ending=time.monotonic()
        return False

    def smooth(x):
        x=max(0,min(1,x))
        return x*x*(3-2*x)

    def draw(w,cr):
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0,0,0,0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        now=time.monotonic()
        alpha=smooth((now-began)/1.25) if ending is None else smooth((ending-began)/1.25)*(1-smooth((now-ending)/1.25))
        width,height=w.get_allocated_width(),w.get_allocated_height()
        iw,ih=image.get_width(),image.get_height()
        scale=max(width/iw,height/ih)
        cr.translate((width-iw*scale)/2,(height-ih*scale)/2)
        cr.scale(scale,scale)
        Gdk.cairo_set_source_pixbuf(cr,image,0,0)
        cr.paint_with_alpha(alpha)
        return True

    def mapped(*_):
        window.get_window().input_shape_combine_region(cairo.Region(),0,0)
        print("READY",flush=True)
        return False

    def tick():
        if ending is not None and time.monotonic()-ending>=1.3:
            Gtk.main_quit()
            return False
        if ending is not None or time.monotonic()-began<=1.35:view.queue_draw()
        return True

    view.connect("draw",draw)
    window.connect("map-event",mapped)
    window.connect("destroy",lambda *_:Gtk.main_quit())
    GLib.io_add_watch(sys.stdin.fileno(),GLib.PRIORITY_DEFAULT,GLib.IOCondition.HUP|GLib.IOCondition.ERR|GLib.IOCondition.IN,leave)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT,signal.SIGTERM,leave)
    GLib.timeout_add_seconds(180,leave)
    GLib.timeout_add(16,tick)
    window.show_all()
    Gtk.main()
    return 0

if __name__=="__main__":raise SystemExit(main())
