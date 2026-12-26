import copy
from pathlib import Path
import tempfile
import unittest

import numpy as np

import features as F
import policy as P
from cohort import split
from engine import grid, interp, path
from io4 import atomic
from score import metrics


class Safety(unittest.TestCase):
    def setUp(self):
        self.rules = P.frozen()
        self.sample = dict(source="ibl", unit="dev", fs=1250, win_n=2560, lfp_scale_v=.25e-6,
                           n_windows=48, spec=dict(source="ibl", unit="dev", subject="ibl/lab/mouse",
                                                  include=True, flags=[], state="awake task", tier="B"))

    def check(self, **fields):
        m = copy.deepcopy(self.sample)
        m["spec"].update(fields)
        return P.reject("ibl", "dev", m, self.rules)

    def test_guard(self):
        self.assertIsNone(self.check())
        for fields in (dict(subject="ibl/nan"), dict(subject="ibl/mainenlab/ZM_2245"),
                       dict(species="rat"), dict(state="sleep"), dict(flags=["pretrain-only"]),
                       dict(include=False), dict(subject="PTEN/2"), dict(flags=["CNO"])):
            self.assertTrue(self.check(**fields))
        self.assertIn(P.mouse("shield_001051/747824"), self.rules[0])
        for src, unit in self.rules[2]:
            self.assertTrue(P.reject(src, unit, {}, self.rules))
        for unit in self.rules[1]:
            self.assertTrue(P.reject("ibl", unit, {}, self.rules))
        with self.assertRaises(ValueError):
            self.check(source="barry_kcnt1")

    def test_no_test_mode_or_cross_mouse(self):
        with self.assertRaises(ValueError):
            split([], "test")
        r = dict(unit="something", mouse="shared", digest="signal", crossing=True, source="ibl")
        with self.assertRaisesRegex(RuntimeError, "crosses mouse"):
            split([r, dict(r, source="allen_vbn")], "ibl")

    def test_atomic_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp)/"receipt"
            f.write_bytes(b"old")
            with self.assertRaises(ValueError):
                with atomic(f) as out:
                    out.write(b"partial")
                    raise ValueError()
            self.assertEqual(f.read_bytes(), b"old")


class Signal(unittest.TestCase):
    def test_stream(self):
        rng = np.random.default_rng(33)
        depth = np.arange(12) * 20.
        bad = depth == 60
        x = rng.normal(size=(12, 12, F.SAMPLES)).astype("f")
        ref = rng.normal(size=(12, 1, F.SAMPLES)).astype("f")
        a = F.block_features(x, depth, bad, 125)
        b = F.block_features((x+ref)*4, depth, bad, 125)
        np.testing.assert_allclose(a, b, atol=3.e-5)
        self.assertTrue((a[:, 5*F.PER_BAND:-1] == 0).all())
        self.assertEqual(a[bad, -1].item(), 1.)
        with self.assertRaises(ValueError):
            F.block_features(x, depth[::-1], bad, 125)
        with self.assertRaises(ValueError):
            F.block_features(x*0, depth, bad, 125)
        def stream():
            for _ in range(4):
                yield from x
            raise AssertionError("Read beyond signal budget")
        self.assertEqual(len(list(F.stream_blocks(stream(), depth, bad, 625))), 4)
        self.assertEqual(list(F.stream_blocks(iter(x[:11]), depth, bad, 625)), [])

    def test_geometry(self):
        d = np.arange(64, dtype="f") * 20
        g = grid(d)
        self.assertEqual(len(g), 33)
        np.testing.assert_allclose(interp(g[:, None], g, d).ravel(), d)
        np.testing.assert_array_equal(path(np.eye(3), d[:3], np.full((3,3), 1/3)), [0, 1, 2])

    def test_wrong_layers_do_not_count_as_recall(self):
        out = metrics(np.array([3, 3, 5, 5, 9]), np.array([3, 4, 5, 8, 9]), np.arange(5)*20)
        self.assertEqual(out["cell_v3"], 1.)
        self.assertEqual(out["cell_recall"], 0.)
        self.assertEqual(out["miss_rate"], 1.)


if __name__ == "__main__":
    unittest.main()
