"""34–35. End-to-end checks on an ephemeral Windows sample job after phase25.py.

Use only the two AE fixtures, the job's own writer, and its pinned SDK tools.
There is no game installation, driver registration, capture, or network request.
No binary from this step is retained.
"""
from contextlib import chdir
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import install_prepare as prep
import install_test
import phase28 as ae
from experiment import TARGETS, lab, plugin, soc
from phase2 import checked
from phase11 import BASE, check_desc, field
from v_consumer import scope
from v_source import need
from w_baseline import witness

ROOT = Path.cwd()
PLUGINS = {v: plugin(v) for v, _, _ in TARGETS.values()}
# Source SODB bytes from 49750227851. PSDB file hashes are not stable, compare
# semantic fingerprints against the separate AD builder and WARP-checked AE.
PINS = {
    'ae-full': ('62', '7c03e1459dbde5aeb9bbf6e14d7e8fe6098198f745045b969849715c264ff57e'),
    'ae-strip': ('stripped', '0b5e002214b0827d57c2c7b3e10bdf38d1f0fe9d6b474015b4a16712d60a5946'),
}


def reject(fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except ValueError:
        return
    raise ValueError('34 unexpected acceptance')


def trial(home, build, other):
    # Only copy the 30 source files. No result, executable or database goes in.
    source, stage = home/'source', home/'stage'
    for name in sorted(prep.EXPECTED):
        (source/name).write_bytes((ROOT/build/name).read_bytes())
    prior = {p: p.read_bytes() for p in stage.iterdir()}
    need(prep.prepare(home, build) == 'would-stage', '34 dry run')
    reject(prep.prepare, home, other, stage=True)
    if prior:
        reject(prep.consume, home, other)
    path = source/'0.bin'
    saved = path.read_bytes()
    for blob in ((ROOT/other/path.name).read_bytes(), (source/'1.bin').read_bytes(),
                 saved[:-1]+bytes([saved[-1]^1])):
        path.write_bytes(blob)
        reject(prep.prepare, home, build, stage=True)
    path.write_bytes(saved)
    need({p: p.read_bytes() for p in stage.iterdir()} == prior, '34 mutation on failure')
    need(prep.prepare(home, build, stage=True) == 'staged', '34 publish')
    result = prep.consume(home, build)
    need(prep.prepare(home, build, stage=True) == 'already-staged', '34 reuse')
    need(result == (ROOT/build/'result.batch').read_bytes(), '34 different AE batch')
    need(len(list(stage.iterdir())) == len(prior)+1 and
         all(p.read_bytes() == b for p,b in prior.items()), '34 replaced previous stage')
    print(f'INSTALL34 {build} records=24 dry_writes=0 rejects=4/4 reuse=1 batch={ae.stamp(result)}')
    return result


def compile_trial(work, build, batch):
    tag, pinned = PINS[build]
    work.mkdir()
    with chdir(work):
        Path('verified.batch').write_bytes(batch)
        out = checked(lab, 'u-import', 'verified.batch', 'local.sodb')
        need(out.count('roundtrip=ok') == 24 and 'D IMPORT count=24' in out and
             out.count('gc tag=C ') == 20 and out.count('gc tag=G ') == 4, '35 import')
        checked(soc, 'checkpoint-db', 'local.sodb')
        data = Path('local.sodb').read_bytes()
        need(ae.stamp(data) == pinned and data == (ROOT/f'ae-{tag}.sodb').read_bytes(),
             '35 source fingerprint')
        need(scope(data, 4, 20) == 24, '35 SDK identity and stages')
        print(f'INSTALL35 {build} compute=20 graphics=4 bytes={len(data)} sodb={pinned}')
        for target, (version, family, abi) in TARGETS.items():
            source, output = Path(target+'.sodb'), Path(target+'.psdb')
            source.write_bytes(data)
            log = checked(soc, 'compile', '--plugin', PLUGINS[version], '--adapter-family',
                          family, '--abi', abi, source, output)
            need('Create PSO: 24 (0 failed)' in log, '35 compiler count')
            check_desc(log, BASE)
            need(tuple(field(log, k) for k in ('Compiler Version', 'Adapter Family', 'ABI Version'))
                 == (version, family, abi), '35 compiler target')
            seen = witness(output, target, 24)
            for ref in ('ae', 'ad'):
                need(seen == witness(ROOT/f'{ref}-{tag}-{target}.psdb', target, 24),
                     '35 compiled reference mismatch')
            wrong = 'stripped' if tag == '62' else '62'
            opposite = witness(ROOT/f'ad-{wrong}-{target}.psdb', target, 24)
            need(all(seen[k] != opposite[k] for k in ('groups', 'payload')), '35 cross-build')
            print(f'INSTALL35 {build} {target} groups=24/24 values=48/48 wrong_build=blocked '
                  f'groups_sha256={seen["groups"]} payload_sha256={seen["payload"]}')


def main():
    need(os.name == 'nt' and os.environ.get('GITHUB_ACTIONS') == 'true' and
         os.environ.get('GITHUB_REF') == 'refs/heads/arastirma/asd' and
         ROOT == Path(os.environ['RUNNER_TEMP'])/'asd', 'research job only')
    tests = unittest.defaultTestLoader.loadTestsFromModule(install_test)
    need(unittest.TextTestRunner(verbosity=2).run(tests).wasSuccessful(), '34 unit tests')
    pins = json.loads(Path(__file__).with_name('w_lock.json').read_text(encoding='utf-8'))
    need(ae.stamp(soc.read_bytes()) == pins['soc'], '35 SDK binary')
    for version in PLUGINS:
        need(ae.stamp(PLUGINS[version].read_bytes()) == pins['plugins'][version], '35 plugin')
    with TemporaryDirectory(dir=ROOT) as tmp:
        home = Path(tmp)
        (home/'source').mkdir()
        (home/'stage').mkdir()
        for build, other in (('ae-full', 'ae-strip'), ('ae-strip', 'ae-full')):
            data = trial(home, build, other)
            compile_trial(home/build, build, data)
    need(not home.exists(), '35 cleanup')
    print('INSTALL PASS builds=2 targets_per_build=3 cleanup=1 game=0 registration=0 hardware=0')


if __name__ == '__main__':
    main()
