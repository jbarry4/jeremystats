"""
trail.py -- every click and keystroke, sealed so that only the lab can read it.

WHAT IS RECORDED

    web/js/trail.js watches the page: each click (what was clicked: its
    label, id and classes), each key pressed outside a text box (the
    shortcuts, Panning's label keys), and each change to a menu or tick box.
    Typing inside a text box is counted, never recorded: the trail says
    "typed 14 keys in the notes box", not what was typed. Password boxes are
    not watched at all. Once a minute the page hands the batch to the server.

WHERE IT GOES

    Into the activity log Jarvis already keeps (GUI_logs/activity/<day>@
    <machine>.jsonl), one line per batch, action "trail.sealed", so it
    travels to the cloud's activity table with everything else. Only the
    sealed blob is in the line: the readable activity (who, when, which
    machine) is already in the log, and the trail inside cannot be read
    without the lab's private key.

THE KEYS

    Public half   backend/trail_public.txt, in the repo. Public on purpose:
                  it can only lock, so every machine can seal its own trail
                  without holding anything secret -- including the laptops
                  that never see netfiles.
    Private half  netfiles, "Jarvis Data (Non VACC)/Jarvis keys/trail.key".
                  Needed only to read the trail (tools/trail_read.py). It is
                  never in the repo, and Jarvis itself never reads it.

    Made once with tools/trail_keygen.py. No public key, no trail: the page
    stops recording and nothing is written.

THE CIPHER is stdlib only, like softmouse_login.py (colleagues' Pythons may
lack `cryptography`): X25519 (RFC 7748) between a key made fresh for every
batch and the lab's public key; SHA-512 of the shared secret and both public
keys gives an encryption and a MAC key; HMAC-SHA256 in counter mode as the
keystream, HMAC-SHA256 over everything as the tag, checked before anything
is decrypted. The batch is zlib-compressed first.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
PUBLIC_FILE = os.path.join(HERE, "trail_public.txt")
NETFILES_KEY = r"\\netfiles03.uvm.edu\bigdata_jbarry\Jarvis Data (Non VACC)\Jarvis keys\trail.key"
ACTION = "trail.sealed"
_DOMAIN = b"jarvis-trail-v1"

# --- X25519, RFC 7748 -------------------------------------------------------------

_P = 2 ** 255 - 19
_A24 = 121665
BASE = (9).to_bytes(32, "little")


def x25519(k, u):
    kb = bytearray(k)
    kb[0] &= 248
    kb[31] &= 127
    kb[31] |= 64
    k = int.from_bytes(kb, "little")
    x1 = int.from_bytes(u, "little") & ((1 << 255) - 1)
    x2, z2, x3, z3, swap = 1, 0, x1, 1, 0
    for t in range(254, -1, -1):
        kt = (k >> t) & 1
        swap ^= kt
        if swap:
            x2, x3, z2, z3 = x3, x2, z3, z2
        swap = kt
        a = x2 + z2
        aa = a * a % _P
        b = x2 - z2
        bb = b * b % _P
        e = aa - bb
        c = x3 + z3
        d = x3 - z3
        da = d * a % _P
        cb = c * b % _P
        x3 = (da + cb) ** 2 % _P
        z3 = x1 * (da - cb) ** 2 % _P
        x2 = aa * bb % _P
        z2 = e * (aa + _A24 * e) % _P
    if swap:
        x2, z2 = x3, z3
    return (x2 * pow(z2, _P - 2, _P) % _P).to_bytes(32, "little")


def keypair():
    sk = os.urandom(32)
    return sk, x25519(sk, BASE)


# --- the cipher -------------------------------------------------------------------

def _keys(shared, eph_pub, lab_pub):
    k = hashlib.sha512(_DOMAIN + shared + eph_pub + lab_pub).digest()
    return k[:32], k[32:]


def _stream(key, nonce, n):
    out, i = bytearray(), 0
    while len(out) < n:
        out += hmac.new(key, nonce + i.to_bytes(8, "big"), hashlib.sha256).digest()
        i += 1
    return bytes(out[:n])


def _mac(key, nonce, ct):
    return hmac.new(key, _DOMAIN + nonce + ct, hashlib.sha256).digest()


def _b64(b):
    return base64.b64encode(b).decode()


def public_key():
    """The lab's public key (32 bytes), or None when the trail is not set up."""
    try:
        with open(PUBLIC_FILE, encoding="utf-8") as fh:
            for ln in fh:
                ln = ln.strip()
                if ln and not ln.startswith("#"):
                    b = base64.b64decode(ln)
                    return b if len(b) == 32 else None
    except (OSError, ValueError):
        return None
    return None


def seal(events, lab_pub=None):
    """One batch of trail events -> the `detail` of an activity line."""
    lab_pub = lab_pub or public_key()
    if not lab_pub:
        raise RuntimeError("the trail has no public key (tools/trail_keygen.py)")
    esk, epub = keypair()
    ek, mk = _keys(x25519(esk, lab_pub), epub, lab_pub)
    nonce = os.urandom(16)
    pt = zlib.compress(json.dumps(events, separators=(",", ":")).encode(), 6)
    ct = bytes(a ^ b for a, b in zip(pt, _stream(ek, nonce, len(pt))))
    return {"v": 1, "n": len(events), "key": _b64(lab_pub)[:8],
            "eph": _b64(epub), "nonce": _b64(nonce), "ct": _b64(ct),
            "tag": _b64(_mac(mk, nonce, ct))}


def open_sealed(detail, lab_sk):
    """The events in one sealed batch. Raises ValueError if it was altered
    or sealed to a different key."""
    d = lambda k: base64.b64decode(detail[k])
    epub, nonce, ct = d("eph"), d("nonce"), d("ct")
    lab_pub = x25519(lab_sk, BASE)
    ek, mk = _keys(x25519(lab_sk, epub), epub, lab_pub)
    if not hmac.compare_digest(_mac(mk, nonce, ct), d("tag")):
        raise ValueError("not sealed to this key, or altered")
    pt = bytes(a ^ b for a, b in zip(ct, _stream(ek, nonce, len(ct))))
    return json.loads(zlib.decompress(pt))


def read_private(path=NETFILES_KEY):
    with open(path, encoding="utf-8") as fh:
        for ln in fh:
            ln = ln.strip()
            if ln and not ln.startswith("#"):
                return base64.b64decode(ln)
    raise ValueError("no key in %s" % path)


# --- what the page may send -------------------------------------------------------

MAX_EVENTS = 2000
_FIELDS = ("t", "k", "key", "n", "el", "view", "val", "win")


def clean(events):
    """Only the fields the page is meant to send, bounded, so a page bug can
    never smuggle a whole form's text into the trail."""
    out = []
    for e in (events or [])[:MAX_EVENTS]:
        if not isinstance(e, dict):
            continue
        c = {}
        for f in _FIELDS:
            v = e.get(f)
            if v is None:
                continue
            if isinstance(v, str):
                v = v[:160]
            elif isinstance(v, dict):
                v = {str(k)[:40]: (str(x)[:120] if x is not None else None)
                     for k, x in list(v.items())[:12]}
            elif not isinstance(v, (int, float, bool)):
                continue
            c[f] = v
        if c:
            out.append(c)
    return out
