# -*- coding: utf-8 -*-
"""Leadline tests on small synthetic files: every native reader, the probe parsers, plans, signal steps, the
hippocampal region rules and the outputs. No model bundle and no torch needed.

    python -m unittest discover -s tests -v
"""
import json
import os
import shutil
import struct
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from leadline import plan as P                                     # noqa: E402
from leadline.io import detect, open_recording                    # noqa: E402
from leadline.probes import catalog, load_file, resolve           # noqa: E402

FS_LF = 2500.0


def sine(n, fs, f=7.0, amp=100.0, phase=0.0):
    return amp * np.sin(2 * np.pi * f * np.arange(n) / fs + phase)


class Tmp(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix='leadline_test_')

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)


# ------------------------------------------------------------------ readers
class TestSpikeGLX(Tmp):
    def write(self, with_geom=True, n=FS_LF * 4):
        n = int(n)
        nch = 385
        X = np.zeros((n, nch), np.int16)
        X[:, 5] = sine(n, FS_LF).astype(np.int16)
        X[:, 384] = 1                                            # sync
        stem = os.path.join(self.d, 'run_g0_t0.imec0')
        X.tofile(stem + '.lf.bin')
        imro = '(0,384)' + ''.join('(%d 0 0 500 250 1)' % i for i in range(384))
        lines = ['imSampRate=%g' % FS_LF, 'nSavedChans=385', 'snsApLfSy=0,384,1', 'imAiRangeMax=0.6',
                 'imDatPrb_type=0', 'imDatPrb_pn=PRB_1_4_0480_1', 'snsSaveChanSubset=all', '~imroTbl=' + imro]
        if with_geom:
            geom = '(PRB_1_4_0480_1,1,0,70)' + ''.join(
                '(0:%d:%d:1)' % ([43, 11, 59, 27][i % 4], 20 * (i // 2)) for i in range(384))
            lines.append('~snsGeomMap=' + geom)
        open(stem + '.lf.meta', 'w').write('\n'.join(lines) + '\n')
        return stem + '.lf.bin'

    def test_read_and_scale(self):
        p = self.write()
        self.assertEqual(detect(p), 'spikeglx')
        rec = open_recording(p)
        self.assertEqual(rec.n_channels, 384)
        self.assertEqual(rec.fs, FS_LF)
        x = rec.read(0, 2500, [5])[0]
        want = sine(2500, FS_LF).astype(np.int16) * 0.6 / 512 / 250
        np.testing.assert_allclose(x, want, rtol=1e-9)
        self.assertEqual(rec.probe.y[5], 40.0)
        self.assertEqual(rec.probe.x[5], 11.0)

    def test_imro_layout_without_geom(self):
        rec = open_recording(self.write(with_geom=False))
        self.assertIn('imro layout', rec.probe.name)
        np.testing.assert_allclose(rec.probe.y[:4], [0, 0, 20, 20])

    def test_folder_and_meta_probe_file(self):
        p = self.write()
        rec = open_recording(self.d)
        self.assertEqual(rec.fmt, 'spikeglx')
        pr = load_file(os.path.splitext(p)[0] + '.meta')
        self.assertEqual(len(pr), 384)


class TestOpenEphys(Tmp):
    def test_binary_lfp_ap_and_settings(self):
        rd = os.path.join(self.d, 'Record Node 101', 'experiment1', 'recording1')
        streams = []
        for name, fs, nch in (('Neuropix-PXI-100.ProbeA-LFP', 2500.0, 384), ('Neuropix-PXI-100.ProbeA-AP', 30000.0, 384)):
            fd = os.path.join(rd, 'continuous', name)
            os.makedirs(fd)
            n = int(fs * 2)
            X = np.zeros((n, nch), np.int16)
            X[:, 3] = sine(n, fs).astype(np.int16)
            X.tofile(os.path.join(fd, 'continuous.dat'))
            streams.append({'folder_name': name + '/', 'stream_name': name, 'sample_rate': fs, 'num_channels': nch,
                            'channels': [{'channel_name': 'CH%d' % (i + 1), 'bit_volts': 0.195, 'units': 'uV'}
                                         for i in range(nch)]})
        json.dump({'continuous': streams}, open(os.path.join(rd, 'structure.oebin'), 'w'))
        xs = ' '.join('CH%d="%d"' % (i, [43, 11, 59, 27][i % 4]) for i in range(384))
        ys = ' '.join('CH%d="%d"' % (i, 20 * (i // 2)) for i in range(384))
        open(os.path.join(self.d, 'Record Node 101', 'settings.xml'), 'w').write(
            '<SETTINGS><NP_PROBE probe_name="Neuropixels 1.0"><ELECTRODE_XPOS %s/><ELECTRODE_YPOS %s/></NP_PROBE>'
            '</SETTINGS>' % (xs, ys))
        rec = open_recording(self.d)
        self.assertEqual(rec.fmt, 'openephys-binary')
        self.assertEqual(rec.fs, 2500.0)
        self.assertIsNotNone(rec.fast)
        self.assertEqual(rec.fast.fs, 30000.0)
        x = rec.read(0, 100, [3])[0]
        np.testing.assert_allclose(x, sine(100, 2500.0).astype(np.int16) * 0.195e-6)
        self.assertEqual(rec.probe.y[3], 20.0)

    def test_legacy_continuous(self):
        fs = 1000.0
        hdr = ("header.format = 'Open Ephys Data Format';\nheader.sampleRate = %d;\nheader.bitVolts = 0.195;\n"
               % fs).encode('latin-1').ljust(1024, b' ')
        for c in (1, 2, 10):
            x = (sine(2048, fs, phase=c)).astype('>i2')
            with open(os.path.join(self.d, '100_CH%d.continuous' % c), 'wb') as f:
                f.write(hdr)
                for r in range(2):
                    f.write(struct.pack('<qHH', r * 1024, 1024, 0))
                    f.write(x[r * 1024:(r + 1) * 1024].tobytes())
                    f.write(bytes(range(10)))
        rec = open_recording(self.d)
        self.assertEqual(rec.fmt, 'openephys-legacy')
        self.assertEqual(rec.channel_names, ['100_CH1', '100_CH2', '100_CH10'])
        self.assertEqual(rec.n_samples, 2048)
        x = rec.read(1000, 1100, [2])[0]
        np.testing.assert_allclose(x, sine(2048, fs, phase=10).astype('>i2')[1000:1100] * 0.195e-6)


class TestNeuralynx(Tmp):
    def test_ncs_folder(self):
        fs = 2000.0
        for c in (1, 2, 11):
            hdr = ('######## Neuralynx Data File Header\n-SamplingFrequency %g\n-ADBitVolts 0.000000030518\n'
                   '-InputInverted True\n-AcqEntName CSC%d\n' % (fs, c)).encode('latin-1').ljust(16384, b' ')
            x = sine(512 * 3, fs, phase=c).astype(np.int16)
            with open(os.path.join(self.d, 'CSC%d.ncs' % c), 'wb') as f:
                f.write(hdr)
                for r in range(3):
                    f.write(struct.pack('<QIII', int(r * 512 / fs * 1e6), c, int(fs), 512))
                    f.write(x[r * 512:(r + 1) * 512].tobytes())
        rec = open_recording(self.d)
        self.assertEqual(rec.fmt, 'neuralynx')
        self.assertEqual(rec.channel_names, ['CSC1', 'CSC2', 'CSC11'])
        y = rec.read(500, 600, [1])[0]
        want = sine(512 * 3, fs, phase=2).astype(np.int16)[500:600] * 0.000000030518 * -1
        np.testing.assert_allclose(y, want)
        self.assertEqual(rec.meta['gaps_over_1ms'], 0)


class TestNWB(Tmp):
    def test_lfp_series_and_geometry(self):
        import h5py
        p = os.path.join(self.d, 'x.nwb')
        n, nch = 5000, 8
        with h5py.File(p, 'w') as f:
            e = f.create_group('general/extracellular_ephys/electrodes')
            e['rel_x'] = np.zeros(nch)
            e['rel_y'] = np.arange(nch) * 25.0
            e['group_name'] = np.array([b'shank0'] * nch)
            e['location'] = np.array([b'CA1'] * nch)
            g = f.create_group('processing/ecephys/LFP/lfp')
            g.attrs['neurodata_type'] = 'ElectricalSeries'
            d = g.create_dataset('data', data=(np.tile(sine(n, 1250.0), (nch, 1)).T).astype(np.int16))
            d.attrs['conversion'] = 1e-6
            st = g.create_dataset('starting_time', data=0.0)
            st.attrs['rate'] = 1250.0
            g['electrodes'] = np.arange(nch)
        rec = open_recording(p)
        self.assertEqual(rec.fmt, 'nwb')
        self.assertEqual(rec.fs, 1250.0)
        np.testing.assert_allclose(rec.read(0, 50, [2])[0], sine(n, 1250.0).astype(np.int16)[:50] * 1e-6)
        self.assertEqual(rec.probe.y[3], 75.0)


class TestArray(Tmp):
    def test_npy_with_info_json(self):
        X = np.stack([sine(5000, 1250.0, phase=i) for i in range(4)]).astype(np.int16)
        np.save(os.path.join(self.d, 'lfp.npy'), X)
        json.dump({'fs': 1250.0, 'scale_uv': 0.25}, open(os.path.join(self.d, 'info.json'), 'w'))
        rec = open_recording(self.d)
        self.assertEqual((rec.n_channels, rec.n_samples), (4, 5000))
        np.testing.assert_allclose(rec.read(0, 10, [1])[0], X[1, :10] * 0.25e-6)

    def test_raw_dat_and_missing_scale(self):
        X = (np.arange(3000 * 6).reshape(3000, 6) % 100).astype(np.int16)
        p = os.path.join(self.d, 'raw.dat')
        X.tofile(p)
        with self.assertRaises(ValueError):
            open_recording(p, fs=1000.0, n_channels=6)
        rec = open_recording(p, fs=1000.0, n_channels=6, scale_uv=0.195)
        np.testing.assert_allclose(rec.read(10, 20, [4])[0], X[10:20, 4] * 0.195e-6)


# ------------------------------------------------------------------ probes
class TestProbes(Tmp):
    def test_catalog(self):
        for n in catalog.names():
            if n.startswith('linear:'):
                continue
            p = catalog.make(n, 'top-first') if catalog.is_passive(n) else catalog.make(n)
            self.assertGreater(len(p), 0)
            self.assertEqual(len(np.unique(p.channel)), len(p))
        h3 = catalog.make('h3', 'top-first')
        self.assertEqual((len(h3), h3.y.max() - h3.y.min()), (64, 1260.0))
        self.assertEqual(h3.rows(0)[0], (1260.0, [0]))
        tip = catalog.make('h3', 'tip-first')
        self.assertEqual(tip.rows(0)[0], (1260.0, [63]))
        lin = catalog.make('linear:16:100:2:300', 'top-first')
        self.assertEqual(lin.shanks(), [0, 1])
        with self.assertRaises(ValueError):
            catalog.make('h3')                                     # passive probes need a channel order

    def test_custom_order(self):
        order = list(range(63, -1, -1))                            # channel i feeds contact 63 - i
        p = catalog.make('h3', order)
        self.assertEqual(p.rows(0)[0][1], [63])

    def test_probeinterface_json(self):
        d = {'specification': 'probeinterface', 'version': '0.2.21', 'probes': [{
            'ndim': 2, 'contact_positions': [[0, 0], [0, 50], [0, 100], [0, 150]],
            'device_channel_indices': [3, 2, -1, 0], 'shank_ids': ['', '', '', '']}]}
        f = os.path.join(self.d, 'probe.json')
        json.dump(d, open(f, 'w'))
        p = load_file(f)
        self.assertEqual(len(p), 3)                                 # the unconnected contact is dropped
        self.assertEqual(dict(zip(p.channel.tolist(), p.y.tolist())), {3: 0.0, 2: 50.0, 0: 150.0})

    def test_kilosort_chanmap_and_csv(self):
        from scipy.io import savemat
        f = os.path.join(self.d, 'chanMap.mat')
        savemat(f, {'chanMap': np.arange(1, 9), 'xcoords': np.zeros(8), 'ycoords': np.arange(8) * 20.0,
                    'kcoords': np.ones(8), 'connected': np.array([1, 1, 1, 0, 1, 1, 1, 1])})
        p = load_file(f)
        self.assertEqual(len(p), 7)
        self.assertNotIn(3, p.channel.tolist())
        c = os.path.join(self.d, 'probe.csv')
        open(c, 'w').write('channel,x,y,shank\n0,0,100,0\n1,0,50,0\n2,200,100,1\n')
        p = load_file(c)
        self.assertEqual(p.shanks(), [0, 1])

    def test_resolve_checks_channel_count(self):
        class R:
            n_channels = 32
            probe = None
        with self.assertRaises(ValueError):
            resolve('h3', R(), 'top-first')                        # 64 contacts, 32 channels
        with self.assertRaises(ValueError):
            resolve(None, R())                                     # nothing in the file


# ------------------------------------------------------------------ plans
class TestPlan(unittest.TestCase):
    def test_vertical_tip_dv(self):
        s = P.from_dict({'ap_mm': -2.0, 'ml_mm': 1.5, 'tip_dv_mm': 2.0}).to_search()
        np.testing.assert_allclose(s['tip'], [7400.0, 2332.0, 7239.0])
        np.testing.assert_allclose(s['u'], [0, -1, 0], atol=1e-12)   # tip -> top points up (DV decreases)

    def test_tilts_and_hemisphere(self):
        pl = P.Plan(ap_mm=-2.0, ml_mm=-1.5, tip_dv_mm=2.0, ap_tilt_deg=10.0, ml_tilt_deg=20.0)
        u = pl.direction()
        # tip posterior (+AP in CCF) and lateral (left hemisphere: smaller LR) -> top is anterior and medial
        self.assertLess(u[0], 0)
        self.assertGreater(u[2], 0)
        self.assertAlmostEqual(np.linalg.norm(u), 1.0)

    def test_depth_from_surface(self):
        vol = np.zeros((528, 320, 456), np.int8)
        vol[:, 40:, :] = 1                                          # brain surface at DV 1000 um
        s = P.Plan(ap_mm=-2.0, ml_mm=1.5, depth_mm=2.0).to_search(vol)
        np.testing.assert_allclose(s['tip'], [7400.0, 3000.0, 7239.0])

    def test_no_depth_is_ap_ml_only(self):
        pl = P.Plan(ap_mm=-2.0, ml_mm=1.5)
        s = pl.to_search()
        self.assertTrue(np.isnan(s['tip'][1]))
        self.assertTrue(pl.warnings)

    def test_ccf_entry_and_tip(self):
        pl = P.from_dict({'ccf_tip_um': '7000,3000,7000', 'ccf_entry_um': '7000,1000,7000'})
        np.testing.assert_allclose(pl.direction(), [0, -1, 0])

    def test_csv_plan(self):
        d = tempfile.mkdtemp()
        try:
            f = os.path.join(d, 'plans.csv')
            open(f, 'w').write('recording,ap_mm,ml_mm,depth_mm\nm1.bin,-2.2,1.4,2.8\nm2.bin,-2.0,-1.4,3.0\n')
            self.assertEqual(P.load(f, 'm2.bin').ml_mm, -1.4)
        finally:
            shutil.rmtree(d)


# ------------------------------------------------------------------ signal steps
class TestDsp(unittest.TestCase):
    def test_resample_and_notch(self):
        from leadline import dsp
        fs, n = 30000.0, 30000 * 8
        t = np.arange(n) / fs
        x = 100 * np.sin(2 * np.pi * 8.0 * t) + 50 * np.sin(2 * np.pi * 60.0 * t)
        y = dsp.to_fs(x, fs, 1250.0)
        self.assertEqual(len(y), 10000)
        z = dsp.notch_mains(y[None], 1250.0)[0]
        mid = slice(2500, 7500)                                  # away from the filter edges
        f = np.fft.rfftfreq(5000, 1 / 1250.0)
        A, B = np.abs(np.fft.rfft(z[mid])), np.abs(np.fft.rfft(y[mid]))
        self.assertLess(A[f == 60][0], 0.05 * B[f == 60][0])
        self.assertGreater(A[f == 8][0], 0.95 * B[f == 8][0])

    def test_find_bad(self):
        from leadline import dsp
        from leadline.io.base import ArrayRecording
        rng = np.random.default_rng(0)
        n, nch, fs = int(1250 * 120), 16, 1250.0
        common = np.cumsum(rng.normal(size=n))
        common -= np.convolve(common, np.ones(625) / 625, 'same')
        X = np.stack([common + 0.2 * rng.normal(size=n) for _ in range(nch)])
        X[4] = 0.0                                                  # flat
        X[9] = rng.normal(size=n) * 30                              # noisy and uncorrelated
        rec = ArrayRecording(X * 1e-6, fs, 1.0)
        pr = catalog.make('linear:16:20', 'top-first')
        bad = dsp.find_bad(rec, pr, 0)
        self.assertEqual(sorted(bad), [4, 9])


# ------------------------------------------------------------------ hippocampal regions
class TestHippocampusRules(unittest.TestCase):
    def test_regions_and_placement(self):
        from leadline.hippocampus.readout import placement, regions
        L = ['ctx', 'alv', 'ca1so', 'ca1sp', 'ca1sr', 'ca1slm', 'ml_up', 'gcl', 'hil', 'gcl', 'ml_lo']
        r = regions(L)
        self.assertEqual(r[7], 'upper blade')
        self.assertEqual(r[9], 'lower blade')
        self.assertEqual(r[8], 'hilus')
        self.assertIn('both blades', placement(L))


# ------------------------------------------------------------------ outputs
class TestOutputs(Tmp):
    def test_write(self):
        from leadline.outputs import write
        bins = [{'height_um': 60.0 + 40 * i, 'division': d, 'p_division': 0.8, 'region': r, 'region_name': r,
                 'p_region': 0.6, 'division_probabilities': {}, 'cosmos': d, 'p_cosmos': 0.9, 'region_top3': []}
                for i, (d, r) in enumerate([('TH', 'LGd'), ('HPF', 'DG'), ('HPF', 'CA1'), ('Isocortex', 'VISp')])]
        res = {'leadline': 'test', 'created': 'now', 'input': {'format': 'array', 'path': 'x', 'fs': 1250.0,
                                                              'n_channels': 4, 'duration_s': 600.0},
               'probe': {'name': 'p', 'contacts': 4, 'shanks': []}, 'plan': None,
               'models': {'bundle': '1.0.0'}, 'settings': {}, 'warnings': ['a warning'],
               'shanks': [{'shank': 0, 'brain': {'bins': bins[::-1], 'y': [b['height_um'] for b in bins[::-1]],
                                                 'tracks': []},
                           'channels': [{'channel': i, 'shank': 0, 'x_um': 0.0, 'y_um': 60.0 + 40 * i, 'bad': False,
                                         'division': bins[i]['division'], 'region': bins[i]['region']}
                                        for i in range(4)]}]}
        write(res, self.d)
        for f in ('leadline_result.json', 'channels.csv', 'report.html'):
            self.assertTrue(os.path.exists(os.path.join(self.d, f)), f)
        html = open(os.path.join(self.d, 'report.html'), encoding='utf-8').read()
        self.assertNotIn('...', html)
        self.assertNotIn('\u2026', html)
        self.assertIn('a warning', html)


if __name__ == '__main__':
    unittest.main()
