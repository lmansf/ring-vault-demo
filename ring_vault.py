#!/usr/bin/env python3
"""Ring Vault Demo One. Ordinary BlueZ discovery; never pairs or connects."""
import argparse
from collections import deque
from contextlib import contextmanager
import os
from pathlib import Path
import queue
import re
import shutil
import subprocess
import tempfile
import threading
import time

ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
ADDR = r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}"
EVENT = re.compile(r"\[(NEW|CHG|DEL)\]\s+Device\s+(" + ADDR + r")(?:\s+(.*))?$", re.I)
RSSI = re.compile(r"^RSSI:\s*(?:-?\d+|0x[0-9a-f]+(?:\s*\(-?\d+\))?)$", re.I)
OURA = re.compile(r"\bOura\b", re.I)
NAME = re.compile(r"^(?:Name:|Alias:)\s*", re.I)

def event(line):
    m = EVENT.search(ANSI.sub("", line).strip())
    if not m:
        return None
    action, address, detail = m.groups()
    return action.upper(), address.upper(), detail or ""

class Presence:
    def __init__(self, target, gap=12.0, fast=False):
        self.target = target.upper()
        self.gap = gap
        self.fast = fast
        self.hits = deque(maxlen=2)

    def observe(self, line, now):
        e = event(line)
        if not e or e[1] != self.target:
            return
        action, _, detail = e
        if action == "DEL":
            self.hits.clear()
        # Fast mode needs a signal measurement, not a name or cached device announcement.
        measured = action == "CHG" and RSSI.fullmatch(detail)
        if measured or (action == "NEW" and not self.fast):
            if self.hits and now - self.hits[-1] >= self.gap:
                self.hits.clear()
            if not self.hits or now - self.hits[-1] >= 0.4:
                self.hits.append(now)

    def visible(self, now):
        return len(self.hits) >= (1 if self.fast else 2) and now - self.hits[-1] < self.gap

class DummyVault:
    def __init__(self, root):
        self.link = root / "Ring Vault"
        self.payload = root / ".demo-files"
        self.payload.mkdir(mode=0o700)
        (self.payload / "Field note.txt").write_text("You found the Ring Vault. These are dummy files.\n", encoding="utf-8")
        self.shown = False

    def set_visible(self, value):
        if value == self.shown:
            return False
        if value:
            self.link.symlink_to(self.payload.name, target_is_directory=True)
        else:
            self.link.unlink(missing_ok=True)
        self.shown = value
        return True

