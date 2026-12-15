"""SDK 621 observations. Report only counts; do not export shader or driver bytes."""
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import sqlite3


def rows(name, query):
    uri = Path(name).resolve().as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as con:
        return con.execute(query).fetchall()


def fingerprints(mode):
    data = rows(mode+'.sodb', 'SELECT Bytecode FROM shader_bytecode')
    return {sha256(blob).digest() for blob, in data}


def ids(mode):
    return {key for key, in rows(mode+'.sodb', 'SELECT Key FROM pipeline_states')}


def keys(mode, target):
    return {k for k, in rows(f'{mode}-{target}.psdb', 'SELECT key FROM keys')}


def check_all(targets):
    api = ['compute', 'graphics']
    failures = []
    for label, fn in [('SODB-PSO', ids), ('SODB-shader', fingerprints)]:
        ref = fn(api[0]) | fn(api[1])
        extra = fn('empty')
        origin = fn('capture')
        for mode in ['gc', 'capture', 'capture-gc']:
            raw = fn(mode)
            observed = raw - extra
            print('MATCH', label, mode, 'api', len(ref), 'total', len(raw), 'empty', len(extra),
                  'empty_overlap', len(raw & extra), 'remaining', len(observed),
                  'intersection', len(observed & ref), 'same_as_capture', raw == origin)
            if (mode == 'gc' and raw != ref) or (mode == 'capture-gc' and raw != origin):
                failures.append((mode, label, 'different from reference'))
            if label == 'SODB-shader' and (len(ref) != 90 or observed != ref):
                failures.append((mode, 'shader content'))
            if mode.startswith('capture') and not extra <= raw:
                failures.append((mode, label, 'missing WARP baseline'))
    for target in targets:
        ref = keys(api[0], target) | keys(api[1], target)
        origin = keys('capture', target)
        for mode in ['gc', 'capture', 'capture-gc', 'normalized']:
            raw = keys(mode, target)
            print('MATCH PSDB', target, mode, 'api', len(ref), 'total', len(raw),
                  'intersection', len(raw & ref), 'same_as_capture', raw == origin)
            if mode == 'gc' and (len(ref) != 70 or raw != ref):
                failures.append((mode, target, 'PSDB keys'))
            if mode in ['capture-gc', 'normalized'] and raw != origin:
                failures.append((mode, target, 'PSDB capture keys'))
        extra = keys('empty', target)
        print('CONTROL', target, 'empty', len(extra), 'overlap', len(extra & origin),
              'capture_minus_empty_equals_api', (origin - extra) == ref)
        if not extra <= origin or origin - extra != ref:
            failures.append((target, 'capture minus baseline'))
    return failures
