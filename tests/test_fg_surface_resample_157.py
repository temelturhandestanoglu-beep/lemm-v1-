"""Execute actual guide HLSL and host constants with CPU texture primitives.

Checks numerical silhouette counterexamples and NR isolation. Optional DXC checks
SM6 syntax only: the production runtime uses D3DCompile SM5, not executed here.
"""
import argparse, ast, hashlib, json, re, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--out', type=Path, required=True)
p.add_argument('--dxc', type=Path)
a = p.parse_args(); a.out.mkdir(parents=True, exist_ok=False)
source = (ROOT/'OptiScaler/dlssnr/amd/LegacyFsrStage.cpp').read_text()
section = source[source.index('        // scale = render/display, limit ='):]
section = section[section.index('const char* cs ='):section.index('        if (FAILED(D3DCompile')]
raw = re.search(r'R"shader\((.*?)\)shader"', section, re.S)
shader = raw.group(1) if raw else ''.join(ast.literal_eval(s) for s in re.findall(r'"(?:[^"\\]|\\.)*"', section))
start = source.index('        const float w = float(in.width)', source.index('    void Guides('))
constants = source[start:source.index('        ID3D12DescriptorHeap* heaps[]', start)]
body = shader[shader.index('};')+2:]
body = re.sub(r'\[numthreads\([^]]+\)\]|\[unroll\]', '', body)
body = body.replace(':SV_DispatchThreadID', '').replace(': SV_DispatchThreadID', '')
body = body.replace('void main(', 'void Guide(')
unit = (ROOT/'tests/fg_surface_resample_fixture.cpp.in').read_text()
unit = unit.replace('// @SHADER@', body).replace('// @CONSTANTS@', constants)
(a.out/'guide.hlsl').write_text(shader)
(a.out/'guide.cpp').write_text(unit)
commands = []; passed = True
def run(label, command):
    global passed
    result = subprocess.run(command, capture_output=True, text=True)
    (a.out/(label+'.log')).write_text(result.stdout+result.stderr)
    commands.append(dict(name=label, command=list(map(str,command)), exit_code=result.returncode))
    print(label, result.returncode, result.stdout+result.stderr)
    passed &= result.returncode == 0
    return result.returncode == 0
if run('compile', ['c++','-std=c++20','-O1','-fsanitize=undefined','-fno-sanitize-recover=all',
                   str(a.out/'guide.cpp'),'-o',str(a.out/'guide')]):
    run('numerical', [str(a.out/'guide')])
if a.dxc:
    run('dxc-sm6-syntax', [str(a.dxc),'-T','cs_6_0','-E','main',str(a.out/'guide.hlsl'),'-Fo',str(a.out/'guide.dxil')])
(a.out/'results.json').write_text(json.dumps(dict(passed=passed,gpu_executed=False,
    runtime_sm5_compiled=False, shader_sha256=hashlib.sha256(shader.encode()).hexdigest(),
    constants_sha256=hashlib.sha256(constants.encode()).hexdigest(),commands=commands),indent=2)+'\n')
raise SystemExit(0 if passed else 1)
