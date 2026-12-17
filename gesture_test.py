#!/usr/bin/env python3
"""Compare a slow reach-and-pull with control movements using your own ring's RSSI."""
import argparse
import queue
import random
import re
from statistics import median
import time

from ring_vault import ADDR, event, scanner

RSSI = re.compile(r"^RSSI:\s*(?:0x[0-9a-f]+\s*\((-?\d+)\)|(-?\d+))$", re.I)

def sample(line, target):
    item = event(line)
    if not item or item[:2] != ("CHG", target):
        return None
    match = RSSI.fullmatch(item[2])
    if not match:
        return None
    value = int(match[1] or match[2])
    return value if -127 <= value <= 20 else None

def judge(phases):
    if any(len(p) < 2 for p in phases):
        return None, None
    start, middle, finish = map(median, phases)
    contrast = min(middle - start, middle - finish)
    return contrast >= 8, contrast

def capture(updates, target, start, seconds):
    out = []
    end = start + seconds
    while (remaining := end - time.monotonic()) > 0:
        try:
            when, line = updates.get(timeout=min(.2, remaining))
        except queue.Empty:
            continue
        if line is None:
            raise RuntimeError("Bluetooth scan ended early. Check Bluetooth and stop other scans.")
        if any(e in line.lower() for e in ("failed to start discovery", "no default controller", "org.bluez.error")):
            raise RuntimeError("BlueZ couldn't start the scan. Check Bluetooth and stop other scans.")
        if start <= when < end and (level := sample(line, target)) is not None:
            out.append(level)
    return out

def run(address, trials, seconds):
    plan = ["gesture"] * trials + ["control"] * trials
    random.SystemRandom().shuffle(plan)
    phases = {
        "gesture": ["START: Hold your ring hand at your starting spot.",
                    "REACH: Bring the ring toward the Surface and hold.",
                    "RETURN: Pull back to the starting spot and hold."],
        "control": ["START: Hold your ring hand at your starting spot.",
                    "CONTROL: Move normally near that spot; don't reach toward the Surface.",
                    "RETURN: Return to the starting pose and hold."]
    }
    results = {"gesture": [], "control": []}
    maxima = len(plan)*3*seconds + 8
    print("Keep the Ring 4 away. Wear your Gen 3 and sit in one spot. Use the same starting distance each time.", flush=True)
    print("Only the chosen ring's signal-strength updates are scored. Nothing is saved or paired.", flush=True)
    with scanner(maxima) as updates:
        capture(updates, address, time.monotonic(), 3)
        for n, kind in enumerate(plan, 1):
            captured = []
            print(f"\nTrial {n}/{len(plan)} · {kind.upper()}", flush=True)
            for pc in phases[kind]:
                print(pc, flush=True)
                captured.append(capture(updates, address, time.monotonic(), seconds))
            hit, contrast = judge(captured)
            counts = "/".join(str(len(p)) for p in captured)
            vals = " / ".join(f"{median(p):g}" if p else "—" for p in captured)
            print(f"Updates {counts}; medians {vals} dBm. " +
                  ("Too sparse to score." if hit is None else
                   f"{'Gesture-like' if hit else 'No gesture-like peak'} ({contrast:+g} dB)."), flush=True)
            results[kind].append(hit)
    print("\nRESULTS · fixed 8 dB peak; minimum 2 updates in each phase")
    for k, data in results.items():
        print(f"{k}: {sum(v is True for v in data)} peaks, {sum(v is False for v in data)} no peak, "
              f"{sum(v is None for v in data)} unscorable / {len(data)} trials")
    print("A small pilot, not an authentication or motion-sensor test. A sparse trial is not a miss.")

def self_test():
    target = "AA:BB:CC:DD:EE:FF"
    assert sample(f"[CHG] Device {target} RSSI: 0xffffffb0 (-80)", target) == -80
    assert sample(f"[CHG] Device {target} RSSI: -65", target) == -65
    assert sample(f"[CHG] Device {target} RSSI: nil", target) is None
    assert sample("[CHG] Device 11:22:33:44:55:66 RSSI: -44", target) is None
    t = time.monotonic()
    q = queue.Queue()
    q.put((t-1, f"[CHG] Device {target} RSSI: -61"))
    q.put((t, f"[CHG] Device {target} RSSI: -81"))
    assert capture(q,target,t,.03) == [-81]
    assert judge([[-81,-80],[-67,-65],[-80,-79]]) == (True,13.5)
    assert judge([[-80,-81],[-78,-81],[-79,-80]]) == (False,0.0)
    assert judge([[-81],[-67,-65],[-80,-79]]) == (None,None)
    print("PASS: target filtering, phase timestamps, RSSI formats, gesture, control, and sparse samples.")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--self-test",action="store_true")
    mode.add_argument("--address")
    p.add_argument("--trials",type=int,default=4,help="trials per condition (1–10)")
    p.add_argument("--phase-seconds",type=int,default=4,help="seconds to hold each pose (3–8)")
    args=p.parse_args()
    if args.self_test:
        self_test()
        return 0
    if not re.fullmatch(ADDR,args.address,re.I) or not 1 <= args.trials <= 10 or not 3 <= args.phase_seconds <= 8:
        p.error("Use your ring's address, 1–10 trials per condition, and 3–8 second phases.")
    try:
        run(args.address.upper(),args.trials,args.phase_seconds)
    except KeyboardInterrupt:
        print("\nStopped; no data saved.")
    except (RuntimeError,OSError) as e:
        p.exit(1,f"Gesture test stopped: {e}\n")
    return 0

if __name__=="__main__": raise SystemExit(main())
