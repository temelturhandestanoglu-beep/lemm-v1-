"""Synthetic phase F. No file I/O, shader payloads or implicit root selection.

ASDG v1 is a lab format, not a UE cache. The caller supplies a trusted build
digest and local stage catalog. The trailer detects damage, not forgery.
"""
from hashlib import sha1, sha256
from struct import Struct, pack

from ue28 import Row
from ue_translate import graphics


HEADER = Struct("<4sHHI32s")  # magic, version, G size, row count, build SHA-256
SIZE = 764
MAX_ROWS = 256
MAX_INPUT = 4096


def _check(ok, reason):
    if not ok:
        raise ValueError(reason)


def _state(perm):
    """Independent Win64 records.h witness suffix, starting after root/VS/PS."""
    msaa = int(bool(perm & 2))
    depth = int(bool(perm & 8))
    # DS, HS and GS references are empty. Both global blend flags are off.
    out = bytearray(60 + 8)
    opaque = pack("<10I", 0, 0, 2, 1, 1, 2, 1, 1, 4, 15)
    straight = pack("<10I", 1, 0, 5, 6, 1, 2, 1, 1, 4, 15)
    out += (straight if perm & 4 else opaque) + opaque * 7
    out += pack("<12I", 0xffffffff, 3, 1, 0, 0, 0, 0, 1, msaa, 0, 0, 0)
    out += pack("<5I", depth, depth, 4 if depth else 8, 0, 0xffff)
    out += pack("<4I", 1, 1, 1, 8) * 2
    out += pack("<I", 4)
    for i, (fmt, offset) in enumerate(((6, 0), (16, 12), (28, 0), (16, 4))):
        slot = i // 2
        out += pack("<I9s6I", 9, b"ATTRIBUTE", i, fmt, slot, offset, slot, slot)
    out += pack("<4I", 0, 3, 1, 10 if perm & 1 else 28)
    out += bytes(28)  # inactive RT slots
    out += pack("<5I", 45 * depth, 4 if msaa else 1, 0, 0, 0)
    _check(len(out) == SIZE - 60, "G state width")
    return bytes(out)


_PERMS = {_state(i): i for i in range(16)}


def _key(body):
    root, vs, ps = body[:20], body[20:40], body[40:60]
    _check(len({root, vs, ps, bytes(20)}) == 4, "invalid G references")
    perm = _PERMS.get(body[60:])
    _check(perm is not None, "unsupported G state")
    return vs, ps, perm


def _seal(payload):
    return payload + sha256(payload).digest()


def _build(build):
    _check(isinstance(build, bytes) and len(build) == 32, "expected build SHA-256")


def dump(raw: bytes, build: bytes) -> bytes:
    _build(build)
    _check(isinstance(raw, bytes) and 0 < len(raw) <= SIZE * MAX_INPUT and
           len(raw) % SIZE == 0, "teacher size")
    rows = {}
    for at in range(0, len(raw), SIZE):
        body = raw[at:at + SIZE]
        key = _key(body)
        _check(rows.setdefault(key, body) == body, "conflicting teacher rows")
        _check(len(rows) <= MAX_ROWS, "teacher row budget")
    header = HEADER.pack(b"ASDG", 1, SIZE, len(rows), build)
    return _seal(header + b"".join(rows[k] for k in sorted(rows)))


