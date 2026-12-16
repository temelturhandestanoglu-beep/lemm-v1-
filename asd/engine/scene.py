"""Link *synthetic* v28 scheduling metadata to our fixed WARP catalog.

This only transfers the order of lab recipe IDs. It is not a UE state translator.
It does not load game data or rely on a route to decide the order.
"""
from hashlib import sha256
from pathlib import Path
from statistics import median
from struct import pack
import subprocess
import sys
from time import perf_counter_ns

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import ue_index
import ue_fixture

HISTORY = (0, 5, 10, 3, 8, 1, 6, 11, 4, 9, 2, 7)
# Each observation demands four graphics and two compute states. Only history
# is used for ranking. A novel path can make every selected job unnecessary.
ROUTES = {'same':(0,5,10,3,8,1), 'mixed':(6,0,11,1,4,8), 'changed':(6,11,4,9,2,7)}
MODES = ('direct','early','normal','all1','all4')
HEADER = pack('<QIIB16s',0x5049504543414348,28,55,53,b'Lab-only-capture')
PINS = {
    'root':('D3D12_ROOT_PARAMETER p{};', 'vs = compile(',
            '3d033eac9ac6787c8bf46bd63087bac6b0a43056ef6e0041fab522da9087fff7'),
    'signature':('vs = compile(', 'D3D12_DESCRIPTOR_HEAP_DESC desc{};',
                 '734a983dd496f3ddffa78ce311247d926bc672eebddb09af187b5d79416123e7'),
    'catalog':('struct Recipe {','struct Stats {',
               'e4645651a16fed071fb39325bb75659e3944ca2c716ed5b22d90ab306e1c0a58'),
}


def body(i):
    token = sha256(bytes([i])).digest()[:20]
    return (ue_fixture.body(b'v'*20, token, int(i>=4)) if i<8 else pack('<I',0)+token)


def capture(fault):
    bodies = bytearray()
    entries = []
    for i in range(12):
        first = 1+20*HISTORY.index(i) if fault != 'unknown' else -1
        descriptor = body(i)
        if fault == 'onebody' and i==0:
            descriptor = descriptor[:-1]+b'\x01'
        key = 4000+i
        meta = pack('<IQQ16sqqQqIi', key, 49+len(bodies), len(descriptor), HEADER[17:33],
                    first, 5000, 1, 120-i, key, 2 if i<8 else 1)
        entries.append(meta+descriptor[4:44 if i<8 else 24]+pack('<QHq',7,0,1))
        bodies.extend(descriptor)
    header = bytearray(HEADER)
    if fault in ('version','guid','platform'):
        header[{'version':12,'guid':17,'platform':16}[fault]] ^= 1
    raw = (bytes(header)+pack('<QQ',49+len(bodies),0)+bodies+
           pack('<QBIi',0x544F435354415232,0,0,len(entries))+
           b''.join(reversed(entries))+pack('<Q',0x454F462D4D41524B))
    return raw[:-1] if fault == 'index' else raw


def order(fault=None):
    text = (HERE/'pipeline_warp.cpp').read_text(encoding='utf-8')
    for k, (left, right, pin) in PINS.items():
        start = text.find(left)
        end = text.find(right, start)
        if start<0 or end<=start:
            return []
        source = text[start:end].encode()+ (b'x' if k==fault else b'')
        if sha256(source).hexdigest() != pin:
            return []
    # Independent of the untrusted captured records, fixed by our lab catalog.
    eligible = {4000+i:sha256(body(i)).digest() for i in range(12)}
    data = capture(fault)
    if not data.startswith(HEADER):
        return []
    try:
        return [key-4000 for key in ue_index.rank(data,eligible,12)]
    except ValueError:
        return []


def code(ids):
    return ''.join(format(i,'x') for i in ids) or '-'


def arguments(route, mode, side):
    limit = 0 if mode=='direct' or not side else 6 if mode in ('early','normal') else 12
    return [mode,str(side),code(order()[:limit]) if limit else '-',code(ROUTES[route])]


def sample(route, mode, side, *, schedule=None):
    start = perf_counter_ns()
    if schedule is None:
        args = arguments(route, mode, side)
    else:
        ids = schedule()
        mode = 'early' if ids else 'direct'
        args = [mode, str(side), code(ids), code(ROUTES[route])]
    plan_ns = perf_counter_ns()-start
    result = subprocess.run([str(HERE/'scene_warp.exe'), *args],text=True,capture_output=True,timeout=40)
    if result.returncode or not result.stdout.startswith('SCENE '):
        raise RuntimeError((args, result.returncode, result.stdout[-300:],result.stderr[-200:]))
    row = {k:int(v) for k,v in (w.split('=') for w in result.stdout.split()[1:])}
    limit = 0 if args[2]=='-' else len(args[2])
    planned = sum(1<<int(i,16) for i in args[2] if i!='-')
    if not (row['seen']==sum(1<<i for i in ROUTES[route]) and
            row['issued']>=0 and not row['issued'] & ~planned and
            row['issued'].bit_count()==row['created'] and
            (row['issued'] & row['seen']).bit_count()==row['hits']+row['race']):
        raise ValueError('unexpected preparation or demand mask')
    if not (row['pixels']==128 and row['values']==2 and row['hits']+row['direct']==6 and
            0<=row['hits']+row['race']<=row['created']<=row['limit']==limit and
            row['peak']<=row['workers']<=(4 if mode=='all4' else 1) and
            row['first_total_ns']<=row['record_ns']<=row['submit_ns'] and
            row['first_ns']<=row['worst_ns']<=row['demand_ns']):
        raise ValueError(row)
    row.update(plan_ns=plan_ns, extra=row['created']-row['hits'], total_ns=plan_ns+row['submit_ns'])
    if schedule is None and mode in ('early','normal') and row['hits']>{'same':6,'mixed':3,'changed':0}[route]:
        raise ValueError('impossible route coverage')
    return row


def run():
    if order() != list(HISTORY):
        raise ValueError('fixture changed')
    checksums = {}
    count = 0
    for route, side in [('same',1024),('mixed',1024),('changed',1024),('same',256),('same',0)]:
        # Balanced positions with a deterministic sequence. The empty window
        # control bypasses scheduling so it needs only two arms.
        arms = MODES if side else ('direct','early')
        data = {mode:[] for mode in arms}
        for r in range(len(arms)):
            for mode in arms[r:]+arms[:r]:
                z = sample(route,mode,side)
                if z['mip'] != checksums.setdefault(side,z['mip']):
                    raise ValueError('load differs')
                data[mode].append(z)
                count+=1
                print(f'RAW {route} {side} {mode} {r} '+' '.join(f'{k}={v}' for k,v in z.items()))
        for mode, rows in data.items():
            def mid(key):
                return median(row[key] for row in rows)
            def totals(key):
                return sum(row[key] for row in rows)
            wins = sum(a['total_ns']<b['total_ns'] for a,b in zip(rows,data['direct']))
            print(f'SCENE {route} side={side} mode={mode} n={len(rows)} '
                  f'hits={totals("hits")} extra={totals("extra")} races={totals("race")} '
                  f'peak={max(z["peak"] for z in rows)} wins={wins} '
                  f'wcycles={mid("worker_cycles")} pcycles={mid("process_cycles")} '+
                  ' '.join(f'{k}_us={mid(k+"_ns")/1000:.1f}' for k in (
                      'plan','load','entry','first','first_total','demand','worst','record','submit','total','cleanup')))
    print(f'SCENE PASS processes={count} pixels={count*128} values={count*2} game=0 adapter=WARP')


if __name__=='__main__':
    run()
