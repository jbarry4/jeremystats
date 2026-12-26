"""Desktop-only adapters for Jarvis Lucidify. No raw signal copies or bridge control commands."""
from pathlib import Path
import queue
import re
import struct
import time
import zipfile
import numpy as np

from io4 import HERE


class Snapshot:
    """Map uncompressed NumPy voltage directly in a Lucidify snapshot without unpacking it."""
    def __init__(self,path,probe):
        import readers
        self.file=Path(path)
        with zipfile.ZipFile(path) as archive:
            entries=archive.infolist()
            if len(entries)>96 or len({item.filename for item in entries})!=len(entries):
                raise ValueError("Ambiguous snapshot entries")
            names={item.filename for item in entries}
            if not {"lfp_uv.npy","channels.npy","fs.npy","pitch_um.npy"}.issubset(names):
                raise ValueError("Expected a Lucidify snapshot with voltage, channels, pitch and rate")
            def metadata(name):
                member=archive.getinfo(name+".npy")
                if member.file_size>16384:
                    raise ValueError("Oversized snapshot metadata")
                import io
                return np.load(io.BytesIO(archive.read(member)),allow_pickle=False)
            self.fs=float(metadata("fs").item())
            self.pitch=float(metadata("pitch_um").item())
            channels=metadata("channels")
            if (self.fs!=1250 or not 10<=self.pitch<=55 or channels.ndim!=1 or not 6<=len(channels)<=384 or
                    channels.dtype.kind not in "iu" or channels[0]<1 or np.any(np.diff(channels.astype(int))!=1)):
                raise ValueError("Expected contiguous CSC numbers, 1250 Hz LFP and a supported row pitch")
            mask=metadata("bad") if "bad.npy" in names else np.array([],int)
            if mask.size and (mask.ndim>1 or mask.dtype.kind not in "iu"):
                raise ValueError("Invalid snapshot bad-channel list")
            bad=set(map(int,np.atleast_1d(mask)))|set(probe["bad_channels"])
            if not bad.issubset(set(channels)):
                raise ValueError("Bad-channel numbers outside the snapshot")
            self.rows=readers.probe_rows(len(channels),dict(probe,bad_channels=sorted(bad),
                                       pitch_um=self.pitch),order=list(channels))
            self.rev=not probe["csc1_at_top"]
            member=archive.getinfo("lfp_uv.npy")
            if member.compress_type!=zipfile.ZIP_STORED or member.flag_bits&1:
                raise ValueError("Use an uncompressed Lucidify Save snapshot")
            with archive.open(member) as stream:
                version=np.lib.format.read_magic(stream)
                if version not in ((1,0),(2,0)):
                    raise ValueError("Unsupported voltage header")
                parser=np.lib.format.read_array_header_1_0 if version==(1,0) else np.lib.format.read_array_header_2_0
                shape,fortran,dtype=parser(stream)
                header_end=stream.tell()
                if (len(shape)!=2 or shape[0]!=len(channels) or shape[1]<=0 or
                       dtype not in (np.dtype("<f4"),np.dtype("<f8")) or
                       header_end+int(shape[0])*int(shape[1])*dtype.itemsize!=member.file_size):
                    raise ValueError("Unexpected array in snapshot")
                # Check the archive CRC using bounded chunks before returning inference.
                while stream.read(1<<20):
                    pass
            with self.file.open("rb") as f:
                f.seek(member.header_offset)
                header=f.read(30)
                if not header.startswith(b"PK\x03\x04"):
                    raise ValueError("Invalid local voltage member")
                offset=f.tell()+sum(struct.unpack_from("<HH",header,26))+header_end
            self.n_samples=shape[1]
            self.values=np.memmap(path,mode="r",offset=offset,shape=shape,dtype=dtype,order="F" if fortran else "C")

    def read(self,a,b):
        x=self.values[:,a:b]
        return (x[::-1] if self.rev else x).astype("f")*1.e-6

    def close(self):
        self.values._mmap.close()


def live_reader(probe,config=None):
    """Use the existing installed client only on an explicit live request.
    Configuration is read from the same fixed location as the existing localizer.
    Host, port, credentials and raw metadata do not enter browser requests or results.
    """
    import readers
    from stream import lucidify_config
    if config is None:
        config_file=HERE.parents[2]/"_Jarvis"/"Operation Lucidify"/"Lucidify Beta"/"lucidify.json"
        config=lucidify_config({"lucidify_config":str(config_file)})
    if not config.get("rig_host"):
        raise ValueError("Configure the Lucidify bridge in Lucidify Beta first")
    n=int(config.get("n_channels",64))
    pitch=float(config.get("pitch_um",probe["pitch_um"]))
    bad=set(config.get("bad_channels",[]))|set(probe["bad_channels"])
    if not 6<=n<=384 or not 10<=pitch<=55 or not bad.issubset(set(range(1,n+1))):
        raise ValueError("Check channels, masked rows and pitch in Lucidify")
    rows=readers.probe_rows(n,dict(probe,pitch_um=pitch,bad_channels=sorted(bad)))
    return Bridge(config,rows,pitch)