def load(data: bytes, build: bytes, catalog: dict, limit: int) -> dict:
    _build(build)
    _check(type(limit) is int and 1 <= limit <= MAX_ROWS, "invalid profile budget")
    _check(isinstance(catalog, dict), "invalid catalog")
    _check(isinstance(data, bytes) and
           HEADER.size + SIZE + 32 <= len(data) <= HEADER.size + SIZE * limit + 32,
           "profile size or row budget")
    magic, version, width, count, product = HEADER.unpack_from(data)
    _check((magic, version, width) == (b"ASDG", 1, SIZE), "unsupported profile")
    _check(count <= limit and len(data) == HEADER.size + count * SIZE + 32, "row count")
    _check(product == build, "wrong build")
    _check(sha256(data[:-32]).digest() == data[-32:], "damaged profile")

    def resolve(key, stage):
        item = catalog.get(key)
        _check(isinstance(item, tuple) and len(item) == 3 and item[0] == stage,
               "missing or wrong shader stage")
        _, blob, root = item
        _check(isinstance(blob, bytes) and 0 < len(blob) <= 1 << 20 and
               sha1(blob).digest() == key, "missing, oversized or changed shader")
        _check(isinstance(root, bytes) and 0 < len(root) <= 65536, "unknown root")
        return blob, root

    rows = {}
    last = None
    for at in range(HEADER.size, len(data) - 32, SIZE):
        body = data[at:at + SIZE]
        key = _key(body)
        _check(last is None or last < key, "duplicate or unordered profile row")
        last = key
        vs, ps, p = key
        v, root = resolve(vs, "vs")
        f, other = resolve(ps, "ps")
        _check(root == other and sha1(root).digest() == body[:20], "root mismatch")
        row = Row(0, vs, ps, 10 if p & 1 else 37, 4 if p & 2 else 1,
                  bool(p & 4), bool(p & 8))
        materialized = graphics(row, 45 if row.depth else 0, root, v, f)
        _check(materialized[-SIZE - 5:] == pack("<cI", b"G", SIZE) + body,
               "reconstructed G differs from witness")
        rows[key] = body
    return rows


def selftest():
    """CPU-only codec controls using opaque local sentinels, not shader code."""
    build = sha256(b"F test build").digest()
    root, v, f = b"root signature sentinel", b"VS sentinel", b"PS sentinel"
    vs, ps = sha1(v).digest(), sha1(f).digest()
    catalog = {vs: ("vs", v, root), ps: ("ps", f, root)}
    prefix = sha1(root).digest() + vs + ps
    bodies = [prefix + _state(i) for i in range(16)]
    raw = b"".join(bodies)
    profile = dump(raw, build)
    _check(profile == dump(b"".join(reversed(bodies)) + raw, build), "order or dedup")
    expected = {(vs, ps, p): body for p, body in enumerate(bodies)}
    _check(load(profile, build, catalog, 16) == expected, "round trip")
    _check(all(b not in profile for b in (v, f, root)), "payload leaked")

    rejected = []

    def reject(label, fn, *args):
        try:
            fn(*args)
        except ValueError:
            rejected.append(label)
            return
        raise ValueError(f"F negative control accepted: {label}")

    def bad(label, data=profile, product=build, blobs=catalog, limit=16):
        reject(label, load, data, product, blobs, limit)

    bad("build", product=bytes(32))
    bad("missing", blobs={})
    bad("changed", blobs={**catalog, vs: ("vs", v + b"!", root)})
    bad("stage", blobs={**catalog, ps: ("vs", f, root)})
    bad("root", blobs={**catalog, ps: ("ps", f, b"")})
    bad("other-root", blobs={vs: ("vs", v, f), ps: ("ps", f, f)})
    bad("limit", limit=15)
    bad("truncated", profile[:-1])
    bad("trailing", profile + b"!")
    bad("checksum", profile[:-1] + bytes([profile[-1] ^ 1]))
    bad("version", _seal(profile[:4] + b"\x02" + profile[5:-32]))
    bad("count", _seal(profile[:8] + pack("<I", 15) + profile[12:-32]))
    head = profile[:HEADER.size]
    bad("duplicate", _seal(head + bodies[1] + raw[SIZE:]))
    bad("unordered", _seal(head + bodies[1] + bodies[0] + raw[2 * SIZE:]))
    changed = raw[:744] + pack("<I", 20) + raw[748:]  # unsupported DSV
    bad("resealed-state", _seal(head + changed))
    reject("teacher-state", dump, changed, build)
    reject("teacher-conflict", dump, raw + sha1(b"other").digest() + bodies[0][20:], build)
    reject("teacher-framing", dump, raw[:-1], build)
    reject("teacher-budget", dump, bodies[0] * (MAX_INPUT + 1), build)
    print(f"F CODEC rows=16 bytes={len(profile)} dedup=ok rejected={len(rejected)}", *rejected)
