#!/usr/bin/env python3
"""Preview Signal / Black without a ring or changes to desktop settings."""
import argparse
from pathlib import Path
import select
import shutil
import subprocess
import sys
import time

from keyboard_wallpaper import ART, Wall

LAYER=Path(__file__).resolve().with_name("backdrop_layer.py")

class LayerWall:
    def __init__(self,output=None):
        self.command=[sys.executable,str(LAYER)]+(["--output",output] if output else [])
        r=subprocess.run(self.command+["--probe"],capture_output=True,text=True,timeout=5)
        if r.returncode:raise ValueError(r.stderr.strip() or "GTK Wayland fade unavailable.")
        self.process=None
    def fade(self):
        if self.process is not None:return
        self.process=subprocess.Popen(self.command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        if not select.select([self.process.stdout],[],[],4)[0] or self.process.stdout.readline().strip()!=b"READY":
            self.restore()
            raise ValueError("The desktop didn't map the temporary background layer.")
    def restore(self):
        if self.process is None:return
        p,self.process=self.process,None
        p.stdin.close()
        try:p.wait(timeout=3)
        except subprocess.TimeoutExpired:
            p.terminate()
            try:p.wait(timeout=2)
            except subprocess.TimeoutExpired:p.kill();p.wait()
        p.stdout.close()

def choose_wall(output=None):
    try:return Wall(output),"wallpaper service crossfade"
    except (ValueError,OSError,subprocess.SubprocessError):
        return LayerWall(output),"temporary desktop layer crossfade"

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output")
    p.add_argument("--seconds",type=int,default=8)
    p.add_argument("--check",action="store_true",help="report the available backend without showing anything")
    p.add_argument("--cut",action="store_true",help="allow a temporary hard cut via swaybg as a last resort")
    a=p.parse_args()
    if not 2<=a.seconds<=30:p.error("Choose 2–30 seconds.")
    wall=background=None
    try:
        try:wall,backend=choose_wall(a.output)
        except (ValueError,OSError,subprocess.SubprocessError) as e:
            if not a.cut or not (exe:=shutil.which("swaybg")):
                p.exit(1,f"No smooth preview backend: {e}\n")
            if not a.output:
                hypr=shutil.which("hyprctl")
                if not hypr:p.exit(1,"Cut preview needs --output when the sole screen can't be checked.\n")
                import json
                screens=json.loads(subprocess.check_output([hypr,"monitors","-j"],text=True,timeout=3))
                if len(screens)!=1:p.exit(1,"Choose one screen with --output. Nothing was changed.\n")
                a.output=screens[0]["name"]
            backend="temporary swaybg layer (hard cut)"
        print(backend,flush=True)
        if a.check:return
        if wall:wall.fade()
        else:
            background=subprocess.Popen([exe,"-o",a.output,"-i",str(ART),"-m","fill"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            time.sleep(.3)
            if background.poll() is not None:p.exit(1,"Temporary background did not start.\n")
        print(f"Preview requested for {a.seconds} seconds. Ctrl+C closes it early.",flush=True)
        time.sleep(a.seconds)
    except KeyboardInterrupt:
        pass
    finally:
        if wall:wall.restore()
        if background and background.poll() is None:
            background.terminate()
            try:background.wait(timeout=2)
            except subprocess.TimeoutExpired:background.kill();background.wait()
if __name__=="__main__":main()
