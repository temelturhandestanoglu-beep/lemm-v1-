#!/usr/bin/env python3
"""exports_sha256 as installer/h024/layout.ps1 (Get-H024Pe -Exports) computes it: "ordinal\tname\n" per exported
function with a non-zero address, in ordinal order, names of one ordinal sorted ordinally; SHA-256 of that text."""
import hashlib
import struct
import sys


def exports_sha256(path):
    d = open(path, "rb").read()
    pe = struct.unpack_from("<I", d, 0x3C)[0]
    nsec = struct.unpack_from("<H", d, pe + 6)[0]
    optsize = struct.unpack_from("<H", d, pe + 20)[0]
    opt = pe + 24
    magic = struct.unpack_from("<H", d, opt)[0]
    base = 96 if magic == 0x10B else 112
    ndirs = struct.unpack_from("<I", d, opt + base - 4)[0]
    secs = []
    for i in range(nsec):
        s = pe + 24 + optsize + 40 * i
        vsize, va, rawsize, raw = struct.unpack_from("<IIII", d, s + 8)
        secs.append((va, max(vsize, rawsize), raw))

    def off(rva):
        for va, size, raw in secs:
            if va <= rva < va + size:
                return raw + rva - va
        raise ValueError(hex(rva))

    text = ""
    if ndirs > 0:
        rva, size = struct.unpack_from("<II", d, opt + base)
        if rva or size:
            e = off(rva)
            obase, nfunc, nnames, frva, nrva, orva = struct.unpack_from("<IIIIII", d, e + 16)
            by = {}
            for n in range(nnames):
                entry = struct.unpack_from("<I", d, off(nrva + 4 * n))[0]
                ordinal = struct.unpack_from("<H", d, off(orva + 2 * n))[0]
                o = off(entry)
                name = d[o:d.index(b"\0", o)].decode("ascii")
                by.setdefault(ordinal, []).append(name)
            for n in range(nfunc):
                addr = struct.unpack_from("<I", d, off(frva + 4 * n))[0]
                if not addr:
                    continue
                for name in sorted(by.get(n, [""])):
                    text += f"{obase + n}\t{name}\n"
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(exports_sha256(p), p)
