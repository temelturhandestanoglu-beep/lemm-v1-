#!/usr/bin/env python3
"""Run the actual native NetworkSwitch with controlled disk/owner publication boundaries."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--out', type=Path, required=True)
args = parser.parse_args()
repo = Path(__file__).resolve().parents[1]
out = args.out.resolve()
if out.exists() and any(out.iterdir()):
    parser.error('Use a new or empty evidence directory.')
out.mkdir(parents=True, exist_ok=True)

def body(text, marker):
    start = text.index(marker)
    end = text.index('{', start) + 1
    depth = 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]

header = repo / 'third_party/mochizuki/windows/src/pe/nr_pe_config.hpp'
source = repo / 'third_party/mochizuki/windows/src/pe/nr_pe_config.cpp'
template = repo / 'tests/mochi110_native_config.cpp.in'
functions = ['uint64_t stamp_of(', 'int NetworkSwitch::fallback(', 'int NetworkSwitch::listed(',
             'int NetworkSwitch::next_available(', 'void NetworkSwitch::unavailable(',
             'bool NetworkSwitch::write(', 'void NetworkSwitch::set(', 'int NetworkSwitch::frame(']
fixture = out / 'production-network-switch.cpp'
fixture.write_text(template.read_text().replace('@NETWORK_CLASS@', body(header.read_text(), 'class NetworkSwitch {') + ';')
                   .replace('@NETWORK_FUNCTIONS@', '\n'.join(body(source.read_text(), marker) for marker in functions)))
records = []
for mode, flags in [('ubsan', ['-O1', '-g', '-fsanitize=undefined', '-fno-sanitize-recover=all']),
                    ('fast', ['-O2', '-ffast-math'])]:
    target = out / ('production-network-' + mode)
    includes = ['tests/settings-win-stubs', 'OptiScaler/dlssnr/backend',
                'third_party/mochizuki/windows/src/core']
    commands = [['c++', '-std=c++20', '-Wall', '-Wextra', '-Werror', *flags,
                 *['-I' + str(repo / p) for p in includes], str(fixture), '-o', str(target)], [str(target)]]
    for stage, command in zip(['compile', 'run'], commands):
        result = subprocess.run(command, cwd=repo, text=True, capture_output=True)
        label = mode + '-' + stage
        (out / (label + '.log')).write_text(result.stdout + result.stderr)
        records.append({'name': label, 'exit_code': result.returncode, 'command': command})
        print(label, result.returncode, flush=True)
        if result.returncode:
            break
sources = [header, source, template, repo / 'OptiScaler/dlssnr/backend/MochizukiNativeNetwork.h',
           repo / 'OptiScaler/dlssnr/backend/MochizukiNativeConfig.h']
(out / 'results.json').write_text(json.dumps({'schema': 1, 'commands': records,
    'windows_executed': False, 'gpu_executed': False,
    'scope': 'Actual NetworkSwitch methods; deterministic model publication and immutable owner-document simulations.',
    'source_sha256': {str(p.relative_to(repo)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}}, indent=2) + '\n')
raise SystemExit(int(any(item['exit_code'] for item in records)))
