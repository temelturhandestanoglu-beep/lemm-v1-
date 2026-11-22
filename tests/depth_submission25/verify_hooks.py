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
CAPTURE_COUNTS = {'native-binding': 1, 'native-unknown': 3, 'native-predicate': 3,
                  'native-pass': 3, 'native-suspend': 3, 'native-reset-failure': 1}
API_COUNTS = {'native-binding': 8, 'native-unknown': 10, 'native-predicate': 10,
              'native-pass': 12, 'native-suspend': 11, 'native-reset-failure': 4}
SOURCE_EXITS = {'native-binding': 4, 'native-unknown': 5, 'native-predicate': 5,
                'native-pass': 5, 'native-suspend': 5, 'native-reset-failure': 2}


def require(value, message):
    if not value:
        raise ValueError(message)


def parsed_events(log):
    return [dict(index=int(i), name=name, object=int(obj, 16), a=int(a), b=int(b))
            for i, name, obj, a, b in re.findall(
                r'^EVENT (\d+) ([\w-]+) object=([0-9a-f]+) a=(\d+) b=(\d+)$', log, re.M)]


def original_groups(events):
    groups = {}
    for event in events:
        if event['name'].startswith('original-'):
            groups.setdefault(event['a'], []).append(event)
    for request, group in groups.items():
        entered = [e for e in group if e['name'].startswith('original-enter-')]
        leaves = [e for e in group if e['name'].startswith('original-leaf-')]
        require(entered and len({e['object'] for e in entered}) == len(entered),
                f'duplicate original object in request {request}')
        require(len(leaves) == 1, f'original request {request} did not have exactly one leaf')
        ended = [e for e in group if e['name'].startswith(('original-leaf-', 'original-return-'))]
        require(sorted(e['object'] for e in entered) == sorted(e['object'] for e in ended),
                f'original request {request} entry/return mismatch')
    return groups


def legacy_capture_audit(events, case):
    """Apply the single-Append oracle to already recorded forwarding traces.

    Old traces lack per-API resource receipts. An immediate private-barrier run
    belongs to the preceding outer game barrier until the next unrelated API
    request/creation. Queue/snapshot/reset and readback work close that interval.
    This mode detects the existing duplicate; it is not full new-receipt acceptance.
    """
    original_groups(events)
    groups, current = [], None

    def finish():
        nonlocal current
        if current is not None:
            groups.append(current)
            current = None

    for e in events:
        if e['name'] == 'original-enter-game-barrier' and e['b'] == 0:
            finish()
            current = dict(request=e['a'], outer_object=hex(e['object']), private_leaves=[])
        elif ((e['name'].startswith('original-enter-') and e['b'] == 0
               and e['name'] != 'original-enter-private-barrier')
              or e['name'] in ('raw-create', 'raw-create1', 'barrier-api-end')):
            finish()
        if current is not None and e['name'] == 'original-leaf-private-barrier':
            current['private_leaves'].append(dict(request=e['a'], object=hex(e['object']), depth=e['b']))
    finish()
    captured = [g for g in groups if g['private_leaves']]
    errors = [f"request {g['request']}: expected 2 private physical leaf barriers, got {len(g['private_leaves'])}"
              for g in captured if len(g['private_leaves']) != 2]
    if len(captured) != CAPTURE_COUNTS[case]:
        errors.append(f"expected {CAPTURE_COUNTS[case]} capture transitions, got {len(captured)}")
    return dict(case=case, passed=not errors, capture_transitions=captured, errors=errors)


