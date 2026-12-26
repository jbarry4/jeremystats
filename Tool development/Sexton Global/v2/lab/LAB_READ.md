# Sexton Global v2 and Sexton v5 on the lab recordings (2026-12-25)

The user, 12-25: "can you run our KCNT1 and PTEN mice on the most recent Global and the most recent HIP focused
one? And let me know what the results say?"

- **Global:** v2 L3 final models (5 seeds), read with `sg.labread`. VACC job 7485606, about 2 s per recording.
  Readings are in `E:\Sexton Data\Global\labread\L3` and on the VACC at `sexton_global/labread/L3`.
- **Hippocampus model:** Sexton v5 pspl, the latest v5. It already read these 77 recordings on 12-24
  (`E:\Sexton Data\v5\lab_check\v5pspl`, `summary_v3.json`); it was not rerun.
- **Recordings:** the same 77 as the v5 lab check: 31 PTEN, 46 KCNT1; 61 DS hits and 16 DS misses from the Miss check.
- **Rules:** reading only, frozen models; nothing trains or tunes on these recordings. The comparison rules were
  written in `compare.py` before the Global readings were looked at.

## Checks

| | Global v2 | v5 pspl |
|---|---|---|
| Finest level | Allen Beryl, with one DG and no blades | blades, hilus and CA1 strata |
| Check on a DS hit | DG called within 40 um of both DS sinks | the matching blade at each sink ("both blades"); also counted with any dentate class |

## DS hits with dentate at both sinks

| Group | Hits | Global | v5, both blades | v5, any dentate |
|---|---|---|---|---|
| KCNT1 2026 | 23 | 22 | 23 | 23 |
| PTEN 2023-25 | 22 | 15 | 17 | 16 |
| KCNT1 2023-25 | 16 | 8 | 7 | 9 |
| **All** | **61** | **45** | **47** | **48** |

- **The two models fail on the same recordings.**
  - Both see dentate at both sinks on 43 hits; both miss on 11.
  - Global alone succeeds on 2; v5 alone on 5.
  - The two use unrelated features: Global's are local and work on short spans; v5's come from the window.
- **Contact-by-contact agreement with v5:** median 85%, mean 71%, over CA1 / dentate / CA3 / not hippocampus.
  - KCNT1 2026: median 94%.
  - Most disagreements: v5 CA1 where Global says not hippocampus; v5 dentate where Global says CA1 or CA3.
- **The 11 shared failures:**
  - 7 are KCNT1 2023-25. On 4 of them (m461 s2, m416 s1, m835 s1, m812 s5), Global calls most of the shank
    isocortex, and v5 calls CA1 with no dentate, or the upper blade only.
  - 4 are PTEN 2023-25 (m22 s3, m13 s2, m7 s2, m5 s2). Where the DS sinks put the dentate, Global calls CA3,
    fiber tract or cortex.
- **The 16 DS misses:**
  - Global finds no hippocampus at all on 6: STR, MB, a ventricle, or isocortex. v5 says "no hippocampus" on 5 of
    the same 6.
  - Global calls some DG on 6; v5 calls both blades on 3.
- **Tracks:**
  - Blind, Global puts most tips near AP -4.1, ML 3.6-4.5: the intermediate or ventral hippocampus, which holds
    the same CA1-to-dentate sequence. Without a plan it cannot tell this from the dorsal target.
  - With the craniotomy plan (AP -2.2, ML 1.4, vertical), the tip stays on the plan. The track adds nothing beyond
    the plan, so it is not used as evidence.

Code: `code/sg/labread.py` (VACC), `lab/compare.py` (PC). Results: `lab/results/lab_compare_L3_pspl.json`.
