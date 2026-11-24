#!/usr/bin/env python3
"""Run the unchanged Vulkan FG enumeration hook against controlled API boundaries.

Catches exposing unfilled image tails when caller capacity exceeds real count,
capacity expansion on small arrays, lost VK_INCOMPLETE/error propagation, and
incorrect native/FG-origin routing. No GPU, Windows or vendor runtime execution.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

from test_upstream_stability23 import Extractor

ROOT = Path(__file__).resolve().parents[1]
CASES = ('large-streamline', 'large-ffx', 'exact', 'small', 'zero-capacity',
         'zero-available', 'native-object-count', 'count-only', 'count-only-error',
         'query-error', 'query-incomplete', 'fill-error', 'fill-incomplete',
         'null-count', 'native-no-fg', 'native-foreign', 'native-output')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=ROOT)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--source-revision')
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    ex = Extractor(repo, args.source_revision)
    path = 'OptiScaler/hooks/Vulkan_Hooks.cpp'
    marker = ('static VkResult hkvkGetSwapchainImagesKHR(VkDevice device, VkSwapchainKHR swapchain, uint32_t* pSwapchainImageCount,\n'
              '                                          VkImage* pSwapchainImages)\n{')
    production = ex.function(path, marker)
    template = (repo / 'tests/vk_fg_images236.cpp.in').read_bytes()
    code = template.decode().replace('@PRODUCTION@', production)
    cpp, binary = out / 'vk-fg-images.cpp', out / 'vk-fg-images'
    cpp.write_text(code)
    (out / 'production-hook.cpp').write_text(production)
    command = ['g++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
               '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
               '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
               '-I' + str(repo / 'external/vulkan/include'), str(cpp), '-o', str(binary)]
    built = subprocess.run(command, capture_output=True, text=True)
    (out / 'compile.log').write_text(built.stdout + built.stderr)
    cases = []
    if built.returncode:
        print(built.stdout + built.stderr)
    else:
        env = dict(os.environ, ASAN_OPTIONS='detect_leaks=0', LSAN_OPTIONS='detect_leaks=0')
        for case in CASES:
            result = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=10, env=env)
            output = result.stdout + result.stderr
            (out / (case + '.log')).write_text(output)
            cases.append(dict(case=case, exit_code=result.returncode, output=output))
            print(('PASS' if result.returncode == 0 else 'FAIL'), case, output.strip())
    report = dict(schema=1, source_revision=args.source_revision,
                  production_sha256={p: hashlib.sha256(raw).hexdigest() for p, raw in ex.sources.items()},
                  extracted_ranges=ex.ranges, fixture_sha256=hashlib.sha256(template).hexdigest(),
                  runner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  generated_sha256=hashlib.sha256(code.encode()).hexdigest(),
                  compile_command=command, compile_exit=built.returncode, cases=cases,
                  passed=sum(c['exit_code'] == 0 for c in cases), total=len(CASES),
                  asan_ubsan=True, leak_sanitizer=False, windows_executed=False,
                  gpu_executed=False, vendor_runtime_executed=False,
                  production_bodies_changed_by_harness=False)
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f"{report['passed']}/{report['total']} passed")
    return int(built.returncode != 0 or report['passed'] != report['total'])


if __name__ == '__main__':
    raise SystemExit(main())
