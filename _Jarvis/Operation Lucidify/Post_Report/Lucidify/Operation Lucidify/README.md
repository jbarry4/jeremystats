# Operation Lucidify

**Goal: stream a Neuralynx recording off the rig computer, live, so another machine can show where the probe
is in 3D as it goes down. Later, hold the probe still, fit where it really is, and correct a digital twin of the
probe.**

You are an agent on the recording computer of the Barry lab (University of Vermont, hippocampal
electrophysiology in head-fixed mice). The lab records with a Neuralynx **Digital Lynx SX** driven by **Cheetah 6.x**,
using a **Cambridge NeuroTech H3** probe: one shank, 64 contacts, 20 µm apart. Today the probe is lowered by hand on a
stand-alone digital readout, and finding the right depth takes about 30 minutes with poor accuracy.

Your job is not to build the whole system. It is to **find out what this computer and this Cheetah installation make
possible, prove that live data can leave the machine, and fill in the gaps** in the plan below. The person who sent you
will point the rest of the work at your report.

---

## What you are allowed to do

- **Survey freely**: read configuration files, logs, folders, installed software, network settings and documentation on disk.
- **Install small things** if they help, such as a Python runtime, the Neuralynx NetCom SDK, or a small command-line tool.
  Keep it small. **Do not install IDEs, browsers, Electron apps, Docker, Anaconda or anything that runs in the background.**
  Say in the report exactly what you installed and how to remove it.
- **Test streaming while Cheetah is acquiring without an animal** (noise or a test signal). The person said yes to this.
- **Never touch anything while a real recording runs.** If Cheetah is recording, or you see a session folder growing,
  stop, write what you have, and say so. Ask the person when in doubt.
- **Never change a Cheetah configuration file in place.** Copy it first (`<name>.lucidify-backup`). Prefer settings
  that can be undone from Cheetah itself. Never delete, move or rename recordings.
- **Mind the CPU.** This machine cannot hold three browser tabs open. Before each test, look at CPU and memory
  (`Get-Counter '\Processor(_Total)\% Processor Time'`, `Get-Process | Sort CPU -desc | Select -First 10`). Run your
  own processes at below-normal priority, and stop at once if Cheetah reports dropped packets or buffer overruns.
- **Do the heavy work elsewhere.** The receiving machine computes; this one only sends.

## Phases

**Phase 1: survey (read-only).** Run `tools/survey.ps1`, which only reads. Then look further yourself:
- **The computer**: CPU, RAM, disks, free space, OS version, network adapters, and which adapter talks to the Digital Lynx
  and which to the lab LAN.
- **Cheetah**: version, install path, configuration files (`*.cfg`, especially the one named like `*_H3*.cfg`), data
  directory, and `CheetahLogFile.txt` from a recent session.
- **NetCom**: is the NetCom server enabled? On which port? Are the NetCom client SDK, the Router, MATLAB or Python already
  installed? Look under `C:\Program Files\Neuralynx` and `C:\Neuralynx`, and search the disk for `*NetCom*`.
- **The channel map**: which A/D channel feeds which CSC, from the cfg and the CSC headers (`-ADChannel`). The lab's
  analysis assumes CSC k is contact k from the top of the H3. Check that.
- **Firewall and network policy**: can another LAN machine reach this one, and on which ports?
- **What else runs here**: antivirus, Teams, updaters. Note what eats the CPU.

**Phase 2: candidate routes.** For each streaming route in `01_NEURALYNX_PRIMER.md`, plus any you discover, write
whether it is possible here, what it costs this computer, its latency, and what it needs. Rank them. Use what you found,
not what the primer guessed.

**Phase 3: one working stream test**, with Cheetah acquiring and no animal:
- Pick the best route and get **live CSC data from all 64 channels onto another LAN machine**. The receiver is most likely
  the lab's Z390 work PC; a laptop also works. If no second machine is available, prove the route on this one at low
  priority and say so.
- Measure:
  - latency (sample time against wall time on arrival);
  - throughput (64 channels × the real sampling rate: 30–32 kHz × 2 bytes is about 4 MB/s);
  - dropped or late records;
  - this computer's CPU before and during the test.
- Save a 60-second sample on the receiver as `.npy` or raw records, with its timestamps.
- `tools/ncs_tail.py` (standard library only) tests the simplest route: reading the `.ncs` files Cheetah is writing.
  Use it as a fallback or a baseline.

**Phase 4: the report.** Fill in `REPORT.md` from `04_REPORT_TEMPLATE.md`. Be concrete: paths, versions, ports, numbers,
and the commands you ran. Say what you could not find out and what the person must do by hand, for example open a
firewall port, plug in a switch, or check a setting in the Cheetah GUI.

## What to hand back

1. `REPORT.md`, filled in.
2. The stream-test code you wrote, in `receiver/`, with a one-paragraph README on how to run it.
3. The 60-second sample, or where it is.
4. A list of everything you installed or changed, and how to undo each item.

Then stop. Do not start building the viewer or the depth model. That comes next, from your report.
