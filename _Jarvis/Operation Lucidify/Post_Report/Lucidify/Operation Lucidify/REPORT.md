# Operation Lucidify: rig report

Written 2026-11-28, 20:39–21:30, on the rig PC, with the person present. Cheetah was started and stopped by the person;
all tests ran with **no animal connected**.

## 0. Summary
- **The route I recommend:** Cheetah's own **NetCom** stream. The NetCom client is already on the rig. A small bridge
  (`receiver/LucidifyBridge.exe`) should run **on the receiver**, connect to Cheetah over the LAN, and hand records to
  the Python node. The rig then runs nothing new.
- **Did the stream test work?** Yes, on this PC (localhost), because no second machine was available tonight.
  - All 64 CSCs at 30 kHz for 66 s acquiring and 70 s recording.
  - Latency (sample time against wall time on arrival): **median 8 ms, 95th percentile 11–17 ms, max 0.22 s**.
  - Throughput 3.99 MB/s. **0 gaps, 0 dropped or late records.**
  - Cheetah's CPU was 26% of the machine with or without the stream, so the stream cost Cheetah nothing measurable.
  - Cheetah dropped no data while my tools ran. It did drop some (0.04–0.18%) at other moments, mostly in the
    first 50 s after Record was pressed (see §5).
  - Depth checkpoints work: `-PostEvent` reached `Events.nev` while recording.
- **What the person must do next (by hand):**
  1. Pick the receiver machine and allow the bridge through its firewall (see §7).
  2. Scope Cheetah's wide-open inbound firewall rules to the receiver.
  3. Confirm two channel-map questions (CSC59 on AD 60; CSC k = contact k).
  4. Read the depth readout's label.
  5. Turn off Teams auto-start on the rig.

