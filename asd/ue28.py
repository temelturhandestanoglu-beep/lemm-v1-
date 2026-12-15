"""Strict reader for the lab's synthetic v28 subset, with no file or GPU access.

Wire layout reference: FabianFG/CUE4Parse cdfa8a2d2cb351331b017f15e0deeca53dc6ea6f,
CUE4Parse/UE4/Shaders/PSOPipelineCache, Readers/FArchive.cs and Objects/Core/RHI.
This is an independent implementation. Only the lab's chosen field values are
accepted. It does not infer Windows DXGI formats or read arbitrary UE caches.
"""
from dataclasses import dataclass
from struct import Struct, unpack_from


@dataclass(frozen=True)
class Row:
    key: int
    vs: bytes
    ps: bytes
    fmt: int  # EPixelFormat, not DXGI_FORMAT
    samples: int
    alpha: bool
    depth: bool

    @property
    def perm(self) -> int:
        """The four state axes used in states.h, in the lab's bit order."""
        return ((self.fmt == 10) | ((self.samples == 4) << 1)
                | (self.alpha << 2) | (self.depth << 3))


_HEADER = Struct("<QIIB16sQQ")
_TOC = Struct("<QBIi")
_ENTRY = Struct("<IQQ52si20s20s18s")
_END = Struct("<Q")
_STAGES = Struct("<I20s20s60si")
_VERTEX = Struct("<4B2H")
# Slot, byte offset, VET type, ATTRIBUTE index, stride, instance flag.
_LAYOUT = ((0, 0, 3, 0, 20, 0), (0, 12, 2, 1, 20, 0),
           (1, 0, 7, 2, 12, 1), (1, 4, 2, 3, 12, 1))
_STATE = _STAGES.size + _VERTEX.size * len(_LAYOUT)
_BODY = _STATE + 253


def _check(ok: bool, reason: str) -> None:
    if not ok:
        raise ValueError(reason)


def _graphics(body: bytes, key: int, h0: bytes, h1: bytes) -> Row:
    kind, vs, ps, other, n = _STAGES.unpack_from(body)
    _check(kind == 1 and not any(other), "expected graphics with only VS and PS")
    _check(any(vs) and any(ps) and vs != ps, "missing or repeated shader hash")
    _check((vs, ps) in ((h0, h1), (h1, h0)), "shader hashes disagree with TOC")
    declaration = body[_STAGES.size:_STATE]
    _check(n == len(_LAYOUT) and tuple(_VERTEX.iter_unpack(declaration)) == _LAYOUT,
           "unsupported vertex declaration")

    # Offsets below are relative to the end of the vertex declaration.
    # Compare whole inactive regions so an unknown flag cannot be ignored.
    s = body[_STATE:]
    blend = unpack_from("<7B", s)
    opaque = (0, 1, 0, 0, 1, 0, 15)
    straight = (0, 4, 5, 0, 1, 0, 15)
    _check(blend in (opaque, straight) and not any(s[7:64]), "unsupported blend")
    _check(not any(s[64:72]) and s[72:75] == bytes((2, 0, 0)), "unsupported rasterizer")
    msaa, write, compare = unpack_from("<IIB", s, 75)
    stencil = unpack_from("<IBBBBIBBBBBB", s, 84)
    _check(stencil == (0, 7, 0, 0, 0, 0, 7, 0, 0, 0, 255, 255),
           "unsupported stencil state")
    # Eight target slots, each with a u32 format, u64 flags and two action bytes.
    fmt, = unpack_from("<I", s, 102)
    _check(fmt in (37, 10) and not any(s[106:214]), "unsupported RT format, flags or slots")
    active, samples, primitive, dsv = unpack_from("<IIII", s, 214)
    _check(active == 1 and primitive == 0, "expected one RT and triangle list")
    _check((samples, msaa) in ((1, 0), (4, 1)), "invalid sample count or MSAA flag")
    _check((dsv, write, compare) in ((0, 0, 7), (11, 1, 1)), "unsupported depth state")
    _check(not any(s[230:]), "unsupported DS flags, actions, subpass or depth bounds")
    return Row(key, vs, ps, fmt, samples, blend == straight, dsv == 11)


def parse(data: bytes) -> list[Row]:
    """Return rows in TOC order. Reject the whole input on any error."""
    _check(isinstance(data, (bytes, bytearray)), "expected bytes")
    end = len(data) - _END.size
    _check(end >= _HEADER.size + _TOC.size, "truncated header")
    magic, version, game, platform, guid, toc, gc = _HEADER.unpack_from(data)
    _check(magic == 0x5049504543414348 and version == 28, "expected PIPECACH v28")
    _check(game == platform == gc == 0 and not any(guid), "unexpected header metadata")
    _check(_HEADER.size <= toc <= end - _TOC.size, "invalid TOC offset")
    _check(_END.unpack_from(data, end)[0] == 0x454F462D4D41524B, "missing EOF-MARK")
    marker, shared, sort, count = _TOC.unpack_from(data, toc)
    _check(marker == 0x544F435354415232 and shared == sort == 0, "invalid TOC header")
    entries = toc + _TOC.size
    _check(count > 0 and entries + count * _ENTRY.size == end, "invalid TOC size or count")
    _check(_HEADER.size + count * _BODY == toc, "body span disagrees with TOC")

    rows, keys, offsets = [], set(), set()
    for i in range(count):
        key, at, size, stats, n, h0, h1, usage = _ENTRY.unpack_from(data, entries + i * _ENTRY.size)
        try:
            _check(key not in keys, "duplicate key")
            _check(not any(stats) and not any(usage), "unexpected TOC metadata")
            _check(n == 2, "expected two TOC hashes")
            _check(size == _BODY and _HEADER.size <= at <= toc - size, "invalid body bounds")
            _check((at - _HEADER.size) % _BODY == 0 and at not in offsets, "overlapping bodies")
            row = _graphics(bytes(data[at:at + size]), key, h0, h1)
        except ValueError as error:
            raise ValueError(f"entry {i}: {error}") from error
        keys.add(key)
        offsets.add(at)
        rows.append(row)
    return rows
