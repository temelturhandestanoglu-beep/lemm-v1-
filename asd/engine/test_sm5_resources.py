"""Non-executable SM5 token fixtures. No archive, codec or driver."""
from struct import pack
import unittest

import sm5_resources as sm
from ue_resources import Range, uncovered


GLOBAL = (0x0100086a,)
RET = (0x0100003e,)
CB = (0x04000859,0x208e46,0,128)
S = (0x0300085a,0x106000,0)
T = (0x04001858,0x107000,0,0x5555)
RAW = (0x030000a1,0x107000,1)
STRUCT = (0x040000a2,0x107000,2,16)
U4 = (0x0400009e,0x11e000,4,12)
U0 = (0x0400289c,0x11e000,0,0x4444)


def wrap(words, counts=bytes(5), mask=0, token=0x50, tag=b'SHEX', extra=()):
    body = pack('<II',token,2+len(words))+pack(f'<{len(words)}I',*words)
    parts = [(b'ISGN',bytes(8)),(b'OSGN',bytes(8)),(tag,body),*extra]
    offsets, chunks = b'',b''
    base = 32+4*len(parts)
    for key,value in parts:
        offsets += pack('<I',base+len(chunks))
        chunks += pack('<4sI',key,len(value))+value
    code = b'DXBC'+bytes(16)+pack('<III',1,base+len(chunks),len(parts))+offsets+chunks
    fields = b'p'+pack('<I',len(counts))+counts
    if mask is not None:
        fields += pack('<cII',b'm',4,mask)
    return bytes(28)+code+fields+pack('<I',len(fields)+4)


class Legacy(unittest.TestCase):
    def test_resource_forms_and_extra_words(self):
        raw = wrap(GLOBAL+CB+S+T+RAW+STRUCT+U0+RET,bytes((1,1,3,1,1)),1)
        row = sm.inspect(raw,3)
        self.assertEqual([(b.reg,b.low,b.high,b.space) for b in row.bindings],
                         [('b',0,0,0),('s',0,0,0),('t',0,0,0),('t',1,1,0),('t',2,2,0),('u',0,0,0)])
        self.assertEqual([b.extra for b in row.bindings],[128,None,0x5555,None,16,0x4444])
        self.assertEqual(row.bindings[0].control,1)
        self.assertEqual(row.bindings[2].control,3)

    def test_same_slots_different_sizes_and_modes(self):
        packed = bytes((0,1,1,1,0))
        a = sm.inspect(wrap(GLOBAL+CB+S+T+RET,packed),3)
        b = sm.inspect(wrap(GLOBAL+CB[:3]+(64,)+(0x0300005a,)+S[1:]+T+RET,packed),3)
        stats = sm.summary([a,b])
        self.assertEqual(stats['groups_multiple_register_layouts'],0)
        self.assertEqual(stats['groups_multiple_declaration_layouts'],1)
        self.assertEqual(stats['groups_varying_b'],1)
        self.assertEqual(stats['groups_varying_s'],1)
        self.assertEqual(stats['groups_varying_t'],0)

    def test_sparse_mask_and_candidate_rejection(self):
        row = sm.inspect(wrap(GLOBAL+U4+RET,bytes([0,0,0,0,5]),16),3)
        self.assertEqual(len(row.bindings),1)
        self.assertEqual(uncovered(row,(Range('ps','u',0,4,4),)),())
        for wrong in (Range('ps','u',0,0,3),Range('vs','u',0,4,4),
                      Range('ps','t',0,4,4),Range('ps','u',1,4,4)):
            self.assertEqual(uncovered(row,(wrong,)),row.bindings)
        stats = sm.summary([row,row])
        self.assertEqual(stats['sparse'],2)
        self.assertEqual(stats['distinct_sparse'],1)
        self.assertEqual(stats['count_only_rejected'],2)

    def test_header_model_stage_and_unknown_sources(self):
        for kwargs in (dict(token=0x51),dict(token=0x10050),dict(tag=b'SHDR'),
                       dict(extra=((b'RDEF',bytes(60)),)),dict(extra=((b'RTS0',bytes(4)),)),
                       dict(mask=None),dict(counts=bytes(6))):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                sm.inspect(wrap(GLOBAL+RET,**kwargs),3)
        self.assertEqual(sm.inspect(wrap(GLOBAL+RET,token=0x10050),0).bindings,())

    def test_mismatch_and_bad_declarations(self):
        for counts,mask in [(5,0),(5,15),(1,16),(4,16),(5,None)]:
            with self.assertRaises(ValueError):
                sm.inspect(wrap(GLOBAL+U4+RET,bytes((0,0,0,0,counts)),mask),3)
        for words in (T+T,(T[0],0x107001,0,T[3]),(T[0],T[1],128,T[3]),T[:-1]+(0,),
                      (0x84001858,)+T[1:],(0x04007858,)+T[1:],(0x040000a2,0x107000,0,3)):
            with self.subTest(words=words), self.assertRaises(ValueError):
                sm.inspect(wrap(GLOBAL+words+RET,bytes([0,0,1,0,0])),3)

    def test_boundaries_never_search_for_declarations(self):
        # Four immediate constants happen to look exactly like a texture declaration.
        constants = (0x1835,18)+T*4
        self.assertEqual(sm.inspect(wrap(GLOBAL+constants+RET),3).bindings,())
        for words in ((),RET,GLOBAL,GLOBAL+(0,)+RET,GLOBAL+(0x1835,0xffffffff)+RET,
                      GLOBAL+(0x1835,18)+RET,GLOBAL+(0x010007ff,)+RET,GLOBAL+GLOBAL+RET,
                      GLOBAL+RET+T+RET,GLOBAL+(0x8b000045,)+RET):
            with self.subTest(words=words), self.assertRaises(ValueError):
                sm.inspect(wrap(words),3)