## 1. This computer
| Item | Value |
|---|---|
| Computer name, OS / version | `DESKTOP-TBDKE24`, HP Z4 G4 Workstation, WORKGROUP. **Windows 11 Pro for Workstations 10.0.26200** (64-bit). Cheetah's logs say "Windows 10 Pro for Workstations" (Cheetah misreads the version), so I cannot tell whether or when the OS was upgraded. Last boot 2026-11-28 20:19. |
| CPU, RAM | Intel Xeon W-2104 @ 3.2 GHz, **4 cores / 4 threads**. **7.7 GB RAM**: 2.9 GB free before Cheetah, 2.4 GB free with Cheetah acquiring. GPU: AMD FirePro W2100, 2 GB; two monitors. |
| Disks; the data drive | C: (Windows) 930 GB, 377 GB free. **D: (DATA) 3726 GB, 1162 GB free: the data drive** (`D:\Jeremy3\...`). F: (Transfer_Drive, USB) 931 GB, 901 GB free. E: optical. |
| Idle CPU %; top processes | About 12% before Cheetah, most of it this agent. **Cheetah acquiring the H3 config: Cheetah 26% of the machine (about 1 core), total about 49%.** Cheetah runs at High priority and uses about 500 MB. Other processes: explorer, msedgewebview2, java (Xilinx Information Center, `C:\Xilinx\xic`), WinTVTray, RadeonSettings, OneDrive. |
| Network adapters | **`DLSX`** = Intel I350-F2 port 2 (**fibre**), 1 Gbps, 192.168.3.100/24, no gateway. **This is the Digital Lynx link**: the box is at 192.168.3.10 (command TCP 26011) and sends data as UDP to 192.168.3.100:26090. **`Ethernet`** = Intel I210, 1 Gbps, **132.198.72.150/24**, gateway 132.198.72.1: **the lab LAN / UVM network, a public, routable address**, firewall profile "Public". Disconnected: `Ethernet 2` (onboard I219-LM; **its MAC 3C5282744A38 is Cheetah's licence Host ID, do not disable it**), `Ethernet 3` (I210-T1), `Ethernet 4` (I350-F2 port 1). |
| Firewall profile and rules that matter | All three profiles on; inbound default not configured (block). **"Cheetah 6.4.2 TCP/UDP"** and the old "Cheetah 6.3.2 TCP/UDP" rules allow inbound to `Cheetah.exe` on **any port, from any address, on every profile**. The NeuralynxFirmwareUpdater has the same. File and Printer Sharing (SMB-In etc.) is allowed on Public. Shares: only the admin shares (C$, D$, F$); **there is no data share**. |
| Antivirus and background updaters | Windows Defender, real-time protection on. Auto-start at login: **Microsoft Teams** (known to crash this PC), Edge auto-launch, Edge Update, OneDrive, WinTV (IR + recording status), Xilinx Information Center, Realtek audio, Intel RST. |

## 2. Cheetah
| Item | Value |
|---|---|
| Version, install path | **Cheetah 6.4.2 Development**, build 2021-10-06, `C:\Program Files\Neuralynx\Cheetah\Cheetah.exe`. Licence "UVM Barry 192 1VT_troubleshoot", 256 AD channels, 1 video tracker. Also installed: Neuraview, SpikeSort3D 2.5.4, Pulse, SpectraLynx, MATLAB R2022a. |
| Configuration files; the active H3 config | At start-up Cheetah runs `%APPDATA%\Neuralynx\Cheetah\CheetahSystemConfiguration.cfg`, then the config the person picks. The lab's configs are in **`C:\CheetahData\Jeremy\*.cfg`**. **Active H3 config: `C:\CheetahData\Jeremy\Cheetah2026-06-01_wheel_H3.cfg`** (loaded tonight at 21:08). Other H3 configs: `Cheetah2025-07-21_13-49-57_H3Probe_NewWheel.cfg`, `Cheetah2025-05-15_12-42-15_JBH3_051525.cfg`, `Cheetah2025-04-17_10-59-12(H3AcuteVideoSaved).cfg`, `Cheetah2024-07-03_11-46-54 (H3 Acute Video New).cfg`, `Cheetah2024-01-26_17-58-25_H3Acute_video.cfg`, `Cheetah2023-11-16_13-23-22_H3_Headfixed.cfg`. The generic `C:\Users\Public\Documents\Cheetah\Configuration\Cheetah.cfg` chains to an H10b 128-CSC file that fails ("max number of hardware sub systems"). **Watch out:** the first Cheetah opened tonight was `H10 Chronic new map_wheel_06-12-26.cfg`, not H3. It is easy to pick the wrong one. |
| Data directory; session folder naming | The H3 config sets `D:\Jeremy3\Kcnt1\Spring'26\`. The lab then points Cheetah at a per-session folder, e.g. `D:\Jeremy3\Kcnt1\Summer'26\KCNT1_m1616\KCNT1_m1616_s08_110226\`, and Cheetah creates `yyyy-mm-dd_hh-mm-ss\` inside it. Each Cheetah start also creates a dated folder in the config's data directory, and a log folder on the Desktop. "Create new files per recording" is off. |
| Sampling frequency | **30 000 Hz** (CSC headers, `-GetSampleFrequency`, NetCom records). Timestamps run 59 ppm slow against nominal 30 kHz (−81 ms over 23 min), with ±25 µs jitter per record. Index samples by count, not by individual timestamps. |
| Input inverted? DSP filters | **InputInverted = True** on every CSC. **DSP low cut 0.1 Hz (DCO), high cut 7500 Hz (FIR, 256 taps), delay compensation on** (4250 µs). Range ±3000 µV, ADBitVolts 9.1552734375e-8 V, reference "External Hardware Reference". **These are wide-band CSCs**, so the 1250 Hz copy and the 300–6000 Hz MUA band can be computed from the stream. The config also streams and records Encoder-Voltage (AD 0, ±131 mV) and Analog2–32 (AD 1–31). |
| Channel map | CSC1–64 → AD `84,86,87,93,92,79,81,83,90,82,80,88,89,95,91,85, 64,66,68,70,72,74,76,78,94,77,75,73,71,69,67,65, 127,125,123,121,119,117,115,113,97,114,116,118,120,122,124,126, 107,105,104,98,99,112,110,108,101,109,60,103,102,96,100,106`. **The cfg, the recorded headers (`-ADChannel`) and the live NetCom query agree, 64/64.** Two things to check: **(a) CSC59 is on AD 60 with its own reference (36000003), while AD 111 is the only unused channel in 64–127.** That looks like a deliberate reroute of one channel, or a typo. **(b) Whether CSC k is contact k from the top** cannot be shown from this PC. It depends on the H3 + adapter/headstage pinout that this AD order encodes. The lab's header check confirms the cfg is applied, not that the cfg's order is the shank order. |
| Acquire vs record | The lab acquires for minutes (positioning; e.g. 17:26–17:44 on 2026-11-02 with no recording), then records 20–30 min sessions. **NetCom streams in both states** (Cheetah's manual: in acquisition, data is "visible and available over NetCom"; tested tonight in both). |
| NetCom server | **Always on.** TCP **26100** and **26200** on **0.0.0.0**, so every interface, including the public LAN address. Each client gets its own message port (26201, 26202, …; the number grows with each connection). **Cheetah then connects back to the client** on ports the client listens on (262xx), one per data type. Remote clients are allowed by the rig firewall (Cheetah.exe, any port, any address). NetCom buffering is off for every entity, so a client receives data from the moment it connects. |
| Dropped-packet or buffer warnings | **2026-11-02 (real session):** 482 AD records dropped while acquiring and 545 while recording (≤0.007%); 161 video-tracker filter errors; Cheetah left open until 11-10 and ended with a display error (D3DERR_DEVICELOST), so files read "File was not closed properly". **2026-11-28 (tonight, no animal):** 5 734 samples per channel lost while acquiring (0.04%) and 10 527 while recording (0.18%). `DataProcessingErrors.nde` places every burst at 21:17:52–21:18:40 (the first 50 s after Record), 21:20:44 and 21:21:03 (just before Stop Record). **None fall while the NetCom bridge or the file tail ran**: the recorded file is complete across 21:19:05–21:20:23. The drops come with recording start/stop and disk writes, not with streaming. They are worth watching in the lab's own sessions. |

## 3. Software found or installed
**Nothing was installed.**

| Thing | Found / installed | Version | Path | How to remove |
|---|---|---|---|---|
| Cheetah | found | 6.4.2 | `C:\Program Files\Neuralynx\Cheetah` | n/a |
| **NetCom .NET client** (`MNetComClient3.dll` + native `NetComClient3.dll`) | found (shipped with the firmware updater) | 3.1.0, **32-bit (x86)**, 2019 | `C:\Program Files\Neuralynx\Cheetah\Resources\NeuralynxFirmwareUpdater\` | n/a |
| NetCom Development Package / Router / MATLAB NetCom client | **not found** | — | — | — |
| VC++ 2012 x86 runtime (`msvcr110`, `msvcp110`; NetCom needs it) | found | — | `C:\Windows\SysWOW64` | n/a |
| .NET Framework + C# compiler | found | 4.8 (csc 4.8.9221) | `C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe` | n/a |
| Python | found: **Anaconda, Python 3.13.5** (64-bit; was already here). `python` on PATH is only the Microsoft Store stub. | 3.13.5 | `C:\Users\Stafford B038\anaconda3\python.exe` | n/a |
| MATLAB | found | R2022a | `C:\Program Files\MATLAB\R2022a` | n/a |
| `LucidifyBridge.exe` | **built here** (not installed: one exe + copies of the two NetCom DLLs) | — | `F:\Lucidify\Operation Lucidify\receiver\bin\` | delete the `bin` folder |

## 4. Streaming routes
- **A. NetCom: possible, tested, recommended.**
  - **Cost on this PC:** none measurable for Cheetah (26% → 26%). The bridge itself uses 1–2.5% if it runs on the rig; 0% if it runs on the receiver.
  - **Latency:** about 8 ms median, under 20 ms at the 95th percentile.
  - **Needs:**
    - the two NetCom DLLs (on disk) plus .NET 4.x and the VC++ 2012 x86 runtime on whichever machine runs the bridge;
    - for a remote receiver, inbound TCP to the bridge on 262xx from the rig.
  - **Works acquiring and recording.** Depth checkpoints go back via `-PostEvent`.
  - **Risks:**
    - The client DLL passes a **wrong stream name** to the CSC callback (CSC1 and CSC2 both arrived as "Analog17"). The bridge keys on the record's `dwChannelNum` and learns the map at connect time. Any other NetCom client must do the same.
    - The DLLs are 32-bit, so 64-bit Python cannot load them directly; hence the bridge.
    - Cheetah keeps closed client sockets (`CloseWait`) and its port numbers grow per connection. Prefer one long-lived connection; restarting Cheetah clears them.
    - NetCom accepts any command (including `-StopRecording`) from any machine that can reach port 26200. The firewall should be scoped (§7).
- **B. File tail over a share: possible, tested locally, fallback.**
  - Works **only while recording**.
  - **Latency** (absolute, local): median 0.56 s, 95th percentile 0.96 s, max 1.10 s. Cheetah writes files in roughly 1-s bursts. 3.95 MB/s, 0 gaps.
  - **Needs:** a read-only SMB share of `D:\Jeremy3` (none exists; SMB-In is already allowed). Over SMB, expect a little more latency (not tested remotely).
  - **Cost:** serving SMB reads, small.
  - I fixed a bug in `tools/ncs_tail.py`: on Windows, a file Cheetah holds open reports 0 bytes through `os.path.getsize`, which made the tail start at the beginning of the file. It now uses `os.fstat`, and it also reports absolute lateness.
- **C. Raw packet tap: possible in principle, not tested.**
  - The Digital Lynx link is **fibre** (I350-F2 SFP port), with data as UDP to 192.168.3.100:26090. A tap needs a fibre splitter, or a managed switch with SFP ports and port mirroring, plus a second NIC on the receiver.
  - The packet format is in the Digital Lynx SX hardware manual, which is **not on disk** (only the SpectraLynx quick-start is).
  - You would also have to redo Cheetah's DSP (0.1 Hz DCO, 7500 Hz FIR), the inversion and the AD→CSC map.
  - Zero rig load, most work, some risk to the acquisition link.
- **D. Other.**
  - Cheetah's per-entity subsampling (`-SetSubSamplingInterleave`) would shrink the stream, but it also changes the recorded files. Not needed: 4 MB/s is trivial on gigabit.
  - MATLAB is installed but has no NetCom client, and it is too heavy for the rig.
  - The NetCom Router is not on disk; it is not needed for one receiver.
  - A **64-bit NetCom client** from Neuralynx's current development package (check neuralynx.com) would let the Python node load NetCom directly via pythonnet and drop the bridge. Not verified.
  - No Open Ephys or Bonsai bridge found (I did not search the whole disk).
- **Ranking:** **A** (fastest, free on the rig, works while only acquiring, carries checkpoints) ≫ **B** (only while recording, ~1 s, needs a share) > **C** (hardware and a lot of work).

## 5. The stream test
- **Route, machines, connection:** route A (NetCom).
  - Server: Cheetah 6.4.2 on DESKTOP-TBDKE24 (H3 config, no animal).
  - Client: `LucidifyBridge.exe` on the same PC → TCP 127.0.0.1:5150 → `lucidify_rx.py` (Anaconda Python), both at below-normal priority.
  - **No second LAN machine was available, so this proves the route on the rig itself.** The LAN hop (≈4 MB/s on 1 Gbps) and the receiver-side firewall are untested.
- **Commands and code (`receiver/`):** see `receiver/README.md`. In short:
  - `powershell -ExecutionPolicy Bypass -File receiver\build.ps1`
  - `receiver\bin\LucidifyBridge.exe --server localhost --channels 1-64 --events --listen 127.0.0.1:5150`
  - `python receiver\lucidify_rx.py --port 5150 --seconds 66 --out receiver\sample_live_60s --post "Lucidify test checkpoint 0000 um (no animal)"`
  - CPU was measured with `receiver\cpu_sampler.ps1`. An offline check (`--replay` of the 2026-11-02 recording) confirmed the saved `.npy` is sample-for-sample identical to the source `.ncs`.
- **Results:**

| | Acquiring, not recording (21:14:30, 66 s) | Recording (21:19:05, 70 s) |
|---|---|---|
| Channels, records | 64; 3860–3861 per channel | 64; 4103–4104 per channel |
| Throughput | 3.98 MB/s (payload 3.84 MB/s = 64 × 30 kHz × 2 B) | 3.99 MB/s |
| Gaps / late (>2 s) / bridge drops | 0 / 0 / 0 | 0 / 0 / 0 |
| Latency, Cheetah → bridge (median / p95 / max) | 7.7 / 10.7 / 31 ms | 7.4 / 10.3 / 25 ms |
| Latency, end to end (median / p95 / max) | 8.5 / 17 / 219 ms | 7.9 / 11.5 / 168 ms |
| Clock, Cheetah − PC (`-GetTimestamp`) | 0.3–1.0 ms | 0.4–0.9 ms |
| Cheetah CPU, before → during | 26.2% → 25.8% | 25.5% (recording only) → 26–28% (+ stream) |
| Bridge / receiver CPU | 1.7% / about 3.5% | 1.7% / about 2.5% |
| Cheetah losses during the test window | none (stream complete, every record full) | none (recorded file complete 21:19:05–21:20:23) |

  Latency is absolute: Cheetah timestamps are **µs since 1970-01-01 in local time** (checked against the log), and the bridge measures Cheetah's clock offset with `-GetTimestamp` every 30 s, so it stays absolute when the bridge runs on another machine.
- **The 60-second sample:** `F:\Lucidify\Operation Lucidify\receiver\sample_live_60s\` (241 MB).
  - `csc_int16.npy`: 64 × 1 976 320 int16 counts (65.9 s), CSC1 first; volts = counts × 9.1552734375e-8.
  - `record_timestamps_us.npy`: 3860 record start times, µs since 1970-01-01 local time; first sample at 21:14:35.038.
  - `channels.npy` and `sample_meta.json`: the per-channel facts from Cheetah, the NetCom channel numbers and the run statistics.
  - Content: 98% mains (60/120/180 Hz), channels 0.98 correlated. That is expected with no animal attached.
  - The recorded test session from the same evening is `D:\Jeremy3\Kcnt1\TEST-DEBUG\2026-11-28_21-09-19\`.
- **Did it work while acquiring but not recording?** **Yes.**
- **A depth checkpoint as a Cheetah event:** tried, works.
  - Syntax: `-PostEvent "<text, under 128 chars>" <TTL 0–65535> <EventID> [<timestamp µs>]`. The bridge sends `-PostEvent "<text>" 0 0` when a receiver sends `POST <text>`, and Cheetah replies `0`.
  - The event comes back on the NetCom Events stream within 4 ms, with Cheetah's µs timestamp.
  - **While recording it lands in `Events.nev`:** `21:19:14.671219  "Lucidify test checkpoint while recording 0000 um (no animal)"`, between "Starting Recording" and "Stopping Recording".
  - **While only acquiring it does not reach `Events.nev`.** It appears only in `CheetahLogFile.txt` (the command line, to the second). So the live node must keep its own checkpoint log, with the µs timestamp from the returned event.

## 6. The depth readout
- **Make and model: unknown.** No manipulator software found.
- USB-serial devices present: **Silicon Labs CP210x (COM9)**, **USB Serial Device (COM6)**, **Arduino Uno (COM3)** and a **USB Serial Converter** (FTDI-type).
  - The Arduino is probably the wheel or behaviour hardware.
  - Any of the others could be the readout, or something else. I did not open any port, because opening one can reset an Arduino.
- **To do:** read the readout's label and check its back for a data port (USB / RS-232 / "DATA"). If one of the COM ports above disappears when the readout is unplugged, that is it.
- **Today:** type the readout at checkpoints into the receiver, which sends `POST Lucidify depth <µm> um` through the bridge. That is logged with Cheetah's timestamp, and written to `Events.nev` when recording.

## 7. Gaps and next steps
- **What I could not find out:**
  - The LAN hop to a second machine (none available). Expected to be easy: 4 MB/s on 1 Gbps.
  - Whether CSC k = contact k from the top: needs the H3 + adapter pinout (Cambridge NeuroTech, plus the lab's adapter part number).
  - Why CSC59 uses AD 60: ask whoever edited the config.
  - The Digital Lynx raw packet format (manual not on disk).
  - Whether a 64-bit NetCom client is available now (neuralynx.com).
  - The manipulator's make.
  - Whether the OS really was upgraded (Cheetah's log cannot tell).
- **What the person must do by hand:**
  1. **On the receiver (Windows):**
     - Copy `F:\Lucidify\Operation Lucidify\receiver\` (including `bin\`).
     - Allow `LucidifyBridge.exe` inbound TCP from 132.198.72.150 in Windows Defender Firewall. Windows usually asks the first time it runs.
     - Run the two commands in `receiver/README.md` with `--server 132.198.72.150`.
     - Python 3.8+ with the standard library is enough for the stream test.
  2. **On the rig (security):** scope the four inbound "Cheetah 6.x TCP/UDP" rules to the receiver's IP (or the lab subnet) instead of "Any". Right now anyone who can route to 132.198.72.150 can send Cheetah NetCom commands.
  3. **Turn off Teams auto-start** on the rig: Settings → Apps → Startup.
  4. Confirm the CSC59 → AD 60 reroute and the shank order (§2).
  5. Read the depth readout's label and port (§6).
  6. Before a real recording, **restart Cheetah**. That clears the test connections, and the H3 config should be picked on purpose.
  7. Delete tonight's test folders if unwanted (§8). I did not delete anything.
- **The recommended architecture for the receiver node:**
  - On the Z390 (or the lab laptop), run `LucidifyBridge.exe --server <rig>`, kept connected all session. The rig only runs Cheetah.
  - The Python node reads frames from localhost:5150 and keeps a ring buffer of the last N minutes (64 × 30 kHz int16 = 230 MB per minute; keep raw for a few minutes and the 1250 Hz copy for longer).
  - Each second it computes Sextant's features: 1250 Hz copy, band powers, MUA 300–6000 Hz, and the theta cross-spectrum. Volts = counts × ADBitVolts; mind the inversion (Cheetah already inverted; the lab's reader flips again).
  - It sends checkpoints through the bridge (`POST …`) and logs them itself.
  - If the receiver is not Windows, run the bridge on the rig at below-normal priority with `--listen 132.198.72.150:5150` (about 2% CPU), firewalled to the receiver, or get a 64-bit/managed NetCom client.
  - VACC: push recordings or feature files for batch Sextant fits. It cannot reach the rig live.

## 8. Changes made to this computer
| Change | Where | How to undo |
|---|---|---|
| Survey output (read-only survey) | `F:\Lucidify\Operation Lucidify\survey_DESKTOP-TBDKE24_2026-11-28_2039.txt` | delete |
| This report | `F:\Lucidify\Operation Lucidify\REPORT.md` | delete |
| Stream-test code and build | `F:\Lucidify\Operation Lucidify\receiver\`: `LucidifyBridge.cs`, `build.ps1`, `lucidify_rx.py`, `cpu_sampler.ps1`, `README.md` (replaced the placeholder), `cheetah_info_live.json`, and `bin\` (the exe plus **copies** of `MNetComClient3.dll` and `NetComClient3.dll`) | delete the files / `bin\` |
| 60-s sample | `F:\Lucidify\Operation Lucidify\receiver\sample_live_60s\` (241 MB) | delete |
| **Edited** `tools/ncs_tail.py` | (1) `os.fstat` instead of `os.path.getsize` for the start position; (2) adds `abs_late_s_*` (absolute lateness, local-time clock) | restore the original from the USB master copy |
| Temporary script | `%TEMP%\lucidify_reflect.ps1` | already deleted |
| Installs, services, registry, firewall, Cheetah configs | **none**. No `.cfg` was copied or edited. | — |
| In Cheetah (running instance) | NetCom test connections: per-client ports 26201–26235 and some `CloseWait` sockets; my commands in the session logs (`-SetApplicationName "Lucidify bridge"`, `-Get…` queries, two `-PostEvent` test checkpoints); one event in the TEST-DEBUG `Events.nev` | restart Cheetah clears the sockets; logs stay as a record |
| Folders Cheetah created tonight (from the person's starts and the test recording, not from my tools) | `D:\Jeremy3\Kcnt1\TEST-DEBUG\2026-11-28_21-09-19\` (test recording, about 0.7–1.2 GB); `D:\Jeremy3\Kcnt1\Spring'26\2026-11-28_21-08-19\` and `D:\Jeremy3\Chronic_SAPilot\m5s23jan16\2026-11-28_21-01-40\` (empty start-up sessions); `C:\CheetahData\2026-11-28_21-00-50\`; four `C:\Users\Stafford B038\Desktop\2026-11-28_*\` log folders | the person may delete them; I deleted nothing |
