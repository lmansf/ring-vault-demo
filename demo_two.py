#!/usr/bin/env python3
"""Ring Vault Demo Two: an empty folder and separate test signer, no real authentication."""
import argparse
import contextlib
import hmac
import os
from pathlib import Path
import queue
import re
import secrets
import select
import shutil
import subprocess
import sys
import tempfile
import time

from ring_vault import ADDR, Presence, scanner

PASSPHRASE = "owl-demo"  # intentionally public; never enter a real password
NOTE = "Field note.txt"

class TestSigner:
    def __init__(self, root):
        self.key = root / "private.pem"
        self.public = root / "public.pem"
        self.challenge = root / "challenge"
        self.reply = root / "reply"
        self.openssl("genpkey", "-algorithm", "ED25519", "-out", self.key)
        self.openssl("pkey", "-in", self.key, "-pubout", "-out", self.public)

    @staticmethod
    def openssl(*args, check=True):
        return subprocess.run(["openssl", *args], capture_output=True, timeout=3, check=check)

    def fresh(self):
        self.reply.unlink(missing_ok=True)
        self.challenge.write_bytes(b"ring-vault-demo-two:" + secrets.token_bytes(32))

    def sign(self):
        subprocess.run([sys.executable, str(Path(__file__).resolve().with_name("demo_signer.py")),
                        self.key, self.challenge, self.reply], timeout=4, check=True)

    def verify(self):
        return self.reply.is_file() and self.openssl(
            "pkeyutl", "-verify", "-rawin", "-pubin", "-inkey", self.public,
            "-in", self.challenge, "-sigfile", self.reply, check=False
        ).returncode == 0

class Vault:
    def __init__(self, path, signer):
        self.folder = path / "Ring Vault"
        self.signer = signer
        self.unlocked = False

    def notice(self):
        self.folder.mkdir(exist_ok=True, mode=0o700)

    def lock(self, present=False):
        if self.folder.is_dir():
            (self.folder / NOTE).unlink(missing_ok=True)
            if not present:
                self.folder.rmdir()
        self.unlocked = False

    def submit(self, phrase):
        if not hmac.compare_digest(phrase.encode(), PASSPHRASE.encode()):
            return False
        self.signer.fresh()
        self.signer.sign()
        if not self.signer.verify():
            return False
        self.notice()
        (self.folder / NOTE).write_text("This is a dummy file for Ring Vault Demo Two.\n")
        self.unlocked = True
        return True

def self_test(root, vault):
    assert not vault.folder.exists()
    vault.notice()
    assert list(vault.folder.iterdir()) == []
    assert not vault.submit("wrong") and list(vault.folder.iterdir()) == []
    assert vault.submit(PASSPHRASE) and (vault.folder / NOTE).is_file()
    old_reply = vault.signer.reply.read_bytes()
    vault.signer.fresh()
    assert not vault.signer.verify()
    vault.signer.reply.write_bytes(old_reply)
    assert not vault.signer.verify()
    vault.signer.sign()
    assert vault.signer.verify()
    vault.signer.reply.write_bytes(b"x" * 64)
    assert not vault.signer.verify()
    vault.lock()
    assert not vault.folder.exists()
    assert vault.submit(PASSPHRASE)
    vault.lock()
    print("PASS: instant empty folder; bad passphrase rejected; fresh independent signer response accepted; missing, stale and altered replies rejected; lock and no-ring fallback work.")

def run(args, root, vault):
    presence = Presence(args.address, gap=12, fast=True) if args.address else None
    print(f"Open this demo parent folder in your file manager: {root}", flush=True)
    print("Demo passphrase: owl-demo. Type it here to reveal dummy contents; never use a real password.", flush=True)
    print("Type lock to hide contents or quit to end." +
          (" Simulated mode: type near or away to test presence." if not presence else ""), flush=True)
    deadline = time.monotonic() + args.seconds
    if presence and not all(shutil.which(cmd) for cmd in ("bluetoothctl", "stdbuf")):
        print("Bluetooth tools unavailable. The demo passphrase still works.", flush=True)
        source = contextlib.nullcontext()
    else:
        source = scanner(args.seconds) if presence else contextlib.nullcontext()
    with source as updates:
        present = False
        while time.monotonic() < deadline:
            if updates is not None:
                try:
                    when, line = updates.get(timeout=.1)
                except queue.Empty:
                    when, line = time.monotonic(), ""
                if line is None or any(error in line.lower() for error in ("failed to start discovery", "no default controller", "org.bluez.error")):
                    print("Bluetooth unavailable. The demo passphrase still works.", flush=True)
                    updates = None
                    if present:
                        vault.lock()
                        present = False
                else:
                    presence.observe(line, when)
                    fresh = presence.visible(time.monotonic())
                    if fresh and not present:
                        vault.notice()
                        print("RING NEARBY: folder visible." if vault.unlocked else
                              "RING NEARBY: folder visible; enter the demo passphrase.", flush=True)
                    if present and not fresh:
                        vault.lock()
                        print("RING LOST: demo folder hidden.", flush=True)
                    present = fresh
            if select.select([sys.stdin], [], [], 0 if updates is not None else .1)[0]:
                line = sys.stdin.readline()
                if not line or line.strip() == "quit":
                    break
                entry = line.strip()
                if not presence and entry == "near":
                    present = True
                    vault.notice()
                    print("SIMULATED NEAR: empty folder shown.", flush=True)
                elif not presence and entry == "away":
                    present = False
                    vault.lock()
                    print("SIMULATED AWAY: folder hidden.", flush=True)
                elif entry == "lock":
                    vault.lock(present=present)
                    print("LOCKED", flush=True)
                elif entry:
                    try:
                        accepted = vault.submit(entry)
                    except (OSError, subprocess.SubprocessError):
                        accepted = False
                    print("OPEN: test signer verified; dummy contents shown." if accepted else
                          "Not accepted. No new files were revealed.", flush=True)
    vault.lock()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--address", help="watch the current address of your own ring")
    mode.add_argument("--simulate", action="store_true")
    mode.add_argument("--self-test", action="store_true")
    parser.add_argument("--seconds", type=int, default=120)
    args = parser.parse_args()
    if not 5 <= args.seconds <= 300 or (args.address and not re.fullmatch(ADDR, args.address, re.I)):
        parser.error("Use a valid Bluetooth address and a duration of 5–300 seconds.")
    if not shutil.which("openssl"):
        parser.error("Demo Two needs OpenSSL on PATH.")
    os.umask(0o077)
    try:
        with tempfile.TemporaryDirectory(prefix="ring-vault-two-") as public, \
             tempfile.TemporaryDirectory(prefix="ring-vault-signer-") as private:
            root = Path(public)
            vault = Vault(root, TestSigner(Path(private)))
            if args.self_test:
                self_test(root, vault)
            else:
                run(args, root, vault)
    except KeyboardInterrupt:
        print("\nDemo ended; temporary files removed.")
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"Could not run Demo Two: {exc}\n")

if __name__ == "__main__":
    main()
