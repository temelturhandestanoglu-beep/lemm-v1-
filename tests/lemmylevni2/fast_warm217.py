"""Check the real RenoDX recording path on the Vulkan stub. No rendering or timing claims."""
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile

here = Path(__file__).resolve().parent
root = here.parents[1]
core = root / "third_party/mochizuki/windows/src/core"
stage = core / "nr_renodx.cpp"
runtime = root / "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp"
cpp = r"""
#include "nr_renodx.hpp"
#include "nr_log.hpp"
#include "nr_gpu_completion.hpp"
#include <cassert>
#include <set>
#include <cstdlib>
#include <cstdio>
#include <cstring>
#define vkCreateComputePipelines stubCreate
#define vkCreateImage stubImage
#define vkDestroyImage stubFreeImage
#define vkDestroyPipeline stubDestroy
#define vkCmdBindPipeline stubBind
#include "vk_stub.cpp"
#undef vkCreateComputePipelines
#undef vkDestroyPipeline
#undef vkCreateImage
#undef vkDestroyImage
#undef vkCmdBindPipeline
using namespace nr::renodx;
static std::atomic<bool> stop{};
static unsigned builds, images, nontrivial, fail, interrupt, traces, special, errors;
static std::set<VkPipeline> live;
static std::set<VkImage> allocated;
extern "C" {
VkResult vkCreateComputePipelines(VkDevice d,VkPipelineCache c,uint32_t n,const VkComputePipelineCreateInfo* info,
                                  const VkAllocationCallbacks* a,VkPipeline* out){
    assert(n==1);
    auto r=stubCreate(d,c,n,info,a,out);
    assert(live.insert(*out).second);
    if (++builds==interrupt) stop=true;
    return builds==fail?VK_ERROR_OUT_OF_DEVICE_MEMORY:r;
}
void vkDestroyPipeline(VkDevice,VkPipeline p,const VkAllocationCallbacks*) {assert(live.erase(p)==1);}
void vkCmdBindPipeline(VkCommandBuffer,VkPipelineBindPoint,VkPipeline p) {assert(live.count(p));}
VkResult vkCreateImage(VkDevice d,const VkImageCreateInfo* ci,const VkAllocationCallbacks* a,VkImage* out){
    auto r=stubImage(d,ci,a,out);
    ++images;
    if (ci->extent.width>1 || ci->extent.height>1) ++nontrivial;
    assert(allocated.insert(*out).second);
    return r;
}
void vkDestroyImage(VkDevice,VkImage im,const VkAllocationCallbacks*) {assert(allocated.erase(im)==1);}
VkResult vkCreateBuffer(VkDevice,const VkBufferCreateInfo*,const VkAllocationCallbacks*,VkBuffer* b){
    *b=fresh<VkBuffer>(); return VK_SUCCESS;
}
void vkDestroyBuffer(VkDevice,VkBuffer,const VkAllocationCallbacks*){}
void vkGetBufferMemoryRequirements(VkDevice,VkBuffer,VkMemoryRequirements* r){*r={65536,256,1};}
VkResult vkBindBufferMemory(VkDevice,VkBuffer,VkDeviceMemory,VkDeviceSize){return VK_SUCCESS;}
void vkCmdFillBuffer(VkCommandBuffer,VkBuffer,VkDeviceSize,VkDeviceSize,uint32_t){}
VkResult vkMapMemory(VkDevice,VkDeviceMemory,VkDeviceSize,VkDeviceSize,VkMemoryMapFlags,void** p){
    static float probe[64]{}; *p=probe; return VK_SUCCESS;
}
void vkUnmapMemory(VkDevice,VkDeviceMemory){}
VkResult vkFreeDescriptorSets(VkDevice,VkDescriptorPool,uint32_t,const VkDescriptorSet*){return VK_SUCCESS;}
void vkCmdCopyImageToBuffer(VkCommandBuffer,VkImage,VkImageLayout,VkBuffer,uint32_t,const VkBufferImageCopy*){}
}
int main(){
    nr::set_log_sink([](const char* line){
        if(!std::strstr(line, "RenoDX pipeline name=")) return;
        assert(std::strstr(line, " step=") && std::strstr(line, " cpu_us=") && std::strstr(line, " result="));
        ++traces;
        if (!std::strstr(line, " step=-1 ")) ++special;
        if (std::strstr(line, " result=-")) ++errors;
    });
    nr::HostDevice host{};
    host.device=fresh<VkDevice>(); host.physical=fresh<VkPhysicalDevice>();
    StageConfig cfg{};
    cfg.width=cfg.nr_width=2128; cfg.height=cfg.nr_height=1200;
    cfg.shaders="."; cfg.frame_format=VK_FORMAT_R8G8B8A8_UNORM;
    StageFrame sf;
    sf.colour.image=fresh<VkImage>(); sf.colour.width=cfg.width; sf.colour.height=cfg.height;
    sf.colour.usage=VK_IMAGE_USAGE_SAMPLED_BIT; sf.colour.format=cfg.frame_format; sf.output=sf.colour;
    sf.motion=sf.colour; sf.motion.image=fresh<VkImage>(); sf.motion.format=VK_FORMAT_R16G16_SFLOAT;
    sf.motion_scale_x=sf.motion_scale_y=1;
    auto options=cfg.settings;
    options.passes_mode=1; options.fast_method=0; options.fast_interleaved_passes=2; options.fast_interleaved_preset=2;
    auto draw=[&](Stage& stage, bool mv) {
        sf.fast_motion_available=mv;
        unsigned calls=0;
        stage.record(fresh<VkCommandBuffer>(),sf,[&](auto,auto&,auto&,auto){++calls;});
        assert(stage.facts().interleaved==mv);
        assert(stage.pass_path()==(mv ? 2u : 3u));
        return calls;
    };
    {
        Stage stage(host,cfg);
        const auto first=images, cold=builds;
        assert(stage.prepare_fast(stop,false));
        assert(images==first);
        auto warm=builds;
        stage.set(options);
        assert(draw(stage,true)==2);
        std::printf("first Interleaved frame: %u newly built pipelines\n",builds-warm);
        std::fflush(stdout);
        assert(builds==warm);
        assert(draw(stage,true)==1);
        const auto before=nontrivial;
        assert(draw(stage,false)==1);
        assert(nontrivial==before); // mode 10 only uses P and N, no full-sized filter intermediates
        assert(builds==warm && cold+10+5==warm); // the pair's ten and Sade's five pipelines
        // The ABI's legacy fallback and Sade share the input. Switching never builds a pipeline.
        for (unsigned i=0;i<64;i++) {
            auto test=options;
            test.fast_sade=i%2 ? 0u : 3u;
            stage.set(test);
            assert(draw(stage,true)==2 && stage.sade_active()==test.fast_sade && builds==warm);   // (a fresh start of both slots)
            assert(draw(stage,true)==1 && stage.sade_active()==test.fast_sade && builds==warm);
        }
        stage.set(options);
        assert(draw(stage,false)==1);
        auto initial=images;
        for(unsigned i=0;i<128;i++) {
            assert(draw(stage,true)==2); // missing vectors must not preserve temporal history
            assert(draw(stage,false)==1);
        }
        assert(builds==warm && images==initial);
        for (unsigned gap : {2u, 3u, 8u, 32u, 63u}) {
            for (unsigned i=1;i<gap;i++) assert(draw(stage,false)==1);
            assert(draw(stage,true)==2);
            for (unsigned i=1;i<gap;i++) assert(draw(stage,true)==1);
            assert(draw(stage,false)==1);
            assert(images==initial && builds==warm);
        }
        bool done=false;
        {
            auto pending=std::make_shared<nr::gpu::Recording>();
            nr::gpu::Scope inFlight(pending);
            assert(draw(stage,true)==2);
            pending->submitted([&]{return done;},true);
            pending->seal();
        }
        const auto active=allocated.size();
        for(unsigned i=0;i<70;i++) assert(draw(stage,false)==1);
        assert(allocated.size()==active);
        done=true;
        assert(draw(stage,false)==1 && allocated.size()<active);
        assert(draw(stage,true)==2);
        assert(images>initial && builds==warm);
    }
    assert(live.empty() && allocated.empty());
    {
        Stage stage(host,cfg);
        auto start=builds;
        auto startLive=live.size();
        assert(!stage.prepare_fast(stop,false,false) && builds==start);
        setenv("LEMMY_217_FAST_WARMUP","0",1);
        assert(!stage.prepare_fast(stop,false) && builds==start);
        unsetenv("LEMMY_217_FAST_WARMUP");
        interrupt=start+2;
        assert(!stage.prepare_fast(stop,false) && stop && builds==interrupt && live.size()==startLive);
        stop=false;
        fail=builds+3;
        assert(!stage.prepare_fast(stop,false) && builds==fail && live.size()==startLive);
        assert(stage.prepare_fast(stop,true));
        auto ready=builds;
        assert(stage.prepare_fast(stop,true) && ready==builds);
        stage.set(options);
        assert(draw(stage,true)==2 && builds==ready);
    }
    assert(live.empty() && allocated.empty());
    {
        Stage stage(host,cfg);
        fail=builds+3;
        assert(!stage.prepare_fast(stop,false));
        stage.set(options);
        assert(draw(stage,true)==2); // lazy path can recover after partial specialization failure
    }
    assert(live.empty() && allocated.empty());
    // A plain single-pass session can switch in place without a network rebuild.
    // Its first use pays for the programs once. A 2 -> 1 replacement gets them on the builder.
    auto normal=[&](Stage& stage, unsigned n) {
        auto regular=cfg.settings;
        regular.passes=n;
        stage.set(regular);
        unsigned calls=0;
        stage.record(fresh<VkCommandBuffer>(),sf,[&](auto,auto&,auto&,auto){++calls;});
        assert(calls==n && stage.pass_path()==1);
    };
    {
        Stage plain(host,cfg);
        assert(!plain.prepare_fast(stop,false,false));
        normal(plain,1);
        plain.set(options);
        auto start=builds;
        assert(draw(plain,true)==2 && builds==start+9);
        const auto created=images;
        for (unsigned i=0;i<128;i++) {
            normal(plain,1);
            plain.set(options);
            assert(draw(plain,true)==2 && builds==start+9 && images==created);
        }
    }
    {
        Stage plain(host,cfg);
        setenv("LEMMY_217_FAST_WARMUP","1",1);
        assert(plain.prepare_fast(stop,false,false));
        unsetenv("LEMMY_217_FAST_WARMUP");
        auto ready=builds;
        normal(plain,1);
        plain.set(options);
        assert(draw(plain,true)==2 && builds==ready);
    }
    {
        Stage original(host,cfg);
        normal(original,2);
        Stage replacement(host,cfg);
        assert(replacement.prepare_fast(stop,false));
        auto ready=builds;
        normal(original,2);
        normal(replacement,1);
        replacement.set(options);
        assert(draw(replacement,true)==2 && builds==ready);
        auto disabled=options;
        disabled.nr_enabled=false;
        replacement.set(disabled);
        replacement.record(fresh<VkCommandBuffer>(),sf,[](auto,auto&,auto&,auto){assert(false);});
        assert(replacement.pass_path()==1);
    }
    assert(live.empty() && allocated.empty());
    {
        // 2.1.19's option, on when the session starts: its programs are ready with the pair's, and the first frame builds none.
        auto on=cfg;
        on.settings=options;
        on.settings.fast_sade=4u;
        Stage stage(host,on);
        const auto cold=builds;
        assert(stage.prepare_fast(stop,false) && builds==cold+10+5);
        auto less=options, plain=options;
        less.fast_sade=4u;
        plain.fast_sade=3u;
        stage.set(less);
        assert(draw(stage,true)==2 && stage.sade_active()==4u && builds==cold+15);
        // Off and on again in the running game: Sade's own five programs once, then nothing more, and no image piles up.
        stage.set(plain);
        assert(draw(stage,true)==2 && stage.sade_active()==3u && builds==cold+20);
        for(unsigned i=0;i<70;i++) assert(draw(stage,true)==1);
        const auto held=allocated.size();
        for (unsigned i=0;i<64;i++) {
            stage.set(i%2 ? plain : less);
            assert(draw(stage,true)==2 && stage.sade_active()==(i%2 ? 3u : 4u) && builds==cold+20);
            assert(draw(stage,true)==1 && stage.sade_active()==(i%2 ? 3u : 4u));
        }
        for(unsigned i=0;i<70;i++) assert(draw(stage,true)==1);
        assert(allocated.size()==held && builds==cold+20);
    }
    assert(live.empty() && allocated.empty());
    const char* trace = std::getenv("LEMMY_217_TRACE");
    if(trace && std::strcmp(trace, "1")==0) assert(traces==builds && special>0 && errors==2);
    else assert(!traces);
    std::printf("PASS pipeline trace %u / %u builds, specialized=%u, injected errors=%u\n",traces,builds,special,errors);
    std::puts("PASS warm, retry, cancel, 1 -> fast, 2 -> 1 -> fast, 128 live toggles, retained in-flight images");
}
"""
code = runtime.read_text()
point = code.index("pipelines.Finish();")
ready = code.index("made->reno->prepare_fast(", point)
assert code.index("lock.unlock();", point) < ready < code.index("built = std::move(made);", ready)
assert "fast || replacing" in code[ready:ready+90]

