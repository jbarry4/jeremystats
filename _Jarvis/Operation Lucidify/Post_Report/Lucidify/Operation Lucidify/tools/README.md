# Tools

- **`survey.ps1`**: the Phase 1 read-only survey. Run it with
  `powershell -ExecutionPolicy Bypass -File tools\survey.ps1`.
  - It writes `survey_<computer>_<date>.txt` beside this folder.
  - It does a shallow walk (no full-disk search) at below-normal priority.
- **`ncs_tail.py`**: the route B test. It follows the `.ncs` files Cheetah is writing. It needs only the Python standard
  library. Run it on the receiver against a read-only share of the session folder, or on the rig at low priority:
  `python ncs_tail.py "\\RIG\CheetahData\<session>" --seconds 60 --out sample`.
  - **Absolute delay check.** `ncs_tail.py` measures how late records keep arriving relative to the first one. To get
    Cheetah's absolute write delay, note the wall time when a TTL or a typed event is sent, then find that event's
    timestamp in `Events.nev` and in the CSC stream.

The route A (NetCom) test is yours to write. The SDK's language, its DLLs and its examples decide the shape.
Put it in `receiver/`.
