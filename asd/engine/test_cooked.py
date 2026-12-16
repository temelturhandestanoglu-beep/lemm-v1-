"""Non-executable v2 records and deliberate cross-build mismatches."""
from hashlib import sha256
import json
from struct import pack, pack_into
from unittest import TestCase
from unittest.mock import Mock

import cooked
from test_ue_inputs import compute, library


def wrapped(blob):
    return bytes(28)+blob+pack('<I', 4)


def metadata(data):
    return json.dumps(dict(AssetInfoVersion=2, ShaderCodeToAssets=[
        dict(ShaderMapHash=data[8:28].hex(), Assets=['fixture'])])).encode()


def compressed(size):
    archive = bytearray(library((5, b'\x8c\x0aTEST')))
    pack_into('<I', archive, 4+4*4+20+20+16+12, size)
    return bytes(archive)


class Cooked(TestCase):
    def test_reader_and_pinned_output(self):
        program = compute(root=True)
        data = library((5, wrapped(program)))
        report, ids = cooked.inspect(data, metadata(data))
        self.assertEqual(report['roots'], 1)
        self.assertEqual(report['compressed'], 0)
        self.assertEqual(ids[data[32:52]], (5, sha256(program).digest()))
        pins = [(k,*v) for k,v in ids.items()]
        self.assertEqual(cooked.repack(data, metadata(data), pins), library((5, program)))
        for bad in ([], pins*2, [(pins[0][0],5,bytes(32))], [(pins[0][0],0,pins[0][2])]):
            with self.assertRaises(ValueError):
                cooked.repack(data, metadata(data), bad)

    def test_decoder_gate_and_length(self):
        blob = wrapped(compute())
        data = compressed(len(blob))
        meta = metadata(data)
        decoder = Mock(return_value=blob)
        for raw, info in [(data, b'{}'), (data, meta.replace(data[8:28].hex().encode(),b'0'*40)),
                          (data,meta[:-1]+b',"AssetInfoVersion":2}'),(data[:-1],meta),
                          (data+b'X',meta),(compressed(1048577),meta),
                          (data[:-6]+b'123456',meta)]:
            with self.assertRaises(ValueError):
                cooked.inspect(raw, info, decoder)
        decoder.assert_not_called()
        with self.assertRaises(ValueError):
            cooked.inspect(data, meta)
        report,_ = cooked.inspect(data, meta, decoder)
        self.assertEqual(report['compressed'], 1)
        decoder.assert_called_once_with(data[-6:],len(blob))
        with self.assertRaises(ValueError):
            cooked.inspect(data, meta, lambda src,n:blob[:-1])

    def test_program_stage_extent_and_trailer(self):
        raw = wrapped(compute())
        for freq,blob in [(0,raw),(254,raw),(5,raw[:-1]),(5,raw[1:]),
                          (5,raw[:-4]+pack('<I',5)),(5,raw+raw),(5,wrapped(compute(stage=3)))]:
            data=library((freq,blob))
            with self.assertRaises(ValueError):
                cooked.inspect(data, metadata(data))
        # 0x62 -> 0x63 is a valid model change. It fails identity, not framing.
        changed = bytearray(raw)
        changed[84] ^= 1
        valid = library((5,raw))
        other = library((5,changed))
        _,ids = cooked.inspect(valid,metadata(valid))
        with self.assertRaisesRegex(ValueError,'unverified-program'):
            cooked.repack(other, metadata(other), [(k,*v) for k,v in ids.items()])
        for pos in (28,48,52,56,60,64,76,80,85,88,92,100,104,108):
            bad=bytearray(raw)
            bad[pos]^=1
            data=library((5,bad))
            with self.assertRaises(ValueError,msg=str(pos)):
                cooked.inspect(data, metadata(data))

    def test_legacy_program(self):
        part = pack('<4sIII',b'SHEX',8,0x10050,2)
        dxbc = b'DXBC'+bytes(16)+pack('<IIII',1,36+len(part),1,36)+part
        data=library((0,wrapped(dxbc)))
        self.assertEqual(cooked.inspect(data,metadata(data))[0]['sm5'],1)

    def test_resource_tables_names_and_optional_fields(self):
        dx = compute()
        # The first resource also contains the letters DXBC. It is not code.
        prefix = bytes(4)+pack('<I',1)+b'DXBC'+bytes(20)
        trailer = b'p'+pack('<I',5)+bytes(5)+pack('<I',14)
        data = library((5,prefix+dx+trailer))
        self.assertEqual(cooked.inspect(data,metadata(data))[0]['sm6'],1)
        for raw in (bytes(28)+dx+trailer[:-4]+pack('<I',16),
                    bytes(28)+dx+b'p'+pack('<I',6)+trailer[5:],
                    bytes(28)+dx+trailer[:-4]*2+pack('<I',24),
                    bytes(32)+dx+trailer):
            data = library((5,raw))
            with self.assertRaises(ValueError):
                cooked.inspect(data,metadata(data))
        rt = pack('<I',2)+b'M\0'+bytes(16)
        prog = compute(ver=0x60066,stage=6)
        data = library((7,bytes(28)+rt+prog+trailer))
        self.assertEqual(cooked.inspect(data,metadata(data))[0]['stages'],{7:1})
        data = library((7,bytes(28)+rt.replace(b'M\0',b'MM')+prog+trailer))
        with self.assertRaises(ValueError):
            cooked.inspect(data,metadata(data))
