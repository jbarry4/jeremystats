# -*- coding: utf-8 -*-
"""A read-only, seekable file over HTTP byte ranges (for h5py, mtscomp and flat binaries).

Built on v1's code/httpfile.py, with the plan's error handling (SEXTON_V3_PLAN.md section 4.4):
  * retries with exponential backoff and jitter on timeouts, dropped connections and 5xx (8 tries);
  * 429 waits for Retry-After (or backs off) and counts against the host;
  * 403 re-resolves the address once (DANDI's redirect can be re-asked), then fails;
  * 404 fails at once (the unit is marked missing by the caller);
  * a short read (fewer bytes than asked) is retried.
Small reads go through an LRU block cache (HDF5 metadata); read_range() fetches a large contiguous span
in one request (flat binaries, compressed chunks) without touching the cache.
"""
import io
import random
import threading
import time
from collections import OrderedDict

import requests

UA = {'User-Agent': 'sexton-broadband/0.3 (research data; public datasets)'}
TIMEOUT = (10, 90)  # connect, read

_HOST_FAIL = {}
_HOST_LOCK = threading.Lock()


class HttpError(RuntimeError):
    def __init__(self, msg, status=None):
        super().__init__(msg)
        self.status = status


def _host(url):
    return url.split('/')[2] if '://' in url else url


def host_note(url, ok):
    """Keep the last 50 outcomes per host; callers may pause a host that fails often."""
    h = _host(url)
    with _HOST_LOCK:
        q = _HOST_FAIL.setdefault(h, [])
        q.append(0 if ok else 1)
        if len(q) > 50:
            del q[:len(q) - 50]


def host_bad(url):
    h = _host(url)
    with _HOST_LOCK:
        q = _HOST_FAIL.get(h, [])
        return len(q) >= 20 and sum(q) >= 20


def resolve(url, session=None):
    """Follow redirects once and return (final url, size)."""
    f = HttpFile(url, session=session)
    return f.url, f.size


class HttpFile(io.RawIOBase):
    def __init__(self, url, block=1 << 20, max_blocks=256, session=None, tries=8):
        self.url0 = url
        self.url = url
        self.block = block
        self.max_blocks = max_blocks
        self.tries = tries
        self.s = session or requests.Session()
        self.n_requests = 0
        self.n_bytes = 0
        self.size = None
        self._resolve()
        self.pos = 0
        self.cache = OrderedDict()

    # ------------------------------------------------------------------ requests
    def _resolve(self):
        try:
            r = self._req('HEAD', self.url0, allow_redirects=True)
            self.url = r.url
            self.size = int(r.headers['Content-Length'])
        except HttpError as e:
            if e.status == 404:
                raise
            # some presigned redirects refuse HEAD: ask for one byte instead
            r = self._req('GET', self.url0, headers={'Range': 'bytes=0-0'}, allow_redirects=True)
            self.url = r.url
            self.size = int(r.headers['Content-Range'].rsplit('/', 1)[1])

    def _get_body(self, r, expect):
        """Read a streamed body with an overall deadline: a connection that trickles bytes never trips
        the socket read timeout, and one such stall held a build for 30 minutes (2026-12-14)."""
        deadline = time.time() + 30.0 + (expect or 0) / 1.0e6  # at least 1 MB/s after a 30 s grace
        parts = []
        got = 0
        for b in r.iter_content(1 << 20):
            parts.append(b)
            got += len(b)
            if time.time() > deadline:
                r.close()
                raise HttpError('stalled: %d of %s bytes after the deadline' % (got, expect))
        return b''.join(parts)

    def _req(self, method, url, headers=None, allow_redirects=True, expect=None):
        last = None
        reresolved = False
        for i in range(self.tries):
            try:
                stream = method == 'GET' and expect is not None
                r = self.s.request(method, url, headers=dict(UA, **(headers or {})), timeout=TIMEOUT,
                                   allow_redirects=allow_redirects, stream=stream)
                if r.status_code in (200, 206):
                    if stream:
                        try:
                            body = self._get_body(r, expect)
                        except HttpError as e:
                            host_note(url, False)
                            last = e
                            time.sleep(min(64.0, 2.0 ** i) * (0.5 + random.random()))
                            continue
                        r._content = body
                    if expect is not None and len(r.content) != expect:
                        last = HttpError('short read %d of %d bytes' % (len(r.content), expect))
                        host_note(url, False)
                    else:
                        host_note(url, True)
                        return r
                elif r.status_code == 404:
                    host_note(url, True)  # the host answered; the object is missing
                    raise HttpError('HTTP 404 for %s' % url, 404)
                elif r.status_code == 403:
                    if not reresolved and method == 'GET' and self.url0 != url:
                        reresolved = True
                        self._resolve()
                        url = self.url
                        continue
                    raise HttpError('HTTP 403 for %s' % url, 403)
                elif r.status_code in (400, 405, 416):  # a request the server will never accept
                    raise HttpError('HTTP %d for %s' % (r.status_code, url), r.status_code)
                elif r.status_code == 429:
                    host_note(url, False)
                    wait = float(r.headers.get('Retry-After', 0) or 0)
                    time.sleep(max(wait, 2.0 ** min(i, 6)) + random.random())
                    last = HttpError('HTTP 429', 429)
                    continue
                else:
                    host_note(url, False)
                    last = HttpError('HTTP %d for %s' % (r.status_code, url), r.status_code)
            except requests.RequestException as e:
                host_note(url, False)
                last = e
            time.sleep(min(64.0, 2.0 ** i) * (0.5 + random.random()))
        raise last if isinstance(last, Exception) else HttpError('failed: %s' % url)

    def read_range(self, a, b):
        """Bytes [a, b) in one request (no cache)."""
        if b <= a:
            return b''
        r = self._req('GET', self.url, headers={'Range': 'bytes=%d-%d' % (a, b - 1)}, expect=b - a)
        self.n_requests += 1
        self.n_bytes += len(r.content)
        return r.content

    def _block(self, i):
        b = self.cache.get(i)
        if b is not None:
            self.cache.move_to_end(i)
            return b
        a = i * self.block
        z = min(self.size, a + self.block)
        b = self.read_range(a, z)
        self.cache[i] = b
        if len(self.cache) > self.max_blocks:
            self.cache.popitem(last=False)
        return b

    # ------------------------------------------------------------------ io interface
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
        if n >= 4 * self.block:  # a big read: one request, no cache
            out[:n] = self.read_range(self.pos, self.pos + n)
            self.pos += n
            return n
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
