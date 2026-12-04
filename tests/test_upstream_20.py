#!/usr/bin/env python3
"""Execute upstream compatibility regressions against extracted production bodies.

Named breaks: reading beyond a game's versioned DLSSGOptions; using stale/missing
plugin functions; unwrapping the device identity instead of its queue interface;
elevating Mass Effect LE's requested D3D11 feature level. Real Streamline structs,
option mutation clock, quirk selection and feature-level branches are compiled.
Only Windows/COM/vendor calls are controlled boundaries; no Windows/GPU run.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess


def block(text, signature):
    start = text.index(signature)
    brace = text.index('{', start)
    depth, end = 1, brace + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


def compose(repo, read):
    hooks = read('OptiScaler/hooks/Streamline_Hooks.cpp')
    sl = (repo/'tests/upstream_20_streamline.cpp.in').read_text()
    setter = block(hooks, 'sl::Result StreamlineHooks::hkslDLSSGSetOptions(')
    # 1.1.9: the size-safe copy the setter calls is production code too (CopyGameDlssgOptions)
    if 'static sl::DLSSGOptions CopyGameDlssgOptions(' in hooks:
        setter = block(hooks, 'static sl::DLSSGOptions CopyGameDlssgOptions(') + '\n' + setter
    lookup = block(hooks, 'void* StreamlineHooks::hkdlssg_slGetPluginFunction(')
    # Windows accepts function pointers as void* here. ISO C++ requires an
    # explicit cast; adapt only those return conversions, not lookup decisions.
    lookup = re.sub(r'return (&?(?:hkdlssg_slOnPluginLoad|o_slDLSSGSetOptions|hkslDLSSGSetOptions|'
                    r'o_slDLSSGGetState|hkslDLSSGGetState|hkdlssg_slGetPluginJSONConfig_sl1));',
                    r'return reinterpret_cast<void*>(\1);', lookup)
    sl = sl.replace('// @PRODUCTION@', setter + '\n' + lookup)

    overlay = read('OptiScaler/menu/menu_overlay_dx.cpp')
    capture_start = overlay.index('    ID3D12CommandQueue* cq = nullptr;', overlay.index('void MenuOverlayDx::Present('))
    capture_end = overlay.index('    if (_dx11Device &&', capture_start)
    queue = (repo/'tests/upstream_20_queue.cpp.in').read_text()
    queue = queue.replace('// @UNWRAP@', block(overlay, 'static bool CheckForRealObject('))
    queue = queue.replace('// @CAPTURE@', overlay[capture_start:capture_end])

    # Execute actual quirk entries, matching and consumer branches. Unrelated
    # config defaults are outside this test: their setting providers require the
    # whole Windows host. Entries are taken verbatim, never recreated by a mock.
    games = read('OptiScaler/misc/GameConfigs.cpp')
    table = block(games, 'const std::vector<GameConfig> gameConfigs =')
    entries, depth, start = [], 0, None
    for i, char in enumerate(table[table.index('{') + 1:-1]):
        if char == '{':
            if depth == 0:
                start = i
            depth += 1
        elif char == '}':
            depth -= 1
            if depth == 0:
                entry = table[table.index('{') + 1:-1][start:i + 1]
                if 'SkipD3D11FeatureLevelElevation' in entry:
                    # Settings defaults need the whole Config host; only exes and quirks are exercised.
                    entries.append(re.sub(r'\.defaults\s*=\s*\{[^{}]*\},\s*', '', entry))
    d3d = read('OptiScaler/hooks/D3D11_Hooks.cpp')
    signature = '    if (!(State::Instance().gameQuirks & GameQuirk::SkipD3D11FeatureLevelElevation))'
    first = block(d3d[d3d.index('static HRESULT hkD3D11CreateDevice('):], signature)
    second = block(d3d[d3d.index('static HRESULT hkD3D11CreateDeviceAndSwapChain('):], signature)
    quirks = read('OptiScaler/misc/Quirks.h')
    game = (repo/'tests/upstream_20_games.cpp.in').read_text()
    game = game.replace('// @QUIRKS@', block(quirks, 'enum class GameQuirk') + ';')
    game = game.replace('// @GAME_TYPES@', re.sub(r'^\s*#(?:include|pragma once).*$', '',
                                               read('OptiScaler/misc/GameConfigs.h'), flags=re.M))
    game = game.replace('// @LOWER@', block(read('OptiScaler/SysUtils.h'),
                                          'inline static void to_lower_in_place(std::string&'))
    game = game.replace('// @TABLE@', 'using enum GameQuirk;\nconst std::vector<GameConfig> gameConfigs = {\n' +
                                      ',\n'.join(entries) + '\n};')
    game = game.replace('// @MATCHING@', block(games, 'bool MatchesExe(') + '\n' +
                                           block(games, 'flag_set<GameQuirk> ApplyGameConfigs('))
    game = game.replace('// @CREATE@', first).replace('// @CREATE_SWAPCHAIN@', second)
    return {'streamline': sl, 'queue': queue, 'games': game}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--source-ref', help='Replay production files from a git ref without changing the tree')
    parser.add_argument('--only', choices=['streamline', 'queue', 'games'])
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    production = {}

    def read(name):
        value = (subprocess.check_output(['git', 'show', args.source_ref + ':' + name], cwd=repo, text=True)
                 if args.source_ref else (repo/name).read_text())
        production[name] = hashlib.sha256(value.encode()).hexdigest()
        return value

    sources = compose(repo, read)
    cases = {
        'streamline': ['v1', 'v2', 'v3', 'v4', 'v5', 'snapshot-before-override', 'setter-switch',
                       'getter-switch', 'missing-getter', 'switch-missing-getter', 'switch-missing-setter',
                       'get-failure', 'set-failure', 'missing-setter', 'steam-original', 'unknown-export'],
        'queue': ['tearoff', 'direct', 'proxy', 'retirement-refused', 'get-device-failed', 'dx11'],
        'games': ['MassEffect1.exe', 'MASSEFFECT2.EXE', 'masseffect3.exe', 'masseffect4.exe',
                  'masseffect1.exe.bak', 'efootball.exe', 'rottr.exe', 'graphadapterdesc.exe'],
    }
    results = []
    for group, code in sources.items():
        if args.only and args.only != group:
            continue
        cpp, binary = out/(group + '.cpp'), out/(group + '-test')
        cpp.write_text(code)
        cmd = ['g++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
               '-Wno-unused-parameter', '-Wno-missing-field-initializers', '-Wno-class-memaccess',
               '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-fno-omit-frame-pointer',
               '-fno-pie', '-no-pie', '-pthread', '-I' + str(repo/'OptiScaler'),
               '-I' + str(repo/'OptiScaler/include'), '-I' + str(repo/'external/streamline'), str(cpp), '-o', str(binary)]
        build = subprocess.run(cmd, capture_output=True, text=True)
        (out/(group + '-compile.log')).write_text(build.stdout + build.stderr)
        row = {'group': group, 'command': cmd, 'compile_exit': build.returncode, 'cases': [],
               'generated_sha256': hashlib.sha256(cpp.read_bytes()).hexdigest()}
        if build.returncode:
            print('COMPILE_FAIL', group, build.stderr)
        else:
            for case in cases[group]:
                result = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=15,
                                        env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0', 'LSAN_OPTIONS': 'detect_leaks=0'})
                output = result.stdout + result.stderr
                (out/(group + '-' + case + '.log')).write_text(output)
                row['cases'].append({'case': case, 'exit_code': result.returncode, 'output': output})
                print(('PASS' if result.returncode == 0 else 'FAIL'), group, case,
                      output.splitlines()[0] if output else '')
        results.append(row)
    count = sum(len(r['cases']) for r in results)
    passed = sum(c['exit_code'] == 0 for r in results for c in r['cases'])
    report = {'groups': results, 'passed': passed, 'total': count, 'production_sha256': production,
              'source_ref': args.source_ref, 'scope': __doc__, 'windows_executed': False, 'gpu_executed': False,
              'vendor_runtime_executed': False, 'asan_ubsan': True, 'leak_sanitizer': False}
    (out/'results.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f'{passed}/{count} cases passed')
    return int(any(r['compile_exit'] for r in results) or count != passed)


if __name__ == '__main__':
    raise SystemExit(main())
