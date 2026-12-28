"""OptiScaler #1379. Compile the real Dx12 init expression and stack helper.
Windows uses actual threads/fibers. Linux models only the Win32 API calls.
"""
import argparse
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument('--base')
parser.add_argument('--expect-red', action='store_true')
args = parser.parse_args()


def source(path):
    path = 'OptiScaler/' + path
    if args.base:
        return subprocess.check_output(['git', 'show', f'{args.base}:{path}'], cwd=ROOT).decode('utf-8-sig').replace('\r\n', '\n')
    return (ROOT / path).read_text(encoding='utf-8-sig')


def selected(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


sites = []
proxy = source('proxies/NVNGX_Proxy.h')
for api, name in [('Dx11', 'D3D11'), ('Dx12', 'D3D12'), ('Vk', 'VULKAN')]:
    upscaler = source(f'upscalers/IFeature_{api}.cpp')
    sites.append((upscaler, 'InitInternal('))
    passthrough = source(f'inputs/NVNGX_DLSS_{api}.cpp')
    for suffix in (['', '1'] if api == 'Vk' else ['']):
        sites.append((passthrough, f'NVNGXProxy::{name}_CreateFeature{suffix}()('))
    for suffix in ['ProjectID', 'Ext']:
        sites.append((proxy, f'_module.{name}_Init_{suffix}('))

wrapped = 0
for text, call in sites:
    assert text.count(call) == 1, call
    pattern = r'Util::RunWithStackHeadroom\(\s*\[&\]\s*\{\s*return\s+' + re.escape(call) + r'[^;]+;\s*\}\s*\);'
    wrapped += bool(re.search(pattern, text))
print(f'OptiScaler #1379: {wrapped}/{len(sites)} init and passthrough calls protected', flush=True)

init = selected(source('upscalers/IFeature_Dx12.cpp'), 'bool IFeature_Dx12::Init(', 'if (result)')
expression = selected(init, 'auto result = ', '\n')
assert 'InitInternal(InCommandList, InParameters)' in expression
header = source('Util.h')
helper = ''
if 'void RunWithStackHeadroom(' in header:
    helper = 'namespace Util {\n' + selected(header, 'void RunWithStackHeadroom(', 'template <typename T> void DelayedDestroy') + '}\n'
    helper += selected(source('Util.cpp'), 'namespace\n{\nstruct StackSwitch', 'void Util::SetFlagEnvVar(')

program = Path(__file__).with_suffix('.inc').read_text(encoding='utf-8')
if 'FrameStackHeadroom' in helper:
    program = '#define FRAME_222 1\n' + program
program = program.replace('@HELPER@', helper).replace('@INIT@', expression)
with tempfile.TemporaryDirectory() as temp:
    directory = Path(temp)
    (directory / 'probe.cpp').write_text(program, encoding='utf-8')
    if sys.platform == 'win32':
        compiler = ['cl', '/nologo', '/EHsc', '/W4', '/std:c++20', '/O2', '/utf-8', 'probe.cpp', '/Fe:probe.exe']
    else:
        compiler = ['g++', '-std=c++20', '-O2', '-Wall', '-Wextra', '-pthread', 'probe.cpp', '-o', 'probe.exe']
    subprocess.run(compiler, cwd=temp, check=True)
    result = subprocess.run([directory / 'probe.exe'], cwd=temp, timeout=30)
    if args.expect_red:
        assert wrapped == 0 and result.returncode == 42, (wrapped, result.returncode)
        print('RED reproduced: unchecked init has less than 512 KiB available')
    else:
        assert result.returncode == 0 and wrapped == len(sites), (wrapped, result.returncode)
        print('PASS: short thread and existing fiber, normal stack, nested call, TLS, result, C++ exception')
