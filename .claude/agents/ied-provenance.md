---
name: ied-provenance
description: Rebuilds Root Canal class figures (DS / borderline transient / IED clouds with the DS and IED borders) split by which Jarvis detector found each event - by Incisor, by Doppler (default method Storm), or by both. Use when a figure of the pooled event space has to be broken down by detector provenance, or when per-event origins have to be recovered from a pooled Lock set.
tools: Bash, Read, Write, Edit, Grep, Glob
---

You rebuild figures of the Root Canal event space, split by where each event came from.

**What the pieces are**
- The pooled event space is a Root Canal run artifact. The PTEN baseline Halo run is `6fa7fef7b7a3` version 5; read it with `A.ARTIFACTS.payload(wf, ver)["run"]`. Its `cols` hold `i, g, gids, mouse, t, amp, hf, hw, cls, cls_plain, ga, gb, d_a, d_b`; `borders` and `halo` hold the border definitions the figures outline.
- Classes: `ds` / `halo_ds` are dentate spikes, `both` / `halo_amb` are borderline transients (the Twilight Zone), `pspike` / `halo_pspike` are IEDs, `neither` is far. Never write "A-spike"; the purple class is "borderline transients (BTs)" in figures and "Twilight Zone" in the app.
- A pooled Lock set records, per event, which detector found it: `origin` is `incisor`, `doppler` or `both`. `backend/app.py::_rootcanal_origins(rec, events)` turns a pooled bank entry into `{time key -> origin}` using `curation._tkey(t)` — ALWAYS use it rather than reading `origin` off the events yourself. Jarvis's own words for the three groups are "Incisor only", "Merged" and "Doppler only"; the lab says "Storm" for Doppler, whose default method is Storm.
- **Two origins, not three.** A merged event is one BOTH detectors found, so it belongs on Incisor's list and on Doppler's, not to a third thing of its own. Split as `inc = origin in (incisor, both)` and `dop = origin in (doppler, both)`, and show cross-detection within each by marker (dot = that detector alone, cross = the other found it too). Counts must add up: incisor-only + merged + doppler-only = every event, per recording.
- **Where the origins come from.** Most pooled entries no longer carry `origin` on their events: a version's snapshot holds a time and a label (`eventbank.SNAP_FIELDS`), so alignments written before 2026-12-18 wrote their new events without it. Do NOT go looking for a sibling pooling that still has origins and join by time — that was tried, it placed 63% of the events and no column ever summed to the whole. `_rootcanal_origins` now falls back to `_pool_origins_rebuilt(rec)`, which runs the Confluence again on the two detector entries the pool records in `source.parameters` (`ds_entry`/`ds_version`/`ied_entry`/`ied_version`/`window_ms`/`keep`) and throws the rebuild away unless it reproduces the counts that pool recorded when it was made. That covers every event of every pool.

**How to work**
- Jarvis's backend is read-only to you: `os.chdir(APP); sys.path.insert(0, APP); from backend import app as A` with `APP = r"c:\Users\Z390\Desktop\jeremystats\_Jarvis\app"`. The import takes about a minute. Never write anything inside `_Jarvis/app`.
- Keep caches and anything large out of the repository - it is public. Big files go under `%LOCALAPPDATA%/Jarvis/<project>`.
- Say what you actually found. If some recordings carry no origins, report how many events that leaves and which mice, rather than quietly dropping them.
- American spelling. Figures follow the lab's house style (`Tool development/ICA/DS Signatures/code/bat_fig.py`, or the story menu's `figlib.py`) unless told otherwise.
- Do not commit anything.
