#!/usr/bin/env python3
"""Click the first visible custom-provider shortcut and replay the saved BO2 startup tuple."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from test_custom_fg_runtime import block


def between(source, first, after):
    begin = source.index(first)
    return source[begin:source.index(after, begin)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    root = args.repo.resolve()
    read = lambda name: (root / 'OptiScaler' / name).read_text()
    menu = read('menu/menu_common.cpp')
    startup = read('dllmain.cpp')
    settings = re.sub(r'^#.*$', '', read('framegen/HostFgSwitchSettings.h'), flags=re.M)
    loop = menu[menu.index('for (const auto& name : customFgs)'):]
    buttons = loop[loop.index('{') + 1:loop.index('                    // Common-API FSR')]
    boot = between(startup, '        State::Instance().activeFgInput = Config::Instance()->FGInput',
                   '        // XeFG input to XeFG output')
    pieces = {'SETTINGS': settings, 'BUTTONS': buttons, 'BOOT': boot,
              'SAVE': block(menu, 'auto saveFgSelection =') + ';'}
    source = Path(__file__).with_name('bridge_anr_shortcut.cpp.in').read_text()
    for key, piece in pieces.items():
        source = source.replace('// @' + key + '@', piece)
    cpp = out / 'bridge-anr.cpp'
    exe = out / 'bridge-anr'
    cpp.write_text(source)
    subprocess.run(['c++', '-std=c++20', '-fsanitize=undefined', '-fno-sanitize-recover=all',
                    '-I' + str(root / 'OptiScaler'), str(cpp), '-o', str(exe)], check=True)
    for lib in ('sl.interposer.dll', 'sl.common.dll', 'sl.dlss_g.dll'):
        (out / 'streamline').mkdir(exist_ok=True)
        (out / 'streamline' / lib).touch()
    cases = ('bridge', 'bridge-selected', 'bridge-fsr-setting', 'bridge-missing-streamline', 'native-game', 'native-own-input', 'boot-bridge',
             'boot-native', 'boot-missing-provider', 'boot-other-provider', 'boot-xefg')
    results = {}
    for case in cases:
        r = subprocess.run([str(exe), case, str(out)], capture_output=True, text=True)
        results[case] = dict(exit_code=r.returncode, output=(r.stdout + r.stderr).strip())
        print(case, results[case])
    (out / 'results.json').write_text(json.dumps(results, indent=2) + '\n')
    return int(any(entry['exit_code'] for entry in results.values()))


if __name__ == '__main__':
    raise SystemExit(main())
