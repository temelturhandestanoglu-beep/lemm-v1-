"""Read-only SM5.0 VS/PS evidence for the two pinned SM5 cooked_lab inputs.

These DXBC containers have SHEX and no RDEF. Unknown layouts stop the scan.
Extract declarations at instruction boundaries, never by searching bytes.
Instruction operands outside declarations are not interpreted or validated.
No signature synthesis, PSO creation, shader execution or driver calls.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from struct import unpack_from
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0,str(Path(__file__).resolve().parent))
import cooked
import cooked_lab
from dc_plan import chunks
import release_bind as rb
from ue_inputs import MAX_RAW, require
from ue_resources import Range, high_water, uncovered


# Microsoft DirectXShaderCompiler, include/dxc/Support/d3d12TokenizedProgramFormat.hpp.
# Opcode -> class, exact immediate operand, length in words, supported controls.
# SM5.0 has a single slot per declaration in implicit space0. cb#'s second
# operand index is a size in 16-byte vectors, never an upper register bound.
DCL = {
    88: ('t',0x107000,4,(1,3,5,6,8,10)),   # typed SRV
    89: ('b',0x208e46,4,(0,1)),            # constant buffer
    90: ('s',0x106000,3,(0,1)),            # default/comparison sampler
    156:('u',0x11e000,4,(1,3,5)),          # typed UAV
    158:('u',0x11e000,4,(0,)),             # structured UAV
    161:('t',0x107000,3,(0,)),             # raw SRV
    162:('t',0x107000,4,(0,)),             # structured SRV
}
LIMIT = {'s':16,'t':128,'b':14,'u':8}
# Non-binding declarations and executable opcodes seen in these pinned inputs.
OTHER = {95:(2,3),96:(4,),98:(3,),99:(4,),100:(4,),101:(2,3),103:(4,),104:(2,),105:(4,)}
EXEC = {0,1,2,3,7,13,14,15,16,17,18,21,22,24,25,26,27,28,29,30,31,32,33,34,35,
        36,37,38,39,40,41,42,43,45,47,48,49,50,51,52,54,55,56,57,59,60,61,62,
        64,65,66,68,69,71,72,73,74,75,77,78,79,80,83,84,85,86,87,109,122,124,
        129,131,134,138,140,142,164,165,167,168,180,184}


@dataclass(frozen=True, order=True)
class Declaration:
    reg: str
    low: int
    opcode: int
    control: int  # resource dimension, sampler mode or CB access pattern
    extra: int | None  # return type token, structure byte stride or CB vector count

    @property
    def high(self):
        return self.low

    @property
    def space(self):
        return 0


@dataclass(frozen=True)
class Record:
    stage: int
    packed: bytes
    mask: int
    bindings: tuple
    program_hash: bytes


def _declarations(body,stage):
    # cooked._program checked SM5.0, token stage and exact word count.
    words = unpack_from(f'<{len(body)//4}I',body)
    require(len(words)>=4 and words[2] in (0x0100086a,0x0100286a),'global-flags')
    pos, running, immediate = 3,False,False
    slots = {}
    while pos<len(words):
        token = words[pos]
        op,n = token&2047,(token>>24)&127
        if op==53:  # CUSTOMDATA immediate constant buffer, length follows token
            require(not running and not immediate and token==0x1835 and pos+1<len(words)
                    and words[pos+1]==18,'immediate-data')
            immediate,n = True,words[pos+1]
        require(n and pos+n<=len(words),'instruction-length')
        if op in DCL:
            reg,operand,length,controls = DCL[op]
            control = (token>>11)&0x1fff
            require(not running and token>>31==0 and n==length and control in controls
                    and words[pos+1]==operand,'unsupported-declaration')
            slot = words[pos+2]
            require(slot<LIMIT[reg] and (reg!='u' or stage==3) and
                    (reg,slot) not in slots,'unexpected-register')
            extra = words[pos+3] if n==4 else None
            if op in (88,156):
                require(extra in (0x4444,0x5555),'typed-return')
            elif op in (158,162):
                require(4<=extra<=2048 and extra%4==0,'structure-stride')
            elif op==89:
                require(1<=extra<=4096,'constant-vectors')
            slots[reg,slot] = Declaration(reg,slot,op,control,extra)
        elif op in OTHER:
            require(not running and token>>31==0 and n in OTHER[op],'other-declaration')
        elif op!=53:
            running = True
            require(op in EXEC and ((n==1) if op in (2,7,18,21,22,48,62) else n>=3),
                    'unsupported-instruction')
            if token>>31:
                # The extension chain must end before the first regular operand.
                at = pos+1
                while True:
                    require(at<pos+n-1 and (words[at]&63) in (1,2,3),'extended-instruction')
                    at += 1
                    if not words[at-1]>>31:
                        break
        pos += n
    require(running and token==0x0100003e,'terminal-ret')
    return tuple(slots.values())


def inspect(raw,stage):
    require(type(raw) is bytes and 64<=len(raw)<=MAX_RAW and
            type(stage) is int and stage in (0,3),'sm5-vs-ps')
    code,model,root = cooked._program(raw,stage)
    parts = chunks(code)
    require(model==0x50 and not root and b'SHEX' in parts and
            set(parts) in ({b'ISGN',b'OSGN',b'SHEX'},{b'ISGN',b'OSGN',b'SHEX',b'SFI0'}),
            'unsupported-container')
    rows = _declarations(parts[b'SHEX'],stage)
    # _program has already checked the entire optional tail and key uniqueness.
    at = len(raw)-unpack_from('<I',raw,len(raw)-4)[0]
    fields = {}
    while at<len(raw)-4:
        tag,size = unpack_from('<cI',raw,at)
        at += 5
        if tag in (b'p',b'm'):
            fields[tag] = raw[at:at+size]
        at += size
    packed = fields.get(b'p',b'')
    require(len(packed)==5 and high_water(rows)==tuple(packed[1:]),'packed-disagreement')
    # Empirical on this subset only. Verify independently, never derive slots
    # from packed counts or fill in holes based on this bit mask.
    mask = sum(1<<b.low for b in rows if b.reg=='u')
    require(fields.get(b'm')==mask.to_bytes(4,'little'),'mask-disagreement')
    return Record(stage,packed,mask,rows,sha256(code).digest())


def summary(records):
    stats = Counter()
    registers,details = defaultdict(set),defaultdict(set)
    hashes,sparse = set(),set()
    for row in records:
        stats['shex'] += 1
        stats['vs' if row.stage==0 else 'ps'] += 1
        stats['declarations'] += len(row.bindings)
        stats['without_bindings'] += not row.bindings
        hashes.add(row.program_hash)
        key = row.stage,row.packed
        registers[key].add(tuple(sorted((b.reg,b.low) for b in row.bindings)))
        details[key].add(tuple(sorted(row.bindings)))
        counts = Counter(b.reg for b in row.bindings)
        if len(row.bindings)<sum(row.packed[1:]):
            stats['sparse'] += 1
            sparse.add(row.program_hash)
        stats['u4_only'] += row.mask==16
        # Negative control: a hypothetical dense interval from the *number*
        # of declarations misses a sparse binding. Never emit this candidate.
        dense = tuple(Range('all',reg,0,0,n-1) for reg,n in counts.items())
        stats['count_only_rejected'] += bool(uncovered(row,dense))
    stats['distinct_programs'] = len(hashes)
    stats['distinct_sparse'] = len(sparse)
    stats['stage_packed_groups'] = len(registers)
    stats['groups_multiple_register_layouts'] = sum(len(v)>1 for v in registers.values())
    stats['groups_multiple_declaration_layouts'] = sum(len(v)>1 for v in details.values())
    for reg in LIMIT:
        # A single group can vary independently in more than one class.
        stats['groups_varying_'+reg] = sum(
            len({tuple(b for b in layout if b.reg==reg) for layout in variants})>1
            for variants in details.values())
    return dict(stats)


def _records(root,name,decode):
    data,meta = (cooked_lab.verified(root,cooked_lab.SAMPLES,name+'/'+f)
                 for f in ('archive.bin','meta.json'))
    ids,layout = rb.index(data,meta)
    needed = {k:f for k,f in ids.items() if f in (0,3)}
    selected = rb.select(data,ids,layout,needed,decode)
    require(len(selected)==len(needed) and sum(r for _,_,r,_ in selected.values())<=cooked.MAX_TOTAL,
            'selection')
    for start,size,n,stage in selected.values():
        raw = data[start:start+size]
        if size<n:
            raw = decode(raw,n)
        require(len(raw)==n,'decoder-length')
        yield inspect(raw,stage)


def trial(root):
    with TemporaryDirectory() as work:
        decode = cooked_lab.decoder(root,Path(work))
        records = []
        for name,total in (('sm5',1117),('genome5',1221)):
            batch = list(_records(root,name,decode))
            require(len(batch)==total,'unexpected inventory')
            print('SM5_RESOURCES',name,json.dumps(summary(batch),sort_keys=True))
            records.extend(batch)
        totals = summary(records)
        require(totals['sparse']==totals['count_only_rejected']==totals['u4_only']==8,
                'unexpected sparse bindings')
        print('SM5_RESOURCES total',json.dumps(totals,sort_keys=True))
        print('SM5_RESOURCES PASS rdef=0 shdr=0 packed_mismatch=0 mask_mismatch=0 '
              'approved_roots=0 emitted_psos=0 driver_calls=0')


if __name__=='__main__':
    if len(sys.argv)!=2:
        raise SystemExit('usage: sm5_resources.py PINNED_SAMPLE_DIR')
    trial(Path(sys.argv[1]))
