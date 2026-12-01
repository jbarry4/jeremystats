"""Every shape of slide 1 of a deck: id -> (name, box in inches, image md5, text md5, text)."""
import hashlib
import zipfile

from lxml import etree

NSP = '{http://schemas.openxmlformats.org/presentationml/2006/main}'
A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
E = 914400


def shapes(fn):
    z = zipfile.ZipFile(fn)
    s = etree.fromstring(z.read('ppt/slides/slide1.xml'))
    rels = etree.fromstring(z.read('ppt/slides/_rels/slide1.xml.rels'))
    rmap = {r.get('Id'): r.get('Target') for r in rels}
    out = {}
    for el in s.find('.//' + NSP + 'spTree'):
        nv = el.find('.//' + NSP + 'cNvPr')
        if nv is None:
            continue
        xf = el.find('.//' + A + 'xfrm')
        box = None
        if xf is not None and xf.find(A + 'off') is not None:
            o, e = xf.find(A + 'off'), xf.find(A + 'ext')
            box = tuple(round(int(v) / E, 2) for v in (o.get('x'), o.get('y'), e.get('cx'), e.get('cy')))
        b = el.find('.//' + A + 'blip')
        h, target = None, None
        if b is not None:
            target = rmap[b.get(R + 'embed')].replace('../', 'ppt/')
            h = hashlib.md5(z.read(target)).hexdigest()[:8]
        txt = ''.join(t.text or '' for t in el.iter(A + 't'))
        out[nv.get('id')] = dict(name=nv.get('name'), box=box, img=h, target=target, txt=txt,
                                 thash=hashlib.md5(txt.encode()).hexdigest()[:6])
    return out
