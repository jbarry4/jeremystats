"""Operation Lucidify, route B: follow the CSC files Cheetah is writing, live.

    python ncs_tail.py <session folder> [--channels 1-64] [--seconds 60] [--out sample] [--poll 0.25]

Standard library only, so it runs anywhere: on the receiver against a read-only network share of the rig's data
folder (preferred), or on the rig itself at low priority. Every poll it reads the complete 1044-byte records that
appeared since the last one in each CSCn.ncs. It reports latency (the newest sample's acquisition time against
wall time; the first record of the run sets the offset between the two clocks, so what it measures is how late
records keep arriving after that), throughput and missing records. With --out it saves the raw records it saw
(one .bin per channel, the same record layout) and a JSON of the header facts, for the receiver to turn into numpy.

NCS layout (confirmed from the lab's own reader): a 16 KiB ASCII header, then records of
uint64 timestamp_us, uint32 channel, uint32 sample_freq, uint32 n_valid, int16 samples[512], little-endian.
"""
import argparse
import json
import os
import re
import struct
import sys
import time

HEADER = 16 * 1024
REC = 1044
SPR = 512
HEAD_FMT = "<QIII"


def lower_priority():
    try:
        if os.name == "nt":
            import ctypes
            BELOW_NORMAL = 0x00004000
            ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), BELOW_NORMAL)
        else:
            os.nice(10)
    except Exception:
        pass


def header_facts(path):
    with open(path, "rb") as f:
        raw = f.read(HEADER).split(b"\x00", 1)[0].decode("latin-1", "replace")
    out = {}
    for line in raw.splitlines():
        line = line.strip()
        if line.startswith("-"):
            k, _, v = line[1:].partition(" ")
            out[k] = v.strip()
    keep = ("SamplingFrequency", "ADBitVolts", "ADChannel", "InputInverted", "DspLowCutFrequency", "DspHighCutFrequency",
            "AcqEntName", "TimeCreated", "ApplicationName", "HardwareSubSystemName", "ReferenceChannel")
    return {k: out[k] for k in keep if k in out}


def parse_channels(spec):
    out = []
    for part in spec.split(","):
        a, _, b = part.partition("-")
        out += list(range(int(a), int(b or a) + 1))
    return out


def csc_files(folder, chans):
    files = {}
    for name in os.listdir(folder):
        m = re.match(r"^CSC(\d+)(?:_(\d+))?\.ncs$", name, re.I)
        if m and int(m.group(1)) in chans:
            k = int(m.group(1))
            part = int(m.group(2) or 0)
            if k not in files or part > files[k][0]:
                files[k] = (part, os.path.join(folder, name))   # the newest continuation file is the live one
    return {k: v[1] for k, v in files.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--channels", default="1-64")
    ap.add_argument("--seconds", type=float, default=60)
    ap.add_argument("--poll", type=float, default=0.25)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    lower_priority()
    files = csc_files(a.folder, set(parse_channels(a.channels)))
    if not files:
        sys.exit("no CSCn.ncs files for those channels in %s" % a.folder)
    facts = {k: header_facts(p) for k, p in files.items()}
    print("following %d channels in %s" % (len(files), a.folder))
    print("channel 1 header:", json.dumps(facts.get(min(files)), indent=None))
    handles, pos, sinks = {}, {}, {}
    for k, p in files.items():
        f = open(p, "rb")
        size = os.fstat(f.fileno()).st_size        # not os.path.getsize: on Windows the directory entry of a file that
                                                   # Cheetah holds open for writing reads 0 bytes until it is closed
        n = max(0, (size - HEADER) // REC)
        pos[k] = HEADER + n * REC                  # start at the live edge
        handles[k] = f
        if a.out:
            os.makedirs(a.out, exist_ok=True)
            sinks[k] = open(os.path.join(a.out, "CSC%d.bin" % k), "wb")
    offset = None                                  # wall clock minus acquisition clock, fixed by the first record
    lat, n_rec, n_bytes, gaps = [], 0, 0, 0
    # Lucidify survey addition: Cheetah 6.4.2 timestamps are microseconds since 1970-01-01 in LOCAL time (checked against
    # the log on the rig), so on the rig, or on a receiver whose clock is synced and in the same time zone, the absolute
    # lateness is simply local-now minus the record's last sample time.
    from datetime import datetime as _dt
    _epoch = _dt(1970, 1, 1)
    lat_abs = []
    last_ts = {}
    t_end = time.time() + a.seconds
    while time.time() < t_end:
        for k, f in handles.items():
            size = os.fstat(f.fileno()).st_size
            n = (size - pos[k]) // REC
            if n <= 0:
                continue
            f.seek(pos[k])
            buf = f.read(n * REC)
            pos[k] += n * REC
            now = time.time()
            now_local = (_dt.now() - _epoch).total_seconds()
            for i in range(n):
                ts, ch, fs, nv = struct.unpack_from(HEAD_FMT, buf, i * REC)
                if k in last_ts and fs:
                    expect = last_ts[k] + SPR / fs * 1e6
                    if abs(ts - expect) > 0.5 * SPR / fs * 1e6:
                        gaps += 1
                last_ts[k] = ts
                end_s = (ts + nv / max(fs, 1) * 1e6) / 1e6
                if offset is None:
                    offset = now - end_s
                lat.append(now - (end_s + offset))
                lat_abs.append(now_local - end_s)
            n_rec += n
            n_bytes += n * REC
            if a.out:
                sinks[k].write(buf)
        time.sleep(a.poll)
    for f in list(handles.values()) + list(sinks.values()):
        f.close()
    lat.sort()
    lat_abs.sort()
    qa = (lambda p: lat_abs[min(len(lat_abs) - 1, int(p * len(lat_abs)))] if lat_abs else float("nan"))
    q = (lambda p: lat[min(len(lat) - 1, int(p * len(lat)))] if lat else float("nan"))
    rep = {"channels": len(files), "records": n_rec, "MB": round(n_bytes / 1e6, 2), "seconds": a.seconds,
           "MB_per_s": round(n_bytes / 1e6 / a.seconds, 2), "gaps": gaps,
           "late_s_median": round(q(0.5), 3), "late_s_p95": round(q(0.95), 3), "late_s_max": round(q(1.0), 3),
           "abs_late_s_median": round(qa(0.5), 3), "abs_late_s_p95": round(qa(0.95), 3), "abs_late_s_max": round(qa(1.0), 3),
           "note": "lateness is measured against the first record's arrival, so it is the extra delay records "
                   "pick up after the start, not Cheetah's absolute write delay; see README for the absolute check"}
    print(json.dumps(rep, indent=1))
    if a.out:
        json.dump({"headers": facts, "result": rep}, open(os.path.join(a.out, "tail_meta.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
