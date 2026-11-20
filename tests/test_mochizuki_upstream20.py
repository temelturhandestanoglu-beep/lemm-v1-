#!/usr/bin/env python3
"""Run real Mochizuki compatibility code on controlled CPU/file fixtures; no GPU code executes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def body(text, marker):
    start = text.index(marker)
    end = text.index('{', start) + 1
    depth = 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--group', choices=['pal', 'aco'], default='pal')
    args = parser.parse_args()
    out = args.out.resolve()
    if out.exists() and any(out.iterdir()):
        parser.error('--out must be empty; retained ACO caches are not a fresh test run')
    out.mkdir(parents=True, exist_ok=True)
    source = ROOT / f'tests/mochizuki_{args.group}20.cpp'
    headers = [ROOT / 'third_party/mochizuki/windows/src/core/nr_pal_binary.hpp',
               ROOT / 'third_party/mochizuki/windows/src/core/nr_path_u8.hpp',
               ROOT / 'tests/mochizuki_pal20_fixtures.hpp']
    if args.group == 'aco':
        headers += [ROOT / f'third_party/mochizuki/windows/src/core/{n}' for n in
                    ['nr_pipeline_binary.hpp', 'nr_driver_identity.hpp', 'nr_build_cfg.hpp', 'nr_log.hpp']]
        host = ROOT / 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp'
        text = host.read_text()
        actual = 'namespace host_contract {\nusing HRESULT = int32_t; constexpr HRESULT S_OK=0;\n'
        actual += body(text, 'struct NrError : std::runtime_error') + ';\n'
        actual += body(text, 'NrError::Kind KindOf(VkResult r)') + '\n'
        actual += body(text, 'NrError::Kind KindOf(const std::exception& e)') + '\n}\n'
        (out / 'mochizuki_kindof_actual.hpp').write_text(actual)
        headers.append(host)
    rows = []
    for stamp in (['build-a', 'build-b'] if args.group == 'aco' else ['pal']):
        exe = out / stamp
        command = [os.environ.get('CXX', 'g++'), '-std=c++20', '-O1', '-g', '-Wall', '-Wextra',
                   '-Wno-missing-field-initializers', '-Wno-misleading-indentation',
                   '-fsanitize=undefined', '-fno-sanitize-recover=all', '-DNR_INT4=1',
                   '-DNR_BUILD_STAMP="' + stamp + '"', '-I' + str(ROOT), '-I' + str(out),
                   '-I' + str(ROOT / 'external/vulkan/include'), str(source), '-o', str(exe)]
        compiled = subprocess.run(command, capture_output=True, text=True)
        (out / (stamp + '-compile.log')).write_text(compiled.stdout + compiled.stderr)
        run_command = [str(exe)] + ([str(out / (stamp + '-files'))] if args.group == 'aco' else [])
        run = subprocess.run(run_command, capture_output=True, text=True) if compiled.returncode == 0 else None
        output = run.stdout + run.stderr if run is not None else compiled.stdout + compiled.stderr
        (out / (stamp + '-run.log')).write_text(output)
        rows.append(dict(stamp=stamp, compile_command=command, compile_exit=compiled.returncode,
                         run_exit=run.returncode if run is not None else None,
                         cache_files=[line[6:] for line in output.splitlines() if line.startswith('CACHE ')]))
        print(stamp + ':\n' + output, end='')
    build_cache_separated = args.group != 'aco' or bool(rows[0]['cache_files'] and rows[1]['cache_files'] and
        not set(rows[0]['cache_files']).intersection(rows[1]['cache_files']))
    if args.group == 'aco':
        print(('PASS' if build_cache_separated else 'FAIL') + ' build identity invalidates ACO import cache')
    report = dict(group=args.group, passed=all(row['run_exit'] == 0 for row in rows) and build_cache_separated,
                  results=rows, build_cache_separated=build_cache_separated,
                  sources={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                           for p in [source, *headers, Path(__file__)]},
                  scope='Actual PAL parser/splice and ACO file/import/cache flow; synthetic ELF/SPIR-V and substituted Vulkan driver boundary, never executed on GPU',
                  windows_executed=False, gpu_executed=False)
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
