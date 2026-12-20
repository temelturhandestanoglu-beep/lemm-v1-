"""Run production continuity decisions, frame geometry and guide scaling under ASan and UBSan."""
from pathlib import Path
import os, subprocess, tempfile

root = Path(__file__).resolve().parents[2]
runtime = root / 'OptiScaler/dlssnr/backend/mochizuki_runtime'
core = root / 'third_party/mochizuki/windows/src/core'
source = (runtime / 'MochizukiNrRuntime.cpp').read_text(encoding='utf-8-sig')

def cut(start, end):
    i = source.index(start)
    return source[i:source.index(end, i)]

cpp = r"""
#include <atomic>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <mutex>
#include <optional>
#include <thread>
#include <utility>
#include <vulkan/vulkan.h>
#include "ContinuityStrip.h"
#include "../Continuity.h"
#include "nr_frame_reuse_policy.hpp"
using UINT=uint32_t;
using UINT64=uint64_t;
using DXGI_FORMAT=unsigned;
constexpr UINT DXGI_FORMAT_UNKNOWN=0, DXGI_FORMAT_R11G11B10_FLOAT=26, DXGI_FORMAT_R16G16B16A16_FLOAT=10,
    DXGI_FORMAT_R16G16_FLOAT=34, DXGI_FORMAT_R8G8B8A8_UNORM=28, DXGI_FORMAT_B8G8R8A8_UNORM=87,
    DXGI_FORMAT_R32_FLOAT=41, MZ_NR_JOB_RETIRED=7, D3D12_RESOURCE_DIMENSION_TEXTURE2D=3,
    MOCHIZUKI_NR_FRAME_FLAG_REUSE_GUIDES_VALID=1, MZ_NR_UNAVAILABLE=13;
constexpr UINT64 MiB=1ull<<20;
template<class T> T handle(uintptr_t id){return (T)id;}
struct Image { VkImage image{}; };
struct Plane { VkBuffer buffer{}; };
struct Footprint { VkBufferImageCopy vk{}; UINT64 bytes=0; };
struct Format { UINT bytes; VkFormat vk=VK_FORMAT_R16G16_SFLOAT; };
Format ColourFormat(UINT f){return {f==10?8u:4u};}
struct Desc {
    UINT Width=2560, Height=1440, Format=10, Dimension=3, DepthOrArraySize=1;
    struct { UINT Count=1; } SampleDesc;
};
namespace nr {
    struct Controls { bool enabled=true,apply_model=true; struct {bool active() const{return false;}} preprocess; };
    namespace renodx {
        struct Settings {
            bool frame_reuse=false,nr_enabled=true,follow_input_res=false;
            UINT frame_reuse_mode=2,frame_reuse_frames=1,passes_mode=0,fast_method=0,passes=1,source_encoding=0;
            UINT fast_interleaved_passes=2,fast_interleaved_preset=2;
        };
        UINT stack_passes(const Settings& r){return r.passes;}
        struct Units{int mode=0;float unit_nits=80.f;};
        Units frame_units(const Settings&,VkFormat,bool){return {};}
    }
}
struct Job {
    bool enqueued=true;
    struct {uint64_t current_id=43,source_id=43;} origin;
    UINT state=MZ_NR_JOB_RETIRED;
    enum { Uploaded, Padded, Rescaled } motionPath=Uploaded;
    float motionScaleX=0,motionScaleY=0;
    bool reuseGuidesValid=true,terminalImage=false;
    UINT motionWidth=2560,motionHeight=1440;
    nr::renodx::Settings reno{};
};
@GEOMETRY@
struct Runtime {
    bool reno=true,reuse=false;
@REUSEKEY@
    std::optional<ReuseKey> reuseKey;
};
struct Session {
    Runtime runtimeStorage,*runtime=&runtimeStorage;
    struct Net {
        bool renodx=true,linear=true;
        unsigned sourceEncoding=0;
        VkFormat format=VK_FORMAT_R16G16B16A16_SFLOAT;
        bool operator==(const Net&) const=default;
    } net;
    bool failed=false,deviceLost=false,prepared=false,infoBuilding=false,orphaned=false,untrackedProducer=false;
    bool result=true;
    unsigned jobGen=1,retiredGen=1;
    std::atomic<unsigned> infoPassPath{0};
    Geometry geometry{};
    struct {bool active=false;} geometryHold;
    struct {bool frameReuseShaders=true;} vk;
    VkFormat motionVk=VK_FORMAT_R16G16_SFLOAT;
    struct {UINT limitWidth=0,limitHeight=0,motionWidth=0,motionHeight=0;} bucket;
    Desc activeResultDesc;
    Image motionImage,colourImage,motionScaled;
    Plane input,motionBuffer;
    Footprint colourFootprint,motionFootprint;
    bool building=false,buildDone=false;
    std::mutex buildMutex,jobMutex;
    Job job;
    struct {UINT64 vramBudgetMb=0;} hooks;
    struct {
        bool known=true;
        UINT64 used=11000*MiB,budget=16000*MiB;
        unsigned reads=0;
        bool Read(UINT64& u,UINT64& b){++reads;u=used;b=budget;return known;}
    } vram;
    struct {bool result=false;} alternate;
    struct {UINT64 pressureEvictions=0,low=0;} floatCache;
    UINT64 reclaim=0;
    void DropAlternate(){assert(alternate.result);alternate.result=false;vram.used-=reclaim;}
@MAYKEEP@
};
struct Info {
    UINT color_width=1708,color_height=720,motion_width=2560,motion_height=1080,flags=1;
    float motion_scale_x=-2.f,motion_scale_y=4.f;
};
int Fail(int rc,const char* message) {
    assert(rc==MZ_NR_UNAVAILABLE);
    if(!strcmp(message,"continuity: incompatible active rectangle")) return 1;
    assert(!strcmp(message,DlssNr::Continuity::RetryNormal));
    return 2;
}
int check(Session* s, Info i, Job& next, nr::renodx::Settings reno={}, Desc cd={}, Desc md={2560,1440,34}){
    const Info* info=&i;
    const bool keep=true,temporal=true,renodx=true,linear=s->net.linear,blittable=true;
    const auto key=s->net;
    const UINT drsMode=1;
    const UINT w=std::min(info->color_width,cd.Width),h=std::min(info->color_height,cd.Height);
    const UINT motionW=std::min(info->motion_width?info->motion_width:w,md.Width);
    const UINT motionH=std::min(info->motion_height?info->motion_height:h,md.Height);
    nr::Controls model;
    Format mf{4};
    Geometry g;
    g.colourFormat=cd.Format;
    next={};
@REQUEST@
@CAPACITY@
    const bool depth=false; // always omit the actual crop depth upload
@RETAIN@
@FINAL@
@SCALE@
@PATH@
    return 0;
}
int main(){
    Session s;
    auto& g=s.geometry;
    g.width=1708;g.height=960;g.motionWidth=2560;g.motionHeight=1440;
    g.motionFormat=34;g.colourFormat=10;
    s.input.buffer=handle<VkBuffer>(1);s.motionBuffer.buffer=handle<VkBuffer>(2);
    s.colourImage.image=handle<VkImage>(3);s.motionImage.image=handle<VkImage>(4);
    s.colourFootprint.vk.bufferRowLength=1728;s.colourFootprint.bytes=1728ull*960*8;
    s.motionFootprint.vk.bufferRowLength=2560;s.motionFootprint.bytes=2560ull*1440*4;
    assert(s.MayKeep());
    g.bucketed=true;
    assert(!s.MayKeep());
    s.motionScaled.image=handle<VkImage>(5);
    assert(s.MayKeep());
    for(bool* flag : {&s.building,&s.buildDone,&s.prepared,&s.failed,&s.deviceLost,&s.infoBuilding,
                      &s.orphaned,&s.untrackedProducer,&s.geometryHold.active,&g.firstPass}){
        *flag=true; assert(!s.MayKeep()); *flag=false;
    }
    for(auto* mutex : {&s.buildMutex,&s.jobMutex}){
        std::lock_guard guard(*mutex);
        std::thread contender([&]{assert(!s.MayKeep());});
        contender.join();
    }
    s.retiredGen=0;assert(!s.MayKeep());s.retiredGen=1;
    s.job.state=0;assert(!s.MayKeep());s.job.state=MZ_NR_JOB_RETIRED;
    s.job.enqueued=false;assert(!s.MayKeep());s.job.enqueued=true;
    s.job.origin={0,0};assert(!s.MayKeep()); // submitted passthrough
    s.job.origin={43,0};assert(!s.MayKeep()); // missing answer
    s.job.origin={43,42};assert(!s.MayKeep()); // previous frame
    s.job.origin={43,43};assert(s.MayKeep());
    s.vram.used=14360*MiB;s.alternate.result=true;s.reclaim=221184000;
    s.vram.known=false;assert(!s.KeepBudget(true)&&!s.KeepBudget(false)&&s.alternate.result);s.vram.known=true;
    assert(s.KeepBudget(true)&&s.alternate.result);
    auto reads=s.vram.reads;
    assert(s.KeepBudget(false) && !s.alternate.result && s.vram.reads==reads+2);
    s.vram.used=14360*MiB;s.alternate.result=true;s.reclaim=0;
    assert(!s.KeepBudget(false) && !s.alternate.result && s.floatCache.pressureEvictions==2);
    s.vram.used=11000*MiB;s.hooks.vramBudgetMb=12000;
    assert(!s.KeepBudget(true)&&!s.KeepBudget(false));s.hooks.vramBudgetMb=0;

    Job j;Info i;
    g.bucketed=false;
    for (UINT fmt : {28u,87u}) {
        Desc cd{};
        g.colourFormat=cd.Format=fmt;
        s.net.format=fmt==28 ? VK_FORMAT_R8G8B8A8_UNORM : VK_FORMAT_B8G8R8A8_UNORM;
        assert(!s.MayKeep() && check(&s,{},j,{},cd)==2); // A forced-linear UNORM session is unsafe.
        s.net.linear=false;
        assert(s.MayKeep() && !check(&s,{},j,{},cd) && j.motionPath==Job::Uploaded);
        g.depthFormat=41; // retired storage may stay, no crop depth copy
        assert(s.MayKeep() && !check(&s,{},j,{},cd));
        s.net.renodx=false;
        assert(!s.MayKeep());
        s.net.renodx=true;
        g.depthFormat=16;
        assert(!s.MayKeep());
        g.depthFormat=0;
        s.net.sourceEncoding=1; assert(!s.MayKeep()); s.net.sourceEncoding=0;
        cd.Format=fmt==28 ? 87 : 28;
        assert(check(&s,{},j,{},cd)==2);
        for (UINT bad : {0u,10u,24u,26u,27u,29u,88u,90u,91u}) {
            g.colourFormat=cd.Format=bad;
            assert(!s.MayKeep() && check(&s,{},j,{},cd)==2);
        }
        g.colourFormat=10;
        s.net.linear=true;
        s.net.format=VK_FORMAT_R16G16B16A16_SFLOAT;
    }
    assert(!check(&s,i,j)&&j.motionPath==Job::Uploaded);
    assert(j.motionScaleX==-2.f/2560 && j.motionScaleY==4.f/1080*.75f);
    i.motion_height=1440;assert(check(&s,i,j)==2);
    i.motion_height=1080;i.motion_width=0;assert(check(&s,i,j)==1);
    i={};i.motion_scale_x=NAN;assert(check(&s,i,j)==1);
    i={};i.motion_scale_y=INFINITY;assert(check(&s,i,j)==1);
    i={};i.motion_scale_x=0;assert(check(&s,i,j)==1);
    i={};i.motion_height=1441;assert(check(&s,i,j)==1);
    Desc md{2560,1440,34};
    md.SampleDesc.Count=2;assert(check(&s,{},j,{},{},md)==1);
    md.SampleDesc.Count=1;md.DepthOrArraySize=2;assert(check(&s,{},j,{},{},md)==1);
    s.activeResultDesc.Width=1920;assert(check(&s,{},j)==2);s.activeResultDesc.Width=2560;
    bool native=false;
    auto valid=[&]{return s.KeepPlanes(1708,720,2560,1080,native);};
    assert(valid()&&native);
    s.motionFootprint.bytes--;assert(!valid());s.motionFootprint.bytes++;
    s.motionFootprint.vk.bufferOffset=1;assert(!valid());s.motionFootprint.vk.bufferOffset=0;
    s.colourFootprint.vk.bufferRowLength=1707;assert(!valid());s.colourFootprint.vk.bufferRowLength=1728;
    s.motionImage.image=s.colourImage.image;assert(!valid());s.motionImage.image=handle<VkImage>(4);
    s.motionBuffer.buffer=s.input.buffer;assert(!valid());s.motionBuffer.buffer=handle<VkBuffer>(2);
    assert(!s.KeepPlanes(1708,720,2561,1080,native));
    assert(!s.KeepPlanes(1708,720,2560,1081,native));
    assert(!s.KeepPlanes(1708,720,0,1080,native));
    g.bucketed=true;g.colourWidth=2560;g.colourHeight=1440;
    s.motionScaled.image=s.motionImage.image;assert(!valid());s.motionScaled.image=handle<VkImage>(5);
    assert(!check(&s,{},j)&&j.motionPath==Job::Uploaded);
    i={};i.motion_height=1440;
    assert(!check(&s,i,j)&&j.motionPath==Job::Rescaled&&j.motionScaleY==4.f/1440*.75f);
    i.motion_width=1708;i.motion_height=720;
    assert(!check(&s,i,j)&&j.motionPath==Job::Padded&&j.motionScaleY==4.f/720*.75f);
    assert(!s.bucket.motionWidth&&!s.bucket.motionHeight);
    auto& rt=s.runtimeStorage;
    nr::renodx::Settings rs;
    rs.frame_reuse=true;
    assert(check(&s,{},j,rs)==2);
    rt.reuse=true;
    rt.reuseKey=Runtime::ReuseKey{2,2,1708,960,2560,1440,1,1,s.net.format,s.motionVk,VK_FORMAT_UNDEFINED,false};
    auto& key=*rt.reuseKey;
    assert(!check(&s,{},j,rs)&&j.motionPath==Job::Uploaded);
    assert(check(&s,{},j)==2);
    assert(check(&s,i,j,rs)==2); // no switching an existing high-resolution reuse stage to a DRS grid
    key.motionWidth=1708;key.motionHeight=960;
    assert(!check(&s,i,j,rs)&&j.motionPath==Job::Padded);
    assert(!check(&s,{},j,rs)&&j.motionPath==Job::Rescaled);
    i={};i.flags=0;assert(check(&s,i,j,rs)==2);
    for(UINT mode=0;mode<=4;mode++)for(UINT passes=1;passes<=4;passes++){
        rs.frame_reuse_mode=key.mode=mode;rs.passes=passes;
        assert((check(&s,{},j,rs)==0)==(mode==2||(mode==1&&passes==1)));
    }
    rs.frame_reuse_mode=key.mode=2;rs.passes=1;
    key.period++;assert(check(&s,{},j,rs)==2);key.period--;
    key.scrgb=true;assert(check(&s,{},j,rs)==2);key.scrgb=false;
    key.motion=VK_FORMAT_UNDEFINED;assert(check(&s,{},j,rs)==2);key.motion=s.motionVk;
    key.depthWidth=2560;assert(check(&s,{},j,rs)==2);key.depthWidth=1;
    s.vk.frameReuseShaders=false;assert(check(&s,{},j,rs)==2);s.vk.frameReuseShaders=true;
    // The active Interleaved pair owns its histories. A stale FR stage or key cannot be
    // treated like an idle configuration. Once neither exists, valid motion is mandatory.
    rs.passes_mode=1;
    s.job.reno=rs;
    assert(check(&s,{},j,rs)==2);
    rt.reuse=false;
    assert(check(&s,{},j,rs)==2);
    rt.reuseKey.reset();
    for (unsigned path:{0u,1u,3u,4u}) {
        s.infoPassPath=path;
        assert(check(&s,{},j,rs)==2); // no model, regular, vector fallback, Frame Reuse
    }
    s.infoPassPath=2;
    assert(!check(&s,{},j,rs));
    rt.reuse=true;
    assert(check(&s,{},j,rs)==2);
    rt.reuse=false;
    for (bool requested : {false,true}) for (UINT mode=0;mode<4;mode++) {
        rs.frame_reuse=requested;
        rs.frame_reuse_mode=mode;
        s.job.reno=rs;
        assert((check(&s,{},j,rs)==0)==(!requested||mode==1||mode==2));
        if (requested && (mode==0||mode==3)) continue;
        Info missing;
        missing.flags=0;
        assert(check(&s,missing,j,rs)==2);
        auto changed=rs;
        changed.fast_interleaved_preset=1;assert(check(&s,{},j,changed)==2);
        changed=rs;changed.fast_interleaved_passes=3;assert(check(&s,{},j,changed)==2);
        changed=rs;changed.nr_enabled=false;assert(check(&s,{},j,changed)==2);
        s.job.reno.fast_method=1;assert(check(&s,{},j,rs)==2);s.job.reno=rs;
        s.job.reno.fast_interleaved_passes=4;assert(check(&s,{},j,rs)==2);s.job.reno=rs;
        s.job.reuseGuidesValid=false;assert(check(&s,{},j,rs)==2);s.job.reuseGuidesValid=true;
        s.job.motionHeight=0;assert(check(&s,{},j,rs)==2);s.job.motionHeight=1440;
        s.job.terminalImage=true;assert(check(&s,{},j,rs)==2);s.job.terminalImage=false;
        assert(!check(&s,{},j,rs));
    }
    s.job.reno={};
    g.width=1920;g.height=1080;s.colourFootprint.vk.bufferRowLength=1920;
    s.colourFootprint.bytes=1920ull*1080*8;
    for(UINT n=0;n<1000000;n++){
        i=n%2 ? Info{1680,945,2240,1260}:Info{1440,1080,1920,1440};
        assert(!check(&s,i,j)&&j.motionPath==Job::Uploaded);
        assert(j.motionScaleX==(-2.f/float(i.motion_width))*(float(i.color_width)/g.width));
        assert(j.motionScaleY==(4.f/float(i.motion_height))*(float(i.color_height)/g.height));
        assert(!s.bucket.motionWidth&&!s.bucket.motionHeight);
    }
    puts("PASS keep217: exact and DRS guides, reuse keys, pressure, retirement, 1000000 two-axis/width cuts");
}
"""
for name, start, end in (
    ('GEOMETRY', 'struct Geometry\n{', "// A file's bytes;"),
    ('REUSEKEY', '    struct ReuseKey\n', '    std::optional<ReuseKey> reuseKey;'),
    ('MAYKEEP', '    bool MayKeep()', '    // Baseline allowance for frame buffers.'),
    ('REQUEST', '            bool nativeCrop = false;', '            else if (reserve)'),
    ('CAPACITY', '            if (!g.bucketed)\n', '            // A frame without vectors'),
    ('RETAIN', '            // Likewise a frame without depth', '            // Neither a network nor buffers'),
    ('FINAL', '            if (keep && (!(key == s->net)', '            s->CheckAlternate(key, g, reserve);'),
    ('SCALE', '                next.motionScaleX = info->motion_scale_x', '                // A frame may keep'),
    ('PATH', '                if (keep)\n                {\n                    next.motionScaleX *=', '                next.reset = '),
):
    cpp = cpp.replace('@'+name+'@', cut(start, end))

with tempfile.TemporaryDirectory() as tmp:
    exe=Path(tmp)/'keep217'
    subprocess.run(['g++','-std=c++20','-O2','-pthread','-Werror','-Wall','-Wextra','-Wno-missing-field-initializers','-no-pie',
                    '-fsanitize=address,undefined','-fno-sanitize-recover=all','-I'+str(runtime),'-I'+str(core),
                    '-I'+os.environ.get('LEMMYLEVNI_VULKAN_HEADERS','/usr/include'),
                    '-x','c++','-','-o',str(exe)],input=cpp,text=True,check=True)
    subprocess.run([str(exe)],check=True)
