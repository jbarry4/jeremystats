"""Does anything pop in or out? python tools/seahorse/film/check_pops.py FILM.mp4 [FILM.cues.json]

Finds single-frame jumps in a finished film: the picture decoded small and grey (256 x 144),
the mean change from each frame to the next, and every step that is far bigger (4x + 0.1)
than the median of the three steps either side of it. A region switched on or off, a label
cut off at a scene's end, a layer flipping between dim and bright: each shows as one such
step. Things that are meant to flash (the motor cortex with each jerk, two a second) show too;
read the list against the film. With the cues, each jump is named by its scene and time in it.
"""
import json, subprocess, sys
import numpy as np


def main():
    path = sys.argv[1]
    scenes = json.load(open(sys.argv[2], encoding='utf-8'))['scenes'] if len(sys.argv) > 2 else []
    W, H = 256, 144
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', path, '-vf', 'scale=%d:%d' % (W, H), '-f', 'rawvideo', '-pix_fmt', 'gray', '-'],
                         stdout=subprocess.PIPE)
    prev, d, dmax = None, [], []
    while True:
        b = p.stdout.read(W * H)
        if len(b) < W * H:
            break
        f = np.frombuffer(b, np.uint8).astype(np.int16).reshape(H, W)
        if prev is not None:
            a = np.abs(f - prev)
            d.append(a.mean())
            dmax.append(np.percentile(a, 99.5))
        prev = f
    d, dmax = np.array(d), np.array(dmax)
    print('%d frames' % (len(d) + 1))

    def scene_of(t):
        for s in scenes:
            if s['t0'] <= t < s['t0'] + s['dur']:
                return '%s+%.2f' % (s['name'], t - s['t0'])
        return ''
    n = 0
    for i in range(3, len(d) - 3):
        around = np.median(np.r_[d[i - 3:i], d[i + 1:i + 4]])
        if d[i] > 0.25 and d[i] > 4 * around + 0.1:
            fr = i + 1
            print('frame %5d  t %7.2f  %-22s  change %.2f (around %.2f; 99.5th pct %.0f)' % (fr, fr / 30.0, scene_of(fr / 30.0), d[i], around, dmax[i]))
            n += 1
    print('%d jumps' % n)


if __name__ == '__main__':
    main()
