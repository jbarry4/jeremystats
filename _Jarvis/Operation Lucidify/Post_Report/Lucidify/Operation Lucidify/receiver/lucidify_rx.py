"""Operation Lucidify: the receiver side of the stream test.

    python lucidify_rx.py [--host 127.0.0.1] [--port 5150] [--seconds 60] [--out sample_dir] [--post "Lucidify depth 1250 um"]

Standard library only (Python 3.8+), so it runs on any receiver. It connects to LucidifyBridge (route A, NetCom), reads
the frames, and measures what the live node will care about:
  - lateness: the bridge stamps each record when NetCom hands it over (its own clock, moved onto Cheetah's clock with
    -GetTimestamp), so "bridge lateness" is Cheetah -> bridge. "End-to-end lateness" adds the hop to this process; it is
    only absolute when the receiver and the bridge share a clock (same PC, or both on NTP), otherwise it is reported
    relative to the first record, like tools/ncs_tail.py;
  - throughput, records per channel, timestamp gaps (dropped records), and late records (> --late seconds);
  - with --out: the samples as .npy (int16 counts, channels x samples, CSC1 first), the record timestamps, and a JSON
    with the conversion to volts, the inversion flag and the run's statistics.
With --post it also sends one depth checkpoint (a Cheetah -PostEvent) through the bridge and reports the reply and
the event when it comes back on the Events stream (start the bridge with --events to see it).

Volts = counts * ADBitVolts. Cheetah has already applied its input inversion when InputInverted is True; the lab's
offline reader flips the sign again (invert=True). Keep that convention consistent with Sextant's feature code.
"""
import argparse
import json
import os
import socket
import struct
import sys
import time
from array import array
from datetime import datetime

MAGIC = b"LCF1"
HDR = struct.Struct("<4sBBHIq")          # magic, kind, pad, chan, payload_len, arrival_us
REC_HEAD = struct.Struct("<QIII")        # timestamp_us, channel, sample_freq, n_valid
SPR = 512
EPOCH = datetime(1970, 1, 1)


def now_us():
    # local wall clock in microseconds since 1970-01-01 local time: the same convention as Cheetah's timestamps
    return int((datetime.now() - EPOCH).total_seconds() * 1e6)


def lower_priority():
    try:
        if os.name == "nt":
            import ctypes
            ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00004000)
        else:
            os.nice(10)
    except Exception:
        pass


def recv_exact(sock, n, buf=None):
    buf = bytearray(n) if buf is None else buf
    view = memoryview(buf)
    got = 0
    while got < n:
        k = sock.recv_into(view[got:], n - got)
        if k == 0:
            raise ConnectionError("bridge closed the connection")
        got += k
    return buf


def save_npy(path, typecode_descr, shape, chunks):
    """Write a C-order .npy without numpy. chunks: iterable of bytes-like, concatenated in order."""
    header = "{'descr': '%s', 'fortran_order': False, 'shape': %s, }" % (typecode_descr, repr(tuple(shape)))
    pad = 64 - (10 + len(header) + 1) % 64
    header = header + " " * pad + "\n"
    with open(path, "wb") as f:
        f.write(b"\x93NUMPY\x01\x00" + struct.pack("<H", len(header)) + header.encode("latin-1"))
        for c in chunks:
            f.write(c)


