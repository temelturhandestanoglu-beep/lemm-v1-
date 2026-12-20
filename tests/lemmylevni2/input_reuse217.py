"""Actual bridge image owner and RenoDX stage. Count Vulkan objects and enforce lifetime boundaries."""
from pathlib import Path
import os
import re
import struct
import subprocess
import tempfile

here = Path(__file__).resolve().parent
root = here.parents[1]
core = root / 'third_party/mochizuki/windows/src/core'
stage = core / 'nr_renodx.cpp'
runtime = (root / 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp').read_text(encoding='utf-8-sig')
image = runtime[runtime.index('constexpr VkImageUsageFlags kImageUsage'):runtime.index('void ImageBarrier(')]
assert 'vkDestroyImageView(device, sampled.view' in image and 'sf.stable_colour = colourImage.Sampled' in runtime
assert 'sf.fast_headroom_bytes = job.fastRoom;' in runtime and 'job.fastSample < 250' in runtime
fixture = (here / 'fast_warm217.py').read_text().split('cpp = r"""')[1].split('    auto draw=')[0]
cpp = fixture.replace('#include "vk_stub.cpp"', r"""
#include <utility>
#include <map>
#include "nr_bridge_sets217.hpp"
#define vkCreateImageView stubView
#define vkDestroyImageView stubFreeView
#define vkCreateDescriptorPool stubPool
#define vkResetDescriptorPool stubReset
#define vkAllocateDescriptorSets stubAllocate
#define vkUpdateDescriptorSets stubWrite
#include "vk_stub.cpp"
#undef vkCreateImageView
#undef vkDestroyImageView
#undef vkCreateDescriptorPool
#undef vkResetDescriptorPool
#undef vkAllocateDescriptorSets
#undef vkUpdateDescriptorSets
static unsigned views, allocations, writes, resets;
static bool noView, noPool, noSet;
static VkDescriptorPool primary{};
static std::map<VkImageView,VkImage> liveViews;
extern "C" {
VkResult vkCreateImageView(VkDevice d,const VkImageViewCreateInfo* c,const VkAllocationCallbacks* a,VkImageView* out){
    if(noView){noView=false;return VK_ERROR_OUT_OF_DEVICE_MEMORY;}
    ++views;
    auto r=stubView(d,c,a,out);
    assert(liveViews.emplace(*out,c->image).second);
    return r;
}
void vkDestroyImageView(VkDevice d,VkImageView v,const VkAllocationCallbacks* a){
    assert(liveViews.erase(v)==1);
    stubFreeView(d,v,a);
}
VkResult vkCreateDescriptorPool(VkDevice d,const VkDescriptorPoolCreateInfo* c,const VkAllocationCallbacks* a,VkDescriptorPool* out){
    if(c->maxSets==nr::renodx::BridgeSets217::limit && noPool){noPool=false;return VK_ERROR_OUT_OF_DEVICE_MEMORY;}
    auto result=stubPool(d,c,a,out);
    if(c->maxSets==nr::renodx::BridgeSets217::limit)primary=*out;
    return result;
}
VkResult vkResetDescriptorPool(VkDevice d,VkDescriptorPool p,VkDescriptorPoolResetFlags f){
    if(p==primary)++resets;
    return stubReset(d,p,f);
}
VkResult vkAllocateDescriptorSets(VkDevice d,const VkDescriptorSetAllocateInfo* i,VkDescriptorSet* out){
    if(i->descriptorPool==primary && noSet){noSet=false;return VK_ERROR_OUT_OF_POOL_MEMORY;}
    allocations+=i->descriptorSetCount;
    return stubAllocate(d,i,out);
}
void vkUpdateDescriptorSets(VkDevice d,uint32_t n,const VkWriteDescriptorSet* p,uint32_t q,const VkCopyDescriptorSet* r){
    ++writes;stubWrite(d,n,p,q,r);
}
}
struct Vulkan {VkDevice device; uint32_t MemoryType(uint32_t,VkMemoryPropertyFlags){return 0;}};
static void VkCheck(VkResult r,const char*){assert(r==VK_SUCCESS);}
@IMAGE@
""").replace('@IMAGE@',image).replace('assert(allocated.erase(im)==1);',
    'for(auto [v,i]:liveViews) assert(i!=im); assert(allocated.erase(im)==1);')
cpp += r"""
    cfg.settings=options;
    sf.depth_gain_only=true;
    Vulkan vk{host.device};
    Image rgb{},mv{},z{};
    auto plane=[&](Image& im,nr::ColourFrame& f,VkFormat fmt){
        im.Create(vk,fmt,cfg.width,cfg.height);
        f=sf.colour; f.image=im.image; f.format=fmt;
    };
    plane(rgb,sf.colour,VK_FORMAT_R8G8B8A8_UNORM);sf.output=sf.colour;
    plane(mv,sf.motion,VK_FORMAT_R16G16_SFLOAT);
    const auto draw=[&](Stage& st) {
        unsigned n=0;
        const auto output=st.record_for_readback(fresh<VkCommandBuffer>(),sf,
            [&](unsigned,auto&,auto&,bool){++n;});
        assert(output && (n==1||n==2));
        return st.facts();
    };
    for(bool stable:{false,true}) {
        Stage st(host,cfg);assert(st.prepare_fast(stop,false));
        const auto assign=[&](){
            if(!stable)return;
            sf.stable_colour=rgb.Sampled(vk.device,sf.colour);
            sf.stable_motion=mv.Sampled(vk.device,sf.motion);
            assert(sf.stable_colour.view && sf.stable_motion.view);
        };
        for(unsigned i=0;i<128;++i){assign();assert(draw(st).stable_inputs==stable);}
        unsigned v=views,a=allocations,w=writes, hits=0;
        for(unsigned i=0;i<1000;++i){
            assign();
            auto f=draw(st);
            hits+=f.descriptor_hits;
            assert(f.stable_inputs==stable);
        }
        std::printf("INPUT217 stable=%d, 1000 valid frames, views=%u, alloc=%u, writes=%u, hits=%u\n",
                    int(stable),views-v,allocations-a,writes-w,hits);
        if(!stable){assert(views-v==2000 && allocations-a>=1000 && writes-w>=1000 && !hits);continue;}
        assert(v==views && a==allocations && w==writes && hits>=1000);
        ++sf.stable_motion.serial; // recycled image and view handle
        assert(!draw(st).descriptor_hits);
        sf.stable_motion.format=VK_FORMAT_R32_SFLOAT;
        assert(!draw(st).stable_inputs);assign();
        sf.stable_colour.image=sf.motion.image;
        assert(!draw(st).stable_inputs);assign();
        sf.stable_motion.serial=0;
        assert(!draw(st).stable_inputs);assign();
        sf.stable_motion.view={};
        assert(!draw(st).stable_inputs);assign();
        plane(z,sf.depth,VK_FORMAT_R32_SFLOAT);
        auto strong=options;strong.fast_strength=3;st.set(strong);
        assert(!draw(st).stable_inputs);
        sf.stable_depth=z.Sampled(vk.device,sf.depth);
        assert(draw(st).stable_inputs);
        sf.depth={};sf.stable_depth={};st.set(options);
        assert(draw(st).stable_inputs);
    }
    for(bool fail:{false,true}){
        Stage st(host,cfg);
        noPool=!fail;noSet=fail;
        assert(draw(st).stable_inputs && !noPool && !noSet);
        for(unsigned i=0;i<75;++i)assert(draw(st).stable_inputs);
        assert(draw(st).descriptor_hits);
    }
    {
        Stage st(host,cfg);
        bool done=false;
        auto pending=std::make_shared<nr::gpu::Recording>();
        {
            nr::gpu::Scope scope(pending);
            draw(st);
            pending->submitted([&]{return done;},true);pending->seal();
        }
        const auto before=resets;
        for(int i=0;i<190;++i){
            sf.stable_colour.serial+=5;
            assert(!draw(st).descriptor_hits);
        }
        assert(resets==before);
        done=true;
        for(int i=0;i<12;++i)draw(st);
        assert(resets>before && draw(st).descriptor_hits);
    }
    auto former=sf.stable_motion.serial;
    mv.Release(vk.device);
    plane(mv,sf.motion,VK_FORMAT_R16G16_SFLOAT);
    assert(mv.Sampled(vk.device,sf.motion).serial!=former);
    mv.Release(vk.device);
    plane(mv,sf.motion,VK_FORMAT_R16G16_SFLOAT);
    noView=true;
    assert(!mv.Sampled(vk.device,sf.motion).view && !noView);
    assert(!mv.Sampled(vk.device,sf.motion).view);
    sf.stable_motion={};sf.stable_colour=rgb.Sampled(vk.device,sf.colour);
    {Stage st(host,cfg);assert(!draw(st).stable_inputs);}
    mv.Release(vk.device);rgb.Release(vk.device);z.Release(vk.device);
    assert(allocated.empty() && live.empty() && liveViews.empty());
    std::puts("PASS INPUT217: real image owner, recycled handles, changes, pressure, failures, pending tickets");
}
"""
with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    for shader in re.findall(r'load\([^\n]*?, "([a-z0-9_]+)",', stage.read_text()):
        (work / f'renodx_{shader}.spv').write_bytes(struct.pack('<5I', 0x07230203, 0, 0, 0, 0))
    (work / 'test.cpp').write_text(cpp)
    subprocess.run(['g++', '-O0', '-std=c++20', '-fno-sanitize-recover=all', '-fsanitize=address,undefined',
                    '-no-pie', '-I', os.environ['LEMMYLEVNI_VULKAN_HEADERS'], '-I', str(core),
                    '-I', str(here / 'frame_reuse_anchor'), str(stage), 'test.cpp', '-o', 'test'],
                   check=True, cwd=work)
    subprocess.run(['./test'], cwd=work, check=True, env={k:v for k,v in os.environ.items() if not k.startswith(('NR_', 'LEMMY_'))})
