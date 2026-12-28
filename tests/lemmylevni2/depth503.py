"""DX11 raw depth -> Present's private filter guide. Compile the real setup and the shader's carry branch."""
from pathlib import Path
import os
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2] / 'OptiScaler/dlssnr/amd'
present = (root / 'PresentExperimental.h').read_text(encoding='utf-8')
frame = (root / 'AmdPreSr.h').read_text(encoding='utf-8')
ghost = (root / 'Ghost503.h').read_text(encoding='utf-8')


def part(src, first, after):
    pos = src.index(first)
    return src[pos:src.index(after, pos)]


assert 'return z.Load(int3(p.xy,0));' in (root / 'PresentShaders212.h').read_text()
assert 'f.depthInverted = (flags & NVSDK_NGX_DLSS_Feature_Flags_DepthInverted) != 0;' in (
    root / 'AmdBridge.cpp').read_text()
assert 'Config::Instance()->FGXeFGDepthInverted.value_or_default(), motion.Get()' in present
assert present.count('realDepth ? sharedDepth12.Get() : nullptr, true, false, terminal, depthGuide)') == 2
assert 'depthDirectionKnown' in part(present, 'const bool ghost503Requested =', ';')
capture = part(present, '    bool CaptureDepth(', '    void FrameTexture(')
assert capture.index('OMGetRenderTargets(') < capture.index('dsv->GetDesc(') < capture.index(
    'MochizukiGhost503.value_or_default()') < capture.index('OMGetDepthStencilState(') < capture.index(
    'DepthGuide11::From(viewDesc, stencil)') < capture.index('ExecuteCommandList(') < capture.index('depthGuide = observed')
