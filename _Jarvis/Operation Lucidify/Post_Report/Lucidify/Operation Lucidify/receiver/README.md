# receiver/

**What it is.** Route A (NetCom) stream test, in two pieces:

- `LucidifyBridge.exe` (C#, x86) uses Neuralynx's own .NET NetCom client to open CSC1–64 and Events in Cheetah. It
  re-serves every record over a plain TCP socket and accepts only two kinds of command back: depth checkpoints
  (`POST <text>` → `-PostEvent`) and `-Get…` queries.
- `lucidify_rx.py` (Python 3.8+, standard library only) reads that socket. It measures latency, throughput and gaps,
  can post a checkpoint, and saves a sample as `.npy`.

**Where it ran.** Both ran on the rig itself (DESKTOP-TBDKE24) on 2026-11-28, at below-normal priority, over localhost,
because no second machine was available. For real use, run both on the receiver with `--server <rig IP>`.

**What it saved.** `sample_live_60s/` holds 65.9 s of all 64 channels with Cheetah acquiring the H3 config and no animal:

- `csc_int16.npy`: 64 × N int16 counts, CSC1 first;
- `record_timestamps_us.npy`: µs since 1970-01-01, local time;
- `channels.npy` and `sample_meta.json`: per-channel facts and the run's statistics.

Volts = counts × 9.1552734375e-8. Results are in `../REPORT.md` §5.

```
# build (once; uses the C# compiler in .NET Framework 4.x; nothing to install)
powershell -ExecutionPolicy Bypass -File receiver\build.ps1
#   on a machine without Cheetah: copy MNetComClient3.dll + NetComClient3.dll from the rig's
#   C:\Program Files\Neuralynx\Cheetah\Resources\NeuralynxFirmwareUpdater\ and pass -NetComDir <that folder>
#   (the bin\ folder built here already contains them; it needs the VC++ 2012 x86 runtime)

# 1. bridge (Cheetah must be running; it refuses to start while Cheetah is RECORDING unless --allow-recording)
receiver\bin\LucidifyBridge.exe --server localhost --channels 1-64 --events --listen 127.0.0.1:5150
#   from the receiver:  --server 132.198.72.150   (allow LucidifyBridge.exe inbound TCP from the rig: Cheetah connects back on 262xx)
#   other modes:        --info (Cheetah facts as JSON)   --post "Lucidify depth 1250 um"   --replay "<session folder>" (no Cheetah)

# 2. receiver (any OS, standard library only)
python receiver\lucidify_rx.py --port 5150 --seconds 66 --out sample_live_60s --post "Lucidify depth 0000 um"

# CPU of Cheetah / bridge / python while it runs
powershell -ExecutionPolicy Bypass -File receiver\cpu_sampler.ps1 -Seconds 60 -Out cpu.csv
```

**Wire format** (little-endian). Each frame is a 20-byte header, `"LCF1" | u8 kind | u8 0 | u16 csc | u32 len | i64 arrival_us`,
then a payload whose type depends on `kind`:

- kind 1, CSC record: the payload is the 1044-byte `.ncs` record (`u64 ts, u32 ch, u32 fs, u32 n_valid, i16[512]`);
- kind 2, event: `i64 ts, i16 ttl, i16 id, utf-8 text`;
- kind 3, meta JSON;
- kind 4, command reply.

**Gotcha found tonight.** NetCom's .NET client hands the CSC callback the wrong stream name when many streams are
opened at once. The bridge keys on the record's `dwChannelNum` (CSC1 = 32 in the H3 config) and learns the map by
opening the streams one at a time.
