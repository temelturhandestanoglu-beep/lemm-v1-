#!/usr/bin/env python3
"""Real F5 gate + Context + DX11 bridge + history + provider-reset replay; CPU only.

Catches soft-confidence resets throttling valid continuous host guides. Also guards
hard discontinuities, exact present receipts, and unchanged non-host policy.
"""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
from test_custom_fg_runtime import block


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    root, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    paths = {'gate': 'dlssnr/amd/LegacyGuideSafety.h', 'history': 'framegen/FinalImageHistory.h',
             'continuity': 'dlssnr/amd/FlowContinuity.h', 'flow': 'dlssnr/amd/F5LegacyFlow.cpp',
             'context': 'dlssnr/amd/PresentExperimental.h', 'bridge': 'with_dx12/dx11_with_dx12_sc.cpp',
             'feature': 'framegen/IFGFeature.cpp', 'xe': 'framegen/xefg/XeFG_Dx12.cpp',
             'anr': 'framegen/dlssg/DLSSG_Common.cpp'}
    source = {key: (root/'OptiScaler'/path).read_text() for key, path in paths.items()}
    sections = {'SAFETY': block(source['flow'], 'LegacyGuideSafety::Decision F5LegacyFlow::Safety('),
                'UPDATE': block(source['context'], '    void UpdateGuideSafety('),
                'SET_RESET': block(source['feature'], 'void IFGFeature::SetReset(')}
    swap = source['context'].split('inline bool Render(', 1)[1].split('inline bool RenderResource(', 1)[0]
    sections['LAYOUT'] = block(source['context'], '    bool ObserveGuideLayout(')
    sections['EXPORT'] = swap[swap.index('            guides->reset = context->lastReset;'):
                              swap.index('            if (context->lastMfgEligible)')]
    sections['SEED'] = re.search(r'lastReset = guideReset;', source['context']).group()
    seed = re.search(r'lastBridgeReset = guideReset;', source['context'])
    if seed:
        sections['SEED'] += '\n'+seed.group()
    # Before the fix the extra field/policy does not exist; compile real old
    # statements and expose their 360/600 reset output, rather than failing setup.
    policy = re.search(r'const bool interpolationReset = [^;]+;', source['bridge'])
    sections['BRIDGE_POLICY'] = policy.group() if policy else ''
    observe = re.search(r'_fg->FinalImageHistory\(\).Observe\([^;]+;', source['bridge']).group()
    prepare = re.search(r'const bool historyReset = _fg->FinalImageHistory\(\).Prepare\([^;]+;', source['bridge']).group()
    reset = re.search(r'_fg->SetReset\([^;]+;', source['bridge']).group()
    sections['OBSERVE'] = 'case 0: case 1: '+observe+' break;'
    sections['RESET'] = 'case 0: case 1: { '+prepare+reset+' break; }'
    for key, tag, field in [('xe', 'XE_RESET', 'resetHistory'), ('anr', 'ANR_RESET', 'reset')]:
        sections[tag] = re.search(r'if \(!Config::Instance\(\)->FGSkipReset.value_or_default\(\)\)\s*constData\.'+
                                  field+r' = [^;]+;\s*else\s*constData\.'+field+r' = [^;]+;', source[key]).group()
    unit = Path(__file__).with_name('f5_continuity_fixture.cpp.in').read_text()
    for name, text in sections.items():
        unit = unit.replace('// @'+name+'@', text)
    cpp, binary = out/'continuity.cpp', out/'continuity'
    cpp.write_text(unit)
    command = ['c++', '-std=c++20', '-O1', '-g', '-fsanitize=undefined', '-fno-sanitize-recover=all',
               '-I'+str(root/'OptiScaler'), str(cpp), '-o', str(binary)]
    build = subprocess.run(command, capture_output=True, text=True)
    (out/'compile.log').write_text(build.stdout+build.stderr)
    run = subprocess.run([str(binary)], capture_output=True, text=True) if build.returncode == 0 else build
    (out/'run.log').write_text(run.stdout+run.stderr)
    rows = list(csv.DictReader(io.StringIO(run.stdout))) if build.returncode == run.returncode == 0 else []
    checks = []

    def check(name, actual, expected):
        passed = actual == expected
        checks.append(dict(name=name, actual=actual, expected=expected, passed=passed))
        if not passed:
            print('FAIL', name, 'actual=', actual, 'expected=', expected)

    lookup = {(row['route'], row['provider'], row['scenario']): row for row in rows}
    hard = {'cut': (3, 0), 'invalid_motion': (3, 0), 'partial_repair': (3,0), 'invalid_statistics': (3, 0),
            'unproven': (3, 0), 'stale': (3, 0), 'future': (3, 0), 'source': (3, 0),
            'epoch': (3, 0), 'fence': (2, 0), 'missing': (2, 1), 'unknown': (1, 0),
            'current_source': (1, 0), 'pause': (1, 1), 'disabled': (1, 1),
            'stopped': (1, 1), 'failed_ack': (5, 0), 'foreign_ack': (5, 0)}
    if rows:
        for provider in ['XeFG_resetHistory', 'ANR_SL_reset']:
            for route in ['dx11_host', 'dx11_nonhost']:
                for scenario in ['clean', 'low_structure', 'below_threshold']:
                    check(route+'/'+provider+'/'+scenario, int(lookup[route, provider, scenario]['reset_tagged']), 0)
                for scenario, expected in hard.items():
                    row = lookup[route, provider, scenario]
                    check(route+'/'+provider+'/'+scenario, (int(row['reset_tagged']), int(row['missing'])), expected)
                for scenario, expected in [('rejected', 360), ('rejected_all', 600), ('repaired_rejected_all',600)]:
                    check(route+'/'+provider+'/'+scenario, int(lookup[route, provider, scenario]['reset_tagged']), expected)
                for period, nonhost in [(1,600), (2,600), (3,600), (4,450), (5,360), (6,300), (10,180), (60,30)]:
                    scenario = 'soft_every_'+str(period)
                    row = lookup[route, provider, scenario]
                    check(route+'/'+provider+'/'+scenario, int(row['reset_tagged']), 0 if route == 'dx11_host' else nonhost)
                for scenario, nonhost in [('age_one', 360), ('rejected_below', 600), ('soft_cut_mix', 360)]:
                    expected = (3 if scenario == 'soft_cut_mix' else 0) if route == 'dx11_host' else nonhost
                    check(route+'/'+provider+'/'+scenario, int(lookup[route, provider, scenario]['reset_tagged']), expected)
                repaired=lookup[route,provider,'repaired_motion']
                check(route+'/'+provider+'/repaired_motion',int(repaired['reset_tagged']),0 if route=='dx11_host' else 360)
                check(route+'/'+provider+'/repaired_quality_stays_warned',
                      (int(repaired['recovering']),int(repaired['diagnostic_resets'])),(120,360))
                row = lookup[route, provider, 'soft_every_5']
                check(route+'/'+provider+'/unchanged_quality_diagnostics',
                      (int(row['low_confidence']), int(row['recovering']), int(row['diagnostic_resets'])), (120,120,360))
    passed = build.returncode == run.returncode == 0 and len(rows) == 144 and bool(checks) and all(c['passed'] for c in checks)
    report = dict(passed=passed, command=command, compile_exit_code=build.returncode,
                  run_exit_code=run.returncode, rows=rows, checks=checks,
                  source_sha256={paths[key]: hashlib.sha256(text.encode()).hexdigest() for key, text in source.items()},
                  section_sha256={key: hashlib.sha256(text.encode()).hexdigest() for key, text in sections.items()},
                  source_unchanged=all((root/'OptiScaler'/paths[key]).read_text()==text for key,text in source.items()),
                  gpu_executed=False, provider_sdk_executed=False, physical_fps_measured=False,
                  scope='Real gate, continuity, safety wrapper, Context update/export, DX11 reset expressions, history latch and provider constant assignment; dispatch/present boundary controlled.')
    (out/'results.json').write_text(json.dumps(report, indent=2)+'\n')
    if build.returncode or run.returncode:
        print(run.stdout+run.stderr)
    print(('PASS' if passed else 'FAIL'), len(checks), 'checks;', len(rows), 'scenarios')
    return 0 if passed and report['source_unchanged'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
