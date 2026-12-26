# -*- coding: utf-8 -*-
"""A read-only, seekable file over HTTP range requests, for h5py.

h5py.File(HttpFile(url), 'r') reads only the bytes it needs, so an NWB
electrodes table can be read out of a multi-gigabyte file without
downloading the file. Blocks are cached (LRU) so HDF5's many small reads of
the same metadata pages cost one request each.
"""
import io
import time
from collections import OrderedDict

import requests

UA = {'User-Agent': 'sexton-broadband/0.1 (research data catalogue)'}


class HttpFile(io.RawIOBase):
    def __init__(self, url, block=1 << 20, max_blocks=256, session=None):
        self.url = url
        self.block = block
        self.max_blocks = max_blocks
        self.s = session or requests.Session()
        try:
            r = self._req('HEAD', allow_redirects=True)
            self.url = r.url  # follow redirects once (DANDI -> S3)
            self.size = int(r.headers['Content-Length'])
        except RuntimeError:
            # some presigned redirects refuse HEAD: ask for one byte instead
            r = self._req('GET', headers={'Range': 'bytes=0-0'}, allow_redirects=True)
            self.url = r.url
            self.size = int(r.headers['Content-Range'].rsplit('/', 1)[1])
        self.pos = 0
        self.cache = OrderedDict()
        self.n_requests = 0
        self.n_bytes = 0

    def _req(self, method, **kw):
        last = None
        for i in range(6):
            try:
                r = self.s.request(method, self.url, headers=dict(UA, **kw.pop('headers', {})),
                                   timeout=60, **kw)
                if r.status_code in (200, 206):
                    return r
                last = RuntimeError('HTTP %d for %s' % (r.status_code, self.url))
                if r.status_code in (403, 404):
                    raise last
            except requests.RequestException as e:
                last = e
            time.sleep(1.5 * (i + 1))
        raise last

    def _block(self, i):
        b = self.cache.get(i)
        if b is not None:
            self.cache.move_to_end(i)
            return b
        a = i * self.block
        z = min(self.size, a + self.block) - 1
        r = self._req('GET', headers={'Range': 'bytes=%d-%d' % (a, z)})
        b = r.content
        self.n_requests += 1
        self.n_bytes += len(b)
        self.cache[i] = b
        if len(self.cache) > self.max_blocks:
            self.cache.popitem(last=False)
        return b

    # io interface -------------------------------------------------------
    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        if whence == 0:
            self.pos = off
        elif whence == 1:
            self.pos += off
        else:
            self.pos = self.size + off
        return self.pos

    def readinto(self, buf):
        n = len(buf)
        if self.pos >= self.size or n == 0:
            return 0
        n = min(n, self.size - self.pos)
        out = memoryview(buf)
        got = 0
        while got < n:
            i, o = divmod(self.pos + got, self.block)
            b = self._block(i)
            k = min(n - got, len(b) - o)
            out[got:got + k] = b[o:o + k]
            got += k
        self.pos += n
        return n

    def read(self, n=-1):
        if n is None or n < 0:
            n = self.size - self.pos
        b = bytearray(max(0, min(n, self.size - self.pos)))
        k = self.readinto(b)
        return bytes(b[:k])
