# Lucidify Beta, the receiver

Double-click **`Start Lucidify Beta.bat`**. It opens http://127.0.0.1:8770 in the browser. Then choose a source and
press **Activate**:

- **Rig (live)** connects to the Lucidify bridge on the rig (`132.198.72.150:5150`, set in `lucidify.json`). The rig
  needs the `Lucidify Rig Kit` installed and its bridge running.
- **Replay (recorded)** plays `replay_data/excerpt_m2` in real time, on a loop. It is 120 s of PTEN m2 (CTL) s3,
  2024-01-23, the strongest theta stretch of that session, cut on the VACC. You can type the path of any other folder of
  `CSCn.ncs` files into the box instead.

## On screen

- **Voltage traces:** the 1250 Hz LFP copy of all 64 contacts, channel 1 at the top, 20 µm apart.
- **CSD raster:** current source density over the window, sinks blue.
- **Theta CSD raster:** the same, on the 4–12 Hz band.

Both CSDs are computed the way Jarvis's StrataScope panels do it:

- the second spatial difference over the contact pitch;
- the edge contacts dropped;
- bad contacts interpolated first;
- smoothing across contacts set by the sliders (1 contact by default, as in Jarvis).

The sign follows Jarvis's reader (`invert = true`).

## Controls

- **Mark bad channels:** click a channel number. CSC59 starts out marked bad: it was bad in the Sextant runs, and the
  rig wires it to an odd input.
- **Mark** a depth checkpoint:
  - It goes into Cheetah as an event. Cheetah saves it in `Events.nev` only while recording.
  - It is always written to `sessions/<start time>/checkpoints.csv`, with Cheetah's timestamp once the event comes back.
- **Save last 60 s** writes the LFP copy (µV, 1250 Hz) and the checkpoints to an `.npz` in the same folder.
- **Hold scale** freezes the colour ranges.
- **60 Hz notch** filters 60, 120 and 180 Hz out of the LFP copy.

## When Rig won't connect

Run **`Test rig connection.bat`**. The laptop has to be on the UVM network (the lab's wired LAN, UVM Wi-Fi, or the UVM
VPN) to reach the rig. From home it cannot.

## Notes

- **Processing:** done on this computer. It took about 0.5% CPU and about 110 MB of memory while replaying.
- **The pipeline:**
  1. 30 kHz input is averaged in blocks of 8.
  2. An 8th-order 450 Hz low-pass is applied.
  3. Every 3rd sample is kept, giving 1250 Hz.
  4. The last 300 s are held in memory.
- **The token:** `lucidify.json` holds a token. It must match `token.txt` in the rig kit.
- **Not in git:** `replay_data/` and `sessions/` are left out of git (`.gitignore`).
