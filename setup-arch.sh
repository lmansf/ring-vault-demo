#!/usr/bin/env bash
set -euo pipefail

mode="${1:---check}"
if [[ $# -gt 1 || ( "$mode" != --check && "$mode" != --install ) ]]; then
    printf 'Usage: bash setup-arch.sh [--check|--install]\n' >&2
    exit 2
fi

if [[ "$mode" == --install ]]; then
    for cmd in pacman sudo systemctl; do
        command -v "$cmd" >/dev/null || { printf 'Missing %s; this install path needs pacman and systemd.\n' "$cmd" >&2; exit 1; }
    done
    sudo pacman -S --needed python coreutils bluez bluez-utils
    sudo systemctl start bluetooth.service
fi

missing=0
for cmd in python3 stdbuf timeout bluetoothctl; do
    if ! command -v "$cmd" >/dev/null; then
        printf 'Missing: %s\n' "$cmd" >&2
        missing=1
    fi
done
if (( missing )); then
    printf 'On Arch/BlackArch with systemd, run: bash setup-arch.sh --install\n' >&2
    exit 1
fi
if ! status=$(LC_ALL=C timeout 8 bluetoothctl show 2>&1) || ! grep -q '^Controller ' <<<"$status"; then
    printf 'No Bluetooth controller visible. Check bluetooth.service and rfkill list.\n' >&2
    exit 1
fi
if ! grep -Eq '^[[:space:]]*Powered: yes' <<<"$status"; then
    printf 'Controller found but not powered. Turn on Bluetooth, then rerun this check.\n' >&2
    exit 1
fi
printf 'Bluetooth controller is powered. Next: python3 ring_vault.py discover --seconds 45\n'
