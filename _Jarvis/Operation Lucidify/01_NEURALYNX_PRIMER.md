# How the Neuralynx setup works (as far as the author knew it)

This primer was written from the lab's recorded files and general knowledge of Neuralynx. **Anything marked
(verify) is a belief, not a fact.** Check it on this machine and correct it in your report.

## The chain

```
H3 probe (64 contacts, 20 µm apart, one shank)
  -> headstage -> tether -> Digital Lynx SX (the acquisition box: amplifies and digitizes every channel)
  -> its own network link (a dedicated network card on this PC; raw packets) (verify which adapter)
  -> Cheetah 6.x on this PC: filters each channel, draws it on screen, and while "Record" is on,
     writes one file per channel into the session folder
```

- **Acquire vs Record.** Cheetah can acquire (data flowing and on screen) without recording (writing files). The live
  stream must work during descent, when the lab may be acquiring but not recording. (verify how the lab uses this)
- **Configuration.** Cheetah runs a `.cfg` script at start-up: plain-text commands such as `-SetDataDirectory`,
  `-CreateHardwareSubSystem "AcqSystem1" DigitalLynxSX ...` and `-SetInputInverted`. The lab's recent files name the configs:
  - `Cheetah2026-06-01_wheel_H3.cfg` (2026 KCNT1);
  - `Cheetah2024-07-03_11-46-54 (H3 Acute Video New).cfg` and `Cheetah2024-01-26_17-58-25_H3Acute_video.cfg` (PTEN).
  
  Configs usually live under the Cheetah install folder or a `CheetahData\...` folder. (verify)
- **Log.** Each session folder holds `CheetahLogFile.txt`, which records every config line processed, warnings, and
  dropped-packet or buffer messages. It is the best record of what Cheetah did.

## The files (format confirmed from the lab's own reader)

**`CSCn.ncs`, continuous channel n.** Continuation files are named `CSCn_0001.ncs` and so on.
- A 16 KiB ASCII header made of `-Key value` lines, padded with NULs. Useful keys:
  - `-SamplingFrequency` (the lab's files suggest 30 000 or 32 000 Hz; verify);
  - `-ADBitVolts` (volts per count);
  - `-ADChannel` (the A/D channel feeding this CSC);
  - `-InputInverted`;
  - `-DspLowCutFrequency` / `-DspHighCutFrequency` and the DSP filter settings;
  - `-AcqEntName CSCn`.
- Then fixed 1044-byte records, little-endian:
  `uint64 timestamp_us, uint32 channel, uint32 sample_freq, uint32 n_valid, int16 samples[512]`.
  - The timestamp is the first sample's time in µs, on Cheetah's acquisition clock.
  - Volts = sample × ADBitVolts. The lab's analysis also flips the sign (`invert=True`).
- 64 channels at about 30 kHz is about 3.9 MB/s, about 32 Mbit/s. A gigabit LAN carries this easily.
- **`Events.nev`**: TTLs and **text events**, which are free-text strings with a timestamp. A depth checkpoint typed as a
  Cheetah event would land here.
- `VT1.nvt`: the video tracker.
- `*.nrd`: a raw data file of the whole packet stream, if enabled.

**The lab's assumptions downstream.**
- CSC k is contact k counted from the top of the shank, for the H3 configs. The lab checked this on CSC headers
  (`-ADChannel`) against `Cheetah2026-06-01_wheel_H3.cfg`. Check it for this rig's current config.
- Contacts are 20 µm apart.
- Bad channels are recorded per session in the lab's software (Jarvis), not in Cheetah.

## Ways to get the data off this machine, live

### A. NetCom (Neuralynx's own streaming interface). Probably the right answer.
- Cheetah has a built-in **NetCom server**. Client programs on this PC or on another LAN machine connect over TCP and
  receive CSC records, events and spikes as they are acquired. (verify that it streams while acquiring without
  recording, and the port; the author believes the default is 26090)
- Neuralynx distributes the **NetCom Development Package** (C++ / .NET / MATLAB clients) and a **NetCom Router**, which
  fans one Cheetah out to several clients. (verify the versions and the download on neuralynx.com, and whether they are
  installed already)
- The MATLAB client's functions, as the author remembers them (verify from the SDK's headers and docs):
  - `NlxConnectToServer(host)` and `NlxSetApplicationName(name)`;
  - `NlxGetDASObjectsAndTypes()`, which lists the streams (`CSC1` … `CSC64`, `Events`);
  - `NlxOpenStream(name)`;
  - `NlxGetNewCSCData(name)`, which returns timestamps, samples and the number of valid samples since the last call;
  - `NlxGetNewEventData('Events')`;
  - `NlxSendCommand(cmd)`, which sends any Cheetah command;
  - `NlxCloseStream(name)` and `NlxDisconnectFromServer()`.
  
  The C++ / .NET client has the same verbs, as callbacks or polling.
- **Sending a command** means the receiver can also **write the depth checkpoints into the recording**, e.g.
  `-PostEvent "Lucidify depth 1250 um" 0 0` (verify the exact command syntax). They end up in `Events.nev` beside the data.
- **Cost here**: Cheetah serializes data for each client. One client streaming 64 CSCs is probably modest, but measure it.
- **Python**: no official package is known to the author. Options:
  - call the C/C++ client DLL through `ctypes` / `pythonnet`;
  - run a tiny relay in the SDK's own language that forwards to the receiver;
  - use a community wrapper, if one exists and works.
  
  Report which you found.

### B. Read the files Cheetah is writing, over a network share. The simplest.
- Share the data folder read-only. The receiver opens the growing `CSCn.ncs` files, seeks to the last complete record,
  and polls. `tools/ncs_tail.py` does this with the standard library only.
- It works only while **recording** (files being written). Latency depends on Cheetah's write buffering; expect
  roughly 0.5–3 s, and measure it. The cost here is serving SMB reads, which is small.
- The person accepts this limitation: "stream while we find the spot, then switch once we want to do a recording." So
  the route is still useful even if it means recording during descent.

### C. Tap the raw packets from the Digital Lynx SX. Zero load here, most work.
- The Digital Lynx SX sends its samples to this PC as network packets. A managed switch with port mirroring, or a
  second network card on the receiver on that link, could capture them without this PC doing anything.
- The packet format is described in the Digital Lynx SX hardware manual ("raw data packet"; verify it is on disk or
  online). It is the hardest route: you parse raw packets, apply your own filters, and must not disturb the
  acquisition link.
- Worth reporting on (the manual, the link type, the switch), even if you do not test it.

### D. Anything else you find
For example a newer Cheetah with a different API, Cheetah's own LFP-rate CSCs or downsampling, or an existing
Open Ephys or Bonsai bridge. Report it.

## Clocks and depth
- Cheetah's timestamps are µs on the acquisition clock. The receiver must map them to wall time, both for latency and
  to line the stream up with depth checkpoints.
- The manipulator has a stand-alone digital readout; nothing connects it to a computer. For now, **depth comes from a
  person typing the readout at checkpoints**. Report the manipulator's make and model if any label or software
  reveals it, and whether it has a USB or serial port; reading it automatically would be a later upgrade.
