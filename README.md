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

## Demo Two: fast cue and dummy passphrase

Requires OpenSSL 3 on the command path. No changes to Demo One or desktop sign-in.

    python3 demo_two.py --self-test
    python3 demo_two.py --simulate
    python3 demo_two.py --address YOUR_RING_ADDRESS --seconds 120

Open the printed temporary parent directory. Use the current Gen 3 address from
discovery for a live run (no bond has been verified). A first fresh signal
measurement shows the empty folder; loss hides it after the existing grace
period. In simulated mode enter `near` or `away` to exercise this without hardware.
At any point, type the public demo passphrase `owl-demo` in the demo terminal
(never your actual password). A separate local process signs a fresh challenge;
only a verified response reveals the dummy file. Type `lock` or `quit` when done.
This is a workflow demo, not encryption, device authentication, or proof of
docking. Its ephemeral test keys and files are removed when the demo exits.

### Hands-free option

    python3 demo_two.py --address YOUR_RING_ADDRESS --seconds 120 --hands-free

The first fresh signal triggers the local test signer and shows dummy contents
without a passphrase. Once shown, contents stay visible after the ring leaves
and after the scan ends. Type `lock` to hide them or `quit` to end the demo.
Closing a file-manager window does not end the demo. After a manual lock during
the scan, the ring must leave and be detected again to reveal. To test without
a ring, run `python3 demo_two.py --simulate --hands-free` and type `near` and `away`.
The signal is not proof of identity, and this mode is only for generated dummy
files. Omitting `--hands-free` keeps the original behavior.

### Vault viewer: finish reading, then check again on re-entry

    python3 vault_view.py --address YOUR_RING_ADDRESS --seconds 120

This version opens its view in the terminal (no file manager or password).
When it says the ring is nearby, press Enter to open the dummy note. If the
signal drops while you're reading, the open note stays. Press Enter again
to leave; reopening requires a signal seen in the last 12 seconds. Try
`--gap 5` for a faster cutoff, which can be more sensitive to brief dropouts.
Type Q and press Enter to quit. `python3 vault_view.py --simulate` lets you
type `near` or `away` to try the navigation without Bluetooth.

### Gen 3 gesture pilot (no pairing or sensor access)

    python3 gesture_test.py --self-test
    python3 ring_vault.py discover --seconds 45
    python3 gesture_test.py --address YOUR_GEN3_ADDRESS

Leave only the Gen 3 nearby and follow the phase prompts: a reach-and-pull or a
same-position control movement, in shuffled order. The pilot reports signal
strength medians and counts. It doesn't save raw observations or identify a
wearer. The fixed scoring rule requires a middle-phase median at least 8 dB
above both outer phases, with at least two updates per phase. Unscorable trials
mean Linux didn't report enough updates; they don't prove a gesture is impossible.
If the pilot looks promising, run `--trials 10` for a fresh, larger comparison;
if sparse, try `--phase-seconds 7` after checking the ring's current address.

### Pull to open the dummy vault

    python3 ring_vault.py discover --seconds 45
    python3 pull_vault.py --address YOUR_GEN3_ADDRESS

Wear the selected Gen 3. Start with your hand far enough for a change but still
in Bluetooth range. Wait for READY, reach toward the Surface, then hold until
ARMED. Pull your hand back to the starting spot and hold. Two strong updates arm,
and two weaker updates confirm the pull; disappearing entirely does not count.
A confirmed pull shows the generated dummy folder once and opens it with
xdg-open when available. The terminal prints its path either way. Use
`--no-open` to test without a file manager. Press Enter in the terminal to clean
up. If it never arms or too few updates arrive, run the gesture pilot first.
This is Bluetooth signal strength only, not motion data, authentication,
or protection for personal files.

For a slow READY or a move that never arms, try
`python3 pull_vault.py --address YOUR_GEN3_ADDRESS --responsive --trace`.
This mode accepts one reading per stage, defaults to a 5 dB swing, and allows
longer gaps. It can respond to ordinary signal noise, so use it only for the
dummy demo. The trace stays in the terminal. If the summary shows a large gap
or only a few updates, the radio is limiting the demo; a lower threshold
cannot make the ring broadcast more often.

For a continuous pull, try
`python3 pull_vault.py --address YOUR_GEN3_ADDRESS --fluid --trace`.
After the first READY, reach and pull back in one smooth motion without waiting
for ARMED. The detector checks for a rise and fall inside about three seconds.
This is a small demo, not a guarantee against ordinary Bluetooth fluctuations.
If the system's default folder opener goes to the wrong app, add
`--file-manager thunar` (or the executable for your actual file manager).

### Keyboard-position wallpaper demo

    python3 ring_vault.py discover --seconds 45
    python3 keyboard_wallpaper.py --address YOUR_GEN3_ADDRESS --apply

Sit directly in front of the Surface. Follow the prompts: six calibration holds
and, only if those separate, six fresh check holds. No typing during the
samples. The demo won't change your wallpaper unless every independent check
classifies correctly. A pilot pass applies to this seating arrangement only.

After PASS, start with your ring hand in your lap, then set it on the keyboard.
Two consistent windows are needed to crossfade into Signal / Black; ambiguous
readings do not trigger. Away or missing/ambiguous readings restore the original
after two windows. The original is also restored on normal exit or Ctrl+C, unless
the wallpaper was changed separately in the meantime. No startup setup.

Without `--apply` it is a dry run and never calls the wallpaper backend.
Application requires already-running awww or swww with a readable original
wallpaper image. Use `--output eDP-1` only if that's the intended output and
the backend reports multiple image outputs. It does not install or start
a daemon, change defaults, or run persistently. The bundled art needs no runtime
image packages; regenerate with `make_signal_art.py` only if desired.

### Arrival-only wallpaper demo

    python3 arrival_wallpaper.py --address YOUR_GEN3_ADDRESS --apply

Instead of measuring still hands, this measures the few seconds immediately after
a move. It learns from two reaches and two control moves, then validates against
four fresh trials. If any baseline is silent, or reaches and controls overlap, no
change is made. After a pass, one final detected approach requests the same
1.25-second Signal / Black fade; Enter or Ctrl+C restores the prior wallpaper.
Omit `--apply` for a dry run. This is not a login or display-wake demo.

### One-command wallpaper preview

    ./wallpaper

Shows Signal / Black for eight seconds, without Bluetooth. It fades through your
existing awww/swww service where available, or uses a temporary GTK layer without
altering wallpaper settings when GtkLayerShell is installed. Use --check to
inspect the backend without showing anything. With multiple external displays,
choose one using --output. Arrival-only --apply also supports the GTK layer.
