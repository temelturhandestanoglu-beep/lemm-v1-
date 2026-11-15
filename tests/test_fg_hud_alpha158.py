"""Check the actual RenderUI shader selector, including both bytecode fallbacks."""

import hashlib
import itertools
from pathlib import Path
import re
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
folder = root / 'OptiScaler/shaders/render_ui'
cpp = (folder / 'RUI_Dx12.cpp').read_text()
selector = cpp[cpp.index('    if (Config::Instance()->UsePrecompiledShaders'):cpp.index('    graphicsPsoDesc.BlendState')]
common = (folder / 'RUI_Common.h').read_text()
embedded = dict(re.findall(r'std::string (\w+) = R"\((.*?)\)";', common, re.S))
# DXC disassembly: the first shader adds source RGB directly, the second multiplies
# it by alpha before addition. Pin the inspected bytecode and verify its embedded copy.
shaders = [
    ('render_ui', 'ruiCode', 'src.rgb + dst.rgb * (1.0 - a)', 'b3541ceb929c84c8e1358545afaf7a61872093236df7b7641790c87200f55630'),
    ('render_ui_pm', 'ruipmCode', 'src.rgb * a + dst.rgb * (1.0 - a)', 'a9914a7eea42817d8bdcab1b0388538012dcbae9062d35c085580187dde708ba'),
]
for stem, name, expression, digest in shaders:
    base = folder / 'precompile'
    assert expression in embedded[name]
    assert (base / (stem + '.hlsl')).read_text().strip() == embedded[name].strip()
    raw = (base / (stem + '_PShader.cso')).read_bytes()
    header = (base / (stem + '_PShader.h')).read_text()
    assert bytes(int(value, 16) for value in re.findall(r'0x([0-9a-fA-F]{2})\b', header)) == raw
    assert hashlib.sha256(raw).hexdigest() == digest

harness = r"""
#include <cstdio>
#include <string>
struct Bytecode { const void* data; size_t size; };
using CD3DX12_SHADER_BYTECODE = Bytecode;
struct {Bytecode VS, PS;} graphicsPsoDesc;
struct Flag {bool value; bool value_or_default() {return value;}};
struct Config {Flag UsePrecompiledShaders; static Config* Instance() {static Config config;return &config;}};
const char render_ui_PS_cso[] = "P", render_ui_pm_PS_cso[] = "S", render_ui_VS_cso[] = "V", render_ui_pm_VS_cso[] = "V";
std::string ruiCode = "P", ruipmCode = "S";
struct Blob {
    const char* data;
    const void* GetBufferPointer() {return data;}
    size_t GetBufferSize() {return 2;}
};
struct BlobOwner{
    Blob* value=nullptr;
    void Attach(Blob* blob){value=blob;}
    bool operator!=(std::nullptr_t)const{return value!=nullptr;}
    Blob* operator->()const{return value;}
};
int mode;
Blob* CompileShader(const char* code, const char* entry, const char*) {
    static Blob vertex{"V"}, pixel{};
    if (mode == 2 || (mode == 3 && entry[0] == 'P') || (mode == 4 && entry[0] == 'V')) return nullptr;
    pixel.data=code;
    return entry[0] == 'V' ? &vertex : &pixel;
}
int main() {
    for (bool preMultipliedAlpha : {false,true}) for (mode=0; mode<5; ++mode) {
        Config::Instance()->UsePrecompiledShaders.value = mode == 0;
        bool _pm=preMultipliedAlpha;
        BlobOwner vs, ps;
        SELECTOR
        std::printf("%d %d %c\n", int(preMultipliedAlpha),mode, *static_cast<const char*>(graphicsPsoDesc.PS.data));
    }
}
"""
with tempfile.TemporaryDirectory() as directory:
    source = Path(directory) / 'selector.cpp'
    source.write_text(harness.replace('SELECTOR', selector))
    program = source.with_suffix('')
    subprocess.run(['g++', '-std=c++20', '-Wall', '-Werror', str(source), '-o', str(program)], check=True)
    outputs = subprocess.check_output([str(program)], text=True).splitlines()

assert {(int(row.split()[0]), int(row.split()[1])) for row in outputs} == set(itertools.product(range(2), range(5)))
failures = 0
checks = 0
for row in outputs:
    premult, mode, shader = row.split()
    for alpha, source, background in itertools.product((0., .125, .45, .75, 1.), (.0, .37, .96), (.0, .22, .81)):
        rgb = source * alpha if premult == '1' else source
        actual = (rgb if shader == 'P' else rgb * alpha) + background * (1 - alpha)
        expected = source * alpha + background * (1 - alpha)
        failures += abs(actual - expected) > 1e-9
        checks += 1
print(f'HUD alpha: {len(outputs)} selector paths, {checks} channel checks, {failures} failures')
raise SystemExit(bool(failures))