assert 'FGXeFGDepthInverted' not in capture
setup = part(present, '        AmdPreSr::Frame f {};', '        lastFlowValid = flowValid;')
call = part(present, '            result = boil.Record(', '            if (boil.Changed())')
program = r"""
#include <algorithm>
#include <bit>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
using UINT=unsigned;
using D3D12_RESOURCE_STATES=int;
constexpr int D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE=64;
struct ID3D12Resource{ auto* Get(){return this;} } input,motion,depth,cmd;
enum {DXGI_FORMAT_UNKNOWN, D3D11_COMPARISON_LESS, D3D11_COMPARISON_LESS_EQUAL,
    D3D11_COMPARISON_GREATER, D3D11_COMPARISON_GREATER_EQUAL, D3D11_COMPARISON_ALWAYS};
constexpr UINT D3D11_DSV_READ_ONLY_DEPTH=1, D3D11_DEPTH_WRITE_MASK_ALL=1;
struct D3D11_DEPTH_STENCIL_VIEW_DESC {UINT Flags=0, Format=40;};
struct D3D11_DEPTH_STENCIL_DESC {bool DepthEnable=true;UINT DepthWriteMask=1,DepthFunc=0;};
@GUIDE@
namespace AmdPreSr {
@FRAME@
}
struct Probe {
    bool reverse=false;
    int Record(void*,const AmdPreSr::Frame& f,int image,bool,float,bool) {
        reverse=f.depthInverted;
        return image;
    }
} boil;
bool direction(bool expected) {
    const UINT width=64,height=64;
    const bool sceneCut=false,flowValid=true,continuous=true,ghost503Ready=true;
    const float boilStrength=0;
    int result=1;
    auto depthGuide=DepthGuide11::From({}, {true,1,expected?D3D11_COMPARISON_GREATER:D3D11_COMPARISON_LESS});
    assert(depthGuide.Known());
    @SETUP@
    @FILTER@
    @CALL@
    assert(!f.depthInverted && !f.depthSourceFormat && result==1);
    assert(filterFrame.depthSourceFormat==40);
    return boil.reverse;
}
unsigned carry(float a,float b,bool inverse,float& threshold) {
    using uint=unsigned;
    using std::max;
    const float d=b;
    const uint previous=(std::bit_cast<uint>(inverse?a:1.f-a)&~7u)|4u;
    struct {uint x;} old{previous};
    const uint inverted=unsigned(inverse);
    float z;
    @Z@
    @OLD@
    @EPS@
    threshold=max(z,oldZ)*.05+eps;
    @CARRY@
}
struct History {
    bool reverse=false;
    UINT sourceFormat=0,dw=0,dh=0,depthFormat=0;
    bool keep(bool inverted,UINT w,UINT h,UINT source,UINT format) {
        AmdPreSr::Frame f;
        f.depthInverted=inverted; f.depthSourceFormat=source;
        bool continuous=true;
        UINT x=w,y=h;
        @HISTORY@
        return continuous;
    }
};
int main(){
    for(UINT cmp=0;cmp<=5;++cmp) {
        auto a=DepthGuide11::From({}, {true,1,cmp});
        assert(a.Known()==(cmp>=1 && cmp<=4) && a.Inverted()==(cmp==3 || cmp==4));
        assert(!DepthGuide11::From({}, {true,0,cmp}).Known());
        assert(!DepthGuide11::From({}, {false,1,cmp}).Known());
        assert(!DepthGuide11::From({1,40}, {true,1,cmp}).Known());
        assert(!DepthGuide11::From({0,0}, {true,1,cmp}).Known());
    }
    assert(!DepthGuide11{}.Known());
    History h;
    assert(!h.keep(false,8,8,40,41) && h.keep(false,8,8,40,41));
    assert(!h.keep(true,8,8,40,41) && h.keep(true,8,8,40,41));
    assert(!h.keep(true,8,8,45,41) && h.keep(true,8,8,45,41));
    assert(!h.keep(true,8,8,45,46) && !h.keep(true,7,8,45,46) && !h.keep(true,7,7,45,46));
    std::setbuf(stdout,nullptr);
    float normal=0,reverse=0,wrong=0;
    const auto a=carry(.90f,.88f,direction(false),normal);
    const auto b=carry(.10f,.12f,direction(true),reverse);
    const auto c=carry(.10f,.12f,false,wrong);
    std::printf("DX11 normal %.8f age=%u reverse %.8f age=%u wrong %.8f age=%u blend=%.6f\n",
                normal,a,reverse,b,wrong,c,c*.15625f);
    assert(c==3 && c*.15625f==.46875f && std::abs(wrong-.04503f)<.000002f);
    assert(a==0 && b==0 && std::abs(normal-reverse)<1e-6f && std::abs(reverse-.00603f)<.000002f);
}
"""
for name, value in {
    'FRAME': part(frame, 'struct Frame\n', 'struct LookSettings'),
    'GUIDE': part(present, 'struct DepthGuide11\n', 'struct GridWatch220'),
    'SETUP': setup, 'CALL': call,
    'FILTER': part(present, '            AmdPreSr::Frame filterFrame =', '            const bool continuous = stableLast'),
    'HISTORY': part(ghost, '        continuous = continuous && f.depthInverted', '        return true;'),
    'Z': part(ghost, 'z=inverted!=0', '\n'),
    'OLD': part(ghost, 'float oldZ=asfloat(', '\n').replace('asfloat(', 'std::bit_cast<float>('),
    'EPS': part(ghost, 'float eps=max(', '\n').replace('2.0/65535.0', '2.0f/65535.0f').replace('65536.0', '65536.0f'),
    'CARRY': part(ghost, 'uint age=old.x', '\n    }').replace('abs(', 'std::abs('),
}.items():
    program = program.replace('@' + name + '@', value)
with tempfile.TemporaryDirectory() as folder:
    exe = str(Path(folder) / 'depth')
    subprocess.run([os.environ.get('CXX', 'g++'), '-std=c++20', '-Wall', '-Wextra', '-Werror', '-O2',
                    '-x', 'c++', '-', '-o', exe], input=program, text=True, check=True)
    subprocess.run([exe], check=True)
