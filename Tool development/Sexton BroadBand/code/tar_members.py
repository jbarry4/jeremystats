# -*- coding: utf-8 -*-
"""List the members of a remote, uncompressed .tar (name, data offset, size)
by reading only the 512-byte headers over HTTP range requests.

    python -I tar_members.py <url>
"""
import sys
import tarfile

sys.path.insert(0, __file__.rsplit('\\', 1)[0])
from httpfile import HttpFile  # noqa: E402


def members(url):
    f = HttpFile(url, block=64 << 10, max_blocks=8)
    out = []
    with tarfile.open(fileobj=f, mode='r:') as t:
        for m in t:
            if m.isfile():
                out.append({'name': m.name, 'offset': m.offset_data, 'size': m.size})
    return out, f.url, f.size


if __name__ == '__main__':
    ms, final, size = members(sys.argv[1])
    print(size, final[:120])
    for m in ms:
        print(m)
