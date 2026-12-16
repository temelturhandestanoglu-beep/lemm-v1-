"""Offline negative evidence for the four cooked_lab archives only.

'p' layout is an empirical hypothesis checked against PSV0 for each SM6
non-library shader. No inference of register spaces from counts. Read only
the resource prefix of PSV0, not the dependency/signature data following it.
No root generation, shader execution, driver access or cache output.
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

# Microsoft DirectXShaderCompiler, DxilPipelineStateValidation.h
# PSVRuntimeInfo3, PSVResourceBindInfo1, PSVResourceType and PSVResourceKind.
# Deliberately restricted to the pairs in the pinned inputs.
TYPED = (2,4,5,7,9,10)
KINDS = {1:(14,), 2:(13,), 3:TYPED, 4:(11,), 5:(12,), 6:TYPED, 7:(11,), 8:(12,)}
REGISTER = ' sbtttuuu'
STAGES = {0:'vs',1:'ms',3:'ps',4:'gs',5:'cs'}


@dataclass(frozen=True, order=True)
class Binding:
    resource: int
    space: int
    low: int
    high: int
    kind: int
    flags: int

    @property
    def reg(self):
        return REGISTER[self.resource]


@dataclass(frozen=True)
class Record:
    stage: int
    packed: bytes
    bindings: tuple | None
    program_hash: bytes
    embedded_root: bool


@dataclass(frozen=True)
class Range:
    """One externally established descriptor interval. Bounds are inclusive."""
    visibility: str
    reg: str
    space: int
    low: int
    high: int


def _prefix(data,stage):
    require(stage in STAGES and len(data)>=60 and unpack_from('<I',data)[0]==52 and
            data[28]==cooked.KINDS[stage], 'psv-runtime')
    count, = unpack_from('<I',data,56)
    if not count:
        return ()
    require(count<=256 and len(data)>=64+24*count and unpack_from('<I',data,60)[0]==24,
            'psv-table')
    rows = []
    for i in range(count):
        b = Binding(*unpack_from('<6I',data,64+24*i))
        require(b.kind in KINDS.get(b.resource,()) and
                (not b.flags or (b.resource==6 and b.flags==1)) and
                b.low<=b.high<0xffffffff, 'unsupported-binding')
        require(all((b.reg,b.space)!=(c.reg,c.space) or b.low>c.high or b.high<c.low
                    for c in rows), 'overlapping-bindings')
        rows.append(b)
    return tuple(rows)


def high_water(bindings):
    """The four space0 upper bounds plus one. Holes need not be populated."""
    limits = dict.fromkeys('stbu',0)
    for b in bindings:
        if b.space==0:
            limits[b.reg] = max(limits[b.reg],b.high+1)
    return tuple(limits.values())


def inspect(raw,stage):
    require(type(raw) is bytes and 64<=len(raw)<=MAX_RAW and type(stage) is int, 'envelope')
    code,model,root = cooked._program(raw,stage)
    _,at = cooked._extent(raw,stage)  # already bounds-checked, duplicate tags rejected
    packed = None
    while at<len(raw)-4:
        key,size = unpack_from('<BI',raw,at)
        at += 5
        if key==ord('p'):
            packed = raw[at:at+size]
        at += size
    require(packed is not None and len(packed)==5,'packed-counts')
    psv = chunks(code).get(b'PSV0')
    rows = None
    if psv is not None:
        require(model==0x66,'unsupported-psv-model')
        rows = _prefix(psv,stage)
        require(high_water(rows)==tuple(packed[1:]),'space0-disagreement')
    return Record(stage,packed,rows,sha256(code).digest(),root)


def uncovered(record,candidate):
    """Return missing bindings or None if PSV evidence is unavailable.

    Supply complete effective ranges, including static samplers, root constants
    and descriptors, after visibility/deny rules. Never split arrays. An empty
    result cannot approve a root: flags, heap indexing, descriptor forms,
    constants, sampler state, order and actual engine identity are not checked.
    """
    if record.bindings is None:
        return None
    require(type(candidate) is tuple and len(candidate)<=1024, 'candidate-size')
    for r in candidate:
        require(type(r) is Range and r.visibility in ('all','vs','ps','gs','ms') and
                r.reg in ('s','t','b','u') and all(type(v) is int and 0<=v<=0xffffffff
                for v in (r.space,r.low,r.high)) and r.low<=r.high, 'invalid-range')
    return tuple(b for b in record.bindings if not any(
        r.visibility in ('all',STAGES[record.stage]) and (r.reg,r.space)==(b.reg,b.space)
        and r.low<=b.low and b.high<=r.high for r in candidate))


def _records(root,name,decode):
    data,meta = (cooked_lab.verified(root,cooked_lab.SAMPLES,name+'/'+f)
                 for f in ('archive.bin','meta.json'))
    ids,layout = rb.index(data,meta)
    selected = rb.select(data,ids,layout,ids,decode)
    require(len(selected)==len(ids) and sum(r for _,_,r,_ in selected.values())<=cooked.MAX_TOTAL,
            'inventory')
    for start,size,n,stage in selected.values():
        raw = data[start:start+size]
        if size<n:
            raw = decode(raw,n)
        require(len(raw)==n,'decoder-length')
        yield inspect(raw,stage)


def summary(records):
    totals = Counter()
    groups = defaultdict(list)
    programs, rejected = set(), set()
    registers = defaultdict(set)
    for row in records:
        totals['packed'] += 1
        totals['embedded_roots'] += row.embedded_root
        if row.bindings is None:
            totals['no_psv'] += 1
            totals['vs_ps_no_psv'] += row.stage in (0,3)
            continue
        totals['psv_space0_match'] += 1
        if row.stage not in (0,3):
            continue
        totals['vs_ps_psv'] += 1
        programs.add(row.program_hash)
        groups[row.stage,row.packed].append(tuple(sorted(row.bindings)))
        registers[row.stage,row.packed].add(tuple(sorted(
            (b.reg,b.space,b.low,b.high) for b in row.bindings)))
        # Negative control only. Even preserving every observed space0 range
        # with unrestricted visibility leaves these shaders under-covered.
        zero = tuple(Range('all',b.reg,0,b.low,b.high) for b in row.bindings if not b.space)
        missing = uncovered(row,zero)
        if missing:
            rejected.add(row.program_hash)
            totals['space0_only_rejected'] += 1
            totals[STAGES[row.stage]+'_rejected'] += 1
            for b in missing:
                totals[f'{b.reg}_space{b.space}_ranges'] += 1
    totals['distinct_vs_ps_programs'] = len(programs)
    totals['distinct_vs_ps_rejected'] = len(rejected)
    totals['groups_multiple_register_layouts'] = sum(len(v)>1 for v in registers.values())
    totals['vs_ps_stage_packed_groups'] = len(groups)
    totals['groups_multiple_psv_layouts'] = sum(len(set(v))>1 for v in groups.values())
    return dict(totals)


def trial(root):
    with TemporaryDirectory() as work:
        decode = cooked_lab.decoder(root,Path(work))
        all_records = []
        for name in ('plunder','sm5','genome','genome5'):
            records = list(_records(root,name,decode))
            print('UE_RESOURCES',name,json.dumps(summary(records),sort_keys=True))
            all_records.extend(records)
        totals = summary(all_records)
        require((totals['packed'],totals['psv_space0_match'],totals['vs_ps_psv'],
                 totals['vs_rejected'],totals['ps_rejected'],totals['embedded_roots'])
                == (8741,5069,3303,131,78,0),'unexpected inventory')
        print('UE_RESOURCES total',json.dumps(totals,sort_keys=True))
        print('UE_RESOURCES PASS approved_roots=0 emitted_psos=0 driver_calls=0')


if __name__=='__main__':
    if len(sys.argv)!=2:
        raise SystemExit('usage: ue_resources.py PINNED_SAMPLE_DIR')
    trial(Path(sys.argv[1]))
