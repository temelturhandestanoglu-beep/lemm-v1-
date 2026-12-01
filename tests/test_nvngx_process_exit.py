#!/usr/bin/env python3
"""Run real Nvngx FG process-exit paths against controlled Win32 and NGX boundaries."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

sys.dont_write_bytecode = True
from test_custom_fg_runtime import block

BASELINE = 'b885f390ef6a8266ad364555c2e809855eb46ef7'
FG = 'OptiScaler/framegen/nvngx/'
SDK_DIR = 'external/nvngx_dlss_sdk'
SDK_HEADERS = ('nvsdk_ngx.h', 'nvsdk_ngx_defs.h', 'nvsdk_ngx_params.h')
ENTRY = {
    'dx-shutdown': 'D3D12_Shutdown()',
    'dx-shutdown1': 'D3D12_Shutdown1(ID3D12Device* InDevice)',
    'dx-release': 'D3D12_ReleaseFeature(NVSDK_NGX_Handle* InHandle)',
    'vk-shutdown': 'VULKAN_Shutdown()',
    'vk-shutdown1': 'VULKAN_Shutdown1(VkDevice InDevice)',
    'vk-release': 'VULKAN_ReleaseFeature(NVSDK_NGX_Handle* InHandle)',
}
VALIDATOR = 'D3D12_ValidateDanielShutdown(ID3D12Device* InDevice, const void** sessionIdentity)'
HELPER = 'static bool IsProcessExiting()'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def cases(has_helper):
    for method in ENTRY:
        release = method.endswith('release')
        for mode in ('normal-success', 'normal-error', 'normal-missing', 'normal-mismatch'):
            yield 'normal', method, mode
        if release:
            for mode in ('normal-null', 'normal-unknown', 'normal-empty-native', 'normal-stale'):
                yield 'normal', method, mode
        for mode in ('exit-state', 'exit-rtl', 'exit-missing', 'exit-mismatch'):
            yield 'exit', method, mode
        if release:
            for mode in ('exit-null', 'exit-unknown', 'exit-empty-native', 'exit-blocked'):
                yield 'exit', method, mode
    for mode in ('absent-null', 'absent-typed', 'mismatch', 'active'):
        yield 'daniel', 'daniel', mode
    if has_helper:
        for mode in ('symbol-present', 'symbol-missing', 'module-missing', 'state-short-circuit'):
            yield 'helper', 'helper', mode


def build_unit(repo, revision, template):
    files, fragments = {}, []

    def read(path):
        data = ((repo / path).read_bytes() if revision is None else
                subprocess.check_output(['git', 'show', f'{revision}:{path}'], cwd=repo))
        files[path] = sha(data)
        return data.decode('utf-8')

    def extract(path, source, signature):
        value = block(source, signature)
        fragments.append(dict(path=path, signature=signature, sha256=sha(value.encode()),
                              line=source.count('\n', 0, source.index(signature)) + 1))
        return value

    cpp_path, header_path = FG + 'Nvngx_FG.cpp', FG + 'Nvngx_FG.h'
    cpp, header = read(cpp_path), read(header_path)
    iface = re.sub(r'^(?:#include|#pragma once).*$', '', read(FG + 'IFGNvngx.h'), flags=re.M)
    state_path = 'OptiScaler/State.h'
    state = read(state_path)
    provider_enum = extract(state_path, state, 'enum class FGNvngxReplacement : uint32_t')
    state_fields = [re.search(r'^    .*\b' + field + r'\s*(?:=[^;]*)?;', state, re.M)[0] for field in
                    ('activeFgNvngx', 'activeFgNvngxCustom', 'isShuttingDown')]
    kernel_path = 'OptiScaler/proxies/KernelBase_Proxy.h'
    kernel = read(kernel_path)
    proxy = []
    for api in ('GetModuleHandleW', 'GetProcAddress'):
        for signature in (f'typedef decltype(&{api}) PFN_{api};', f'inline static PFN_{api} _{api} = nullptr;'):
            if signature not in kernel:
                raise ValueError(f'{kernel_path}: missing {signature}')
            proxy.append(signature.replace('= nullptr;', f'= &{api};'))
        proxy.append(extract(kernel_path, kernel, f'static PFN_{api} {api}_()'))
    selected = [extract(header_path, header, 'struct Nvngx_FG_Handle') + ';']
    for field in ('_provider', '_providerMutex', '_handlesMutex', '_handles', 'findHandle', 'registerHandle', 'getProvider'):
        selected.append(re.search(r'^    static .*\b' + field + r'\b[^;]*;', header, re.M)[0])
    for entry in (*ENTRY.values(), VALIDATOR):
        name = entry.split('(')[0]
        selected.append(re.search(r'\bstatic NVSDK_NGX_Result ' + name + r'\([^;]*;', header)[0])
    has_helper = HELPER in cpp
    if has_helper != (revision is None):
        raise ValueError(f'{cpp_path}: unexpected IsProcessExiting presence for {revision or "worktree"}')
    signatures = ['IFGNvngx* Nvngx_FG::getProvider()',
                  'std::shared_ptr<Nvngx_FG::Nvngx_FG_Handle> Nvngx_FG::findHandle(const NVSDK_NGX_Handle* handle)',
                  'NVSDK_NGX_Handle* Nvngx_FG::registerHandle(std::shared_ptr<Nvngx_FG_Handle> handle)']
    signatures += ['NVSDK_NGX_Result Nvngx_FG::' + entry for entry in (*ENTRY.values(), VALIDATOR)]
    if has_helper:
        signatures.insert(0, HELPER)
    bodies = [extract(cpp_path, cpp, signature) for signature in signatures]
    for header_name in SDK_HEADERS:
        path = f'{SDK_DIR}/{header_name}'
        if sha((repo / path).read_bytes()) != sha(read(path).encode()):
            raise ValueError(f'{path}: worktree differs from selected SDK')
    generated = (template.replace('// @PROVIDER_ENUM@', provider_enum + ';')
                 .replace('// @STATE_FIELDS@', '\n'.join(state_fields))
                 .replace('// @KERNEL_PROXY@', '\n'.join(proxy))
                 .replace('// @IFG@', iface)
                 .replace('// @FG_DECLARATIONS@', '\n'.join(selected))
                 .replace('// @PRODUCTION@', '\n\n'.join(bodies)))
    return f'#define HAS_PROCESS_EXIT_HELPER {int(has_helper)}\n' + generated, has_helper, files, fragments


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--baseline', action='store_true', help='Use pinned 1.1.5 objects for the RED run')
    parser.add_argument('--compare', type=Path, help='Compare normal and Daniel traces against baseline results.json')
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    template = Path(__file__).with_name('nvngx_process_exit.cpp.in').read_text()
    revision = BASELINE if args.baseline else None
    text, has_helper, files, fragments = build_unit(repo, revision, template)
    source, binary = out / 'fixture.cpp', out / 'fixture'
    source.write_text(text)
    command = ['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror', '-Wno-unused-parameter',
               '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-fno-pie', '-no-pie', '-pthread',
               '-Wl,--wrap=pthread_mutex_lock', '-Wl,--wrap=pthread_rwlock_wrlock',
               '-I' + str(repo / SDK_DIR), str(source), '-o', str(binary)]
    compile_result = subprocess.run(command, capture_output=True, text=True)
    (out / 'compile.log').write_text(compile_result.stdout + compile_result.stderr)
    results = []
    try:
        if compile_result.returncode == 0:
            for category, method, mode in cases(has_helper):
                result = subprocess.run([str(binary), method, mode], capture_output=True, text=True,
                                        env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0'}, timeout=12)
                results.append(dict(category=category, target=method, mode=mode, exit_code=result.returncode,
                                    stdout=result.stdout, stderr=result.stderr))
    finally:
        binary.unlink(missing_ok=True)
    output = ''.join(f'{r["target"]}/{r["mode"]} exit={r["exit_code"]}\n{r["stdout"]}{r["stderr"]}' for r in results)
    (out / 'cases.log').write_text(output)
    equivalence = []
    if args.compare:
        baseline = json.loads(args.compare.read_text())
        if baseline['revision'] != BASELINE or baseline['compile_exit_code'] != 0:
            raise ValueError('Comparison requires a compiled pinned 1.1.5 baseline')
        prior = {(r['target'], r['mode']): r for r in baseline['cases']}
        for r in results:
            if r['category'] not in ('normal', 'daniel'):
                continue
            key = r['target'], r['mode']
            previous = prior[key]
            actual = r['stdout'].splitlines()[0]
            expected = previous['stdout'].splitlines()[0]
            equivalence.append(dict(target=key[0], mode=key[1], equal=actual.startswith('OBS ') and
                                    actual == expected and r['exit_code'] == previous['exit_code'] == 0))
    versions = subprocess.check_output(['c++', '--version'], text=True).splitlines()
    summary = dict(revision=revision or 'worktree', base=subprocess.check_output(['git', 'rev-parse', 'HEAD'],
                   cwd=repo, text=True).strip(), source_sha256=files, fragments=fragments, command=command,
                   compiler=versions[0], template_sha256=sha(template.encode()), driver_sha256=sha(Path(__file__).read_bytes()),
                   fixture_sha256=sha(source.read_bytes()), compile_exit_code=compile_result.returncode,
                   cases=results, equivalence=equivalence, windows_executed=False, gpu_executed=False, game_executed=False)
    (out / 'results.json').write_text(json.dumps(summary, indent=2) + '\n')
    failed = [f'{r["target"]}/{r["mode"]}' for r in results if r['exit_code']]
    unequal = [f'{r["target"]}/{r["mode"]}' for r in equivalence if not r['equal']]
    print(f'{summary["revision"]} compile={compile_result.returncode} pass={len(results)-len(failed)}/{len(results)} '
          f'equal={len(equivalence)-len(unequal)}/{len(equivalence)}')
    if failed or unequal:
        print('failed:', ', '.join(failed + unequal))
    return int(bool(compile_result.returncode or failed or unequal))


if __name__ == '__main__':
    raise SystemExit(main())
