#!/usr/bin/env python3
"""Seated ring-position pilot and optional reversible wallpaper crossfade."""
import argparse, random, re, shutil, signal, subprocess, time
from pathlib import Path
from statistics import median
from gesture_test import capture
from ring_vault import ADDR, scanner

ART=Path(__file__).resolve().with_name("signal-black.png")
PAT=re.compile(r"^(?:.*?:\s+)?([^:\s]+):\s+\d+x\d+.*?currently displaying:\s*image:\s*(.*?)\s*$",re.I)

def classify(value, model):
    if value is None or not model:return None
    cut,sign=model
    x=(value-cut)*sign
    return True if x>=1.5 else False if x<=-1.5 else None

def calibrate(data):
    if any(x is None for v in data.values() for x in v):return None
    a,b=median(data[True]),median(data[False])
    return ((a+b)/2,1 if a>b else -1) if abs(a-b)>=6 else None

def held_out(data,model):
    return bool(model and all(classify(x,model) is label for label, vals in data.items() for x in vals))

class Gate:
    def __init__(self):
        self.last=None;self.count=0;self.away=False;self.active=False
    def step(self, seen):
        self.count=self.count+1 if self.last is seen else 1
        self.last=seen
        if self.count<2:return
        if seen is None:
            self.away=False
            if self.active:self.active=False;return "restore"
        if seen is False:
            self.away=True
            if self.active:self.active=False;return "restore"
        if seen is True and self.away and not self.active:
            self.active=True;return "fade"

def parse_query(text):
    return {m[1]:Path(m[2]).expanduser() for line in text.splitlines() if (m:=PAT.match(line))}

def terminal(*args):
    return subprocess.run(args,check=True,text=True,capture_output=True,timeout=5).stdout

class Wall:
    def __init__(self,output):
        self.changed=False
        for program in ("awww","swww"):
            if not (exe:=shutil.which(program)):continue
            self.exe=exe
            try: images=parse_query(terminal(exe,"query"))
            except (OSError,subprocess.SubprocessError):continue
            if images:break
        else:raise ValueError("No running awww/swww with an image wallpaper. Run without --apply for the signal test.")
        if output is None:
            if len(images)!=1:raise ValueError("More than one image output: choose one with --output.")
            output=next(iter(images))
        before=images.get(output)
        if not before or not before.is_absolute() or not before.is_file() or not ART.is_file():
            raise ValueError("Couldn't verify the current wallpaper file or the demo art. Nothing changed.")
        self.output=output;self.before=before.resolve()
        if self.before==ART:raise ValueError("The demo wallpaper is already active.")
    def current(self):
        return parse_query(terminal(self.exe,"query")).get(self.output,Path("/")).resolve()
    def set(self,p):
        terminal(self.exe,"img","-o",self.output,str(p),"--transition-type","fade","--transition-duration","1.25","--transition-fps","60")
    def fade(self):
        if self.current()!=self.before:raise ValueError("The wallpaper changed elsewhere. Stopping without overwriting it.")
        self.changed=True
        self.set(ART)
    def restore(self):
        if not self.changed:return
        if self.current()==ART:
            self.set(self.before)
            print("Restored the original wallpaper.",flush=True)
        self.changed=False

def collect(q,address,hold):
    results={True:[],False:[]};order=[True,False]*3
    random.SystemRandom().shuffle(order)
    for n,on in enumerate(order,1):
        position="on the keyboard" if on else "in your lap"
        print(f"{n}/6: Put your ring hand {position}. Hold still, no typing.",flush=True)
        capture(q,address,time.monotonic(),2)
        readings=capture(q,address,time.monotonic(),hold)
        value=median(readings) if len(readings)>=2 else None
        results[on].append(value)
        report=f"{value:g} dBm" if value is not None else "too sparse"
        print(f"  {len(readings)} updates · {report}",flush=True)
    return results

