# Ring Vault Demo One (Linux)

This is a Bluetooth presence experiment using your real Oura Ring Gen 3. It reveals a shortcut to generated dummy files inside an isolated temporary directory. It does not detect charging, authenticate a wearer, decrypt files, touch your desktop login, or pair with the ring.

## Owl and the 2017 Surface Pro

Use Linux with Python 3, GNU coreutils, and a working BlueZ Bluetooth controller. On Arch/BlackArch, bluetoothctl is supplied by bluez-utils and the Bluetooth service by bluez. From the cloned directory, run:

    bash setup-arch.sh --check
    bash setup-arch.sh --install  # only when you want to install prerequisites and start Bluetooth

Installation uses pacman with --needed, does not refresh package databases, and starts Bluetooth for this boot only. It does not enable a startup service or install the demo into your desktop. If pacman reports package or mirror errors, stop and resolve your distro’s update state rather than forcing an install. If there is no controller, check rfkill list and bluetoothctl show. No pip, kernel changes, firmware flashing, or extra hardware are required by the demo itself.

From the extracted folder:

    python3 ring_vault.py self-test
    python3 ring_vault.py discover --seconds 45
    python3 ring_vault.py watch --address YOUR_RING_ADDRESS --seconds 90

Confirm the candidate is your ring using a near/far or same-position lift-and-reseat comparison. Use the address your Linux computer actually sees; it can differ from what the Oura app shows, and if it changes you must discover and confirm it again. The program will not infer ownership by name. Move the powered dock into the open if reception is weak.

Open the printed demo directory in your file manager, not the hidden payload. Two fresh sightings show the Ring Vault shortcut. If fresh sightings stop for 12 seconds, or BlueZ removes the device, the shortcut disappears. Ctrl+C or the scan ending hides it and removes the temporary workspace. Shorter or longer dropout tolerance can be tested with --gap, but no value makes presence a proof of docking or identity.

## Try a faster reveal

    python3 ring_vault.py watch --address YOUR_RING_ADDRESS --seconds 90 --fast

Fast mode reveals the dummy shortcut on the first signal-strength report for the selected address, rather than waiting for two sightings. It ignores name-only announcements and leaves the scan and 12-second default hide timeout unchanged. It cannot speed up the ring's broadcasts, and a single brief sighting can reveal the shortcut. Omit `--fast` to keep the two-sighting check. Try both modes from the same starting spot for a fair comparison.

## Pull updates from GitHub

    bash sync.sh

The sync script only updates a clean main branch from this repository. It stops on local edits, local-only commits, or a different origin. It never pushes, resets, or installs packages. On a clone made before the script was added, run git pull --ff-only once to get it.
