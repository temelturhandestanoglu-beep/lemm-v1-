"""Exercise the production NR guide admission, runtime validation and actual D3D12 box on a CPU command list."""
from pathlib import Path
import argparse
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument("--ref", help="read a frozen revision for the red comparison")
parser.add_argument("--long", action="store_true", help="record 65,536 frames per Vulkan path instead of 4,096")
opts = parser.parse_args()


def read(path):
    if opts.ref:
        return subprocess.check_output(["git", "show", opts.ref + ":" + path], cwd=ROOT).decode("utf-8-sig")
    return (ROOT / path).read_text(encoding="utf-8-sig")


def cut(src, a, b):
    start = src.index(a)
    return src[start:src.index(b, start)]


amd = "OptiScaler/dlssnr/amd/"
backend = "OptiScaler/dlssnr/backend/"
adapter = backend + "mochizuki_runtime/"
bridge = read(amd + "AmdBridge.cpp")
runtime = read(adapter + "MochizukiNrRuntime.cpp")
host = read(backend + "MochizukiBackend.cpp")
frame = read(amd + "AmdPreSr.h")
old = "motion_left" not in read(adapter + "MochizukiNrApi.h")
src = r"""
#include <algorithm>
#include <atomic>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <vector>
#include <limits>
#include "MochizukiNrApi.h"
#include "MochizukiNrControls.h"
using UINT=unsigned; using UINT64=uint64_t; using DXGI_FORMAT=unsigned; using D3D12_RESOURCE_STATES=unsigned;
enum : unsigned {
 DXGI_FORMAT_R16G16_FLOAT=34, DXGI_FORMAT_R16G16_SNORM=37, DXGI_FORMAT_R16G16_TYPELESS=33,
 DXGI_FORMAT_R32G32_FLOAT=16, DXGI_FORMAT_R32G32_TYPELESS=15,
 DXGI_FORMAT_R16G16B16A16_FLOAT=10, DXGI_FORMAT_R16G16B16A16_TYPELESS=9,
 DXGI_FORMAT_R32G32B32A32_FLOAT=2, DXGI_FORMAT_R32G32B32A32_TYPELESS=1,
 VK_FORMAT_R16G16_SFLOAT=1,VK_FORMAT_R32G32_SFLOAT,VK_FORMAT_R16G16B16A16_SFLOAT,VK_FORMAT_R32G32B32A32_SFLOAT,
 D3D12_RESOURCE_DIMENSION_TEXTURE2D, D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE=8,
 D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE=100,D3D12_RESOURCE_STATE_COPY_SOURCE,D3D12_RESOURCE_STATE_COPY_DEST,
 D3D12_RESOURCE_STATE_COMMON,D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT,D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX,
 NVSDK_NGX_Result_Success=0,NVSDK_NGX_DLSS_Feature_Flags_MVLowRes=2,
 NVSDK_NGX_Parameter_MV_Scale_X,NVSDK_NGX_Parameter_MV_Scale_Y,
 NVSDK_NGX_Parameter_DLSS_Input_MV_SubrectBase_X,NVSDK_NGX_Parameter_DLSS_Input_MV_SubrectBase_Y,
 NVSDK_NGX_Parameter_DLSS_Input_Depth_Subrect_Base_X,NVSDK_NGX_Parameter_DLSS_Input_Depth_Subrect_Base_Y
};
struct D3D12_RESOURCE_DESC {
    UINT64 Width=2560;
    UINT Height=1440,DepthOrArraySize=1,Flags=0,Dimension=D3D12_RESOURCE_DIMENSION_TEXTURE2D;
    struct { UINT Count=1; } SampleDesc;
    DXGI_FORMAT Format=DXGI_FORMAT_R16G16_FLOAT;
};
struct ID3D12Resource {
    D3D12_RESOURCE_DESC desc;
    UINT state=D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    std::vector<unsigned char> data;
    D3D12_RESOURCE_DESC GetDesc()const{return desc;}
};
namespace AmdPreSr {
@FRAME@
}
struct Format {UINT vk=0,bytes=0;};
@FORMAT@
struct Param {
    UINT x=0,y=0;
    float scale=-2.5f;
    bool provided=true;
    UINT dx=0,dy=0,missing=UINT32_MAX;
    int Get(UINT key, UINT* v){
        if(key==missing) return -1;
        *v=key==NVSDK_NGX_Parameter_DLSS_Input_MV_SubrectBase_X?x:
           key==NVSDK_NGX_Parameter_DLSS_Input_MV_SubrectBase_Y?y:
           key==NVSDK_NGX_Parameter_DLSS_Input_Depth_Subrect_Base_X?dx:
           key==NVSDK_NGX_Parameter_DLSS_Input_Depth_Subrect_Base_Y?dy:0;
        return 0;
    }
    int Get(UINT, float* v){if(!provided) return -1; *v=scale;return 0;}
};
bool admit(AmdPreSr::Frame& f,Param* params,bool haveFlags=true, bool displayMotionDeclared=false, bool mochizuki=true) {
    const auto motion=f.motion->GetDesc();
    const UINT flags=displayMotionDeclared?0:NVSDK_NGX_DLSS_Feature_Flags_MVLowRes;
    const UINT renderWidth=f.width,renderHeight=f.height;
    @FITS@
    @GATE@
    return f.motion && MotionFormat(motion.Format).vk;
}
struct Footprint {UINT d3d;};
struct D3D12_BOX {UINT left,top,front,right,bottom,back;};
struct D3D12_TEXTURE_COPY_LOCATION {ID3D12Resource* pResource;UINT type,PlacedFootprint;};
struct ID3D12GraphicsCommandList {
   UINT calls=0;
   D3D12_BOX last{};
   void CopyTextureRegion(D3D12_TEXTURE_COPY_LOCATION* to,UINT x,UINT y,UINT z,
                          D3D12_TEXTURE_COPY_LOCATION* from,const D3D12_BOX* b){
      assert(!x&&!y&&!z);
      ++calls;last=*b;
      auto& src=*from->pResource;
      auto& dst=*to->pResource;
      assert(src.state==D3D12_RESOURCE_STATE_COPY_SOURCE && dst.state==D3D12_RESOURCE_STATE_COPY_DEST);
      assert(last.right<=src.desc.Width && last.bottom<=src.desc.Height && !b->front && b->back==1);
      UINT bytes=MotionFormat(src.desc.Format).bytes;
      for(UINT j=b->top;j<b->bottom;++j)
         std::memcpy(&dst.data[(j-b->top)*to->PlacedFootprint],&src.data[(j*src.desc.Width+b->left)*bytes],
                     (b->right-b->left)*bytes);
   }
};
void Transition(ID3D12GraphicsCommandList*,ID3D12Resource* r,UINT old,UINT state){assert(r->state==old);r->state=state;}
@COPY@
@ABI@
int main(){
    constexpr UINT w=2128,h=1200;
    unsigned lost=0,bad=0,exact=0;
    for(auto fmt:{DXGI_FORMAT_R16G16_FLOAT, DXGI_FORMAT_R32G32_FLOAT, DXGI_FORMAT_R16G16B16A16_FLOAT,
                  DXGI_FORMAT_R32G32B32A32_FLOAT, DXGI_FORMAT_R16G16_SNORM,DXGI_FORMAT_R16G16_TYPELESS}) {
        ID3D12Resource mv,dest;
        mv.desc.Format=fmt;
        const UINT texel=MotionFormat(fmt).bytes;
        const UINT pitch=((w*texel+255)/256)*256;
        mv.data.resize(mv.desc.Width*mv.desc.Height*texel);
        for(size_t j=0;j<mv.data.size()/4;++j){
            const UINT stamp=(UINT(j)+1u)*2654435761u;
            std::memcpy(mv.data.data()+4*j,&stamp,4);
        }
        dest.data.resize(h*pitch);
        dest.state=D3D12_RESOURCE_STATE_COMMON;
        unsigned accepted=0,invalid=0;
        for(UINT x:{0u,1u,96u,432u,433u,UINT32_MAX})
        for(UINT y:{0u,1u,40u,240u,241u,UINT32_MAX}){
            Param p{x,y};
            AmdPreSr::Frame f;
            f.width=w;f.height=h;f.motion=&mv;
            const bool target=x<=432 && y<=240 && texel && (fmt!=DXGI_FORMAT_R16G16_TYPELESS || !(x||y));
            const bool yes=admit(f,&p);
            invalid+=x>432||y>240;
            if(!yes){lost+=target;continue;}
            if(!target){++bad;continue;}
            ++accepted;
            assert(f.frameReuseEligible && f.motionScaleX==p.scale && f.motionScaleY==p.scale);
            ID3D12GraphicsCommandList c;
            Footprint d{pitch};
            @TRANSFER@
            assert(c.calls==1 && c.last.left==x && c.last.top==y && c.last.right==x+w && c.last.bottom==y+h);
            assert(dest.state==D3D12_RESOURCE_STATE_COMMON && mv.state==D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
            for(UINT j=0;j<h;++j)
                assert(!std::memcmp(&dest.data[j*pitch],&mv.data[((y+j)*mv.desc.Width+x)*texel],w*texel));
            ++exact;
        }
        std::printf("format=%u accepted=%u out_of_bounds=%u\n",fmt,accepted,invalid);
    }
    std::printf("exact=%u lost=%u bad=%u\n",exact,lost,bad);
    if(bad || lost || exact!=65) return 1;
    @EXTRA@
}
"""