class Bridge:
    """One timestamp-aligned stream. A gap stops the placement instead of adding silence."""
    fs=30000.
    def __init__(self,config,rows,pitch):
        from stream import RigSource,SPR,HDR,REC
        self.rows,self.pitch=rows,pitch
        self.queue=queue.Queue(maxsize=360)
        self.pending=None
        self.failure=None
        self.started=False
        self.last=None
        self.first=None
        self.count=0
        self.record_size=SPR
        owner=self
        class Receiver(RigSource):
            frame=None

            def _recv(self,n):
                if self.frame is None:
                    if n!=HDR.size:
                        owner.fail("Unexpected bridge header")
                    header=super()._recv(n)
                    magic,kind,_,channel,length,_=HDR.unpack(header)
                    if (magic!=b"LCF1" or length>1024*1024 or (kind==1 and length!=REC.size+2*SPR)):
                        owner.fail("Unexpected Lucidify frame. Check the bridge version.")
                    self.frame=(kind,length)
                    return header
                kind,length=self.frame
                self.frame=None
                if n!=length:
                    owner.fail("Bridge length mismatch")
                block=super()._recv(n)
                if kind==1:
                    _,_,fs,nvalid=REC.unpack_from(block)
                    if fs!=owner.fs or nvalid!=owner.record_size:
                        owner.fail("Incomplete block or unexpected sampling rate from the bridge.")
                return block

            def run(self):
                # Use the installed, authenticated LCF1 client for one session only.
                try:
                    self._session()
                except Exception as exc:
                    if not self.stop_flag.is_set():
                        owner.failure=owner.failure or ("Lucidify stream stopped ("+type(exc).__name__+"). Check the bridge and reconnect.")
                finally:
                    self.connected=False
                    with self.slock:
                        if self.sock:
                            self.sock.close()
                            self.sock=None

            def _assemble(self,queues,chans,gain):
                if owner.first is None:
                    owner.first=self.meta
                    for c in chans:
                        m=self.meta.get("channels",{}).get("CSC"+str(c),{})
                        txt=str(m.get("voltage_conversion") or m.get("ADBitVolts") or "")
                        values=re.findall(r"[0-9.]+[eE][+-]?\d+|\d+\.\d+",txt)
                        if not values or not 1.e-10<float(values[-1])<1.e-3:
                            owner.fail("Missing or implausible voltage conversion in the bridge metadata.")
                elif owner.first is not self.meta:
                    owner.fail("Lucidify channel metadata changed. Reconnect and reset.")
                if self.fs!=owner.fs:
                    owner.fail("This Lucidify adapter requires 30 kHz CSC records.")
                if max(map(len,queues.values()))>30:
                    owner.fail("A CSC record did not arrive. Reconnect to restart the placement.")
                while all(queues[c] for c in chans):
                    stamps=[queues[c][0][0] for c in chans]
                    owner.check_timestamps(stamps)
                    uv=np.stack([queues[c].popleft()[1] for c in chans]).astype("f")*gain
                    owner.on_raw(uv,self.fs)

        self.receiver=Receiver(self,config["rig_host"],config.get("rig_port",5150),config.get("token",""),
                              rows,invert=bool(config.get("invert",True)))

    def fail(self,message):
        self.failure=message
        raise ValueError(message)

    def check_timestamps(self,stamps):
        t=min(stamps)
        tolerance=1.e6/self.fs
        if (max(stamps)-t>tolerance or (self.last is not None and
                abs(t-self.last-self.record_size*1.e6/self.fs)>tolerance)):
            self.fail("CSC timestamp gap or misalignment. Reset before continuing.")
        self.last=t

    def note(self,*_):
        # Acquisition events are not copied into model readings.
        pass

    def on_raw(self,uv,fs):
        if fs!=self.fs or uv.shape!=(len(self.rows),self.record_size):
            self.fail("Incomplete CSC block or changed sample rate.")
        try:
            self.queue.put_nowait(uv*1.e-6)
        except queue.Full:
            self.fail("Local processing fell behind. Reset to the current position.")

    def connect(self):
        if self.started:
            raise RuntimeError("Session already active")
        self.started=True
        self.receiver.start()

    def ready(self,cancel,n):
        if n%self.record_size:
            self.fail("Misaligned LFP window")
        blocks=[]
        until=time.monotonic()+20.
        while len(blocks)<n//self.record_size:
            if cancel.is_set():
                return False
            if self.failure:
                raise ValueError(self.failure)
            try:
                blocks.append(self.queue.get(timeout=.2))
            except queue.Empty:
                if self.failure:
                    raise ValueError(self.failure) from None
                if time.monotonic()>until or (self.started and not self.receiver.is_alive()):
                    self.fail("No complete Lucidify window arrived. Check acquisition and reconnect.")
        self.pending=np.concatenate(blocks,axis=1)
        return True

    def read(self,a,b):
        if self.pending is None or self.count!=a or self.pending.shape[1]!=b-a:
            self.fail("Stale live frame. Reset the placement.")
        block,self.pending=self.pending,None
        self.count=b
        return block

    def close(self):
        self.receiver.stop()
        if self.started:
            self.receiver.join(5.5)