def quantile(sorted_vals, p):
    return sorted_vals[min(len(sorted_vals) - 1, int(p * len(sorted_vals)))] if sorted_vals else float("nan")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=5150)
    ap.add_argument("--seconds", type=float, default=60)
    ap.add_argument("--out", default="")
    ap.add_argument("--late", type=float, default=2.0, help="a record later than this (s) counts as late")
    ap.add_argument("--post", default="", help="send this depth checkpoint (Cheetah -PostEvent) after 5 s")
    ap.add_argument("--stats", type=float, default=5)
    a = ap.parse_args()
    lower_priority()

    sock = socket.create_connection((a.host, a.port), timeout=10)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 8 << 20)
    sock.settimeout(30)
    print("connected to bridge %s:%d" % (a.host, a.port), flush=True)

    meta, events, replies = {}, [], []
    samples = {}                  # chan -> array('h') of samples (only while saving)
    rec_ts = {}                   # chan -> array('Q') of record timestamps
    rec_nv = {}                   # chan -> array('H') of n_valid
    last_ts, per_chan = {}, {}
    gaps = late = n_rec = n_bytes = 0
    lat_bridge, lat_e2e, win_b, win_e = [], [], [], []
    e2e_offset = None
    t_start = time.time()
    t_stats = t_start + a.stats
    posted = False
    win_rec = win_bytes = 0
    hdr_buf = bytearray(HDR.size)
    first_ts = None

    try:
        while time.time() - t_start < a.seconds:
            recv_exact(sock, HDR.size, hdr_buf)
            magic, kind, _, chan, plen, arrival = HDR.unpack(hdr_buf)
            if magic != MAGIC:
                sys.exit("stream out of sync (bad magic)")
            payload = recv_exact(sock, plen)
            t_now = now_us()
            if kind == 1:
                ts, ch, fs, nv = REC_HEAD.unpack_from(payload, 0)
                if first_ts is None:
                    first_ts = ts
                end_us = ts + (nv * 1e6 / fs if fs else 0)
                lb = (arrival + meta.get("_clock_offset_us", 0) - end_us) / 1e6
                le = (t_now - end_us) / 1e6
                if e2e_offset is None:
                    e2e_offset = le
                lat_bridge.append(lb); lat_e2e.append(le); win_b.append(lb); win_e.append(le)
                if le > a.late:
                    late += 1
                prev = last_ts.get(chan)
                if prev is not None and fs:
                    step = SPR * 1e6 / fs
                    if abs(ts - (prev + step)) > 0.5 * step:
                        gaps += 1
                last_ts[chan] = ts
                per_chan[chan] = per_chan.get(chan, 0) + 1
                n_rec += 1; n_bytes += plen + HDR.size; win_rec += 1; win_bytes += plen + HDR.size
                if a.out:
                    if chan not in samples:
                        samples[chan] = array("h"); rec_ts[chan] = array("Q"); rec_nv[chan] = array("H")
                    s = array("h"); s.frombytes(bytes(payload[20:20 + 2 * SPR]))
                    samples[chan].extend(s[:nv])
                    rec_ts[chan].append(ts); rec_nv[chan].append(nv)
            elif kind == 2:
                ets, ttl, eid = struct.unpack_from("<qhh", payload, 0)
                text = bytes(payload[12:]).decode("utf-8", "replace")
                events.append({"timestamp_us": ets, "ttl": ttl, "event_id": eid, "text": text,
                               "arrival_local": datetime.now().isoformat(timespec="milliseconds")})
                print("EVENT  ts=%d  \"%s\"" % (ets, text), flush=True)
            elif kind == 3:
                meta = json.loads(bytes(payload).decode("utf-8"))
                print("meta: source=%s state=%s channels=%d" % (meta.get("source"), meta.get("state", "-"),
                                                                 len(meta.get("channels", {}))), flush=True)
            elif kind == 4:
                r = bytes(payload).decode("utf-8", "replace")
                replies.append(r)
                print("bridge reply: " + r, flush=True)

            if a.post and not posted and time.time() - t_start > 5:
                sock.sendall(("POST " + a.post + "\n").encode("utf-8"))
                print("sent checkpoint: " + a.post + "  at " + datetime.now().isoformat(timespec="milliseconds"), flush=True)
                posted = True

            if time.time() >= t_stats:
                dt = a.stats
                win_b.sort(); win_e.sort()
                print("%5.0fs  %6.0f rec/s  %5.2f MB/s  bridge late med %.3fs p95 %.3fs  e2e med %.3fs p95 %.3fs  gaps %d  chans %d"
                      % (time.time() - t_start, win_rec / dt, win_bytes / dt / 1e6, quantile(win_b, .5), quantile(win_b, .95),
                         quantile(win_e, .5), quantile(win_e, .95), gaps, len(per_chan)), flush=True)
                win_b, win_e, win_rec, win_bytes = [], [], 0, 0
                t_stats += a.stats
    except (ConnectionError, socket.timeout) as e:
        print("stopped: %s" % e, flush=True)
    finally:
        sock.close()

    elapsed = time.time() - t_start
    lat_bridge.sort(); lat_e2e.sort()
    recs = sorted(per_chan.values())
    rep = {
        "seconds": round(elapsed, 2), "channels": len(per_chan), "records": n_rec,
        "records_per_channel_min_max": [recs[0], recs[-1]] if recs else None,
        "MB": round(n_bytes / 1e6, 2), "MB_per_s": round(n_bytes / 1e6 / max(elapsed, 1e-9), 3),
        "expected_MB_per_s_at_fs": round(len(per_chan) * 30000 * 2 / 1e6, 3),
        "gaps": gaps, "late_records_over_%gs" % a.late: late,
        "bridge_late_s": {"median": round(quantile(lat_bridge, .5), 4), "p95": round(quantile(lat_bridge, .95), 4),
                          "max": round(quantile(lat_bridge, 1), 4)},
        "end_to_end_late_s": {"median": round(quantile(lat_e2e, .5), 4), "p95": round(quantile(lat_e2e, .95), 4),
                              "max": round(quantile(lat_e2e, 1), 4),
                              "note": "absolute only if this PC and the bridge share a clock"},
        "events": events, "bridge_replies": replies,
    }
    print(json.dumps({k: v for k, v in rep.items() if k not in ("events",)}, indent=1), flush=True)

    if a.out and samples:
        os.makedirs(a.out, exist_ok=True)
        chans = sorted(samples)
        # line the channels up on their shared record timestamps so that column j is the same instant on every row
        common = set(rec_ts[chans[0]])
        for c in chans[1:]:
            common &= set(rec_ts[c])
        common = sorted(common)
        rows = []
        for c in chans:
            idx = {t: i for i, t in enumerate(rec_ts[c])}
            pos, offs = 0, []
            for nv in rec_nv[c]:
                offs.append(pos); pos += nv
            row = array("h")
            for t in common:
                i = idx[t]
                row.extend(samples[c][offs[i]:offs[i] + rec_nv[c][i]])
            rows.append(row)
        n = min(len(r) for r in rows)
        save_npy(os.path.join(a.out, "csc_int16.npy"), "<i2", (len(chans), n), (r[:n].tobytes() for r in rows))
        save_npy(os.path.join(a.out, "record_timestamps_us.npy"), "<u8", (len(common),), [array("Q", common).tobytes()])
        save_npy(os.path.join(a.out, "channels.npy"), "<i4", (len(chans),), [array("i", chans).tobytes()])
        info = {"rows": ["CSC%d" % c for c in chans], "n_samples": n, "sampling_frequency_hz": 30000,
                "first_sample_timestamp_us": common[0] if common else None,
                "timestamp_convention": "microseconds since 1970-01-01, local time of the rig (Cheetah)",
                "samples_per_record": SPR, "records_dropped_to_align": {"CSC%d" % c: len(rec_ts[c]) - len(common) for c in chans},
                "meta_from_bridge": meta, "result": rep}
        with open(os.path.join(a.out, "sample_meta.json"), "w") as f:
            json.dump(info, f, indent=1)
        print("saved %d channels x %d samples (%.1f s) to %s" % (len(chans), n, n / 30000.0, a.out), flush=True)


if __name__ == "__main__":
    main()
