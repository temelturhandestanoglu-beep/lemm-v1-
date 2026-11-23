#!/usr/bin/env python3
"""Extract the shipping loader decisions into the native Windows regression."""
import argparse
from pathlib import Path


def block(source, marker):
    start = source.index(marker)
    opening = source.index('{', start)
    depth = 1
    for index in range(opening + 1, len(source)):
        depth += (source[index] == '{') - (source[index] == '}')
        if depth == 0:
            return source[start:index + 1]
    raise ValueError(f'Unterminated block: {marker}')


def create(repo, out):
    core = repo / 'OptiScaler'
    runtime = (core / 'framegen/nvngx/DanielRuntime.cpp').read_text(encoding='utf-8')
    hook = (core / 'hooks/LibraryLoad_Hooks.cpp').read_text(encoding='utf-8')
    ntdll = (core / 'hooks/Ntdll_Hooks.h').read_text(encoding='utf-8')
    names = (core / 'DllNames.h').read_text(encoding='utf-8')
    scope = runtime[runtime.index('thread_local std::wstring_view nrCarrierLoadPath;'):
                    runtime.index('struct State\n')]
    predicate = block(runtime, 'bool IsNrCarrierLoad(')
    load = block(block(runtime, 'HMODULE LoadNrCarrier('), 'if(!carrier)')
    prefix = '#define NOMINMAX\n#include <windows.h>\n#include <filesystem>\n#include <string_view>\n#include <limits>\n'
    out.mkdir(parents=True, exist_ok=True)
    (out / 'product_scope.cpp').write_text(
        prefix + 'namespace DanielRuntime { namespace { namespace fs = std::filesystem;\n' +
        scope + '\n}\n' + predicate +
        '\nHMODULE Request(decltype(&LoadLibraryExW) load, const std::filesystem::path& path) {\n'
        'HMODULE carrier = nullptr;\n' + load + '\nreturn carrier;\n}\n}\n', encoding='utf-8')

    check = block(hook, 'HMODULE LibraryLoadHooks::LoadLibraryCheckW(')
    early = check[check.index('{') + 1:check.index('auto libNameA')]
    alias = block(check, 'if (CheckDllNameW(&libName, &ffxDx12NamesW))')
    if check.index('auto libNameA') >= check.index(alias):
        raise RuntimeError('FFX alias order changed')
    macro = names[names.index('#define DEFINE_NAME_VECTORS'):names.index('inline std::vector<std::string> dllNames;')]
    definition = next(line for line in names.splitlines() if line.startswith('DEFINE_NAME_VECTORS(ffxDx12,'))
    extracted = [macro, definition, block(names, 'inline static bool CompareFileNameW('),
                 block(names, 'inline static bool CheckDllNameW('),
                 'HMODULE LibraryLoadHooks::LoadLibraryCheckW(std::wstring libName, LPCWSTR) {',
                 early, alias, 'return nullptr;\n}', 'struct ProductHook {',
                 block(ntdll, 'static NTSTATUS NTAPI hkLdrLoadDll('), '};']
    (out / 'product_hook.inc').write_text('\n'.join(extracted) + '\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    create(args.repo, args.out)
