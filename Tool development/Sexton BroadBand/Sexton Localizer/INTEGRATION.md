# Integration: the rig (Operation Lucidify) and, later, Jarvis

Written 2026-12-15 for the lab, so the localizer can be put on the recording setup and merged into Jarvis without
redesign. Read with `_Jarvis/Operation Lucidify/README.md` and `02_ARCHITECTURE.md` (the vision: a live picture of
where the probe is, kept honest by the recording).

## What already fits the Lucidify plan

| Lucidify piece (02_ARCHITECTURE.md) | In the localizer |
|---|---|
| Rig PC sends only; NetCom via LucidifyBridge.exe on TCP 5150, LCF1 frames, token | `engine/stream.py` `RigSource`: the same client as Lucidify Beta's `lucidify_live.py` (one long-lived connection, channel map from the bridge's metadata frame, records assembled by timestamp, gaps counted). Host, port and token are read from Lucidify Beta's `lucidify.json`, so the token is not copied anywhere new. |
| Receiver computes a 1,250 Hz copy, band powers, multiunit, the theta cross-spectrum | The stream cuts consecutive 2.048 s windows and runs the exact offline steps (`sexton/prep.py`: polyphase resampling, mains notch; the 300-600 Hz and 600-6,000 Hz envelopes), so live and offline inputs are the same; the v2 features and the enrichment (theta-gamma, ICA, waveforms, theta CSD) are recomputed on everything received at 30 s and every 60 s. |
| Live landmark tracking during descent | The model reads every window (size S, about 0.1 s each on the lab PC); the CA1 pyramidal centre, the fissure, the granule layer and the hilus are tracked with a Kalman filter. **Probe moving** weights recent windows. A size-L model reads the newest 12 windows every 60 s of data behind it (open diamonds). |
| Depth checkpoints typed by hand, written back as Cheetah events | **Mark depth** sends `POST Sexton depth <um> um <note>` through the bridge (the bridge turns it into `-PostEvent`), and the move shifts the tracked borders by the typed step (motion model: 20% + 20 um uncertainty). Every checkpoint is also logged in the session folder. |
| Hold and fit: a full placement on the stable stretch | **Save this localization**, then **Read again with this model** (size L, five models) and the atlas match (vertical tracks around AP -2.2, ML 1.4: depth below the surface, 90% range). The full 3D placement (entry point, tilts, a cloud of probes) is `v3/tools/pten_map.py`; wiring it in is the next step. |
| Light standalone page, Chromium browsers, on the receiver | `server.py` + `web/`: standard library HTTP on 127.0.0.1, no build step, vanilla JS. |

## Putting it on the receiver (today)

1. On the receiver (the Z390 PC or the lab laptop): copy this folder (after `python make_standalone.py` if the
   repository is not there) with `models/`.
2. Lucidify Beta's `lucidify.json` must be readable at the path in `localizer.json` (`lucidify_config`), or copy its
   host, port and token into a `lucidify.json` beside the localizer and point `lucidify_config` at it. Keep the token
   out of git (see the note below).
3. On the rig: start Cheetah, load the H3 config, press Acquire, start the Lucidify Bridge (the Rig Kit).
4. Start the localizer, open **Live**, choose **Rig (Lucidify bridge)**, press **Start**. The first localization
   comes 30 s after data arrive.

Only one client should hold the bridge at a time if the rig's NetCom sockets pile up (Lucidify's report: each NetCom
connection leaves a socket in Cheetah). The bridge serves several receivers, so Lucidify Beta and the localizer can
both connect to it, but one long-lived connection per receiver is best.

## Security note (found while reading the scaffold)

`_Jarvis/Operation Lucidify/Lucidify Beta/lucidify.json` and `Lucidify Rig Kit/token.txt` hold the bridge token and
are tracked in git, and the repository is public. Anyone who reads the repository and can reach the rig's port from
the UVM network could connect to the bridge (it streams the recording and accepts event posts). Suggest: rotate the
token, keep it in `%LOCALAPPDATA%` (or Supabase, as the lab does for other secrets), and add both files to
`.gitignore`. The localizer only reads the token at run time and never writes it.

## Merging into Jarvis (in a couple of months)

The pieces are kept separable for that:
- `engine/` is plain Python with no web code: `localize.py` (build, predict, decode), `evidence.py`, `atlas_match.py`,
  `stream.py` (sources, the live session), `guard.py`, `jobs.py`. Jarvis's backend can import it as a package and
  mount the same JSON routes (`/api/inspect`, `/api/localize`, `/api/job`, `/api/loc`, `/api/atlas`,
  `/api/stream/*`).
- Recordings: the localizer reads Neuralynx folders through Jarvis's own `backend/nlx.py` (true polarity), so a
  Jarvis recording can be localized by its folder; a Jarvis gid could map to the same call.
- The page uses Jarvis's palette tokens (UVM green and gold, dark and light) and named-state toggles; its panels
  would become a ToolKit tool (`ui.toolFrame`) with the mode bar at the bottom.
- Seahorse (Jarvis's 3D brain) can take `atlas.json` (best track, depth, 90% range) to draw the probe in 3D; the
  live stream's Kalman borders are the "snap to layers" input the digital twin needs.
- Lucidify Beta could import `engine/stream.py`'s `Session` directly instead of the localizer running beside it: its
  `on_raw(block_uv, fs)` takes the same 30 kHz blocks Lucidify's `Processor.push` receives.
