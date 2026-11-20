#!/usr/bin/env python3
"""Execute real Vulkan FFX catalog/init bodies against controlled SDK boundaries.

Catches absent/wrong device-context forwarding, poisoned no-device discovery,
provider-index drift, numeric INI save/reload, failed-refresh retry, repeated
negative menu spoof scope, wrong effect type and lost driver-only fallback.
The production bodies and CustomOptional are extracted unchanged; local FFX and
Vulkan headers define the actual API layout. No Windows, driver or GPU execution.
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
    left = text.index('{', start)
    end, depth = left + 1, 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--source-ref')
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    production = {}

    def read(path):
        text = (subprocess.check_output(['git', 'show', args.source_ref + ':' + path],
                                       cwd=repo, text=True)
                if args.source_ref else (repo/path).read_text())
        production[path] = hashlib.sha256(text.encode()).hexdigest()
        return text

    common = read('OptiScaler/upscalers/ffx/FFXFeature.cpp')
    common_header = read('OptiScaler/upscalers/ffx/FFXFeature.h')
    vk = read('OptiScaler/upscalers/ffx/FFXFeature_Vk.cpp')
    fg = read('OptiScaler/framegen/ffx/FSRFG_Vk.cpp')
    cfg = read('OptiScaler/Config.h')
    driver = read('OptiScaler/fsr4/FSR4DriverProviderVk.h')
    functions = [
        block(common, 'bool FFXFeature::QueryVersionsDx12('),
        block(common, 'bool FFXFeature::QueryVersionsVulkan('),
        block(common, 'void FFXFeature::EnsureVersionsVulkan('),
        block(vk, 'bool FFXFeatureVk::InitFFX('),
        block(fg, 'void FSRFG_Vk::QueryVersions('),
    ]
    decl_start = common_header.index('static bool QueryVersionsVulkan(')
    query_decl = common_header[decl_start:common_header.index(';', decl_start)+1]
    query_call = ('FFXFeature::QueryVersionsVulkan(&backend)'
                  if 'backendDesc' in query_decl else 'FFXFeature::QueryVersionsVulkan()')
    option = (block(cfg, 'enum HasDefaultValue') + ';\n' +
              block(cfg, 'template <class T, HasDefaultValue defaultState = WithDefault>') + ';')
    macros = '\n'.join(line for line in driver.splitlines()
                       if line.startswith('#define FFX_API_CREATE_CONTEXT_DESC_TYPE_BACKEND_VK_V2 ') or
                       line.startswith('#define FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE_VERSION_V2 ') or
                       line.startswith('#define FFX_UPSCALER_VERSION_V2 '))
    compat = macros + '\n' + block(driver, 'struct ffxCreateContextDescUpscaleVersionV2') + ';'
    template = (repo/'tests/ffx_vulkan_query20.cpp.in').read_text()
    code = (template.replace('// @OPTION@', option)
            .replace('// @COMPAT@', compat)
            .replace('// @QUERY_DECL@', query_decl)
            .replace('// @QUERY_CALL@', 'return ' + query_call + ';')
            .replace('// @PRODUCTION@', '\n\n'.join(functions)))
    cpp, binary = out/'ffx-vulkan-query.cpp', out/'ffx-vulkan-query-test'
    cpp.write_text(code)
    command = ['g++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
               '-Wno-unused-parameter', '-Wno-missing-field-initializers',
               '-Wno-sign-compare', '-fsanitize=address,undefined',
               '-fno-sanitize-recover=all', '-fno-omit-frame-pointer',
               '-fno-pie', '-no-pie',
               '-I'+str(repo/'external/vulkan/include'),
               '-I'+str(repo/'external/FidelityFX-SDK/ffx-api/include/ffx_api'),
               str(cpp), '-o', str(binary)]
    built = subprocess.run(command, capture_output=True, text=True)
    (out/'compile.log').write_text(built.stdout+built.stderr)
    cases = [
        'init-live-context', 'init-default-gdpa', 'init-missing-device', 'init-missing-physical',
        'menu-no-sdk-query', 'menu-driver-only-no-sdk', 'menu-negative-retry-live',
        'driver-cache-default', 'driver-cache-explicit-zero', 'driver-cache-config-zero',
        'driver-cache-volatile-only', 'driver-remap-save-reload',
        'failed-refresh-retry-selection', 'failed-refresh-new-selection',
        'explicit-sdk-id-remap', 'missing-id-fallback',
        'fresh-config-index', 'fresh-invalid-index', 'already-active',
        'missing-id-repeat-preserves-config', 'invalid-index-repeat-preserves-config',
        'same-zero-fallback-reorder', 'explicit-choice-after-fallback',
        'sdk-count-failure', 'sdk-fill-failure', 'sdk-fill-failure-driver',
        'sdk-short-fill', 'sdk-oversized-fill', 'sdk-zero-driver',
        'sdk-missing-driver', 'sdk-missing-no-driver', 'query-missing-proc',
        'fg-live-context', 'fg-count-failure', 'fg-fill-failure', 'fg-short-fill',
        'fg-missing-device', 'fg-missing-physical', 'fg-driver-only',
        'second-live-device', 'dx12-forwarding', 'dx12-count-failure',
    ]
    results = []
    if built.returncode:
        print('COMPILE_FAIL', built.stderr[-10000:])
    else:
        for case in cases:
            result = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=15,
                                    env={**os.environ, 'ASAN_OPTIONS': 'detect_leaks=0',
                                         'LSAN_OPTIONS': 'detect_leaks=0'})
            output = result.stdout+result.stderr
            (out/(case+'.log')).write_text(output)
            results.append({'case': case, 'exit_code': result.returncode, 'output': output})
            print(('PASS' if result.returncode == 0 else 'FAIL'), case,
                  output.splitlines()[0] if output else '')
    report = {'schema': 1, 'scope': __doc__, 'source_ref': args.source_ref,
              'production_sha256': production, 'compile_command': command,
              'compile_exit': built.returncode, 'cases': results,
              'passed': sum(r['exit_code'] == 0 for r in results), 'total': len(cases),
              'generated_sha256': hashlib.sha256(cpp.read_bytes()).hexdigest(),
              'fixture_sha256': hashlib.sha256(template.encode()).hexdigest(),
              'runner_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'asan_ubsan': True, 'leak_sanitizer': False, 'windows_executed': False,
              'gpu_executed': False, 'vendor_runtime_executed': False,
              'production_bodies_changed_by_harness': False}
    (out/'results.json').write_text(json.dumps(report, indent=2)+'\n')
    print(f"{report['passed']}/{len(cases)} cases passed; compile exit {built.returncode}")
    return int(built.returncode != 0 or report['passed'] != len(cases))


if __name__ == '__main__':
    raise SystemExit(main())
