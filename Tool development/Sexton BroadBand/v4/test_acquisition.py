"""Synthetic Lucidify voltage and in-memory LCF1 tests. No hardware or real configuration."""
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
import json
import threading
import time
import tempfile
import unittest
import numpy as np

from localize import DEFAULT,analyze
from studio import Growing
from acquisition import live_reader,Snapshot

PROBE=dict(bad_channels=[],csc1_at_top=True,pitch_um=20)
CONFIG=dict(n_channels=8,rig_host="unused.test",invert=True,bad_channels=[],pitch_um=25)


def stream_frames(incomplete=False):
    import stream
    chans={"CSC"+str(i+1):dict(ADBitVolts="1.0e-7") for i in range(8)}
    meta=json.dumps(dict(channels=chans)).encode("utf8")
    yield stream.HDR.pack(b"LCF1",3,0,0,len(meta),0)+meta
    rng=np.random.default_rng(42)
    for k in range(1440):
        timestamp=1_000_000+round(k*512/30_000*1.e6)
        for i in range(8):
            x=rng.normal(0,130,512)
            x+=np.sin((np.arange(512)+k*512)*.002)*(500-100*i)
            body=stream.REC.pack(timestamp,i+1,30000,508 if incomplete else 512)+x.astype("<i2").tobytes()
            yield stream.HDR.pack(b"LCF1",1,0,i+1,len(body),0)+body


class MemoryStream:
    def __init__(self,reader,incomplete=False):
        self.reader=reader
        self.packets=iter(stream_frames(incomplete))
        self.remaining=b""

    def setsockopt(self,*_):
        pass

    def settimeout(self,*_):
        pass

    def recv(self,n):
        while self.reader.queue.qsize()>195 and not self.reader.receiver.stop_flag.is_set():
            time.sleep(.002)
        if not self.remaining:
            self.remaining=next(self.packets,None)
            if self.remaining is None:
                self.reader.receiver.stop_flag.wait(12)
                return b""
        result,self.remaining=self.remaining[:n],self.remaining[n:]
        return result

    def close(self):
        pass


def args(path):
    return SimpleNamespace(input=path,models=DEFAULT,new_awake_control=True,cells=False,spectral=True,
             pitch=None,reverse=False,pairs=False,bad=[],start=0,blocks=2,rig=path is None)


class Inputs(unittest.TestCase):
    def test_bridge_gap(self):
        r=live_reader(PROBE,CONFIG)
        r.check_timestamps([100]*8)
        with self.assertRaisesRegex(ValueError,"gap"):
            r.check_timestamps([35000]*8)
        r.close()

    def test_partial_csc_block(self):
        r=live_reader(PROBE,CONFIG)
        with mock.patch("stream.socket.create_connection",return_value=MemoryStream(r,True)):
            try:
                r.connect()
                with self.assertRaisesRegex(ValueError,"Incomplete block"):
                    r.ready(threading.Event(),61440)
            finally:
                r.close()

    @unittest.skipUnless((DEFAULT.parent/"shape/manifest.json").exists(),"requires trained spectral models")
    def test_live_lcf1(self):
        r=live_reader(PROBE,CONFIG)
        flag=threading.Event()
        def received(value,n):
            if value:
                flag.set()
        with mock.patch("stream.socket.create_connection",return_value=MemoryStream(r)), \
                mock.patch("acquisition.live_reader",return_value=r):
            result=analyze(args(None),received,Growing(flag))
        self.assertFalse(r.receiver.is_alive())
        self.assertEqual(result["unit"],"Lucidify")
        self.assertEqual(len(result["models"]),15)
        self.assertEqual(result["row_pitch_um"],25)
        self.assertEqual(result["steps"][-1]["seconds"],24.576)
        self.assertNotIn(CONFIG["rig_host"],json.dumps(result))

    def test_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"snapshot.npz"
            x=np.random.default_rng(12).normal(0,100,(16,30720)).astype("f")
            np.savez(path,lfp_uv=x,channels=np.arange(1,17),fs=1250.,pitch_um=25.,bad=[5])
            z=Snapshot(path,dict(PROBE,csc1_at_top=False))
            try:
                np.testing.assert_allclose(z.read(400,515),x[::-1,400:515]*1.e-6)
                self.assertEqual(z.rows[0]["channel"],16)
                self.assertTrue(z.rows[-5]["bad"])
            finally:
                z.close()
            if (DEFAULT.parent/"shape/manifest.json").exists():
                result=analyze(args(path))
                self.assertEqual(result["row_pitch_um"],25)
                self.assertEqual(result["source"],"snapshot")
                self.assertEqual(result["steps"][0]["channels"][0],1)
            bad=Path(tmp)/"scrambled.npz"
            np.savez(bad,lfp_uv=x,channels=np.r_[1,3,2,4:17],fs=1250.,pitch_um=25.)
            with self.assertRaisesRegex(ValueError,"contiguous"):
                Snapshot(bad,PROBE)


if __name__=="__main__":
    unittest.main()
