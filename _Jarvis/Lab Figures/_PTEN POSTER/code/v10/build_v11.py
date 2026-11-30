"""PTEN poster v11 (2026-11-30): v10 with Shahriar's two comments on it and the detector citations.
  Figure 1B  the Hilus label boxed so it reads; CA1 apical dendrites through SLM to the fissure (fig_intro10.py)
  Figure 6C  the y label no longer cut ("F is cut off"; fig_dsx.x_output)
  References + the IED detector (Kleen: Baud et al. 2018) and the two DS detectors (Santiago et al. 2024; Schott et al. 2025)
  python build_v11.py V10_WITH_COMMENTS.pptx OUT.pptx"""
import os
import sys
import tempfile
import zipfile
import shutil

import build_v9 as B9
import build_v10 as B10
from build_v9 import NS, Slide

NEW_REFS = " · Baud et al., Neurosurgery (2018) · Santiago et al., Sci Rep (2024) · Schott et al., eLife (2025)"


def build(S):
    x, y, w, h = S.box(402)
    S.replace_pic(402, B10.fig("I_dg10.png"), x, y, h=h)
    B10.TRIM.add("X_output.png")
    x, y, w, h = S.box(292)
    S.replace_pic(292, B10.fig("X_output.png"), x, y, h=h)
    ts = [t for t in S.el(317).iter("{%s}t" % NS["a"]) if t.text]
    ts[-1].text = ts[-1].text.rstrip() + NEW_REFS


def main(src, dst):
    d = tempfile.mkdtemp(prefix="pten_v11_")
    with zipfile.ZipFile(src) as z:
        z.extractall(d)
        order = [i.filename for i in z.infolist()]
    S = Slide(d)
    S.nmedia = 200
    build(S)
    B9.drop_comments(d, S)
    B9.prune_media(d, S)
    S.save()
    if os.path.exists(dst):
        os.remove(dst)
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        done = set()
        for n in order:
            if os.path.exists(os.path.join(d, n)):
                z.write(os.path.join(d, n), n)
                done.add(n)
        for r, _ds, fs in os.walk(d):
            for f in fs:
                rel = os.path.relpath(os.path.join(r, f), d).replace(os.sep, "/")
                if rel not in done:
                    z.write(os.path.join(r, f), rel)
    shutil.rmtree(d)
    print("wrote", dst)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
