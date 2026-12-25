"""Make the lab's trail key pair, once.

    python tools/trail_keygen.py            # private -> netfiles, public -> backend/trail_public.txt
    python tools/trail_keygen.py --private PATH

The private half goes to netfiles ("Jarvis Data (Non VACC)/Jarvis keys/
trail.key") and nowhere else; the public half goes into the repo, where it
is meant to be. Refuses to replace an existing private key: every trail
sealed to the old key would become unreadable. See backend/trail.py.
"""
import argparse
import base64
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend import trail  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--private", default=trail.NETFILES_KEY)
    a = ap.parse_args()
    if os.path.exists(a.private):
        sys.exit("A private key already exists at %s. Not replacing it: trails sealed "
                 "to it would become unreadable." % a.private)
    sk, pk = trail.keypair()
    os.makedirs(os.path.dirname(a.private), exist_ok=True)
    stamp = time.strftime("%Y-%m-%d %H:%M")
    with open(a.private + ".tmp", "w", encoding="utf-8") as fh:
        fh.write("# Jarvis trail PRIVATE key, made %s. Reads every sealed click/keystroke trail.\n"
                 "# Never copy this into the repo (it is public). Losing it makes the trails unreadable.\n"
                 "%s\n" % (stamp, base64.b64encode(sk).decode()))
    os.replace(a.private + ".tmp", a.private)
    with open(trail.PUBLIC_FILE + ".tmp", "w", encoding="utf-8") as fh:
        fh.write("# Jarvis trail PUBLIC key, made %s. Safe to publish: it can only seal.\n"
                 "# The private half is on netfiles: Jarvis Data (Non VACC)/Jarvis keys/trail.key\n"
                 "%s\n" % (stamp, base64.b64encode(pk).decode()))
    os.replace(trail.PUBLIC_FILE + ".tmp", trail.PUBLIC_FILE)
    assert trail.x25519(trail.read_private(a.private), trail.BASE) == trail.public_key()
    print("private:", a.private)
    print("public: ", trail.PUBLIC_FILE)


if __name__ == "__main__":
    main()
