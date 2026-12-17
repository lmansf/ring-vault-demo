#!/usr/bin/env python3
"""Separate, local signer for synthetic Ring Vault challenges only."""
import subprocess
import sys

if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("Usage: demo_signer.py TEST_KEY CHALLENGE REPLY")
    key, challenge, reply = sys.argv[1:]
    raise SystemExit(subprocess.run(
        ["openssl", "pkeyutl", "-sign", "-rawin", "-inkey", key,
         "-in", challenge, "-out", reply], timeout=3, check=False
    ).returncode)
