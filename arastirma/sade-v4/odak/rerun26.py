"""Reuse verified Phaseveil development controls and recapture V3 alongside new methods."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path

import numpy as np
import phaseveilscore as S

R, P, require = S.R, S.P, S.require
D = Path(__file__).resolve().parent
PRIOR = ('V3', 'aspen', 'plum', 'variance', 'bridge', 'relay', 'witness')
PINS = dict(manifest='9cb1f46bd0cde5eaf08467551513c92eed7864f1f3eeadba0fdcabb672c6412b',
            prepared='5306c3445f471cc3f07c7814fc8ea88169a1c2a98adabe3f8749537b452d41ba',
            record='3772b1f5bba677016db1c3478db1efeec131d30007630d6b45981a9ed7203952',
            score='b4a2f8bbc2b08e92f81fc7adf534f1de0c48e7097ee2ac823e27c545952004a3')
FILES = dict(manifest='methods', record='capture', score='score')


def sources():
    return {**S.sources(), 'rerun26.py': R.digest(__file__),
            **{'evidence/phaseveil25_'+v+'.json': PINS[k] for k, v in FILES.items()}}


def fixed():
    for key, label in FILES.items():
        R.verify(D/'evidence'/('phaseveil25_'+label+'.json'), PINS[key])
    return R.read(D/'evidence/phaseveil25_methods.json')


def archive(old):
    methods = fixed()
    require(R.verify_capture(old, PINS['prepared']) == PINS['record'], 'previous capture SHA')
    for key, pin in PINS.items():
        R.verify(old/(key+'.json'), pin)
    doc = R.read(old/'score.json')
    require(doc['sources'] == S.sources() and doc['names'] == list(PRIOR)
            and doc['methods'] == methods and doc['strength'] == 3., 'previous score provenance')
    require(doc['files'] == R.read(old/'record.json')['files'], 'previous trace identities')
    return doc


def save_manifest(paths, target, overrides=None):
    """Append to the frozen manifest, preserving its seven ordered source and SPIR-V pins."""
    old = fixed()
    paths = list(paths)
    require(set(overrides or {}) <= {k for k, _ in paths}, 'source override must name a new method')
    combined = [(m['name'], m['directory']) for m in old] + paths
    src = {m['name']: m['source'] for m in old}
    rows = R.manifest(combined, {**src, **(overrides or {})})
    require(rows[:len(old)] == old, 'original method pins')
    return R.write(target, rows)


def select(rows):
    require(rows[:len(PRIOR)] == fixed(), 'original prefix or hashes changed')
    R.names_only(m['name'] for m in rows)
    return [rows[0], *rows[len(PRIOR):]]


def stage(old, manifest, pin, out):
    previous = archive(old)
    live = select(R.checked_manifest(manifest, pin))
    for path in [R.ROOT, old, *(Path(m['directory']) for m in live)]:
        require(not out.is_relative_to(path.resolve()), 'use a separate output directory')
    out.mkdir(parents=True, exist_ok=False)
    ref = R.read(old/'prepared.json')
    cache = ref['generated']
    R.copy(manifest, out/'manifest.json', pin)
    R.copy(old/'surface', out/'surface', previous['host'])
    (out/'surface').chmod(0o700)
    for name in ('surface.cpp', *R.INCLUDES, *(k+'.spv' for k in R.NETS)):
        R.copy(old/name, out/name, cache[name])
    orchard, _, scene = R.archived()
    for row in live:
        folder = out/'methods'/row['name']
        folder.mkdir(parents=True)
        R.copy(row['source'], folder/'v.comp', row['source_sha256'])
        for name, h in orchard['binaries'].items():
            origin = Path(row['directory']) if name in R.PAIR else old/'methods/V3'
            R.copy(origin/name, folder/name, row['spv_sha256'].get(name, h))
    generated = R.staged(out, live, orchard, scene, pin)
    checks = R.invoke(out/'surface', '--self-check').splitlines()
    require(checks == ref['checks'], 'host self-check')
    data = dict(previous=PINS, sources=sources(), manifest_sha256=pin, methods=live,
                generated=generated, host=previous['host'], checks=checks, device=ref['device'])
    return R.write(out/'prepared.json', data)


def inspect(old, out, pin):
    previous = archive(old)
    live = select(R.checked_manifest(out/'manifest.json', pin))
    ref = R.read(old/'prepared.json')
    R.verify(out/'surface', previous['host'])
    orchard, _, scene = R.archived()
    generated = R.staged(out, live, orchard, scene, pin)
    cfg = R.read(out/'prepared.json')
    require(cfg == dict(previous=PINS, sources=sources(), manifest_sha256=pin, methods=live,
                        generated=generated, host=previous['host'], checks=ref['checks'],
                        device=ref['device']), 'prepared inputs')
    return cfg, previous


def lines(path):
    return [s for s in path.read_text().splitlines() if s.startswith(P.TAGS)]


def sentinel(old, out, net, names):
    """A real V3 is compulsory because the first host row controls all full-frame statistics."""
    trace = net+'.bin'
    for (a, original), (b, repeated) in zip(P.blocks(old/trace, PRIOR), P.blocks(out/trace, names), strict=True):
        require(a == b and np.array_equal(original[0], repeated[0]), 'V3 bytes '+net+'/'+a)
    def v3(d):
        return [s for s in lines(d/(net+'.txt')) if s.split()[3] == 'V3']
    require(v3(old) == v3(out), 'V3 measurement rows '+net)


def capture(old, out, cfg):
    env = {k: v for k, v in os.environ.items() if not k.startswith('NR_IL_') and k != 'SADE_HUE_TEST'}
    env.update(NR_RDX_DIRECT_READBACK='1', LP_NUM_THREADS='1')
    names = [m['name'] for m in cfg['methods']]
    paths = [out/'methods'/k for k in names]

    def execute(net):
        log = R.invoke(out/'surface', out/(net+'.spv'), *paths, out/(net+'.bin'), env=env)
        with (out/(net+'.txt')).open('x') as f:
            f.write(log)
        info = R.files(out, net, cfg)
        sentinel(old, out, net, names)
        print(net, 'V3 OK', info['trace'], flush=True)
        return info

    with ThreadPoolExecutor(max_workers=2) as pool:
        return dict(zip(R.NETS, pool.map(execute, R.NETS), strict=True))


def unchanged(prior, actual):
    """Only extra dictionary entries are possible, for example additional scores at old peak sites."""
    if isinstance(prior, dict):
        return (isinstance(actual, dict) and prior.keys() <= actual.keys()
                and all(unchanged(v, actual[k]) for k, v in prior.items()))
    return prior == actual


def analyse(old, out, cfg, previous, files):
    live = [m['name'] for m in cfg['methods']]
    names = [*PRIOR, *live[1:]]
    scene = R.read(P.RECORD)
    require(tuple(scene['order']) == P.CASES, 'case order')
    alignment = {k: S.alignment(k, scene['cases'][k]) for k in P.CASES}
    frames = len(R.NETS) * len(live) * scene['frames_per_method']
    doc = dict(purpose='development', names=names, live=live, strength=3., frames=frames,
               cached=list(PRIOR[1:]), previous=PINS, sources=sources(), host=cfg['host'],
               prepared_sha256=R.digest(out/'prepared.json'), manifest_sha256=cfg['manifest_sha256'],
               methods=R.read(out/'manifest.json'), files=files, cached_files=previous['files'],
               record_sha256=R.digest(out/'record.json'), records={})
    for net in R.NETS:
        require(files[net] == R.files(out, net, cfg), 'new capture changed')
        sentinel(old, out, net, live)
        host = {}
        for line in lines(out/(net+'.txt')):
            label, surface, event, name, *v = line.split()
            host.setdefault(surface+'/'+event, {})[name, label] = list(map(float, v))
        path = net+'.bin'
        for case, (a, ref), (b, batch) in zip(P.CASES, P.blocks(old/path, PRIOR),
                                                P.blocks(out/path, live), strict=True):
            require(case == a == b, 'case order')
            key = net+'/'+case
            prior = previous['records'][key]
            pixels = dict(zip(PRIOR, ref, strict=True))
            pixels.update(zip(live, batch, strict=True))
            xyz, groups = alignment[case]
            rec = S.analyse(xyz, pixels, groups)
            expected = {**prior['sha'], **files[net]['cases'][case]}
            require(rec['sha'] == expected and rec['patches'] > 0, 'trace SHA or patch')
            rows = {(k, label): row for k, v in prior['host_rows'].items() for label, row in v.items()}
            rows.update(host[case])
            S.check_rows(rows, rec, pixels)
            rec['host_rows'] = {k: {tag: rows[k, tag] for tag in ('AROW', 'AAGE', 'RROW')} for k in names}
            require(unchanged(prior, rec), 'cached outputs changed '+key)
            doc['records'][key] = rec
    return doc


def score(old, out, pin, replay):
    cfg, previous = inspect(old, out, pin)
    record = R.read(out/'record.json')
    files = record['files']
    require(list(files) == list(R.NETS) and record == dict(**cfg, files=files,
            prepared_sha256=R.digest(out/'prepared.json')), 'capture record')
    doc = analyse(old, out, cfg, previous, files)
    require((cfg, previous) == inspect(old, out, pin) and record == R.read(out/'record.json'),
            'input change during scoring')
    for net in R.NETS:
        require(R.files(out, net, cfg) == files[net], 'trace change during scoring')
    path = out/'score.json'
    raw = (json.dumps(doc, allow_nan=False, separators=(',', ':'))+'\n').encode()
    if replay:
        require(raw == path.read_bytes(), 'score replay mismatch')
    else:
        with path.open('xb') as fp:
            fp.write(raw)
    return sha256(raw).hexdigest()


def run(old, manifest, pin, out):
    before = sources()
    prepared = stage(old, manifest, pin, out)
    cfg, _ = inspect(old, out, pin)
    print('prepared', prepared, flush=True)
    files = capture(old, out, cfg)
    R.verify(manifest, pin)
    require(before == sources() and cfg == inspect(old, out, pin)[0], 'capture inputs changed')
    R.verify(out/'prepared.json', prepared)
    record = R.write(out/'record.json', dict(**cfg, files=files, prepared_sha256=prepared))
    print('record', record, flush=True)
    return score(old, out, pin, False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='cmd', required=True)
    m = sub.add_parser('manifest')
    m.add_argument('out', type=Path)
    m.add_argument('methods', nargs='*', metavar='NAME=DIR')
    m.add_argument('--source', action='append', default=[], metavar='NAME=FILE')
    for cmd in ('run', 'verify'):
        a = sub.add_parser(cmd)
        a.add_argument('archive', type=Path)
        a.add_argument('manifest', type=Path)
        a.add_argument('pin')
        a.add_argument('out', type=Path)
    a = p.parse_args()
    if a.cmd == 'manifest':
        print(save_manifest(R.pairs(a.methods), a.out, dict(R.pairs(a.source))))
        return
    old, out = a.archive.resolve(), a.out.resolve()
    R.verify(a.manifest, a.pin)
    if a.cmd == 'run':
        print('score', run(old, a.manifest, a.pin, out))
    else:
        print('score', score(old, out, a.pin, True))


if __name__ == '__main__':
    main()
