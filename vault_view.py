#!/usr/bin/env python3
"""Password-free Ring Vault demo viewer. Generated dummy content only."""
import argparse
import contextlib
import os
from pathlib import Path
import queue
import re
import select
import shutil
import subprocess
import sys
import tempfile
import time

from demo_two import TestSigner
from ring_vault import ADDR, Presence, scanner


def view(args, signer):
    tracker = None if args.simulate else Presence(args.address, gap=args.gap, fast=True)
    present = reading = expired = False
    alternate = sys.stdin.isatty() and sys.stdout.isatty()
    screen = None
    pending = b""
    if alternate:
        print("\x1b[?1049h", end="", flush=True)
    try:
        deadline = time.monotonic() + args.seconds
        source = contextlib.nullcontext() if args.simulate else scanner(args.seconds)
        with source as signals:
            while True:
                if tracker and signals is not None:
                    for _ in range(128):
                        try:
                            when, line = signals.get_nowait()
                        except queue.Empty:
                            break
                        if line is None or any(err in line.lower() for err in
                                               ("failed to start discovery", "no default controller", "org.bluez.error")):
                            signals = None
                            break
                        tracker.observe(line, when)
                    now = time.monotonic()
                    present = signals is not None and now < deadline and tracker.visible(now)
                    expired = signals is None or now >= deadline
                state = "reading" if reading else "near" if present else "ended" if expired else "away"
                if state != screen:
                    screen = state
                    if alternate:
                        print("\x1b[2J\x1b[H", end="")
                    print("RING VAULT • dummy demo", flush=True)
                    if reading:
                        print("Field note.txt\nYou found the Ring Vault.\n\nEnter: leave   Q: quit", flush=True)
                    elif present:
                        print("Ring nearby. Enter: open   Q: quit", flush=True)
                    elif expired:
                        print("Scan ended or unavailable. Restart to check again. Q: quit", flush=True)
                    else:
                        print("Vault hidden. Bring the ring close. Q: quit", flush=True)
                    if args.simulate:
                        print("Simulation: type near or away and press Enter.", flush=True)
                if b"\n" not in pending:
                    if not select.select([sys.stdin], [], [], .08)[0]:
                        continue
                    chunk = os.read(sys.stdin.fileno(), 4096)
                    if not chunk:
                        break
                    pending += chunk
                    if b"\n" not in pending:
                        if len(pending) > 4096:
                            pending = b""
                        continue
                line, pending = pending.split(b"\n", 1)
                entry = line.decode(errors="replace").strip().lower()
                if entry in ("q", "quit"):
                    break
                if args.simulate and entry in ("near", "away"):
                    present = entry == "near"
                elif not entry:
                    if reading:
                        reading = False
                    elif present and (not tracker or (signals is not None and
                                                       time.monotonic() < deadline and
                                                       tracker.visible(time.monotonic()))):
                        try:
                            signer.fresh()
                            signer.sign()
                            if signer.verify():
                                reading = True
                        except (OSError, subprocess.SubprocessError):
                            pass
                        if not reading:
                            print("Demo signer's reply did not verify; vault remains closed.", flush=True)
    finally:
        if alternate:
            print("\x1b[?1049l", end="", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--address", help="fresh Bluetooth address of your ring")
    mode.add_argument("--simulate", action="store_true")
    parser.add_argument("--seconds", type=int, default=120)
    parser.add_argument("--gap", type=float, default=12, help="seconds until the last sighting gets stale")
    args = parser.parse_args()
    if (not 5 <= args.seconds <= 300 or not 3 <= args.gap <= 60 or
            (args.address and not re.fullmatch(ADDR, args.address, re.I))):
        parser.error("Use a valid Bluetooth address, 5–300 seconds, and a gap of 3–60 seconds.")
    if not shutil.which("openssl"):
        parser.error("This demo needs OpenSSL on PATH.")
    os.umask(0o077)
    try:
        with tempfile.TemporaryDirectory(prefix="ring-vault-view-") as root:
            view(args, TestSigner(Path(root)))
    except KeyboardInterrupt:
        pass
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"Could not run the vault viewer: {exc}\n")


if __name__ == "__main__":
    main()
