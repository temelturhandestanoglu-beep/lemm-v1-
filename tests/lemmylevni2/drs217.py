"""Compile the actual stabilizer's Record and Idle with a counting D3D12 test double.

--header accepts a frozen ResidualStabilizer.h. 2.1.16 must fail the allocation test.
This checks command recording and lifetime. drs217_warp.cpp checks the actual shader.
"""
import argparse
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
AMD = ROOT / 'OptiScaler/dlssnr/amd'


def build(header):
    text = header.read_text(encoding='utf-8-sig')
    constants = text[text.index('    static constexpr UINT kSets'):text.index('    Microsoft::WRL::ComPtr<ID3D12Device>')]
    fields = text[text.index('    Resource history[2]'):text.index('    static void Check(')]
    methods = text[text.index('    ID3D12Resource* Record('):text.index('\n};\n} // namespace AmdPreSr')]
    return DRIVER.replace('@CONSTANTS@', constants).replace('@FIELDS@', fields).replace('@METHODS@', methods)


DRIVER = r"""
#include <algorithm>
#include <atomic>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <memory>
#include <stdexcept>
using UINT = unsigned;
using UINT64 = uint64_t;
using SIZE_T = size_t;
using DXGI_FORMAT = int;
enum { DXGI_FORMAT_UNKNOWN=0, DXGI_FORMAT_R16G16B16A16_FLOAT=10,
       D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE=1, D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV,
       D3D12_SRV_DIMENSION_TEXTURE2D, D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING, D3D12_UAV_DIMENSION_TEXTURE2D,
       D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_STATE_UNORDERED_ACCESS };
struct D3D12_RESOURCE_DESC { UINT Width=0, Height=0; int Format=10, Flags=0; };
struct D3D12_SHADER_RESOURCE_VIEW_DESC {
    int Format, ViewDimension, Shader4ComponentMapping;
    struct { UINT MipLevels; } Texture2D;
};
struct D3D12_UNORDERED_ACCESS_VIEW_DESC { int Format, ViewDimension; };
int DepthReadFormat(int f) {return f;}
int ReadFormat(int f) {return f;}
unsigned created=0, peak=0, live=0, failAt=0, frame=0, writes=0, dispatches=0;
uint64_t pixels=0, peakPixels=0;
struct ID3D12Resource {
    D3D12_RESOURCE_DESC desc;
    unsigned id=0, used=0;
    D3D12_RESOURCE_DESC GetDesc() const { return desc; }
    ~ID3D12Resource() {
        if (!id) return;
        assert(!used || frame-used>8);
        --live;
        pixels-=uint64_t(desc.Width)*desc.Height;
    }
};
using Tex=ID3D12Resource;
struct Resource : std::unique_ptr<Tex> {
    using std::unique_ptr<Tex>::unique_ptr;
    Tex* Get() const {return get();}
    void Reset() {reset();}
};
Resource Make(UINT w,UINT h) {
    if (++created==failAt) throw std::bad_alloc();
    assert(w && h);
    peak=std::max(peak,++live);
    pixels+=uint64_t(w)*h;
    peakPixels=std::max(peakPixels,pixels);
    return Resource(new Tex{{w,h},created});
}
struct Slot { Tex* texture; unsigned id; };
Slot table[56];
struct Handle { UINT64 ptr=0; };
struct Device {
    unsigned GetDescriptorHandleIncrementSize(int) {return 1;}
    void put(Handle h,Tex* r) {
        assert(h.ptr<56 && r);
        table[h.ptr]={r,r->id};
        ++writes;
    }
    void CreateShaderResourceView(Tex* r,void*,Handle h) {put(h,r);}
    void CreateUnorderedAccessView(Tex* r,void*,void*,Handle h) {put(h,r);}
};
struct Object {
    int Get() const {return 1;}
    explicit operator bool() const {return true;}
    Object* operator->() {return this;}
    Handle GetCPUDescriptorHandleForHeapStart() {return {};}
    Handle GetGPUDescriptorHandleForHeapStart() {return {};}
};
struct Frame {
    Tex *colour,*motion,*depth;
    UINT width,height;
    UINT motionWidth=0,motionHeight=0;
    float jitterX=0,jitterY=0,preExposure=1,motionScaleX=1,motionScaleY=1;
    bool depthInverted=false,reset=false;
    int colourState=0,motionState=0,depthState=0;
};
struct ID3D12GraphicsCommandList {
    UINT k[12]{};
    Slot* v=nullptr;
    void SetDescriptorHeaps(int,int*) {}
    void SetComputeRootSignature(int) {}
    void SetPipelineState(int) {}
    void SetComputeRootDescriptorTable(int,Handle h) { v=table+h.ptr; }
    void SetComputeRoot32BitConstants(int,int n,const void* data,int) {
        assert(n==12); std::memcpy(k,data,sizeof(k));
    }
    void Dispatch(UINT x,UINT y,UINT z) {
        ++dispatches;
        for (int n=0;n<7;++n) {
            auto* r=v[n].texture;
            assert(r && r->id==v[n].id);
            r->used=frame;
            if(n>=4) assert(r->desc.Width>=k[0] && r->desc.Height>=k[1]);
        }
        assert(v[4].id!=v[6].id && v[4].id!=v[5].id && v[5].id!=v[6].id);
        const auto out=v[5].texture->desc;
        assert(x==(out.Width+7)/8 && y==(out.Height+7)/8 && z==1);
    }
};
struct Pass {
@CONSTANTS@
    static_assert(kSets==8 && kViews==7);
    Object root,pipeline,heap;
    Device dev, *device=&dev;
    void Build() {}
    void Barrier(ID3D12GraphicsCommandList*,Tex*,int,int) {}
@FIELDS@
@METHODS@
};
int main() {
    Pass p;
    Tex colour{{1920,1080}},other{{1920,1080}},result{{1920,1080}},motion{{1920,1080}},depth{{1920,1080}};
    Frame f{&colour,&motion,&depth,1920,1080};
    ID3D12GraphicsCommandList cmd;
    unsigned previous=0;
    auto draw=[&](UINT w,UINT h,bool valid,bool continuous=true) {
        f.width=w; f.height=h; ++frame;
        auto* out=p.Record(&cmd,f,&result,continuous,.5f,2.f);
        assert(out && out!=&result && out->desc.Width==result.desc.Width && out->desc.Height==result.desc.Height);
        assert(cmd.k[0]==w && cmd.k[1]==h && bool(cmd.k[11]&1)==valid);
        assert(cmd.v[0].texture==f.colour && cmd.v[1].texture==&result && cmd.v[2].texture==&motion);
        assert(cmd.v[3].texture==&depth && cmd.v[5].texture==out);
        if(valid) assert(cmd.v[4].id==previous);
        previous=cmd.v[6].id;
        return out->id;
    };
    // A fixed 1080p output, alternating active areas. No idle frame or resource drain between calls.
    for (UINT i=0;i<600;++i) {
        const UINT sizes[][2]={{1920,1080},{1705,960},{1919,1079},{1,1},{1280,720}};
        const auto& d=sizes[(i/3)%5];
        f.colour=(i%3==1) ? &other : &colour;
        draw(d[0],d[1],i%3!=0);
    }
    std::printf("DRS 600 frames: creations=%u peak_live=%u peak_payload_bytes=%llu view_writes=%u\n",
                created,peak,static_cast<unsigned long long>(peakPixels*8),writes);
    std::fflush(stdout);
    if(created!=3 || peak!=3 || writes!=600*4+8*3) {
        frame+=9; // The driver drains pending work before tearing down a failing run.
        return 1;
    }
    // No borrowing stale history or reading outside any active guide.
    f.reset=true; draw(1280,720,false); f.reset=false;
    draw(1280,720,true); p.Invalidate(); draw(1280,720,false);
    draw(1280,720,false,false); draw(1280,720,true);
    auto skipped=[&]() {
        ++frame;
        const auto before=dispatches;
        assert(p.Record(&cmd,f,&result,true,.5f,2.f)==&result && dispatches==before);
    };
    f.depth=nullptr; skipped(); f.depth=&depth; draw(1280,720,false);
    f.motion=nullptr; skipped(); f.motion=&motion; draw(1280,720,false);
    depth.desc.Flags=1; skipped(); depth.desc.Flags=0; draw(1280,720,false);
    f.width=0; skipped(); f.width=1921; skipped();
    f.width=1280; f.motionWidth=1921; skipped(); f.motionWidth=0;
    depth.desc.Height=719; skipped(); depth.desc.Height=1080;
    colour.desc.Width=1279; skipped(); colour.desc.Width=1920;
    result.desc.Height=719; skipped(); result.desc.Height=1080; draw(1280,720,false);
    for(unsigned i=0;i<8;++i) {++frame; p.Idle();}
    assert(live==3);
    ++frame; p.Idle(); assert(live==0 && !pixels);
    // A tiny first frame does not reserve a whole output pair. No partial pair on any failed growth.
    auto old=draw(17,11,false);
    assert(pixels==1920*1080+2*17*11);
    for (unsigned step=1;step<=3;++step) {
        result.desc={1800,1000};
        failAt=created+step;
        f.width=1300; f.height=900;
        const auto before=dispatches;
        try { ++frame; p.Record(&cmd,f,&result,true,.5f,2.f); return 2; } catch(const std::bad_alloc&) {}
        assert(live==3 && dispatches==before);
        result.desc={1920,1080};
        assert(draw(17,11,false)==old);
    }
    failAt=0;
    draw(1300,900,false); assert(live==5);
    for(int i=0;i<9;++i) draw(1300,900,true);
    assert(live==3);
    // A change of output padding alone must preserve the same active history.
    const auto prior=created;
    result.desc={1440,960}; draw(1300,900,true);
    assert(created==prior+1);
    ++frame; p.Idle(); draw(1300,900,false);
    for(int i=0;i<9;++i) draw(1300,900,true);
    assert(live==3);
    for(UINT i=0;i<64;++i) {
        result.desc={1100+i,780+i};
        draw(1099+i,779+i,false);
    }
    assert(live<=27);
    for(unsigned i=0;i<9;++i) {++frame; p.Idle();}
    assert(live==0 && pixels==0);
    std::puts("PASS reset, bounds, active history, 8-slot descriptor rotation, growth faults, resize and idle");
}
"""


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('--header', type=Path, default=AMD / 'ResidualStabilizer.h')
    header = args.parse_args().header
    with TemporaryDirectory() as tmp:
        exe = Path(tmp) / 'drs'
        subprocess.run(['g++', '-std=c++20', '-O1', '-Wall', '-Wextra', '-Werror', '-no-pie',
                        '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                        '-x', 'c++', '-', '-o', exe], input=build(header), text=True, check=True)
        raise SystemExit(subprocess.run([exe]).returncode)