def run(code):
    with tempfile.TemporaryDirectory() as tmp:
        test = Path(tmp) / "mochi22"
        for header in ["MochizukiNrApi.h", "MochizukiNrControls.h"]:
            (Path(tmp) / header).write_text(read(adapter + header), encoding="utf-8")
        subprocess.run(["g++", "-std=c++20", "-O1", "-Wall", "-Wextra", "-Werror", "-Wno-unused-variable",
                        "-Wno-unused-parameter", "-Wno-extra", "-fsanitize=address,undefined", "-no-pie",
                        "-fno-sanitize-recover=all", "-I", tmp, "-xc++", "-", "-o", test],
                       input=code, text=True, check=True)
        subprocess.run([test], check=True)


src = (src.replace("@FRAME@", cut(frame, "struct Frame\n", "struct LookSettings"))
       .replace("@FITS@", cut(bridge, "    const auto fits =", "    if (x || y || outputX"))
       .replace("@GATE@", cut(bridge, "    params->Get(NVSDK_NGX_Parameter_MV_Scale_X" if old else "    const bool scaleXKnown =", "    const bool dynamicResolution ="))
       .replace("@FORMAT@", cut(runtime, "Format MotionFormat(", "// The game's depth"))
       .replace("@COPY@", cut(runtime, "void CopyToBuffer(", "struct Job\n")))
