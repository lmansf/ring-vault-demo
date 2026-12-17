#!/usr/bin/env python3
"""Open a generated dummy folder once after a reach-hold-pull RSSI pattern."""
import argparse
import collections
import queue
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from statistics import median

from gesture_test import sample
from ring_vault import ADDR, DummyVault, event, scanner

class Pull:
    def __init__(self, delta=8, responsive=False):
        self.delta=delta
        self.responsive=responsive
        self.required=1 if responsive else 2
        self.gap=18 if responsive else 8
        self.arm_window=20 if responsive else 12
        self.reset()

    def reset(self):
        self.base=collections.deque(maxlen=5)
        self.high=collections.deque(maxlen=3)
        self.low_since=None
        self.armed=None
        self.last=None
        self.finished=False

    def read(self, t, rssi):
        if self.finished:
            return
        if self.last is not None and (t-self.last>self.gap or
                                      (self.armed is not None and t-self.armed>self.arm_window)):
            self.reset()
        self.last=t
        if len(self.base)<self.required:
            self.base.append(rssi)
            if len(self.base)==self.required: return "READY"
            return
        baseline=median(self.base)
        if self.armed is None:
            if rssi<baseline+self.delta:
                self.high.clear()
                self.base.append(rssi)
                return
            self.high.append((t,rssi))
            if len(self.high)>=self.required and (self.responsive or t-self.high[0][0]>=.35):
                self.armed=t
                return "ARMED"
            return
        peak=median(v for _,v in self.high)
        if peak-rssi>=self.delta and rssi<=baseline+3:
            if self.responsive or (self.low_since is not None and t-self.low_since>=.35):
                self.finished=True
                return "PULL"
            if self.low_since is None:
                self.low_since=t
        else:
            self.low_since=None

class Fluid:
    """A bounded low–high–low pattern; one state transition, no hold prompts."""
    def __init__(self, delta=8):
        self.delta=delta
        self.reset()

    def reset(self):
        self.recent=collections.deque(maxlen=64)
        self.started=None
        self.finished=False

    def read(self,t,rssi):
        if self.finished:return
        while self.recent and t-self.recent[0][0]>3.2:
            self.recent.popleft()
        for i,(peak_time,peak) in enumerate(self.recent):
            if t-peak_time<.12 or peak-rssi<self.delta:
                continue
            for start_time,start in list(self.recent)[:i]:
                if peak_time-start_time>=.12 and peak-start>=self.delta and abs(start-rssi)<=8:
                    self.finished=True
                    return "PULL"
        self.recent.append((t,rssi))
        if self.started is None:
            self.started=t
            return "READY"


def self_test():
    p=Pull()
    assert p.read(0,-81) is None and p.read(1,-79)=="READY"
    assert p.read(2,-79) is None and p.read(3,-68) is None
    assert p.read(4,-68)=="ARMED"
    assert p.read(5,-67) is None
    assert p.read(6,-80) is None
    assert p.read(7,-80)=="PULL" and p.read(8,-83) is None
    p=Pull()
    for i,v in enumerate((-80,-81,-70,-81,-80,-80,-79)): assert p.read(i,v)!="PULL"
    p=Pull()
    for i,v in enumerate((-81,-80,-68,-68)): p.read(i,v)
    assert p.read(20,-81) is None and p.read(21,-80)=="READY"
    p=Pull(5, responsive=True)
    assert p.read(0,-80)=="READY" and p.read(6,-77) is None
    assert p.read(12,-70)=="ARMED" and p.read(19,-79)=="PULL"
    p=Pull(5, responsive=True)
    assert p.read(0,-80)=="READY" and p.read(6,-71)=="ARMED"
    assert p.read(26,-79)=="READY" and not p.finished
    for trace in ([(2.3,-77),(2.9,-68),(3.2,-84)],
                  [(.2,-62),(1.9,-72),(2.7,-81),(4.3,-66),(5.1,-74)]):
        f=Fluid()
        assert [f.read(*sample) for sample in trace][-1]=="PULL"
    for trace in ([(0,-80),(.4,-66),(.8,-65)],[(0,-80),(1,-68),(4,-80)],
                  [(0,-80),(.6,-65),(.8,-100)],[(0,-80),(.6,-78),(.8,-80)]):
        f=Fluid()
        assert all(f.read(*sample)!="PULL" for sample in trace)
    print("PASS: both observed patterns replay; steady, stale, and one-way movements do not trigger.")

