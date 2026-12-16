"""AC. Compare two equal-size plans against individual, independently identified WARP states."""
from hashlib import sha1
from pathlib import Path
import re
from struct import unpack_from

from compare import ids
from experiment import TARGETS
from f_select import require
from phase2 import checked, recording
from phase4 import compile_db
from phase6 import measure


def slots(n, r):
    return [i for i in range(n) if r == 0 or (i+1) & (1 << (r-1))]


def decode(n, refs):
    """Reconstruct native slot -> compiled key without using the candidate or SQLite order."""
    require(len(refs) == n.bit_length()+1, 'AC partition count')
    full, vals = refs[0]
    require(len(full) == n and len(vals) == n*2 and {v[0] for v in vals} == full, 'AC key count')
    result = [None]*n
    for key in full:
        code = sum(1 << bit for bit,(part,_) in enumerate(refs[1:]) if key in part)
        require(0 < code <= n and result[code-1] is None, 'AC non-unique code')
        result[code-1] = key
    for r, pair in enumerate(refs[1:], 1):
        want = {result[i] for i in slots(n, r)}
        require(pair == (want, {v for v in vals if v[0] in want}), 'AC inconsistent subset')
    return result


def capture(exe, route, inputs):
    order = slots(48, route)
    name = 'ac-ref'+str(route)
    db, raw = Path(name+'.sodb').resolve(), Path('ac-reference.raw')
    require(not db.exists() and not raw.exists(), 'AC stale reference')
    with recording(db):
        out = checked(exe, 'ac', route)
    require([int(x) for x in re.findall(r'AC WARP slot=(\d+) created=1', out)] == order, 'AC WARP')
    data = raw.read_bytes()
    raw.unlink()
    require(len(data) == len(order)*616, 'AC witness size')
    states = {}
    for j,i in enumerate(order):
        body = data[j*616:(j+1)*616]
        tags = b''.join(sha1(inputs[k][1]).digest() for k in (20,21+i%4))
        require(body[20:60] == tags and unpack_from('<I',body,128)[0] == int(bool(i & 4))
                and unpack_from('<I',body,564)[0] == (24,29,28)[i//16], 'AC wrong native state')
        states[i] = body
    require(len(set(states.values())) == len(order), 'AC duplicate witness')
    compile_db(name, len(order)+2, True)
    return states, measure(name, True)


def compare(exe, inputs, proposals, built, refs, associations):
    trials = [capture(exe, route, inputs) for route in range(7)]
    native = trials[0][0]
    for r,(states,_) in enumerate(trials):
        require(states == {i:native[i] for i in slots(48,r)}, 'AC subset descriptor')
    require(len({b[:20] for b in native.values()}) == 2, 'AC root diversity')
    for i,b in native.items():
        require(b[:20] == refs[6 if i & 8 else 0][0][20][:20], 'AC root witness')
    # AB captures, independently of the combinations above.
    for route, base in ((0,0), (6,8), (7,0), (8,16)):
        for j in range(4):
            slot = base + j + (4 if route != 7 and j < 2 else 0)
            require(native[slot] == refs[route][0][20+j], 'AC historical native state')
    for target in TARGETS:
        mapping = decode(48, [result[target] for _,result in trials])
        values = trials[0][1][target][1]
        for name in ('ab-wide','ac-dual'):
            items = proposals[name]
            keys, payload = built[name][target]
            links = associations(name,target,items)
            require(len(items) == len(keys) == len(links) == 52 and set(links.values()) == keys,
                    'AC incorrect budget or unlinked key')
            included = {i for i in native if native[i] in links}
            expected = set(range(32)) if name=='ac-dual' else set(range(8)) | set(range(32,40))
            require(included == expected, 'AC unexpected descriptor coverage')
            for i in included:
                require(links[native[i]] == mapping[i], 'AC wrong group association')
            matching = {mapping[i] for i in included}
            require(keys & set(mapping) == matching and payload & values == {v for v in values if v[0] in matching},
                    'AC key or payload discrepancy')
            print(f'AC MATRIX {target} {name} rows=52 graphics={len(included)}/48 '
                  f'rgb10={len(included & set(range(16)))}/16 srgb={len(included & set(range(16,32)))}/16 '
                  f'rgba8={len(included & set(range(32,48)))}/16 mapped={len(matching)} values={2*len(matching)}')
        # All three plans also include the same 20 embedded compute states.
        shared = set(mapping) & refs[0][1][target][0]
        require(len(shared) == 4, 'AC graphics intersection')
        common = refs[0][1][target][0] - shared
        require(built['ac-dual'][target][0] == common | set(mapping[:32]), 'AC combined key set')


def implicit(exe, refs):
    name = 'ac-implicit'
    path = Path(name+'.sodb').resolve()
    require(not path.exists() and not Path('ab-reference.raw').exists(), 'AC stale implicit output')
    with recording(path):
        out = checked(exe, 'ab', 9)
    require('AB IMPLICIT created=24 failed=0' in out and
            [int(i) for i in re.findall(r'AB IMPLICIT index=(\d+) hr=0x00000000 created=1',out)] == list(range(24))
            and not Path('ab-reference.raw').exists(), 'AC implicit creation')
    count = len(ids(name))
    print(f'AC IMPLICIT created=24 recorded_with_baseline={count} '
          f'shared_sodb_with_baseline={len(ids(name) & ids("ab-ref0"))}')
    require(ids(name) == ids('ab-ref0'), 'AC implicit SODB changed')
    compile_db(name, 26, True)
    data = measure(name, True)
    for target,(keys,values) in data.items():
        original, payload = refs[0][1][target]
        require(len(keys) == 24 and (keys,values) == (original,payload), 'AC implicit contents')
        print(f'AC IMPLICIT {target} keys={len(keys & original)}/24 values={len(values & payload)}/48')
    return data
