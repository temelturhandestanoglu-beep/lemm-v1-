"""Offline Linux x64 experiment. No product code, network, graphics API or game launch.

The native decoder can see ONLY four immutable public inputs. Source hashes,
sizes and fixture revisions are fixed. Never use it on user-supplied bytes.
For reproduction see MOTOR-ARSIV.md. No fixture, codec or shader is distributed.
"""
import ctypes as C
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
sys.path.insert(0,str(Path(__file__).resolve().parent))

import cache_audit
import cooked
import ue_index
from ue_inputs import require

SOURCE = {
    'decoder/bitknit.cpp': (10271, 'e1cba568f048bda14f997b5e748a7a28ab46a46bb7e8a089d8283ac690c1caf0'),
    'decoder/kraken.cpp': (127485, '447dd8babe3ab5931da7f0713931142d60bc522b688eae8c0501f9359e7dde76'),
    'decoder/lzna.cpp': (18039, 'e75830b4e18deb6cc8bc441d7b4ec9eed6fae41f952872ba3b1dd393f326d16d'),
    'decoder/ooz.h': (262, 'f2dc3bc49481d3c0cfeaacf82ae14db4fafefe76a05e3baf09a6923a6334ce6b'),
    'decoder/ooz_private.h': (796, '71ed77124f11fa1f9e3b6b87f7d7f9477e87963d84d7538137c50c64dea1a3dd'),
}
SAMPLES = {
    'plunder/archive.bin': (26905024, 'fc30b9c5d99f7b6640c39d33fe5685742a5c79b2f5c00531693989cf76736258'),
    'plunder/meta.json': (20177, 'e86e159e9768e19f5492cc432b248e15007be23f1fcc327abee4f26bd0c29e7f'),
    'sm5/archive.bin': (5083522, 'b35854588b09d110602866491b9e7dd96975327cbc2387a1cee80ed14da673ac'),
    'sm5/meta.json': (20085, 'dc4b081545eaf16e6782300b158f318716a4b97872001f090329ac436d4b025a'),
    'genome/archive.bin': (31091566, '9e9b903c35e133d0d472d53a702e3c63494c460a8cadf0a465b8e32d458824ff'),
    'genome/meta.json': (19129, 'ab79ce830346ac968bb37bd7d0fe51f616a0193b6ffd7f7df6164b93708fa7c4'),
    'genome5/archive.bin': (5054978, 'effe7e52aae790f02185317ee12abe35a3ecc390092b6cc3dd20e7f3edd8ea88'),
    'genome5/meta.json': (19129, 'fdb5e2fd8fabc4c22a7eb897caa798b230b2cb774cf6885003171ba5a08b137f'),
}


def verified(root, pins, key):
    n, expected = pins[key]
    with (root/key).open('rb') as f:
        data = f.read(n+1)
    require(len(data) == n and sha256(data).hexdigest() == expected, 'sample mismatch '+key)
    return data


def decoder(root, work):
    for path in SOURCE:
        (work/Path(path).name).write_bytes(verified(root,SOURCE,path))
    out = work/'trial.so'
    subprocess.run(['g++','-std=c++17','-O2','-fPIC','-fno-strict-aliasing','-msse4.2',
                    '-shared','bitknit.cpp','kraken.cpp','lzna.cpp','-o',out],
                   cwd=work,check=True,timeout=90)
    native = C.CDLL(str(out)).Kraken_Decompress
    native.argtypes = [C.c_char_p,C.c_size_t,C.c_void_p,C.c_size_t]
    native.restype = C.c_int

    def decode(blob, size):
        buf = C.create_string_buffer(size+128)
        require(native(blob+bytes(128),len(blob),buf,size) == size, 'native decode')
        return buf.raw[:size]
    return decode


def trial(root, work):
    samples = {k:verified(root,SAMPLES,k) for k in SAMPLES}
    decode = decoder(root,work)
    inventories = {}
    for name,n,m in [('plunder',2709,126),('sm5',1478,125),('genome',3057,126),('genome5',1497,126)]:
        data = samples[name+'/archive.bin']
        stats, inv = cooked.inspect(data,samples[name+'/meta.json'],decode)
        model = 'sm5' if name.endswith('5') else 'sm6'
        require(stats[model] == n == len(inv) and stats['maps'] == m, 'unexpected inventory')
        inventories[name] = inv
        print('COOKED',name,json.dumps(stats,sort_keys=True))
    for a,b in [('sm5','genome5'), ('plunder','genome')]:
        first,second = inventories[a],inventories[b]
        common = first.keys() & second.keys()
        same = sum(first[k] == second[k] for k in common)
        for left,right in [(a,b),(b,a)]:
            try:
                cooked.inspect(samples[left+'/archive.bin'],samples[right+'/meta.json'],decode)
            except ValueError as e:
                require(str(e) in ('asset-count','wrong-asset-map'), 'unexpected rejection')
            else:
                raise ValueError('foreign metadata accepted')
        print(f'COOKED {a}/{b} shared_ids={len(common)} same_program_and_stage={same} foreign_maps_rejected=2')
    rows_total = matched = 0
    for key in ('com','weird','rogue'):
        with (root/(key+'.bin')).open('rb') as f:
            blob = cache_audit.verified(key, f.read(cache_audit.PINS[key][0]+1))
        rows = []
        ue_index._parse(blob,audit=rows)
        rows_total += len(rows)
        for name in (('sm5','genome5') if key == 'com' else ('plunder','genome')):
            inv = inventories[name]
            ids = {k for _,_,keys in rows for k in keys}
            hits = sum(bool(keys) and keys <= inv.keys() for _,_,keys in rows)
            matched += hits
            print(f'COOKED {key}/{name} refs={len(ids & inv.keys())}/{len(ids)} '
                  f'all_refs={hits}/{len(rows)} cross_build=1')
    require(rows_total == 5863 and matched == 48, 'cross-build control')
    print(f'COOKED PASS archives=4 foreign_rows={rows_total} cross_matches={matched} '
          'game_psos_emitted=0 driver_calls=0')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Expected one directory of pinned fixtures and decoder sources')
    with TemporaryDirectory() as tmp:
        trial(Path(sys.argv[1]).resolve(),Path(tmp))