def observe(address, seconds, delta, responsive=False, trace=False, fluid=False):
    detector=Fluid(delta) if fluid else Pull(delta,responsive)
    begun=time.monotonic()
    count=0
    stage="waiting for READY"
    best_rise=0.0
    widest_gap=0.0
    previous=None
    print("Keep the Gen 3 at a comfortable starting distance, in range. Wait for READY.",flush=True)
    deadline=time.monotonic()+seconds
    with scanner(seconds) as updates:
        while (remain:=deadline-time.monotonic())>0:
            try:
                t,line=updates.get(timeout=min(.25,remain))
            except queue.Empty:
                continue
            if line is None:
                break
            if any(e in line.lower() for e in ("failed to start discovery","no default controller","org.bluez.error")):
                raise RuntimeError("Bluetooth scan failed. Check Bluetooth and stop other scans.")
            e=event(line)
            if e and e[:2]==("DEL",address):
                detector.reset()
                print("Signal lost. Return to the starting spot and wait for READY.",flush=True)
            if (v:=sample(line,address)) is None:
                continue
            count+=1
            if previous is not None:
                widest_gap=max(widest_gap,t-previous)
            previous=t
            baseline=([val for when,val in detector.recent if t-when<=3.2]
                      if fluid else list(detector.base))
            if baseline:
                best_rise=max(best_rise,v-min(baseline) if fluid else v-median(baseline))
            result=detector.read(t,v)
            if trace:
                current=f"{median(baseline):g}" if baseline else "—"
                print(f"{t-begun:5.1f}s · {v:+d} dBm · recent median {current} dBm",flush=True)
            if result:
                stage=result
            if result=="READY":
                print("READY: reach and pull back in one smooth motion." if fluid else
                      "READY: reach toward the Surface and hold there.",flush=True)
            if result=="ARMED":print("ARMED: pull your hand back to the starting spot and hold.",flush=True)
            if result=="PULL":return True
    print(f"Signal summary: {count} RSSI updates; widest gap {widest_gap:.1f}s;"
          f" best rise {best_rise:g} dB (needs {delta}); last cue: {stage}.",flush=True)
    return False

def main():
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--address")
    mode.add_argument("--self-test",action="store_true")
    p.add_argument("--seconds",type=int,default=90)
    p.add_argument("--delta",type=int,help="required rise and drop in dB (5–20)")
    style=p.add_mutually_exclusive_group()
    style.add_argument("--responsive",action="store_true",help="use one reading per stage and a 5 dB threshold by default; dummy-only")
    style.add_argument("--fluid",action="store_true",help="look for a continuous rise and fall with no hold prompts")
    p.add_argument("--file-manager",help="optional file manager executable instead of xdg-open")
    p.add_argument("--trace",action="store_true",help="show selected ring RSSI in this terminal only")
    p.add_argument("--no-open",action="store_true",help="reveal the path without launching the file manager")
    a=p.parse_args()
    if a.self_test:self_test();return 0
    delta=a.delta if a.delta is not None else (5 if a.responsive else 8)
    if not re.fullmatch(ADDR,a.address,re.I) or not 10<=a.seconds<=300 or not 5<=delta<=20:
        p.error("Specify a full address, 10–300 seconds, and delta 5–20.")
    try:
        if not observe(a.address.upper(),a.seconds,delta,a.responsive,a.trace,a.fluid):
            print("No confirmed pull; the vault stayed hidden. If READY or ARMED never appeared, Bluetooth updates may be too sparse.")
            return 0
        with tempfile.TemporaryDirectory(prefix="ring-pull-demo-") as root:
            vault=DummyVault(Path(root))
            vault.set_visible(True)
            print(f"PULL DETECTED — dummy Ring Vault: {vault.link}",flush=True)
            if not a.no_open:
                opener=shutil.which(a.file_manager or "xdg-open")
                if opener is None:
                    print("No folder opener found. Open the printed path manually.",flush=True)
                else:
                    try:
                        proc=subprocess.Popen([opener,str(vault.link)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
                        try:
                            status=proc.wait(timeout=.6)
                        except subprocess.TimeoutExpired:
                            status=None
                        print("File manager launch requested." if status in (None,0) else
                              f"Folder opener exited with status {status}. Try --file-manager with your file manager's command.",flush=True)
                    except OSError:
                        print("Couldn't start the folder opener. Open the printed path manually.",flush=True)
            try:input("Press Enter here when done to remove the dummy vault. ")
            except EOFError:pass
    except KeyboardInterrupt:
        print("\nStopped.")
    except (OSError,RuntimeError) as ex:
        p.exit(1,f"Pull demo stopped: {ex}\n")
    return 0

if __name__=="__main__":raise SystemExit(main())
