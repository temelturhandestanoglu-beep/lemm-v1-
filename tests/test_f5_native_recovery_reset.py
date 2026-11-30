#!/usr/bin/env python3
"""Replay native generic F5 recovery and original-present acknowledgement through production code."""
import argparse
import json
from pathlib import Path
import re
import subprocess
from test_custom_fg_runtime import block

ROOT = Path(__file__).resolve().parents[1]


def statement(source, pattern):
    return re.search(pattern, source).group()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    backend = ROOT/'OptiScaler'
    present = (backend/'dlssnr/amd/PresentExperimental.h').read_text()
    native = (backend/'menu/menu_overlay_dx.cpp').read_text().split('const bool lowConfidence = !ready && guides.lowConfidence', 1)[1]
    swap = present[present.index('inline bool Render('):present.index('inline bool RenderResource(')]
    post_cut = native.split('if(cutOwner){', 1)[1].split('}else {', 1)[1]
    sections = {
        'UPDATE': block(present, '    void UpdateGuideSafety('),
        'OWNER': block(swap, '            if(LegacyGuideSafety::Valid(context->submittedGuideFrame)'),
        'EXPORT': swap[swap.index('            guides->reset = context->lastReset;'):
                       swap.index('            if (context->lastMfgEligible)')],
        'METHOD': block(present, '    bool ResetForNativeFg() const') if 'bool ResetForNativeFg() const' in present else '',
        'CONFIDENCE': block(present, '    void ApplyF5Confidence('),
        'OBSERVE': statement(native, r'fg->FinalImageHistory\(\).Observe\([^;]+;'),
        'PREPARE': statement(post_cut, r'const bool historyReset = fg->FinalImageHistory\(\).Prepare\([^;]+;'),
        'RESET': statement(post_cut, r'fg->SetReset\([^;]+;'),
        'SET': block((backend/'framegen/IFGFeature.cpp').read_text(), 'void IFGFeature::SetReset('),
        'SL': statement((backend/'framegen/dlssg/DLSSG_Common.cpp').read_text(),
                        r'if \(!Config::Instance\(\)->FGSkipReset.value_or_default\(\)\)\s*constData.reset = [^;]+;\s*else\s*constData.reset = [^;]+;'),
    }
    if 'providerResetRequested = guides.' in post_cut:
        # The request is also counted for diagnostics. Execute that production
        # assignment before its real SetReset call; keep every reset expectation.
        sections['RESET'] = statement(native, r'bool providerResetRequested = false;') + '\n' + \
            statement(post_cut, r'providerResetRequested = guides\.[^;]+;') + '\n' + sections['RESET']
    from f5_auto_ffx_fixture import render
    unit = render(Path(__file__).with_name('f5_native_recovery_reset.cpp.in').read_text(), present, requested=False)
    for marker, value in sections.items():
        unit = unit.replace('// @' + marker + '@', value)
    cpp, exe = out/'native.cpp', out/'native'
    cpp.write_text(unit)
    subprocess.run(['c++', '-include', str(ROOT/'tests/present_progress_fixture.h'), '-std=c++20', '-O1', '-fsanitize=undefined', '-fno-sanitize-recover=all',
                    '-I'+str(backend), cpp, '-o', exe], check=True)
    result = subprocess.run([exe], text=True, capture_output=True)
    (out/'results.json').write_text(json.dumps(dict(exit_code=result.returncode, cases=result.stdout.splitlines(),
                                                   scope='CPU production gate, export, history and SL constant'), indent=2))
    print(result.stdout, end='')
    return result.returncode


if __name__ == '__main__':
    raise SystemExit(main())
