"""Independently decode native WARP readbacks and queue/lifetime receipts.

This checks real test output; it is not a physical GPU/game acceptance claim.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct

CASES = ('d16', 'd24s8', 'd32', 'd32s8', 'lifecycle', 'conditions',
         'unknown-miss', 'ownership', 'guide-overlap', 'signal-faults')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def number(row, key):
    value = row[key]
    require(isinstance(value, str) and value.isdecimal(), 'invalid unsigned event field: ' + key)
    return int(value)


def decode_readback(data, event):
    width, height = number(event, 'width'), number(event, 'height')
    pitch, offset, mode = (number(event, key) for key in ('row_pitch', 'offset', 'mode'))
    require((width, height) == (17, 9), 'unexpected test extent')
    require(mode in (0, 1, 2), 'unknown depth encoding')
    unit = 2 if mode == 2 else 4
    require(pitch >= width * unit and pitch % 256 == 0, 'invalid footprint pitch')
    require(offset + (height - 1) * pitch + width * unit <= len(data), 'footprint exceeds readback')
    require(number(event, 'bytes') == len(data), 'readback size mismatch')
    pattern = event['pattern']
    require(pattern in ('uniform', 'asymmetric_rects'), 'unknown expected pattern')
    base = float(event['base'])
    require(math.isfinite(base) and 0 <= base <= 1, 'invalid expected base')
    max_error = 0.0
    for y in range(height):
        for x in range(width):
            pos = offset + y * pitch + x * unit
            raw = struct.unpack_from('<H' if mode == 2 else '<I', data, pos)[0]
            actual = raw / 65535 if mode == 2 else ((raw & 0xffffff) / 16777215 if mode == 1
                                                   else struct.unpack_from('<f', data, pos)[0])
            expected = base
            if pattern == 'asymmetric_rects':
                for left, top, right, bottom, depth in ((1, 2, 6, 5, .25), (11, 1, 17, 3, .375),
                                                       (3, 7, 5, 9, .4375)):
                    if left <= x < right and top <= y < bottom:
                        expected = depth
            require(math.isfinite(actual) and abs(actual - expected) < .00004,
                    f'pixel mismatch at {x},{y}: {actual} != {expected}')
            max_error = max(max_error, abs(actual - expected))
    return dict(texels=width * height, max_error=max_error, pattern=pattern)


def verify_case(root, case):
    receipt = json.loads((root / (case + '.receipt.json')).read_text(encoding='utf-8-sig'))
    events = [json.loads(line) for line in (root / (case + '.events.jsonl')).read_text().splitlines()]
    require(receipt.get('schema') == 3 and receipt.get('case') == case, 'wrong receipt identity')
    require(receipt.get('passed') is True and receipt.get('debug_errors') == 0 and not receipt.get('error'),
            'native case failed or debug errors were present')
    require(receipt.get('native_gpu') is True and receipt.get('full_product_hooks') is False, 'scope mislabelled')
    require(len(events) == receipt['events'] and [e['seq'] for e in events] == list(range(1, len(events) + 1)),
            'missing, reordered or duplicated event')
    require(events[0]['event'] == 'begin' and events[0]['case'] == case and events[-1]['event'] == 'end'
            and events[-1]['passed'] == 'true' and events[-1]['debug_errors'] == '0', 'incomplete case journal')
    queues = [e for e in events if e['event'] == 'queues']
    require(len(queues) == 1 and queues[0]['A'] != queues[0]['B'] and number(queues[0], 'A') > 0
            and number(queues[0], 'B') > 0, 'independent queue identities missing')
    a, b = queues[0]['A'], queues[0]['B']
    pending, raw, requests = None, [], 0
    signals, completions, readbacks = [], [], []
    for event in events:
        kind = event['event']
        if kind == 'submit_request':
            require(pending is None, 'nested/unclosed physical request')
            pending, raw = event, []
            require(number(event, 'count') == len(event['lists'].split(',')), 'request list count differs')
        elif kind == 'raw_execute':
            ids = event['lists'].split(',')
            require(number(event, 'count') == len(ids) and all(s.isdecimal() and int(s) > 0 for s in ids),
                    'invalid raw command-list sequence')
            if pending is not None:
                raw.append(event)
        elif kind == 'submit_return':
            require(pending is not None and len(raw) == 1 and number(event, 'raw_call_delta') == 1,
                    'physical request did not forward exactly once')
            original, sent = pending['lists'].split(','), raw[0]['lists'].split(',')
            require(sent[:len(original)] == original and len(sent) in (len(original), len(original) + 1),
                    'raw batch changed the original order or suffix count')
            require(pending['queue'] == raw[0]['queue'] == event['queue'], 'raw batch changed queue owner')
            require(raw[0]['kind'] == 'game_or_snapshot', 'game request replaced with conversion')
            pending = None
            requests += 1
        elif kind == 'signal':
            signals.append(event)
        elif kind == 'completion':
            complete = event['expected_complete'] == 'true'
            done, target = number(event, 'completed'), number(event, 'target')
            require(done != 2**64 - 1 and (done >= target) == complete, 'fence completion contradicts receipt')
            require(event['queue'] == (b if event['name'] == 'foreign' else a), 'completion used wrong queue owner')
            completions.append(event)
        elif kind == 'readback':
            name = event['file']
            require(Path(name).name == name and name.startswith(case + '-readback-') and name.endswith('.bin'),
                    'unsafe or unrelated readback name')
            readbacks.append(dict(file=name, **decode_readback((root / name).read_bytes(), event)))
    require(pending is None and requests > 0, 'missing physical submission coverage')
    require(len(readbacks) == receipt['readbacks'] and len({r['file'] for r in readbacks}) == len(readbacks),
            'readback inventory differs')
    if case in CASES[:4]:
        require(len(readbacks) >= 6 and sum(r['pattern'] == 'asymmetric_rects' for r in readbacks) == 1,
                'format lacks asymmetric independent readback')

    def completion(name, expected, phase=None):
        rows = [r for r in completions if r['name'] == name and (phase is None or r['phase'] == phase)]
        require(len(rows) == 1 and rows[0]['expected_complete'] == str(expected).lower(),
                'required completion case absent: ' + name)
        return rows[0]

    def lifecycle(name, completed):
        rows = [e for e in events if e['event'] == 'lifetime_check' and e['object'] == name]
        deaths = [e for e in events if e['event'] == 'destroy' and e['object'] == name]
        require([number(e, 'destroyed') for e in rows] == [0, 1], 'lifetime must survive then retire exactly once')
        require(len(deaths) == 1 and number(deaths[0], 'count') == 1
                and rows[0]['seq'] < completed['seq'] < deaths[0]['seq'] < rows[1]['seq'],
                'object destroyed before its owning completion')

    if case == 'ownership':
        blocked = completion('late-A-blocked', False)
        done = completion('late-A-complete', True)
        require(blocked['fence'] == done['fence'] and blocked['seq'] < done['seq'], 'late submission fence changed')
        completion('foreign', True)
        lifecycle('capture-C', done)
        require(any(e['event'] == 'lifetime_check' and e.get('plane_bytes') == '0' for e in events),
                'capture allocation budget did not return to zero')
    elif case == 'guide-overlap':
        f1, f2, done = completion('guide-F1', True), completion('guide-F2', False), completion('guide-F2-complete', True)
        require(f1['fence'] != f2['fence'] == done['fence'], 'guide consumers lack independent frame obligations')
        handoffs = [e for e in events if e['event'] == 'handoffs']
        require(len(handoffs) == 1 and len({handoffs[0][k] for k in ('shared', 'other1', 'other2')}) == 3,
                'conversion pool was not occupied by three outputs')
        records = [e for e in events if e['event'] == 'guide_record']
        require(len(records) == 2 and records[0]['output'] == records[1]['output'] == handoffs[0]['shared'],
                'overlap did not exercise the same output')
        blocked = [e for e in events if e['event'] == 'conversion_blocked']
        recovered = [e for e in events if e['event'] == 'guide_recovered']
        require(len(blocked) == len(recovered) == 1 and blocked[0]['before'] == blocked[0]['after']
                and blocked[0]['destroyed'] == '0' and recovered[0]['destroyed'] == '1'
                and number(recovered[0], 'conversion_calls') > number(blocked[0], 'after'),
                'busy output was overwritten or never recovered')
        require(len(readbacks) >= 3 and len([e for e in events if e['event'] == 'destroy'
                                          and e['object'] == 'guide-O-shared']) == 1, 'guide readback/lifetime absent')
    elif case == 'signal-faults':
        injected = [e for e in signals if e['injected'] == 'true']
        require(len(injected) == 3 and {e['phase'] for e in injected} ==
                {'snapshot-signal-failure', 'conversion-signal-failure', 'guide-frame-signal-failure'}
                and all(e['queue'] == a and int(e['hr']) < 0 for e in injected), 'targeted Signal failures absent')
        require(len([e for e in events if e['event'] == 'frame_signal_omitted']) == 1, 'missing-signal case absent')
        recovered = [e for e in events if e['event'] == 'fault_recovered']
        require({e['stage'] for e in recovered} == {'snapshot', 'conversion', 'guide_failed', 'guide_missing'},
                'not every failed stage recovered')
        for phase, prefix in (('snapshot-signal-failure', 'snapshot'), ('conversion-signal-failure', 'conversion'),
                              ('guide-frame-signal-failure', 'guide'), ('guide-missing-frame-signal', 'guide')):
            blocked = completion(prefix + '-cover-blocked', False, phase)
            done = completion(prefix + '-cover-complete', True, phase)
            veto = completion(prefix + ('-cover-owner-veto' if prefix == 'guide' else '-owner-veto'), False, phase)
            require(blocked['fence'] == done['fence'] == veto['fence'] and blocked['seq'] < done['seq'],
                    'cover completion identity differs')
            require(any(e['queue'] == a and e['fence'] == blocked['fence'] and int(e['hr']) >= 0
                        and number(e, 'value') >= number(blocked, 'target') and e['seq'] < blocked['seq']
                        for e in signals), 'cover did not signal the exact owning queue/fence')
            if prefix == 'guide':
                lifecycle('guide-O-failed' if phase == 'guide-frame-signal-failure' else 'guide-O-missing', done)
    return dict(case=case, passed=True, events=len(events), physical_requests=requests, readbacks=readbacks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path.cwd())
    args = parser.parse_args()
    root = args.root.resolve()
    results = json.loads((root / 'results.json').read_text(encoding='utf-8-sig'))
    require(len(results) == len(CASES) and {r['case'] for r in results} == set(CASES)
            and all(r['passed'] is True and r['exit'] == 0 for r in results), 'incomplete/failed native process matrix')
    cases = [verify_case(root, case) for case in CASES]
    manifest = json.loads((root / 'manifest.json').read_text())
    report = dict(schema=1, passed=True, source_revision=manifest['revision'], cases=cases,
                  native_warp=True, physical_gpu=False, game_executed=False, full_product_hooks=False,
                  evidence_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.iterdir())
                                   if p.name.endswith(('.events.jsonl', '.receipt.json', '.bin'))})
    (root / 'native-validation.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(passed=True, cases=len(cases), readbacks=sum(len(c['readbacks']) for c in cases),
                         texels=sum(r['texels'] for c in cases for r in c['readbacks']))))


if __name__ == '__main__':
    main()
