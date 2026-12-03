#!/usr/bin/env python3
"""RED/GREEN gate for tests/installer_model_ownership117.ps1 results.

RED: the unchanged 1.1.6 installer must fail the generated-model case and
still pass the fail-safe cases (the test detects the bug, not noise).
GREEN: the 1.1.7 installer must pass every case on both layouts.
"""
import json
import sys
from pathlib import Path

CASES = ('generated-unchanged-removed', 'generated-edited-kept', 'user-added-kept',
         'preexisting-same-name-restored', 'preexisting-identical-restored',
         'receipt-hash-mismatch-keeps-all', 'receipt-missing-keeps-all',
         'receipt-unreadable-keeps-all', 'receipt-unsafe-path-ignored',
         'no-installed-state-keeps-all', 'private-files-still-kept')
FAIL_SAFE = ('receipt-hash-mismatch-keeps-all', 'receipt-missing-keeps-all',
             'receipt-unreadable-keeps-all', 'no-installed-state-keeps-all')
LAYOUTS = ('x64', 'x86')


def load(path):
    rows = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    if isinstance(rows, dict):
        rows = [rows]
    result = {row['name']: bool(row['passed']) for row in rows}
    expected = {case + '-' + layout for case in CASES for layout in LAYOUTS}
    if set(result) != expected:
        raise SystemExit('case set differs: missing=%s extra=%s' % (sorted(expected - set(result)), sorted(set(result) - expected)))
    return result


def main(argv):
    if len(argv) != 3 or argv[1] not in ('red', 'green'):
        raise SystemExit('usage: check_model_ownership117.py red|green results.json')
    result = load(argv[2])
    if argv[1] == 'green':
        failed = sorted(name for name, passed in result.items() if not passed)
        if failed:
            raise SystemExit('GREEN failed: ' + ', '.join(failed))
    else:
        for layout in LAYOUTS:
            if result['generated-unchanged-removed-' + layout]:
                raise SystemExit('RED not reproduced on ' + layout)
            broken = [case for case in FAIL_SAFE if not result[case + '-' + layout]]
            if broken:
                raise SystemExit('RED baseline broke fail-safe cases: ' + ', '.join(broken))
    print(argv[1].upper(), 'ok', sum(result.values()), '/', len(result))


if __name__ == '__main__':
    main(sys.argv)
