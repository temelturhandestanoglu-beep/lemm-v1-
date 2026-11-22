"""Independent readback/event checks for byte-exact extracted native hook callbacks."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import struct

EXPECTED = {
    'native-binding': {'binding-positive': .375},
    'native-unknown': {'seed': .125, 'unknown-veto': .125, 'unknown-recovered': .375},
    'native-predicate': {'seed': .125, 'predicate-veto': .125, 'predicate-recovered': .375},
    'native-pass': {'seed': .125, 'pass-veto': .125, 'pass-recovered': .375},
    'native-suspend': {'seed': .125, 'suspend-resumed': .375},
    'native-reset-failure': {'reset-recovered': .375},
}
REQUIRED = {
    'native-binding': ('observed-create-known', 'observed-reset-known', 'observed-create1-known',
                       'disabled-reset-removed', 'nr-queue-rediscovered'),
    'native-unknown': ('unknown-first-touch-veto',),
    'native-predicate': ('predicate-veto-observed',),
    'native-pass': ('pass-veto-observed',),
    'native-suspend': ('pass-veto-observed', 'suspend-veto-observed', 'resume-eligible-observed',
                      'gap-native-command-suppressed'),
    'native-reset-failure': ('simulated-reset-failure', 'failed-reset-preserved'),
}


def require(value, message):
    if not value:
        raise ValueError(message)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=Path.cwd())
    args = p.parse_args()
    root = args.root.resolve()
    manifest = json.loads((root / 'native-hooks-input-manifest.json').read_text())
    source = json.loads((root / 'manifest.json').read_text())
    require(manifest['source_matches_revision'] is True and manifest['revision'] == source['revision']
            and all(i['matches_revision'] for i in manifest['inputs']), 'hook extraction does not match source revision')
    require(len(manifest['extractions']) == 23 and len({e['name'] for e in manifest['extractions']}) == 23,
            'wrong extraction inventory')
    results = json.loads((root / 'hooks-results.json').read_text(encoding='utf-8-sig'))
    require(len(results) == len(EXPECTED) and {r['case'] for r in results} == set(EXPECTED)
            and all(r['passed'] is True and r['exit'] == 0 for r in results), 'incomplete or failed hook matrix')
    cases = []
    for case, wanted in EXPECTED.items():
        log = (root / (case + '.out')).read_text(encoding='utf-8-sig')
        require(re.search(r'^BEGIN ' + case + r' proof=extracted-callbacks-native-WARP-Detours$', log, re.M)
                and re.search(r'^PASS ' + case + '$', log, re.M)
                and re.search(r'^debug-errors=0$', log, re.M), 'hook process markers differ')
        events = re.findall(r'^EVENT (\d+) ([\w-]+) object=([0-9a-f]+) a=(\d+) b=(\d+)$', log, re.M)
        end = re.search(r'^END ' + case + r' events=(\d+)$', log, re.M)
        require(end and int(end[1]) == len(events) and [int(e[0]) for e in events] == list(range(len(events))),
                'hook events missing or reordered')
        names = [e[1] for e in events]
        require(all(name in names for name in REQUIRED[case]), 'required callback outcome absent')
        bindings = [e for e in events if e[1] == 'guides-only-bound']
        require(len(bindings) == 1 and bindings[0][3:] == ('0', '1'), 'guides-only binding did not run with NR off')
        require('raw-create' in names and 'raw-game-barrier' in names and 'raw-execute' in names,
                'native API continuation absent')
        readbacks = re.findall(r'^READBACK ([\w-]+) width=(\d+) height=(\d+) pitch=(\d+) bytes=(\d+) base=([\d.]+)$', log, re.M)
        require(len(readbacks) == len(wanted) and {r[0] for r in readbacks} == set(wanted), 'readback coverage differs')
        records = []
        for name, w, h, pitch, size, base in readbacks:
            w, h, pitch, size, base = int(w), int(h), int(pitch), int(size), float(base)
            require((w, h) == (17, 9) and base == wanted[name] and pitch >= w * 4 and pitch % 256 == 0,
                    'unexpected readback geometry/base')
            file = root / (case + '--' + name + '.bin')
            data = file.read_bytes()
            require(len(data) == size and (h - 1) * pitch + w * 4 <= len(data), 'readback footprint truncated')
            for y in range(h):
                for x in range(w):
                    value, = struct.unpack_from('<f', data, y * pitch + x * 4)
                    expected = base + (.125 if 1 <= x < 6 and 2 <= y < 5 else
                                       .25 if 9 <= x < 16 and 1 <= y < 3 else 0)
                    require(math.isfinite(value) and abs(value - expected) < 1e-6, f'{case}/{name} texel {x},{y} differs')
            records.append(dict(file=file.name, texels=w*h, sha256=hashlib.sha256(data).hexdigest()))
        cases.append(dict(case=case, passed=True, events=len(events), readbacks=records))
    report = dict(schema=1, passed=True, source_revision=manifest['revision'], cases=cases,
                  proof_scope=manifest['proof_scope'], controlled_dependencies=manifest['controlled_dependencies'],
                  not_covered=manifest['not_covered'], physical_gpu=False, game_executed=False)
    (root / 'hooks-validation.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(passed=True, cases=len(cases), texels=sum(r['texels'] for c in cases for r in c['readbacks']))))


if __name__ == '__main__':
    main()