transfer = "CopyToBuffer(&c, &mv, mv.state, &dest, d, w, h);"
abi, extra = "", ""
if not old:
    abi = """
struct MochizukiBackend {
    struct Api {bool motionOrigin;} *api;
    uint32_t FrameInfoSize() const;
};
""" + cut(host, "uint32_t MochizukiBackend::FrameInfoSize()", "void MochizukiBackend::SetStatus")
    abi += cut(runtime, "#define MZ_HOLDS(", "\n") + "\n"
    abi += r"""
bool package(const AmdPreSr::Frame& frame, MochizukiNrFrameInfo& fi, bool supported){
    MochizukiBackend::Api api{supported};
    MochizukiBackend adapter{&api};
    fi.struct_size=adapter.FrameInfoSize();
    const bool temporalOn=true;
    @SUPPORTED@
    @TEMPORAL@
    if(temporal) {
        fi.motion=frame.motion;
        @FORWARD@
    }
    return temporal;
}
struct MotionJob {ID3D12Resource* motion; UINT motionState,motionWidth=0,motionHeight=0,motionLeft=0,motionTop=0;};
bool prepare(MotionJob& next,const MochizukiNrFrameInfo* info,UINT w,UINT h) {
    auto* motion=next.motion;
    auto md=motion->GetDesc();
    @ORIGIN@
    @VALIDATE@
    const UINT motionW=info->motion_width?info->motion_width:w, motionH=info->motion_height?info->motion_height:h;
    @JOB@
    return true;
}
void upload(ID3D12GraphicsCommandList* c, const MotionJob& j, ID3D12Resource* dest, Footprint d) {
    struct Session {struct {ID3D12Resource* resource;} motionBuffer; Footprint motionFootprint;} session{{dest},d};
    auto* s=&session;
    @UPLOAD@
}
"""
    abi = (abi.replace("@SUPPORTED@", cut(host, "    const bool originSupported =", ";") + ";")
           .replace("@TEMPORAL@", cut(host, "    const bool temporal = temporalOn", ";") + ";")
           .replace("@FORWARD@", cut(host, "        fi.motion_width = frame.motionWidth;", "        if (pair &&"))
           .replace("@ORIGIN@", cut(runtime, "            const bool hasOrigin = MZ_HOLDS", "            if (temporal)"))
           .replace("@VALIDATE@", cut(runtime, "                if (motionLeft || motionTop)", "                mf = MotionFormat")
                    .replace('return Fail(MZ_NR_INVALID_ARGUMENT, "PrepareFrame: invalid shifted motion rectangle");', "return false;"))
           .replace("@JOB@", cut(runtime, "                next.motionWidth = motionW;", "                // value * scale"))
           .replace("@UPLOAD@", cut(runtime, "                         CopyToBuffer(c, j.motion,", "                     if (j.depth)")))
    transfer = r"""
        MochizukiNrFrameInfo fi{};
        assert(package(f,fi,true));
        MotionJob job{&mv,mv.state};
        assert(prepare(job,&fi,w,h));
        upload(&c,job,&dest,d);
        assert(package(f,fi,false)==(!x && !y));
        assert(fi.struct_size==offsetof(MochizukiNrFrameInfo,motion_left));
        fi.motion_left=fi.motion_top=UINT32_MAX;
        assert(prepare(job,&fi,w,h) && !job.motionLeft && !job.motionTop);
    """
    extra = r"""
    static_assert(offsetof(MochizukiNrFrameInfo,motion_left)==offsetof(MochizukiNrFrameInfo,depth_inverted)+4);
    static_assert(sizeof(MochizukiNrFrameInfo)==offsetof(MochizukiNrFrameInfo,motion_left)+8);
    ID3D12Resource mv, depth;
    AmdPreSr::Frame base;
    base.width=w;base.height=h;base.motion=&mv;base.depth=&depth;
    Param p{432,240};
    auto f=base;
    assert(!admit(f,&p,false));
    f=base; assert(!admit(f,&p,true,false,false));
    f=base; f.width=0; assert(!admit(f,&p));
    f=base; f.height=0; assert(!admit(f,&p));
    f=base; f.motionWidth=w;f.motionHeight=h;
    f.width=1600; f.height=900; assert(admit(f,&p,true,true));
    MochizukiNrFrameInfo fi{};
    MotionJob j{&mv,mv.state};
    assert(package(f,fi,true) && prepare(j,&fi,1600,900));
    assert(j.motionWidth==w && j.motionHeight==h && j.motionLeft==432 && j.motionTop==240);
    ++fi.motion_width; assert(!prepare(j,&fi,w,h)); --fi.motion_width;
    ++fi.motion_height; assert(!prepare(j,&fi,w,h)); --fi.motion_height;
    fi.motion_left=UINT32_MAX; assert(!prepare(j,&fi,w,h)); fi.motion_left=432;
    fi.motion_top=UINT32_MAX; assert(!prepare(j,&fi,w,h)); fi.motion_top=240;
    fi.motion_width=0; assert(!prepare(j,&fi,w,h)); fi.motion_width=w;
    fi.motion_height=0; assert(!prepare(j,&fi,w,h)); fi.motion_height=h;
    fi.depth=fi.motion; assert(!prepare(j,&fi,w,h)); fi.depth=nullptr;
    fi.color=fi.motion; assert(!prepare(j,&fi,w,h)); fi.color=nullptr;
    f=base; f.colour=&mv; assert(!admit(f,&p));
    f=base; f.depth=&mv; assert(!admit(f,&p));
    for(UINT missing:{NVSDK_NGX_Parameter_DLSS_Input_MV_SubrectBase_X,NVSDK_NGX_Parameter_DLSS_Input_MV_SubrectBase_Y}){
        f=base;p.missing=missing;assert(!admit(f,&p));
    }
    p.missing=UINT32_MAX;
    p.provided=false;
    f=base; assert(!admit(f,&p)); p.provided=true;
    p.dx=1; f=base; assert(admit(f,&p) && !f.depth); p.dx=0;
    p.dy=1; f=base; assert(admit(f,&p) && !f.depth); p.dy=0;
    f=base; assert(admit(f,&p) && f.depth==&depth);
    for(float scale:{NAN,INFINITY,-INFINITY,0.f,-0.f}){
        p.scale=scale; f=base; assert(!admit(f,&p));
        fi.motion_scale_x=scale; assert(!prepare(j,&fi,w,h)); fi.motion_scale_x=-1.f;
        fi.motion_scale_y=scale; assert(!prepare(j,&fi,w,h)); fi.motion_scale_y=2.f;
    }
    p.scale=1;
    for(int i=0;i<10;++i){
        mv.desc={};
        if(i==0) mv.desc.SampleDesc.Count=2;
        if(i==1) mv.desc.DepthOrArraySize=2;
        if(i==2) mv.desc.Dimension=0;
        if(i==3) mv.desc.Flags=D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE;
        if(i==4) mv.desc.Format=DXGI_FORMAT_R16G16_TYPELESS;
        if(i==5) mv.desc.Format=DXGI_FORMAT_R16G16_SNORM;
        if(i==6) mv.desc.Width=w-1;
        if(i==7) mv.desc.Height=h-1;
        if(i==8) mv.desc.Format=DXGI_FORMAT_R32G32_TYPELESS;
        if(i==9) mv.desc.Width=UINT64(UINT32_MAX)+1;
        f=base;
        assert(!admit(f,&p) && !f.frameReuseEligible);
        assert(!prepare(j,&fi,w,h));
    }
    std::printf("ABI legacy=%u extended=%zu, invalid metadata, typed guides and source boxes PASS\n",
                unsigned(offsetof(MochizukiNrFrameInfo,motion_left)),sizeof(MochizukiNrFrameInfo));
    """
    abi += cut(runtime, "struct HistoryTrace22", "struct Session\n")
    extra += r"""
    mv.desc={};
    HistoryTrace22 trace;
    unsigned emitted=0;
    struct { std::atomic<bool> resetPending{true}; } session;
    auto* s=&session;
    for(unsigned i=0; i<65536; ++i) {
        Param param{(i%2)*432,(i%2)*240};
        if(i%1024==3) param.x=433;
        f=base;
        const bool temporal=admit(f,&param);
        bool queuedReset=false;
        const bool continuous=i%4096!=10;
        struct {bool reset;} request{i%2048==4};
        auto* info=&request;
        struct {bool reset=false;} next;
        if(temporal){
            @RESET@
        const bool sample=trace.Note(temporal,f.motionLeft || f.motionTop,queuedReset,temporal && info->reset,!continuous);
        emitted+=sample;
        assert(sample==((i+1)%256==0));
        assert(next.reset==(i==0 || i%1024==4 || i%4096==10));
    }
    assert(emitted==256 && trace.frames==65536 && trace.spatial==64 && trace.shifted==32704);
    assert(trace.resumed==64 && trace.requested==32 && trace.pending==65 && trace.gaps==16 && trace.resets==81);
    std::puts("history: 65536 alternating origins, 64 invalid, 64 resumes, 81 distinct resets, 256 reports PASS");
    """.replace("@RESET@", cut(runtime, "                next.reset = s->resetPending.exchange(false);",
                                "            if (s->traceJobs && !reserve)"))
    assert "tm+motionBase" in read(amd + "Foveation.h")
    assert "out.motionLeft = out.motionTop = 0" in read(amd + "Foveation.h")
    assert "m+int2(motionBase)" in read("OptiScaler/dlssnr/person/PersonShader.h")
    assert "!stabilizerFailed && !f.motionLeft && !f.motionTop" in bridge
    assert "originSupported && frame.frameReuseEligible" in host
    assert "MOCHIZUKI_NR_FEATURE_MOTION_ORIGIN" in host and "MOCHIZUKI_NR_FEATURE_MOTION_ORIGIN" in runtime