with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    text = stage.read_text()
    sade = re.findall(r'"(il_sade[0-9]?(?:_ghost)?(?:_ga)?)"', text)
    assert sorted(sade) == ['il_sade', 'il_sade_ga', 'il_sade_ghost', 'il_sade_ghost_ga']
    for shader in re.findall(r'load\([^\n]*?, "([a-z0-9_]+)",', text) + sade:
        (work / f'renodx_{shader}.spv').write_bytes(struct.pack("<5I", 0x07230203, 0, 0, 0, 0))
    (work / 'test.cpp').write_text(cpp)
    subprocess.run(['g++', '-O0', '-std=c++20', '-fno-sanitize-recover=all', '-fsanitize=address,undefined',
                    '-no-pie', '-I', os.environ['LEMMYLEVNI_VULKAN_HEADERS'], '-I', str(core),
                    '-I', str(here / 'frame_reuse_anchor'), str(stage), 'test.cpp', '-o', 'test'],
                   check=True, cwd=work)
    env = {k:v for k,v in os.environ.items() if not k.startswith(('NR_', 'LEMMY_'))}
    subprocess.run(['./test'], cwd=work, check=True, env=env)
    subprocess.run(['./test'], cwd=work, check=True, env=dict(env, LEMMY_217_TRACE='1'))

subprocess.run(['python3', '-I', '-B', here/'vulkan217.py'], check=True)
