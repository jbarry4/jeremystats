"""Run the two experiment batches on the GPUs Slurm assigned to this one job."""
import os
import signal
import subprocess
import sys

processes = []


def stop(*_):
    for process in processes:
        if process.poll() is None:
            process.send_signal(signal.SIGUSR1)


if __name__ == "__main__":
    devices = os.environ["CUDA_VISIBLE_DEVICES"].split(",")
    if len(devices) != 2:
        raise RuntimeError("Request exactly two GPUs")
    signal.signal(signal.SIGUSR1, stop)
    signal.signal(signal.SIGTERM, stop)
    for gpu, arms in zip(devices, (["joint","events","weak"], ["gamma","both"])):
        processes.append(subprocess.Popen([sys.executable, "-B", "ablate.py", "--arms", *arms],
                                          env=dict(os.environ, CUDA_VISIBLE_DEVICES=gpu)))
    raise SystemExit(int(any([p.wait() != 0 for p in processes])))