def run(a,wall):
    address=a.address.upper()
    with scanner(12*(a.hold+2)+a.watch+12) as q:
        print("Stay in your usual seated position. Keep Ring 4 away. Six calibration holds first.",flush=True)
        data=collect(q,address,a.hold)
        model=calibrate(data)
        if not model:
            print("INCONCLUSIVE: too few readings or less than 6 dB between median positions. Nothing changed.")
            return
        print("Now six independent holds to check the calibration.",flush=True)
        check=collect(q,address,a.hold)
        for on,vals in check.items():
            results=[classify(v,model) for v in vals]
            print(f"CHECK {'keyboard' if on else 'lap'}: {sum(x is on for x in results)}/3 correct, {results.count(None)} uncertain",flush=True)
        if not held_out(check,model):
            print("NOT READY: the check did not separate both positions. Nothing changed.")
            return
        print("PILOT PASS. Start with hand in lap, then rest it on the keys. Ctrl+C stops.",flush=True)
        gate=Gate();deadline=time.monotonic()+a.watch
        while time.monotonic()+2<deadline:
            samples=capture(q,address,time.monotonic(),2)
            action=gate.step(classify(median(samples) if samples else None,model))
            if action=="fade":
                if wall:wall.fade()
                print("KEYBOARD: crossfade requested." if wall else "KEYBOARD: would crossfade (dry run).",flush=True)
            if action=="restore":
                if wall:wall.restore()
                else:print("AWAY or signal lost: would restore.",flush=True)

def self_test():
    model=calibrate({True:[-65,-64,-67],False:[-80,-81,-83]})
    assert held_out({True:[-65,-68,-66],False:[-82,-79,-80]},model)
    assert not held_out({True:[-65,-68,-66],False:[-65,None,-80]},model)
    assert calibrate({True:[-75,-76,-77],False:[-78,-79,-80]}) is None
    assert classify(-85,calibrate({True:[-85,-84,-86],False:[-66,-68,-70]})) is True
    g=Gate()
    assert [g.step(v) for v in [True,True,False,False,True,True,True,None,None,True,True]]==[None,None,None,None,None,"fade",None,None,"restore",None,None]
    assert list(parse_query("namespace: eDP-1: 2736x1824, scale: 2, currently displaying: image: /tmp/original art.png"))==["eDP-1"]
    import tempfile
    from unittest.mock import patch
    with tempfile.TemporaryDirectory() as temp:
        saved=Path(temp)/"old.png";saved.touch(); current=[saved];changes=[]
        def calls(*argv):
            if argv[1]=="query":return f"eDP-1: 2736x1824, scale: 2, currently displaying: image: {current[0]}"
            assert argv[2:4]==("-o","eDP-1") and argv[5:]==("--transition-type","fade","--transition-duration","1.25","--transition-fps","60")
            current[0]=Path(argv[4]);changes.append(current[0])
        with patch(__name__+".terminal",calls),patch("shutil.which",return_value="/fixture/awww"):
            w=Wall(None);w.fade();w.restore()
            assert changes==[ART,saved]
    print("PASS: held-out gate, reversed polarity, sparse signal, one fade per approach, and mock restore.")

def main():
    p=argparse.ArgumentParser(description=__doc__);m=p.add_mutually_exclusive_group(required=True)
    m.add_argument("--address");m.add_argument("--self-test",action="store_true")
    p.add_argument("--apply",action="store_true");p.add_argument("--output");p.add_argument("--hold",type=int,default=6);p.add_argument("--watch",type=int,default=90)
    a=p.parse_args()
    if a.self_test:self_test();return
    if not re.fullmatch(ADDR,a.address,re.I) or not 4<=a.hold<=10 or not 15<=a.watch<=150:p.error("Use your ring address, hold 4–10 seconds, watch 15–150 seconds.")
    signal.signal(signal.SIGTERM,signal.default_int_handler)
    wall=None
    try:
        if a.apply:wall=Wall(a.output)
        run(a,wall)
    except KeyboardInterrupt:print("\nStopped.")
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as e:p.exit(1,f"Demo stopped: {e}\n")
    finally:
        if wall:
            try:wall.restore()
            except (OSError,subprocess.SubprocessError):print(f"Automatic restore failed. Original image: {wall.before}",flush=True)

if __name__=="__main__":main()
