"""Exercise the real Fast 2 host on vk_stub. Counts allocations and dispatches, not GPU performance."""
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile

here = Path(__file__).resolve().parent
core = here.parents[1] / "third_party/mochizuki/windows/src/core"
stage = core / "nr_renodx.cpp"
probe = r"""
#include "nr_renodx.hpp"
#include "nr_log.hpp"
#include <cassert>
#include <set>
#include <cstdlib>
#include <cstdio>
#include <cstring>
#include <limits>
#define vkCreateImage createImage
#define vkDestroyImage destroyImage
#define vkCreateImageView createView
#define vkDestroyImageView destroyView
#define vkAllocateMemory allocateMemory
#define vkFreeMemory freeMemory
#define vkBindImageMemory bindImage
#define vkCmdPipelineBarrier barriers
#define vkCmdPushConstants pushConstants
#include "vk_stub.cpp"
#undef vkCreateImage
#undef vkDestroyImage
#undef vkCreateImageView
#undef vkDestroyImageView
#undef vkAllocateMemory
#undef vkFreeMemory
#undef vkBindImageMemory
#undef vkCmdPipelineBarrier
#undef vkCmdPushConstants
using namespace nr::renodx;
static std::atomic<bool> cancel{};
static float observed[2]{};
static std::set<VkImage> images;
static std::set<VkImageView> views;
static std::set<VkDeviceMemory> memory;
static unsigned failAt, interruptAt, made, nonCodec, transitioned, ring, flags[8];
extern "C" {
VkResult vkCreateImage(VkDevice d,const VkImageCreateInfo* c,const VkAllocationCallbacks* a,VkImage* im) {
    VkResult r=createImage(d,c,a,im);
    ++made;
    if (c->format!=VK_FORMAT_R8G8B8A8_UNORM) ++nonCodec;
    if (made==interruptAt) cancel=true;
    if (c->extent.width==2128 && c->extent.height==1200 &&
        (c->format==VK_FORMAT_R32G32_SFLOAT || c->format==VK_FORMAT_R16G16_SFLOAT)) ++ring;
    assert(images.insert(*im).second);
    return r;
}
void vkDestroyImage(VkDevice,VkImage im,const VkAllocationCallbacks*) {assert(images.erase(im)==1);}
VkResult vkAllocateMemory(VkDevice d,const VkMemoryAllocateInfo* c,const VkAllocationCallbacks* a,VkDeviceMemory* m) {
    if (failAt && made==failAt && failAt%3==0) return VK_ERROR_OUT_OF_DEVICE_MEMORY;
    auto r=allocateMemory(d,c,a,m);
    assert(memory.insert(*m).second);
    return r;
}
void vkFreeMemory(VkDevice,VkDeviceMemory m,const VkAllocationCallbacks*) {assert(memory.erase(m)==1);}
VkResult vkBindImageMemory(VkDevice,VkImage i,VkDeviceMemory m,VkDeviceSize) {
    assert(images.count(i) && memory.count(m));
    return failAt && made==failAt && failAt%3==1 ? VK_ERROR_OUT_OF_DEVICE_MEMORY : VK_SUCCESS;
}
VkResult vkCreateImageView(VkDevice d,const VkImageViewCreateInfo* c,const VkAllocationCallbacks* a,VkImageView* v) {
    if (failAt && made==failAt && failAt%3==2) return VK_ERROR_OUT_OF_DEVICE_MEMORY;
    auto r=createView(d,c,a,v);
    assert(views.insert(*v).second);
    return r;
}
void vkDestroyImageView(VkDevice,VkImageView v,const VkAllocationCallbacks*) {assert(views.erase(v)==1);}
void vkCmdPipelineBarrier(VkCommandBuffer,VkPipelineStageFlags,VkPipelineStageFlags,VkDependencyFlags,
                          uint32_t,const VkMemoryBarrier*,uint32_t,const VkBufferMemoryBarrier*,
                          uint32_t n,const VkImageMemoryBarrier* b) {
    for(unsigned i=0;i<n;i++) if (b[i].oldLayout==VK_IMAGE_LAYOUT_UNDEFINED) {
        assert(images.count(b[i].image)); ++transitioned;
    }
}
void vkCmdPushConstants(VkCommandBuffer,VkPipelineLayout,VkShaderStageFlags,uint32_t,uint32_t bytes,const void* input) {
    if (bytes==28) {
        uint32_t feed[7]; std::memcpy(feed,input,sizeof feed);
        if (feed[0]==2 && feed[5]==2128 && feed[6]==1200) std::memcpy(observed,feed+1,sizeof observed);
    }
    if (bytes!=96) return;
    uint32_t words[24];
    std::memcpy(words,input,sizeof words);
    if (words[0]==2128 && words[1]==1200 && words[8]<8 && words[10]==2) flags[words[8]]|=words[11];
}
VkResult vkCreateBuffer(VkDevice,const VkBufferCreateInfo*,const VkAllocationCallbacks*,VkBuffer* b) {
    *b=fresh<VkBuffer>(); return VK_SUCCESS;
}
void vkDestroyBuffer(VkDevice,VkBuffer,const VkAllocationCallbacks*){}
void vkGetBufferMemoryRequirements(VkDevice,VkBuffer,VkMemoryRequirements* r){*r={65536,256,1};}
VkResult vkBindBufferMemory(VkDevice,VkBuffer,VkDeviceMemory,VkDeviceSize){return VK_SUCCESS;}
void vkCmdFillBuffer(VkCommandBuffer,VkBuffer,VkDeviceSize,VkDeviceSize,uint32_t){}
VkResult vkMapMemory(VkDevice,VkDeviceMemory,VkDeviceSize,VkDeviceSize,VkMemoryMapFlags,void** p){
    static float data[64]{}; *p=data; return VK_SUCCESS;
}
void vkUnmapMemory(VkDevice,VkDeviceMemory){}
VkResult vkFreeDescriptorSets(VkDevice,VkDescriptorPool,uint32_t,const VkDescriptorSet*){return VK_SUCCESS;}
void vkCmdCopyImageToBuffer(VkCommandBuffer,VkImage,VkImageLayout,VkBuffer,uint32_t,const VkBufferImageCopy*){}
}

int main(int argc, char**) {
    nr::set_log_sink([](const char*){});
    nr::HostDevice host{};
    host.device=fresh<VkDevice>(); host.physical=fresh<VkPhysicalDevice>();
    StageConfig cfg{};
    cfg.width=cfg.nr_width=2128; cfg.height=cfg.nr_height=1200;
    cfg.shaders="."; cfg.frame_format=VK_FORMAT_R8G8B8A8_UNORM;
    auto s=cfg.settings;
    s.passes_mode=1; s.fast_method=0; s.fast_interleaved_passes=s.fast_interleaved_preset=2;
    StageFrame sf;
    sf.after_upscale=argc==1;
    sf.colour.image=fresh<VkImage>(); sf.colour.width=cfg.width; sf.colour.height=cfg.height;
    sf.colour.usage=VK_IMAGE_USAGE_SAMPLED_BIT; sf.colour.format=cfg.frame_format; sf.output=sf.colour;
    sf.motion=sf.colour; sf.motion.image=fresh<VkImage>(); sf.motion.format=VK_FORMAT_R16G16_SFLOAT;
    sf.motion_scale_x=sf.motion_scale_y=1;
    sf.depth=sf.colour; sf.depth.format=VK_FORMAT_R32_SFLOAT;
    const auto depth=fresh<VkImage>();
    const bool vectors=std::getenv("NR_IL_HIST") || std::getenv("NR_IL_VPREV");
    const unsigned count=vectors?29:25;
    // vk_stub reports exactly one MiB per image. Reject even one byte below the real requirement.
    const uint64_t budget=uint64_t(count)<<20;
    {
        Stage st(host,cfg);
        assert(!st.prepare_fast_images(cancel,budget));
        assert(st.prepare_fast(cancel,false));
        const auto initial=images.size(), m=memory.size(), v=views.size();
        auto clean=[&] {
            assert(!transitioned && images.size()==initial && memory.size()==m && views.size()==v);
        };
        setenv("NR_IL_PRESET","1",1);
        assert(!st.prepare_fast_images(cancel,budget));
        unsetenv("NR_IL_PRESET");
        assert(!st.prepare_fast_images(cancel,0));
        assert(!st.prepare_fast_images(cancel,budget-1));
        clean();
        for (unsigned i=1;i<=count;++i) {
            failAt=made+i;
            assert(!st.prepare_fast_images(cancel,budget)); failAt=0; clean();
            interruptAt=made+i;
            assert(!st.prepare_fast_images(cancel,budget) && cancel); cancel=false; interruptAt=0; clean();
        }
        ring=0;
        assert(st.prepare_fast_images(cancel,budget));
        assert(st.prepare_fast_images(cancel,budget));
        assert(!transitioned && images.size()==initial+count && ring==(vectors?4:0));
        auto draw=[&](bool mv,bool bound,bool used) {
            std::memset(flags,0,sizeof flags);
            sf.fast_motion_available=mv;
            st.set(s);
            unsigned calls=0;
            st.record(fresh<VkCommandBuffer>(),sf,[&](auto,auto&,auto&,bool reset){
                if (!mv && sf.motion.image) assert(reset);
                const auto n=st.network_motion();
                if (mv && !reset && (flags[0]&2u)) {
                    assert(n.history.image && n.history.width==cfg.width && n.history.height==cfg.height);
                    assert(n.use==(sf.depth_gain_only || !bound));
                    if (n.use) {
                        assert(n.motion.image && n.motion.width==1 && n.motion.height==1);
                        assert(n.motion.usage & VK_IMAGE_USAGE_SAMPLED_BIT);
                        assert(n.motion.format==VK_FORMAT_R16G16B16A16_SFLOAT);
                        assert(n.motion.image!=sf.motion.image && n.motion.image!=n.history.image);
                    }
                } else if (reset || !mv) assert(!n.use && !n.history.image);
                ++calls;
            });
            const auto f=st.facts();
            assert(f.il_depth_bound==bound && f.il_depth_used==used && f.interleaved==mv);
            assert(st.depth_path()==(used ? 2u : bound ? 1u : 0u));
            if (sf.depth_gain_only) {
                assert(!(flags[0] & (256u|512u|1073741824u)));
                assert(!(flags[4] & 67108864u) && !(flags[6] & 131072u));
                assert(bool(flags[1] & 0x80000000u)==used);
            } else {
                assert(!(flags[1] & 0x80000000u));
                assert(bool(flags[0]&512u)==used && bool(flags[6]&131072u)==used);
            }
            for (unsigned step : {0u,1u,4u,6u})
                assert(bool(flags[step] & 4096u)==(mv && calls==1 && (sf.depth_gain_only || !bound)));
            return calls;
        };
        sf.depth_gain_only=true;
        sf.depth.image=depth;
        const auto first=nonCodec; // RGBA8 decode/readback images are separate from Fast.
        assert(draw(true,false,false)==2); // 2.00 must ignore the optional guide.
        assert(nonCodec==first && transitioned>=count);
        assert(!st.prepare_fast_images(cancel,budget));
        s.fast_strength=3.f;
        assert(draw(true,true,false)==1);
        assert(draw(true,true,true)==1);
        sf.depth.image_width=2127;
        assert(draw(true,false,false)==1);
        sf.depth.image_width=2128;
        assert(draw(true,true,false)==1);
        sf.depth_inverted=true;
        assert(draw(true,true,false)==1);
        assert(draw(true,true,true)==1);
        sf.reset=true;
        assert(draw(true,true,false)==2); sf.reset=false;
        assert(draw(true,true,true)==1);
        sf.depth_gain_only=false;
        assert(draw(true,true,false)==1);
        assert(draw(true,true,true)==1);
        sf.depth.image={};
        assert(draw(true,false,false)==1);
        sf.depth.image=depth;
        assert(draw(true,true,false)==1);
        assert(draw(true,true,true)==1);
        sf.depth_gain_only=true;
        assert(draw(false,false,false)==1);
        for (float invalid : {std::numeric_limits<float>::infinity(),std::numeric_limits<float>::quiet_NaN(),
                              std::numeric_limits<float>::max()}) {
            sf.motion_scale_x=invalid; sf.fast_motion_available=true;
            st.record(fresh<VkCommandBuffer>(),sf,[](auto,auto&,auto&,bool reset){assert(reset);});
            assert(st.pass_path()==3 && st.depth_path()==0);
            sf.motion_scale_x=1.f;
            assert(draw(true,true,false)==2);
            assert(draw(false,false,false)==1);
        }
        const auto stable=made;
        for (unsigned i=0;i<200;++i) {
            s.fast_strength=3.f;
            assert(draw(true,true,false)==2);
            assert(draw(true,true,true)==1);
            s.fast_strength=2.f;
            assert(draw(true,false,false)==1);
            assert(draw(false,false,false)==1);
        }
        assert(made==stable);
    }
    assert(memory.empty() && images.empty() && views.empty());
    {
        Stage idle(host,cfg);
        assert(idle.prepare_fast(cancel,false) && idle.prepare_fast_images(cancel,budget));
        auto off=s; off.nr_enabled=false;
        idle.set(off);
        for (int i=0;i<136;++i) idle.record(fresh<VkCommandBuffer>(),sf,[](auto,auto&,auto&,auto){assert(false);});
        idle.set(s); sf.fast_motion_available=true;
        assert(idle.record(fresh<VkCommandBuffer>(),sf,[](auto,auto&,auto&,auto){})==2);
    }
    assert(memory.empty() && images.empty() && views.empty());
    {
        cfg.frame_format=VK_FORMAT_R16G16B16A16_SFLOAT;
        cfg.settings.feed_mode=2; cfg.settings.linear_unit_nits=0.f;
        sf.colour.format=sf.output.format=cfg.frame_format;
        sf.pre_exposure=sf.exposure_scale=std::numeric_limits<float>::infinity();
        Stage hdr(host,cfg);
        hdr.record(fresh<VkCommandBuffer>(),sf,[](auto,auto&,auto&,auto){});
        assert(observed[0]==1.f && observed[1]==1.f);
        sf.pre_exposure=1.25f; sf.exposure_scale=2.f;
        hdr.record(fresh<VkCommandBuffer>(),sf,[](auto,auto&,auto&,auto){});
        assert(observed[0]==1.25f && observed[1]==2.f);
    }
    assert(memory.empty() && images.empty() && views.empty());
    std::printf("PASS %u images, budget, allocation failures & cancellation, bypass, depth flags, 200 alternations\n",count);
}
"""
with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    for shader in re.findall(r'load\([^\n]*?, "([a-z0-9_]+)",', stage.read_text()):
        (work / f'renodx_{shader}.spv').write_bytes(struct.pack("<5I", 0x07230203, 0, 0, 0, 0))
    (work / 'test.cpp').write_text(probe)
    subprocess.run(['g++', '-O0', '-std=c++20', '-fno-sanitize-recover=all', '-fsanitize=address,undefined',
                    '-no-pie', '-I', os.environ['LEMMYLEVNI_VULKAN_HEADERS'], '-I', str(core),
                    '-I', str(here / 'frame_reuse_anchor'), str(stage), 'test.cpp', '-o', 'test'],
                   check=True, cwd=work)
    env = {k:v for k,v in os.environ.items() if not k.startswith(('NR_', 'LEMMY_'))}
    for settings in ({}, {'NR_IL_HIST':'0'}, {'NR_IL_VPREV':'1'}, {'NR_IL_VPREV':'2'}):
        subprocess.run(['./test'], cwd=work, check=True, env={**env, **settings})

    # The two-slot repair depends on guide validity, never on the executable name.
    for name in ('Cronos-Win64-Shipping.exe', 'game.exe', 'legacy-host'):
        os.link(work / 'test', work / name)
        for args in (['pre-sr'], []):
            subprocess.run(['./' + name, *args], cwd=work, check=True, env=env)
    print('PASS Fast surface rejection with and without upscale, reset and missing-vector isolation')
