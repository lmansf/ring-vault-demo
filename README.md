# Ring Vault Demo One (Linux)

This is a Bluetooth presence experiment using your real Oura Ring Gen 3. It reveals a shortcut to generated dummy files inside an isolated temporary directory. It does not detect charging, authenticate a wearer, decrypt files, touch your desktop login, or pair with the ring.

## Owl and the 2017 Surface Pro

Use Linux with Python 3, GNU coreutils, and a working BlueZ Bluetooth controller. On Arch/BlackArch, the bluetoothctl command is supplied by bluez-utils. Existing BlueZ setup must be able to scan from your normal user session; if it cannot, check bluetoothctl show and the desktop Bluetooth controls first. No pip, kernel changes, firmware flashing, or additional hardware required by the demo.

From the extracted folder:

    python3 ring_vault.py self-test
    python3 ring_vault.py discover --seconds 45
    python3 ring_vault.py watch --address YOUR_RING_ADDRESS --seconds 90

Confirm the candidate is your ring using a near/far or same-position lift-and-reseat comparison. Use the address your Linux computer actually sees; it can differ from what the Oura app shows, and if it changes you must discover and confirm it again. The program will not infer ownership by name. Move the powered dock into the open if reception is weak.

Open the printed demo directory in your file manager, not the hidden payload. Two fresh sightings show the Ring Vault shortcut. If fresh sightings stop for 12 seconds, or BlueZ removes the device, the shortcut disappears. Ctrl+C or the scan ending hides it and removes the temporary workspace. Shorter or longer dropout tolerance can be tested with --gap, but no value makes presence a proof of docking or identity.
