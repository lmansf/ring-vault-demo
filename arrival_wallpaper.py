#!/usr/bin/env python3
"""Test the transition onto the keyboard, then optionally crossfade a wallpaper."""
import argparse
import random
import re
import signal
import subprocess
import time
from statistics import median

from gesture_test import capture
from keyboard_wallpaper import ART
from wallpaper_preview import choose_wall
from ring_vault import ADDR, scanner


def peak(trial, sign):
    start, readings=trial
    return max((sign*(x-start) for x in readings),default=None)


def train(keyboard, controls):
    if any(not values for _,values in keyboard+controls):
        return None
    for sign in (1,-1):
        hits=[peak(t,sign) for t in keyboard]
        noise=max(peak(t,sign) for t in controls)
        floor=min(hits)
        if floor>=6 and floor>=noise+4:
            return sign,max(5,(floor+max(noise,0))/2)
    return None


def validate(model, keyboard, controls):
    if not model or any(not values for _,values in keyboard+controls):
        return False
    sign,threshold=model
    return all(peak(t,sign)>=threshold for t in keyboard) and all(peak(t,sign)<threshold for t in controls)


def trial(q,address,on):
    print("Start with your ring hand resting in your lap.",flush=True)
    baseline=capture(q,address,time.monotonic(),6)
    if not baseline:
        raise RuntimeError("No fresh ring reading in the start position. Check the Gen 3 address and retry closer. No wallpaper changed.")
    before=median(baseline)
    print("NOW: move your ring hand onto the keyboard." if on else
          "NOW: move your ring hand in your lap, away from the keyboard.",flush=True)
    values=capture(q,address,time.monotonic(),4)
    print(f"  {len(values)} readings during movement.",flush=True)
    return before,values


def block(q,address):
    ops=[True,False]*2
    random.SystemRandom().shuffle(ops)
    out={True:[],False:[]}
    for k in ops:out[k].append(trial(q,address,k))
    return out


def run(a,wall):
    address=a.address.upper()
    with scanner(106) as q:
        print("Keep the Ring 4 away. Sit normally. This run saves no readings.",flush=True)
        print("Learning: two keyboard moves and two control moves.",flush=True)
        learned=block(q,address)
        model=train(learned[True],learned[False])
        if not model:
            print("INCONCLUSIVE: movement signals were sparse or too similar. Wallpaper unchanged.")
            return
        print("Independent check: two new keyboard and two new control moves.",flush=True)
        check=block(q,address)
        if not validate(model,check[True],check[False]):
            print("NOT READY: the check did not separate keyboard moves from controls. Wallpaper unchanged.")
            return
        print("PILOT PASS: one final arrival demonstration.",flush=True)
        attempt=trial(q,address,True)
        if not attempt[1] or peak(attempt,model[0])<model[1]:
            print("Final arrival not detected. Wallpaper unchanged.")
            return
    if wall:
        wall.fade()
        print("Keyboard arrival detected. Crossfaded to Signal / Black.",flush=True)
        try:input("Press Enter to fade back to your original wallpaper. ")
        except EOFError:pass
    else:print("Keyboard arrival detected. Would crossfade now (dry run).")


def self_test():
    k=[(-80,[-68,-66]),(-78,[-66])]
    c=[(-80,[-81,-77]),(-78,[-77])]
    m=train(k,c);assert m and validate(m,k,c)
    assert not validate(m,k,[(-80,[-65]),c[1]])
    assert not validate(m,k,[(-80,[]),c[1]])
    assert train(k,[(x,[-63]) for x,_ in c]) is None
    inverse=train([(-64,[-79]),(-63,[-76])],[(-64,[-65]),(-63,[-65])])
    assert inverse and inverse[0]==-1
    print("PASS: detects a repeatable arrival in either direction; rejects overlap, false trips and missing readings.")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    m=p.add_mutually_exclusive_group(required=True)
    m.add_argument("--address");m.add_argument("--self-test",action="store_true")
    p.add_argument("--apply",action="store_true")
    p.add_argument("--output")
    a=p.parse_args()
    if a.self_test:self_test();return
    if not re.fullmatch(ADDR,a.address,re.I):p.error("Use the current Bluetooth address of your Gen 3.")
    signal.signal(signal.SIGTERM,signal.default_int_handler)
    wall=None
    try:
        if a.apply:
            wall,backend=choose_wall(a.output)
            print('Wallpaper backend: '+backend,flush=True)
        run(a,wall)
    except KeyboardInterrupt:
        print("\nStopped.")
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as e:
        p.exit(1,f"Demo stopped: {e}\n")
    finally:
        if wall:
            try:wall.restore()
            except (OSError,subprocess.SubprocessError):print(f"Automatic restore failed. Original image: {getattr(wall, 'before', 'managed by your desktop')}",flush=True)

if __name__=="__main__":main()