run(src.replace("@TRANSFER@", transfer).replace("@ABI@", abi).replace("@EXTRA@", extra))


def borrowing_lab():
    """Exercise the actual native planner and RenoDX recording path with the existing Vulkan command stub."""
    import ast
    import os
    import re
    import struct

    here = Path(__file__).resolve().parent
    core = ROOT / "third_party/mochizuki/windows/src/core"
    stage = core / "nr_renodx.cpp"
    graph = (core / "nr_graph.cpp").read_text()
    assert 'vsize[ups_key(vit_last)] = align(size_t(s.tokens),32) * 1024;' in graph
    assert 's.type == "CCDecInputUpsample") return ups_key(vit_last);' in graph
    headers = os.environ.get("LEMMYLEVNI_VULKAN_HEADERS", "/usr/include")
    assert (Path(headers) / "vulkan/vulkan_core.h").is_file(), "Set LEMMYLEVNI_VULKAN_HEADERS to Vulkan-Headers/include"
    preamble = next(ast.literal_eval(n.value) for n in ast.parse((here / "fast_warm217.py").read_text()).body
                    if isinstance(n, ast.Assign) and n.targets[0].id == "cpp")
    code = r"""
#include "nr_native_plan.hpp"
#include <sstream>
#include <array>
@STUB@
    std::setvbuf(stdout,nullptr,_IONBF,0);
    assert(options.fast_strength==2.f);
    sf.fast_headroom_bytes=1024ull*1024*1024;
    sf.depth_gain_only=true;
    // Verify every decoded ViT edge in the shipped planner. The decoder also needs the current skip input.
    for(auto model:{nr::NetworkModel::SmallFp8,nr::NetworkModel::SilverAardwold}){
        const bool small=model==nr::NetworkModel::SmallFp8;
        for(auto size:{std::pair{1920u,1080u},std::pair{2128u,1200u},std::pair{3840u,2160u}}){
            auto plan=nr::make_native_plan(size.first,size.second,model);
            std::istringstream rows(plan.text);
            std::string s;
            unsigned first=small?11:31, tokens=0, vit=0, dec=0;
            while(std::getline(rows,s)){
                std::istringstream row(s);
                std::array<std::string,21> col;
                for(auto& field:col) assert(row>>field);
                auto b=std::stoul(col[0]), l=std::stoul(col[1]);
                if(col[17].starts_with("CCVit1D")){
                    assert(b==first+vit/5 && l==vit%5);
                    if(!vit) tokens=std::stoul(col[5]);
                    assert(std::stoul(col[5])==tokens && tokens==std::stoul(col[3])*std::stoul(col[4]));
                    if(l==0)assert(std::stoul(col[15])==b-1);
                    ++vit;
                }
                if(col[17]=="CCDecInputUpsample"){
                    assert(b==first+8 && vit==40 && std::stoul(col[15])==first+7 && std::stoul(col[16])==first-1);
                    ++dec;
                }
            }
            assert(dec==1 && vit==40);
            const auto bytes=((tokens+31u)/32u)*32u*1024u;
            std::printf("model=%s %ux%u blocks=%u..%u decoder=%u skip=%u tokens=%u FP8_boundary_bytes=%u\n",
                        small?"small":"silver",size.first,size.second,first,first+7,first+8,first-1,tokens,bytes);
        }
    }
    // Count callbacks, never infer milliseconds or fidelity from this stub. Only one same-frame second pass
    // can borrow the first pass. The first post-reset frame also needs a separate quality decision.
    for(unsigned mode=0;mode<3;++mode){
        cfg.settings=options;
        if(mode==1){cfg.settings.passes_mode=0;cfg.settings.passes=2;}
        Stage st(host,cfg);
        unsigned calls=0,both=0,resets=0;
        const unsigned frames=@FRAMES@;
        for(unsigned i=0;i<frames;++i){
            sf.fast_motion_available=true;
            sf.reset=mode==2 && !(i%256);
            resets+=sf.reset;
            unsigned n=0,slots=0;
            auto image=st.record_for_readback(fresh<VkCommandBuffer>(),sf,[&](unsigned slot,auto&,auto&,bool){
                assert(slot<=1);
                slots|=1u<<slot;
                ++n;
            });
            assert(image && (n==1 || n==2));
            if(mode==0) assert(n==1+(!i));
            if(mode==1) assert(n==2 && slots==3);
            calls+=n;
            both+=n==2;
        }
        std::printf("route=%s frames=%u resets=%u single=%u double=%u calls=%u\n",
                    mode==1?"two-real":mode==2?"fast2.00-cuts":"fast2.00",frames,resets,frames-both,both,calls);
        if(mode==2) assert(both==resets);
    }
    assert(live.empty() && allocated.empty());
}
"""
    code = code.replace("@STUB@", preamble[:preamble.index("    auto draw=")])
    code = code.replace("@FRAMES@", "65536" if opts.long else "4096")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for shader in re.findall(r'load\([^\n]*?, "([a-z0-9_]+)",', stage.read_text()):
            (work / f'renodx_{shader}.spv').write_bytes(struct.pack("<5I", 0x07230203, 0, 0, 0, 0))
        (work / "lab.cpp").write_text(code)
        subprocess.run(["g++", "-std=c++20", "-O0", "-fsanitize=address,undefined", "-no-pie",
                        "-fno-sanitize-recover=all", "-I", headers, "-I", core, "-I", here / "frame_reuse_anchor",
                        stage, core / "nr_native_plan.cpp", "lab.cpp", "-o", "lab"], check=True, cwd=work)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("NR_", "LEMMY_"))}
        subprocess.run(["./lab"], check=True, cwd=work, env=env)


if not old:
    borrowing_lab()
