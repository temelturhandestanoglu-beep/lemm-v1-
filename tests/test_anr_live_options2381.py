#!/usr/bin/env python3
"""Execute the production FG menu edits and DLSSG option transactions.

The bug this catches is a count/mode-only ANR edit forcing a full provider reset,
or hiding an SDK failure/changed multiplier behind a cached receipt. SDK and UI
input are controlled boundaries; no Windows, GPU or frame-rate claim is made.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

from test_daniel_options_cache_s7 import body


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    sanitizer_options = os.environ.get('ASAN_OPTIONS', 'detect_leaks=1')
    root, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    common_root = root / 'OptiScaler/framegen/dlssg'
    common = (common_root / 'DLSSG_Common.cpp').read_text()
    header = re.sub(r'^\s*#(?:include|pragma once).*$', '',
                    (common_root / 'DLSSG_Common.h').read_text(), flags=re.M)
    implementation = common[common.index('feature_version DLSSG_Common::Version()'):
                            common.index('void DLSSG_Common::ClearTemporalCamera()')]
    implementation += '\n' + body(common, 'void DLSSG_Common::ClearTemporalCamera()')
    menu = (root / 'OptiScaler/menu/menu_common.cpp').read_text()
    slider_start = menu.index('        const int mode = modes[index];',
                              menu.index('void MenuCommon::RenderFGModeSlider('))
    slider = menu[slider_start:menu.index('\n    }', slider_start)]
    dynamic_start = menu.index('            if (dlssg->GetMaxInterpolationCount() > 1)',
                               menu.index('    // DLSSG controls'))
    dynamic = body(menu[dynamic_start:], '            if (dlssg->GetMaxInterpolationCount() > 1)')
    helper_signature = 'static bool CanApplyAnrOptionsLive('
    helper = body(menu, helper_signature) if helper_signature in menu else ''

    # Reuse the SDK boundary fixture. These additions only model real menu state
    # and input; the menu decisions and Common transactions remain production code.
    fixture = (Path(__file__).parent / 'test_daniel_options_cache_s7.cpp.in').read_text()
    fixture = fixture[:fixture.index('static void Run(')]
    fixture = fixture.replace('enum class FGOutput{NoFG,DLSSG,XeFG};',
                              'enum class FGOutput{NoFG,DLSSG,XeFG};\nenum class FGInput{NoFG,Upscaler,DLSSG};')
    fixture = fixture.replace(' bool fgChanged=false;',
                              ' FGInput activeFgInput=FGInput::Upscaler;\n bool fgChanged=false;')
    fixture = fixture.replace('struct Config{',
                              'struct Config{\n std::optional<bool> FGEnabled{true};\n bool IsFGEnabled()const{return FGEnabled.value_or(false);}')
    fixture = fixture.replace('namespace Util{double MillisecondsNow()',
                              'namespace Util{bool bridge=true;bool IsDx9BridgeHost(){return bridge;}double MillisecondsNow()')
    fixture = fixture.replace(' int AcceptedCount()const{return _framesToInterpolate;}',
                              ' int AcceptedCount()const{return _framesToInterpolate;}\n'
                              ' int GetMaxInterpolationCount()const{return _maxInterpolationCount;}\n'
                              ' bool GetDMFGSupport()const{return _supportsDMFG;}\n'
                              ' void SupportsDynamic(bool enabled){_supportsDMFG=enabled;}')
    unit = fixture.replace('// @HEADER@', header).replace('// @IMPLEMENTATION@', implementation)
    extra = Path(__file__).with_suffix('.cpp.in').read_text()
    unit += extra.replace('// @LIVE_HELPER@', helper).replace('// @SLIDER@', slider).replace('// @DYNAMIC@', dynamic)
    source, binary = out / 'live-options.cpp', out / 'live-options'
    source.write_text(unit)
    command = ['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
               '-Wno-unused-parameter', '-Wno-unused-function', '-fsanitize=address,undefined',
               '-fno-sanitize-recover=all', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie', '-pthread',
               '-I' + str(root / 'OptiScaler'), '-I' + str(root / 'external/streamline'),
               str(source), '-o', str(binary)]
    build = subprocess.run(command, capture_output=True, text=True)
    (out / 'compile.log').write_text(build.stdout + build.stderr)
    cases = ['count-sequence', 'dynamic-sequence', 'failed-count', 'pending-count-reset',
             'pending-dynamic-reset', 'off-to-on', 'default-to-on', 'explicit-off',
             'unknown-custom-count', 'daniel-count', 'native-count', 'other-output-count',
             'other-input-count', 'missing-setter-count', 'unknown-custom-dynamic',
             'daniel-dynamic', 'native-dynamic', 'missing-setter-dynamic',
             'unsupported-dynamic', 'case-insensitive-anr']
    rows = []
    if build.returncode:
        print(build.stderr)
    else:
        for case in cases:
            result = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=20,
                                    env={**os.environ, 'ASAN_OPTIONS': sanitizer_options})
            row = {'case': case, 'exit_code': result.returncode, 'output': result.stdout + result.stderr}
            rows.append(row)
            (out / (case + '.log')).write_text(row['output'])
            print(('PASS ' if result.returncode == 0 else 'FAIL ') + case + ' ' + row['output'].strip())
    paths = ['OptiScaler/framegen/dlssg/DLSSG_Common.cpp', 'OptiScaler/framegen/dlssg/DLSSG_Common.h',
             'OptiScaler/framegen/dlssg/DanielOptionsCache.h', 'OptiScaler/menu/menu_common.cpp']
    provider_header = 'OptiScaler/framegen/dlssg/OptionsProvider.h'
    if (root / provider_header).exists():
        paths.append(provider_header)
    report = {'compile_exit_code': build.returncode, 'command': command, 'cases': rows,
              'asan_options': sanitizer_options,
              'passed': sum(row['exit_code'] == 0 for row in rows), 'total': len(cases),
              'production_sha256': {path: hashlib.sha256((root / path).read_bytes()).hexdigest() for path in paths},
              'scope': __doc__, 'windows_executed': False, 'gpu_executed': False, 'real_sdk_executed': False}
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    return int(build.returncode != 0 or len(rows) != len(cases) or any(row['exit_code'] for row in rows))


if __name__ == '__main__':
    raise SystemExit(main())
