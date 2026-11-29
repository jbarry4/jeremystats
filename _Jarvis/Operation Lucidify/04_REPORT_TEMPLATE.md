# Operation Lucidify: rig report

Copy this file to `REPORT.md` and fill in every section. Write "unknown" and why, rather than leaving a gap.

## 0. Summary (fill in last)
- The route I recommend, in one sentence:
- Did the stream test work? Latency, throughput, drops, the rig's CPU:
- What the person must do next (by hand):

## 1. This computer
| Item | Value |
|---|---|
| Computer name, OS / version | |
| CPU (model, cores), RAM (total / free at idle) | |
| Disks (size / free); the data drive | |
| Idle CPU %; the top 5 processes by CPU | |
| Network adapters: name, IP, speed, and what each connects to (Digital Lynx / LAN) | |
| Firewall profile and rules that matter | |
| Antivirus and background updaters | |

## 2. Cheetah
| Item | Value |
|---|---|
| Version, install path | |
| Configuration files used (path); the active H3 config | |
| Data directory; how session folders are named | |
| Sampling frequency (from the headers) | |
| Input inverted? DSP low/high cut on the CSCs | |
| Channel map: CSC k to AD channel; does CSC k equal contact k? | |
| Acquire vs record: how the lab uses them | |
| NetCom server: enabled? port? clients allowed from the LAN? | |
| Dropped-packet or buffer warnings in recent `CheetahLogFile.txt` | |

## 3. Software found or installed
| Thing | Found / installed | Version | Path | How to remove |
|---|---|---|---|---|

## 4. Streaming routes
For each route: possible here? the cost on this PC, the latency, what it needs, the risks.
- A. NetCom
- B. File tail over a share
- C. Raw packet tap
- D. Other
- Ranking and why:

## 5. The stream test
- Route, receiver machine (name, IP), how the two were connected:
- The commands and code (in `receiver/`):
- Results: latency (median / 95th percentile), throughput, dropped or late records, the rig's CPU before and during, any Cheetah warnings:
- The 60-second sample (where, format):
- Did it work while acquiring but not recording?
- A depth checkpoint as a Cheetah event: tried? the syntax? did it reach `Events.nev`?

## 6. The depth readout
The manipulator's make and model if found; any port or software; how to log checkpoints today.

## 7. Gaps and next steps
- What I could not find out, and who or what can answer it:
- What the person must do by hand (firewall, switch, Cheetah setting, cable):
- The recommended architecture for the receiver node, given what this machine can do:

## 8. Changes made to this computer
Every install, setting and file created, each with how to undo it.