def capture_receipts(events, case):
    original_groups(events)
    sources = [e for e in events if e['name'] == 'scene-source']
    require(len(sources) == 1 and (sources[0]['a'], sources[0]['b']) == (17, 9), 'scene source identity missing')
    scene = sources[0]['object']
    receipts, current, source_exits = [], None, 0
    for e in events:
        if e['name'] == 'barrier-api-begin':
            require(current is None, 'overlapping fixture API receipts')
            current = dict(request=e['a'], object=e['object'], resource=e['b'], body=[])
        elif e['name'] == 'barrier-api-end':
            require(current is not None and (e['a'], e['object']) == (current['request'], current['object']),
                    'barrier API end does not match begin')
            body = current.pop('body')
            expected = [item for item in body if item['name'] == 'barrier-api-expected']
            states = [item for item in body if item['name'] == 'barrier-api-states']
            require(len(expected) == 1 and expected[0]['a'] == e['a'] and expected[0]['object'] == e['object']
                    and expected[0]['b'] in (0, 2), 'capture expectation missing or ambiguous')
            require(len(states) == 1 and states[0]['object'] == current['resource'], 'transition resource differs')
            roots = [item for item in body if item['name'] == 'original-enter-game-barrier' and item['b'] == 0]
            raw = [item for item in body if item['name'] == 'raw-game-barrier' and item['object'] == e['object']]
            require(len(roots) == 1 and roots[0]['object'] == e['object'] and len(raw) == 1 and raw[0]['a'] == 1,
                    'outer barrier original was not called exactly once')
            leaves = [item for item in body if item['name'] == 'original-leaf-private-barrier']
            require(e['b'] == len(leaves) == expected[0]['b'],
                    f"{case} API {e['a']}: expected {expected[0]['b']} private leaf barriers, observed {len(leaves)}")
            before, after = states[0]['a'], states[0]['b']
            exit_scene = current['resource'] == scene and before == 16 and after == 0
            source_exits += int(exit_scene)
            if expected[0]['b'] == 2:
                require(exit_scene, 'capture was attributed to a different source or transition')
            current.update(resource=hex(current['resource']), object=hex(current['object']),
                           original_request=roots[0]['a'], before=before, after=after,
                           expected_private_leaves=expected[0]['b'], private_leaves=len(leaves))
            receipts.append(current)
            current = None
        elif current is not None:
            current['body'].append(e)
    require(current is None, 'unterminated barrier API receipt')
    require(len(receipts) == API_COUNTS[case] and [r['request'] for r in receipts] == list(range(1, len(receipts) + 1)),
            'missing or duplicated barrier API receipt')
    require(source_exits == SOURCE_EXITS[case], 'selected-source exit coverage differs')
    require(sum(r['private_leaves'] == 2 for r in receipts) == CAPTURE_COUNTS[case], 'positive capture count differs')
    return receipts


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=Path.cwd())
    p.add_argument('--report', type=Path)
    p.add_argument('--legacy-capture-audit', action='store_true', help='Apply the new copy-count oracle to an older trace without per-API receipts')
    args = p.parse_args()
    root = args.root.resolve()
    if args.legacy_capture_audit:
        require(args.report is not None, 'legacy audit requires a separate report path')
        cases = [legacy_capture_audit(parsed_events((root / (case + '.out')).read_text()), case) for case in EXPECTED]
        report = dict(schema='hooks-capture-legacy-audit-1', passed=all(case['passed'] for case in cases), cases=cases,
                      proof_scope='Duplicate capture-barrier audit of existing native traces; not new per-API resource-receipt acceptance')
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + '\n')
        print(json.dumps(report))
        return 0 if report['passed'] else 1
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
        require('duplicate-original-object' not in names, 'duplicate original object observed')
        captures = capture_receipts(parsed_events(log), case)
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
        cases.append(dict(case=case, passed=True, events=len(events), readbacks=records, barrier_receipts=captures))
    report = dict(schema=2, passed=True, source_revision=manifest['revision'], cases=cases,
                  proof_scope=manifest['proof_scope'], controlled_dependencies=manifest['controlled_dependencies'],
                  not_covered=manifest['not_covered'], physical_gpu=False, game_executed=False)
    (args.report or root / 'hooks-validation.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(passed=True, cases=len(cases), texels=sum(r['texels'] for c in cases for r in c['readbacks']))))


if __name__ == '__main__':
    raise SystemExit(main())
