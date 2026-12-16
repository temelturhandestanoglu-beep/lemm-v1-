"""Synthetic framing tests. No GPU or game assets."""
import json
from struct import pack
import unittest

import ue_scan
from test_cooked import wrapped
from test_ue_inputs import compute, key


def profile(stage, name=b'SV_Position', register=0):
    # One signature declaration for both stages. Read/write flags differ.
    label = b'ISG1' if stage == 0 else b'OSG1'
    dx = pack('<II4sIII', stage << 16 | 0x66, 7, b'DXIL', 0, 16, 4) + b'BC\xc0\xde'
    psv = pack('<I', 28) + bytes(24) + bytes([stage]) + bytes(7)
    sig = (pack('<II', 1, 8) + pack('<6I2BHI', 0, 40, 0, 1, 3, register,
                                    15, 0 if stage else 15, 0, 0) + name + b'\0')
    chunks = [(b'DXIL', dx), (b'PSV0', psv), (label, sig)]
    out = b''
    offsets = []
    for key, body in chunks:
        offsets.append(44+len(out))
        out += pack('<4sI', key, len(body)) + body
    return wrapped(b'DXBC'+bytes(16)+pack('<6I', 1, 44+len(out), 3, *offsets)+out)


def audit(*entries, maps=None):
    if maps is None:
        maps = [range(len(entries))]
    groups = [[] for _ in range(6)]
    code = bytearray()
    for i, (freq, blob) in enumerate(entries):
        groups[1].append(key(bytes([i])))
        groups[3].append(pack('<QIIB', len(code), len(blob), len(blob), freq))
        code.extend(blob)
    groups[4].append(pack('<qq', 0, len(code)))
    for i, slots in enumerate(maps):
        groups[0].append(key(b'map'+bytes([i])))
        groups[2].append(pack('<4I', len(groups[5]), len(slots), 0, 1))
        groups[5].extend(pack('<I', slot) for slot in slots)
    raw = pack('<I', 2)+b''.join(pack('<I', len(g))+b''.join(g) for g in groups)+code
    meta = json.dumps(dict(AssetInfoVersion=2, ShaderCodeToAssets=[
        dict(ShaderMapHash=k.hex(), Assets=['test']) for k in groups[0]])).encode()
    return ue_scan.audit(raw, meta, None)


class Scan(unittest.TestCase):
    def test_strict_layout_counts_and_no_inference(self):
        data = audit((0, profile(1)), (3, profile(0, b'SV_POSITION')),
                     (3, profile(0, register=1)), (3, profile(0, b'OTHER')),
                     (5, wrapped(compute())))
        self.assertEqual((data['vs66'], data['ps66'], data['other']), (1, 3, 1))
        self.assertEqual((data['co_map'], data['same_layout'], data['roots']), (3, 1, 0))

    def test_repeated_pair_and_unrelated_shader(self):
        data = audit((0, profile(1)), (3, profile(0)), (3, profile(0)),
                     maps=[[0, 1], [1, 0], [2]])
        self.assertEqual((data['mixed66_maps'], data['co_map'], data['same_layout']), (2, 1, 1))

    def test_embedded_root_is_only_a_chunk_and_empty_signatures_never_match(self):
        data = audit((0, wrapped(compute(0x10066, 1, root=True))),
                     (3, wrapped(compute(0x66, 0))))
        self.assertEqual((data['co_map'], data['same_layout'], data['roots']), (1, 0, 1))

    def test_legacy_excluded_and_unsupported_stage_or_psv_rejected(self):
        part = pack('<4sIII', b'SHEX', 8, 0x10050, 2)
        raw = wrapped(b'DXBC'+bytes(16)+pack('<IIII', 1, 36+len(part), 1, 36)+part)
        data = audit((0, raw), (3, profile(0)))
        self.assertEqual((data['legacy'], data['co_map']), (1, 0))
        for wrong in (profile(0), wrapped(compute(0x10066, 0)), wrapped(compute(0x10065, 1))):
            with self.assertRaises(ValueError):
                audit((0, wrong))

    def test_malformed_signature(self):
        for bad in (b'', pack('<II', 1, 8), pack('<II', 1, 8)+bytes(40)):
            with self.assertRaises(ValueError):
                ue_scan.layout(bad)