@contextmanager
def scanner(seconds):
    for program in ("bluetoothctl", "stdbuf"):
        if not shutil.which(program):
            raise RuntimeError("Missing " + program + ". See README.md for Linux prerequisites.")
    process = subprocess.Popen(
        ["stdbuf", "-oL", "bluetoothctl", "--timeout", str(seconds), "scan", "le"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        env={**os.environ, "LC_ALL": "C"}, bufsize=1,
    )
    updates = queue.Queue(maxsize=2048)
    def receive():
        for line in process.stdout:
            try:
                updates.put_nowait((time.monotonic(), line))
            except queue.Full:
                return
        try:
            updates.put_nowait((time.monotonic(), None))
        except queue.Full:
            pass
    reader = threading.Thread(target=receive, daemon=True)
    reader.start()
    try:
        yield updates
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        reader.join(timeout=2)
        process.stdout.close()

def scan(mode, duration, address=None, gap=12.0, fast=False):
    print("Ordinary BLE discovery only. No pairing, firmware changes, or sensor reads.", flush=True)
    tracker = Presence(address, gap, fast) if address else None
    named = set()
    seen = False
    started = False
    with tempfile.TemporaryDirectory(prefix="ring-vault-demo-") as temp:
        vault = DummyVault(Path(temp)) if tracker else None
        if vault:
            print(f"Demo folder to watch: {temp}\nHIDDEN (dummy files only)", flush=True)
        deadline = time.monotonic() + duration + 4
        try:
            with scanner(duration) as updates:
                while time.monotonic() < deadline:
                    try:
                        when, line = updates.get(timeout=0.25)
                    except queue.Empty:
                        when, line = time.monotonic(), ""
                    if line is None:
                        break
                    low = line.lower()
                    if "discovery started" in low:
                        started = True
                    if any(x in low for x in ("failed to start discovery", "no default controller", "org.bluez.error", "dbus_connection")):
                        raise RuntimeError("BlueZ discovery could not run. Verify Bluetooth is enabled and your account can use it.")
                    e = event(line)
                    if mode == "discover" and e and ((e[0] == "NEW" and OURA.search(e[2])) or (e[0] == "CHG" and NAME.match(e[2]) and OURA.search(e[2]))) and e[1] not in named:
                        named.add(e[1])
                        print(f"Oura candidate: {e[1]} ({NAME.sub('', e[2])})", flush=True)
                    if tracker:
                        tracker.observe(line, when)
                        if vault.set_visible(tracker.visible(time.monotonic())):
                            seen |= vault.shown
                            print("REVEALED: " + str(vault.link) if vault.shown else "HIDDEN (signal expired or lost)", flush=True)
                if not (started or named or seen):
                    raise RuntimeError("No confirmation that discovery started. Check bluetoothctl show and try again.")
        finally:
            if vault and vault.set_visible(False):
                print("HIDDEN (scan ended)", flush=True)
    if mode == "discover":
        print(f"{len(named)} Oura candidate(s) observed. Only use the address you confirmed is your ring.")
    elif not seen:
        print("No fresh signal measurements from the selected ring. Nothing was revealed." if fast
              else "No repeated fresh sightings of the selected ring. Nothing was revealed.")

def self_test():
    target = "AA:BB:CC:DD:EE:FF"
    tracker = Presence(target)
    first = f"[NEW] Device {target} Oura Ring Gen3"
    second = f"[CHG] Device {target} RSSI: -95"
    with tempfile.TemporaryDirectory(prefix="ring-vault-test-") as root:
        vault = DummyVault(Path(root))
        assert not vault.link.exists()
        tracker.observe(first.replace(target, "11:22:33:44:55:66"), 0)
        tracker.observe(f"[CHG] Device {target} Name: Oura Ring Gen3", 0.2)
        assert not tracker.hits
        tracker.observe(first, 1)
        tracker.observe(second, 1.1)
        assert not tracker.visible(1.1)
        tracker.observe(second, 2)
        assert vault.set_visible(tracker.visible(2))
        assert vault.link.is_symlink() and (vault.link / "Field note.txt").is_file()
        assert tracker.visible(13.9)
        assert vault.set_visible(tracker.visible(14))
        assert not vault.link.exists() and (vault.payload / "Field note.txt").is_file()
        tracker.observe(first, 20)
        assert not tracker.visible(20)
        tracker.observe(second, 21)
        assert vault.set_visible(tracker.visible(21))
        tracker.observe(f"[DEL] Device {target} Oura Ring Gen3", 22)
        assert vault.set_visible(tracker.visible(22))
        assert not vault.link.exists()
        assert event("\x1b[0;92m" + first + "\x1b[0m")[1] == target
        fast = Presence(target, fast=True)
        fast.observe(first, 30)
        fast.observe(f"[CHG] Device {target} RSSI: nil", 30.1)
        fast.observe(second.replace(target, "11:22:33:44:55:66"), 30.2)
        assert not fast.visible(30.2)
        fast.observe(second, 31)
        assert vault.set_visible(fast.visible(31))
        assert vault.set_visible(fast.visible(43))
        fast.observe(f"[CHG] Device {target} RSSI: 0xffffffa1 (-95)", 44)
        assert vault.set_visible(fast.visible(44))
        fast.observe(f"[DEL] Device {target}", 45)
        assert vault.set_visible(fast.visible(45))
    print("PASS: fast mode reveals on the first measured signal, ignores other and name-only events, and hides on timeout or removal.")
    print("PASS: starts hidden, ignores other devices and name-only events, debounces repeated sightings, reveals real dummy shortcut, tolerates a gap, hides on timeout or loss, and cleans up.")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    subs = p.add_subparsers(dest="command", required=True)
    discover = subs.add_parser("discover", help="list only Oura-named candidates")
    discover.add_argument("--seconds", type=int, default=45)
    watch = subs.add_parser("watch", help="watch a specific ring you own")
    watch.add_argument("--address", required=True)
    watch.add_argument("--seconds", type=int, default=90)
    watch.add_argument("--gap", type=float, default=12)
    watch.add_argument("--fast", action="store_true", help="reveal on the first measured signal instead of waiting for two sightings")
    subs.add_parser("self-test", help="exercise dummy folder with synthetic events")
    args = p.parse_args()
    if args.command == "self-test":
        self_test()
        return 0
    if not 5 <= args.seconds <= 300:
        p.error("--seconds must be 5–300")
    if args.command == "watch" and (not re.fullmatch(ADDR, args.address, re.I) or not 3 <= args.gap <= 60):
        p.error("Specify a Bluetooth address and a gap of 3–60 seconds.")
    try:
        scan(args.command, args.seconds, getattr(args, "address", None), getattr(args, "gap", 12), getattr(args, "fast", False))
    except KeyboardInterrupt:
        print("\nStopped.")
    except (OSError, RuntimeError) as exc:
        print(f"Could not run the demo: {exc}")
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
