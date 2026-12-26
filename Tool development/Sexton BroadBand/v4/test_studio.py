"""Exercise desktop inference on synthetic int16 recordings and a held-out public replay."""
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from types import SimpleNamespace
from urllib import request

import numpy as np
from localize import DEFAULT, RESULTS, analyze, read
from studio import serve

WINDOW = 2560
DEMO = Path(r"E:\Sexton Data\v3\shards\ibl\3eb6e6e0-8a57-49d6-b7c9-f39d5834e682")


def settings(file, live=False):
    return dict(path=str(file), channels=32, pitch=20, scale=.25, fs=1250, bad="", start=0,
                awake=True, live=live)


def append(file, windows):
    rng = np.random.default_rng(111)
    with file.open("ab") as f:
        for _ in range(windows):
            x = rng.normal(0, 20, (WINDOW, 32))
            x += np.sin(np.arange(WINDOW)[:,None]*.04)*np.linspace(-400,400,32)
            f.write(x.astype("<i2").tobytes())


@unittest.skipUnless((DEFAULT/"manifest.json").exists(), "requires verified v4 model bundle")
class Desktop(unittest.TestCase):
    def test_partial_and_multiunit(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/"short.dat"
            rng=np.random.default_rng(95)
            with f.open("wb") as buf:
                for _ in range(12):
                    buf.write(rng.normal(0,70,(25600,16)).astype("<i2").tobytes())
            a=SimpleNamespace(input=f,models=DEFAULT,cells=False,span=False,survey=True,
                    multiunit=True,pairs=False,blocks=1,new_awake_control=True,pitch=20,
                    channels=16,fs=12500,scale=.195,reverse=False,bad=[],start=0)
            result=analyze(a)
            self.assertEqual(result["arm"],"terrain")
            self.assertEqual(len(result["models"]),15)
            step=result["steps"][0]
            self.assertEqual(np.shape(step["fast"]),(2,16))
            self.assertIn(step["support"]["hippocampus"],("weak","review","supported"))
            self.assertEqual(len(result["history"]),1)

    def test_span_duration_and_pairing(self):
        from localize import raw_windows
        from scipy.signal import resample_poly
        rng=np.random.default_rng(87)
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/"control.dat"
            with f.open("wb") as buf:
                for _ in range(12):
                    x=rng.normal(0,25,(2*WINDOW*12,20)).astype("<i2")
                    buf.write(x.tobytes())
            a=SimpleNamespace(input=f,models=DEFAULT,cells=False,span=True,pairs=True,blocks=12,
                  new_awake_control=True,pitch=20,channels=20,fs=2500,scale=.195,reverse=False,bad=[3,4,7],start=0)
            result=analyze(a)
            self.assertEqual(result["arm"],"span")
            self.assertEqual(len(result["steps"]),12)
            self.assertAlmostEqual(result["steps"][-1]["elapsed"],294.912)
            self.assertEqual(result["steps"][0]["channels"][:2],["1+2","3+4"])
            self.assertTrue(result["steps"][0]["bad"][1])
            self.assertFalse(result["steps"][0]["bad"][3])
            self.assertEqual(len(result["models"]),15)
            a.cells=True
            with self.assertRaisesRegex(ValueError,"standard decisions"):
                analyze(a)
            reader=SimpleNamespace(rows=[dict(bad=False) for i in range(20)],fs=2500,
               n_samples=len(x),read=lambda i,j:x[i:j].T.astype("f")*.195e-6)
            z=np.concatenate(list(raw_windows(reader,0,None,1,True,True)),axis=1)
            ref=resample_poly((x.T[::2].astype("f")+x.T[1::2])*.0975,1,2,axis=1)
            np.testing.assert_allclose(z,ref,atol=5.e-6)

    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp, serve() as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            self.addCleanup(server.shutdown)
            base = "http://"+server.host
            file = Path(tmp)/"control.bin"
            append(file, 12)

            def call(endpoint, req=None):
                data = None if req is None else json.dumps(req).encode()
                obj = request.Request(base+endpoint, data=data,
                                      headers={"Origin":base, "Content-Type":"application/json"})
                with request.urlopen(obj, timeout=20) as resp:
                    return json.load(resp)

            def wait_for(check):
                until = time.monotonic()+35
                while time.monotonic()<until:
                    state = call("/state")
                    if state.get("error"):
                        self.fail(state["error"])
                    if check(state):
                        return state
                    time.sleep(.12)
                self.fail("Timed out")

            try:
                call("/start", settings(file))
                offline = wait_for(lambda r:r["phase"]=="complete")["reading"]["steps"][0]
                self.assertEqual(len(offline["layers"]), 32)
                self.assertEqual(offline["seconds"], 24.576)
                self.assertEqual(len(offline["gamma"]), 3)
                call("/start", settings(file, True))
                wait_for(lambda r:r["phase"]=="following" and r.get("connected"))
                append(file, 12)
                live = wait_for(lambda r:r.get("reading"))["reading"]["steps"][0]
                self.assertEqual(live, offline)
                append(file, 12)
                next_step = wait_for(lambda r:len(r["reading"]["steps"])==2)
                self.assertEqual(next_step["reading"]["steps"][-1]["elapsed"],49.152)
                call("/stop", {})
            finally:
                server.session.stop()
                server.shutdown()

    @unittest.skipUnless(DEMO.exists(), "requires local public development mirror")
    def test_replay(self):
        for cells in (False, True):
            case = analyze(SimpleNamespace(input=DEMO, models=DEFAULT, cells=cells))
            ref = read(RESULTS / ("replay_ibl_calibrated.json" if cells else "replay_ibl.json"))
            self.assertEqual(len(case["steps"]), len(ref["steps"]))
            for actual, expected in zip(case["steps"], ref["steps"]):
                self.assertEqual(actual["layers"], expected["layers"])
                np.testing.assert_allclose(actual["probability"], expected["probability"], atol=.00002)


if __name__ == "__main__":
    unittest.main()
