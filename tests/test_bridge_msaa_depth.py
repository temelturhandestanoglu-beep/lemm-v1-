"""Run the game-side MSAA depth conversion for every coverage mask and both Z conventions.

Execute the production MSAA resolve and FFX densifier bodies as scalar C++ with fixture textures.
With --glslang, also compile the exact HLSL entry points to SPIR-V.
"""
import argparse
import ast
from pathlib import Path
import re
import subprocess
import tempfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--glslang')
parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
args = parser.parse_args()
root = args.root
source = (root / 'tools/dx9-x86/proxy_dxgi.cpp').read_text()

def shader(name):
    declaration = re.search(r'char ' + name + r'\[\]\s*=\s*((?:"(?:[^"\\]|\\.)*"\s*)+);', source)
    return ''.join(ast.literal_eval(s) for s in re.findall(r'"(?:[^"\\]|\\.)*"', declaration[1]))

with tempfile.TemporaryDirectory() as tmp:
    cwd = Path(tmp)
    cpp = '''
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstdlib>
using std::min; using std::max; using uint = unsigned;
struct Coord { int x, y; };
Coord int2(Coord p) { return p; }
struct Pos { Coord xy; };
struct Samples {
    std::array<float,8> depth{};
    uint count = 0;
    void GetDimensions(uint& w, uint& h, uint& n) const { w=1; h=1; n=count; }
    float Load(Coord at, uint sample) const {
        if(at.x!=0 || at.y!=0 || sample>=count) std::abort();
        return depth[sample];
    }
} z;
'''
    for entry, method in [('psMsText','standard'),('psMsReversedText','reversed')]:
        hlsl = shader(entry)
        if args.glslang:
            path = cwd / (entry + '.frag.hlsl')
            path.write_text(hlsl)
            subprocess.run([args.glslang, '-D', '-V', '-S', 'frag', '-e', 'main',
                            str(path), '-o', str(cwd / (entry + '.spv'))], check=True)
        body = hlsl.split('SV_Target',1)[1].replace('[loop]', '')
        cpp += 'float ' + method + '(Pos p) ' + body + '\n'
    # Execute the production 8x8 FFX densifier after this x86 depth resolve.
    # The sparse optical-flow field is a fixture. No neural model is run here.
    shared = (root / 'tests/fg_surface_resample_fixture.cpp.in').read_text()
    vectors = shared.split('using uint=unsigned;', 1)[1].split('Texture<float2> M,OM;', 1)[0]
    vectors = vectors.replace('struct uint2{uint x,y;', 'struct uint2{uint x,y; operator int2()const{return {int(x),int(y)};}')
    vectors = vectors.replace('int2 operator+(int2', 'int2 operator*(int2 a,int b){return {a.x*b,a.y*b};}\nint2 operator+(int2')
    wrapper = (root / 'OptiScaler/dlssnr/amd/PresentExperimental.h').read_text()
    densify = wrapper.split('const char* shader = R"(Texture2D<int2> src:',1)[1].split('})";',1)[0] + '}'
    body = densify.split('void main(',1)[1].replace('uint3 p:SV_DispatchThreadID','uint3 p').replace('[unroll]','')
    # HLSL implicitly converts the small literal offsets and broadcasts scalars.
    vectors += 'int2 operator+(int2 a,int b){return {a.x+b,a.y+b};}\n'
    body = body.replace('max(max(zp,zb),1e-6)','max(max(zp,zb),1e-6f)').replace('max(sum,1e-9)','max(sum,1e-9f)')
    cpp += '#include <vector>\n#include <limits>\nnamespace densify {\n' + vectors
    cpp += 'Texture<float2> src,dst; Texture<float> depth; uint w=32,h=8,useDepth=1; void run(' + body + '\n}\n'
    cpp += '''
int main() {
    unsigned checks=0, errors=0, missed4=0;
    for (auto count : {2u,4u,8u}) {
        z.count=count;
        for (uint mask=0; mask<(1u<<count); ++mask) {
            for (bool reverse : {false,true}) {
                for(uint i=0; i<count; ++i) {
                    const float nearest=(mask&(1u<<i)) ? .0625f : .015625f;
                    z.depth[i]= reverse ? nearest : 1.0f-nearest;
                }
                const float expected=mask ? .0625f : .015625f;
                const float actual= reverse ? reversed({{0,0}}) : standard({{0,0}});
                if(actual!=expected) { ++errors; if(count==4 && !reverse) ++missed4; }
                ++checks;
            }
        }
    }
    std::printf("MSAA depth: %u sample masks/conventions, %u failures, %u/16 four-sample standard-Z coverage masks lost the nearer surface.\\n",checks,errors,missed4);
    // Right edge of a moving opaque foreground, 3 of 4 color samples covered.
    // The center of its 8x8 motion block moves -24 pixels; the next block is stationary.
    // Compare projected guide positions to that foreground at all three 4x phases.
    using namespace densify;
    src.Fill(w/8,1,{}); dst.Fill(w,h,{}); depth.Fill(w,h,0);
    src.data={float2(0),float2(-24,0),float2(0),float2(0)};
    for(uint y=0;y<h;++y) for(uint x=0;x<w;++x) {
        const uint covered=(x>=8 && x<16) ? 15u : (x==16 ? 14u : 0u);
        z.count=4;
        for(uint i=0;i<4;++i) z.depth[i]=(covered&(1u<<i)) ? .9375f : .984375f;
        depth.data[y*w+x]=standard({{0,0}});
    }
    run({16,4});
    const float motion=dst.data[4*w+16].x;
    for(float phase : {.25f,.5f,.75f}){
        const float errorPx=std::abs((1-phase)*(motion-(-24.f)));
        std::printf("4x phase %.2f: moving-edge position error %.4f px (synthetic guide projection)\\n",phase,errorPx);
        if(errorPx>1.f) ++errors;
    }
    return errors!=0;
}
'''
    file, exe = cwd / 'test.cpp', cwd / 'test'
    file.write_text(cpp)
    subprocess.run(['c++', '-std=c++17', '-O2', str(file), '-o', str(exe)], check=True)
    raise SystemExit(subprocess.run([str(exe)]).returncode)
