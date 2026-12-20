"""Record real RenoDX stage + bridge transfers on the Vulkan stub. No shader or GPU timing claims."""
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
runtime = (root / "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp").read_text(encoding="utf8")


def cut(a, b):
    start = runtime.index(a)
    return runtime[start:runtime.index(b, start)]


assert "sf.colour = sf.output = frame.colour;" in runtime
assert "frame.colour.usage = kImageUsage;" in runtime
assert "sub.renoTouched = true;\n            consumed = RecordReno(c, frame, readback);" in runtime
assert "if (reuse)" in cut("bool RecordReno(", "else if (job.controls.apply_model &&")

# Minimal binary fixtures for the stage's reflection code. Track the sampled input of the
# encode/linearize programs and the storage output of the decode. No shader runs in vk_stub.
def fixture(name):
    words = [0x07230203, 0, 0, 0, 0]
    for binding, kind in ([(0, 1)] if name in {"legacy_encode", "v6_linearize"} else
                          [(4, 2)] if name in {"legacy_decode", "legacy_decode_up", "debug"} else []):
        words += [4 << 16 | 71, 3, 33, binding, 4 << 16 | 32, 2, 0, 1,
                  9 << 16 | 25, 1, 0, 0, 0, 0, 0, kind, 0, 4 << 16 | 59, 2, 3, 0]
    return struct.pack("<" + "I" * len(words), *words)


cpp = r"""
#include "nr_renodx.hpp"
#include "nr_log.hpp"
#include <atomic>
#include <cassert>
#include <cstdio>
#include <map>
#include <vector>
#define vkGetQueryPoolResults stubResults
#define vkCmdCopyImage stubCopy
#define vkCmdBlitImage stubBlit
#define vkCmdPipelineBarrier stubBarrier
#define vkCmdBindPipeline stubPipeline
#define vkCreateImageView stubView
#define vkDestroyImageView stubDestroy
#define vkUpdateDescriptorSets stubUpdate
#define vkCmdBindDescriptorSets stubBind
#define vkGetPhysicalDeviceFormatProperties stubFormat
#include "vk_stub.cpp"
#undef vkGetQueryPoolResults
#undef vkCmdCopyImage
#undef vkCmdBlitImage
#undef vkCmdPipelineBarrier
#undef vkCmdBindPipeline
#undef vkCreateImageView
#undef vkDestroyImageView
#undef vkUpdateDescriptorSets
#undef vkCmdBindDescriptorSets
#undef vkGetPhysicalDeviceFormatProperties
using namespace nr::renodx;

@usage@
@barrier@
@blit@
const auto frame = fresh<VkImage>();
const auto packed = fresh<VkImage>();
const auto target = fresh<VkBuffer>();
std::map<VkImage,VkImageLayout> layout;
std::map<VkImageView,VkImage> views;
std::map<VkDescriptorSet,std::pair<VkImageView,bool>> sets;
bool failView = false, noStorage = false;
struct Trace {
    VkImage copiedIn{}, copiedOut{}, sampled{}, decoded{}, bufferSource{}, conversionSource{}, readySource{};
    VkBufferImageCopy region{};
    VkImageMemoryBarrier restored{};
    std::vector<VkPipeline> shaders;
    std::vector<unsigned> network;
    unsigned transfers = 0, bypass = 0, blits = 0;
} q;
bool timeQueries = false;
std::string timing;
extern "C" {
// Synthetic ticks only for the profile denominator check. The shader and copy markers vary
// between two- and one-pass frames, but each completed frame contributes exactly 1 ms.
VkResult vkGetQueryPoolResults(VkDevice,VkQueryPool,uint32_t,uint32_t count,size_t bytes,void* p,
                               VkDeviceSize stride,VkQueryResultFlags flags){
    if(!timeQueries) return VK_NOT_READY;
    assert(stride==8 && bytes==count*8 && flags==VK_QUERY_RESULT_64_BIT && count>1);
    auto* t=static_cast<uint64_t*>(p);
    t[count-1]=1000000u;
    return VK_SUCCESS;
}

VkResult vkCreateBuffer(VkDevice,const VkBufferCreateInfo*,const VkAllocationCallbacks*,VkBuffer* b){
    *b = fresh<VkBuffer>(); return VK_SUCCESS;
}
void vkDestroyBuffer(VkDevice,VkBuffer,const VkAllocationCallbacks*){}
void vkGetBufferMemoryRequirements(VkDevice,VkBuffer,VkMemoryRequirements* r){ *r={65536,256,1}; }
VkResult vkBindBufferMemory(VkDevice,VkBuffer,VkDeviceMemory,VkDeviceSize){return VK_SUCCESS;}
void vkCmdFillBuffer(VkCommandBuffer,VkBuffer,VkDeviceSize,VkDeviceSize,uint32_t){}
VkResult vkMapMemory(VkDevice,VkDeviceMemory,VkDeviceSize,VkDeviceSize,VkMemoryMapFlags,void** p){
    static float probe[64]{}; *p=probe; return VK_SUCCESS;
}
void vkUnmapMemory(VkDevice,VkDeviceMemory){}
VkResult vkFreeDescriptorSets(VkDevice,VkDescriptorPool,uint32_t,const VkDescriptorSet*){return VK_SUCCESS;}
void vkGetPhysicalDeviceFormatProperties(VkPhysicalDevice d,VkFormat f,VkFormatProperties* p) {
    stubFormat(d,f,p);
    if (noStorage) p->optimalTilingFeatures &= ~VK_FORMAT_FEATURE_STORAGE_IMAGE_BIT;
}
VkResult vkCreateImageView(VkDevice d,const VkImageViewCreateInfo* i,const VkAllocationCallbacks* a,VkImageView* out){
    if (failView && i->image == frame) return VK_ERROR_OUT_OF_DEVICE_MEMORY;
    auto r=stubView(d,i,a,out); views[*out]=i->image; return r;
}
void vkDestroyImageView(VkDevice,VkImageView v,const VkAllocationCallbacks*) { assert(views.erase(v)); }
void vkUpdateDescriptorSets(VkDevice,uint32_t n,const VkWriteDescriptorSet* w,uint32_t,const VkCopyDescriptorSet*){
    for (unsigned i=0;i<n;i++)
        sets[w[i].dstSet]={w[i].pImageInfo->imageView,w[i].dstBinding==0};
}
void vkCmdBindDescriptorSets(VkCommandBuffer,VkPipelineBindPoint,VkPipelineLayout,uint32_t,uint32_t n,
                             const VkDescriptorSet* s,uint32_t,const uint32_t*){
    for (unsigned i=0;i<n;i++) if (sets.count(s[i])) {
        auto [view,source]=sets.at(s[i]);
        VkImage im=views.at(view);
        assert(layout.at(im)==VK_IMAGE_LAYOUT_GENERAL);
        if (source) { if (!q.sampled) q.sampled=im; }
        else q.decoded=im;
    }
}
void vkCmdBindPipeline(VkCommandBuffer,VkPipelineBindPoint,VkPipeline p){q.shaders.push_back(p);}
void vkCmdPipelineBarrier(VkCommandBuffer,VkPipelineStageFlags src,VkPipelineStageFlags dst,VkDependencyFlags,
    uint32_t,const VkMemoryBarrier*,uint32_t,const VkBufferMemoryBarrier*,uint32_t n,const VkImageMemoryBarrier* a){
    for(unsigned i=0;i<n;i++){
        const auto& b=a[i];
        if(b.oldLayout!=VK_IMAGE_LAYOUT_UNDEFINED) assert(layout.at(b.image)==b.oldLayout);
        layout[b.image]=b.newLayout;
        if(b.srcAccessMask==VK_ACCESS_MEMORY_WRITE_BIT && b.dstAccessMask==VK_ACCESS_TRANSFER_READ_BIT &&
           src==VK_PIPELINE_STAGE_ALL_COMMANDS_BIT && dst==VK_PIPELINE_STAGE_TRANSFER_BIT)
            q.readySource=b.image;
        if(q.bufferSource==b.image || q.conversionSource==b.image) {
            assert(src==VK_PIPELINE_STAGE_TRANSFER_BIT && dst==VK_PIPELINE_STAGE_ALL_COMMANDS_BIT);
            assert(!q.bufferSource || !q.conversionSource);
            q.restored=b;
        }
    }
}
void vkCmdBlitImage(VkCommandBuffer,VkImage src,VkImageLayout sl,VkImage dst,VkImageLayout dl,
                    uint32_t n,const VkImageBlit* r,VkFilter filter) {
    if(src!=packed && dst!=packed) return;  // stage format fallback
    assert(n==1 && filter==VK_FILTER_NEAREST && sl==VK_IMAGE_LAYOUT_GENERAL && dl==sl);
    assert(layout.at(src)==sl && layout.at(dst)==dl);
    const bool upload=q.blits++==0;
    if(upload) assert(src==packed && dst==frame);
    else {
        assert(q.blits==2 && dst==packed && src==q.readySource);
        q.conversionSource=src;
    }
    for(auto corners:{r->srcOffsets,r->dstOffsets}) {
        assert(corners[0].x==0 && corners[0].y==0 && corners[0].z==0);
        assert(corners[1].x==(upload?3840:3777) && corners[1].y==(upload?2160:2011) && corners[1].z==1);
    }
}
void vkCmdCopyImage(VkCommandBuffer,VkImage src,VkImageLayout sl,VkImage dst,VkImageLayout dl,
                    uint32_t n,const VkImageCopy* r){
    assert(n==1 && src!=dst && layout.at(src)==sl && layout.at(dst)==dl);
    assert(r->extent.width==3840 && r->extent.height==2160);
    if (src==frame) {assert(!q.copiedIn); q.copiedIn=dst;}
    if (dst==frame) {assert(!q.copiedOut); q.copiedOut=src;}
}
void vkCmdCopyBuffer(VkCommandBuffer,VkBuffer,VkBuffer dst,uint32_t,const VkBufferCopy*) {
    assert(dst==target); ++q.bypass;
}
void vkCmdCopyImageToBuffer(VkCommandBuffer,VkImage src,VkImageLayout sl,VkBuffer dst,
                            uint32_t n,const VkBufferImageCopy* r){
    if (dst!=target) return;  // HDR exposure probe
    assert(n==1 && layout.at(src)==sl && sl==VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL);
    if(q.conversionSource && q.conversionSource!=frame) assert(q.restored.image==q.conversionSource);
    q.bufferSource=src; q.region=*r; ++q.transfers;
}
}

Trace record(Stage& stage, StageFrame sf, bool reference, bool apply=true, bool convert=false){
    q={};
    layout[convert?packed:frame]=VK_IMAGE_LAYOUT_GENERAL;  // just uploaded
    const auto c=fresh<VkCommandBuffer>();
    const uint32_t w=3777,h=2011,W=3840,H=2160;
    struct {VkImage image;} colour{convert?packed:frame}, netImage{convert?frame:nullptr};
    const auto colourVk=convert?VK_FORMAT_B10G11R11_UFLOAT_PACK32:sf.colour.format;
    struct {VkFormat netFormat;} geometry{convert?sf.colour.format:VK_FORMAT_UNDEFINED};
@ready@
@upload@
    struct {VkBuffer buffer;} output{target},input{fresh<VkBuffer>()};
    struct { VkBufferImageCopy vk{}; VkDeviceSize bytes=0; } colourFootprint;
    colourFootprint.vk.bufferRowLength=3904;
    colourFootprint.vk.bufferImageHeight=2160;
    colourFootprint.vk.imageSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1};
    colourFootprint.vk.imageExtent={3840,2160,1};
    struct {struct {bool apply_model;} controls;} job{{apply}};
    struct Runtime {Stage* reno;} state{&stage};
    auto* runtime=&state;
    // This fixture exercises the two non-Frame-Reuse branches of RecordReno.
    constexpr bool reuse=false;
    std::atomic<bool> idleBudgetNeeded{false};
    VkImage readback=VK_NULL_HANDLE;
    Stage::Network network=[](unsigned k,const auto&,const auto&,bool){q.network.push_back(k);};
    if(reference) stage.record(c,sf,network);
@choose@
    assert(idleBudgetNeeded.load(std::memory_order_relaxed)==stage.idle_budget_needed());
    const auto borrowed=readback;
@transfer@
    assert(q.transfers==unsigned(apply) && q.bypass==unsigned(!apply));
    assert(q.blits==(convert?2u:0u));
    if(convert) assert(q.conversionSource==(borrowed?borrowed:frame));
    if(apply){
        assert(q.bufferSource==(convert?packed:borrowed?borrowed:frame));
        assert(q.region.bufferRowLength==3904 && q.region.bufferImageHeight==2160);
        assert(q.region.imageExtent.width==w && q.region.imageExtent.height==h && q.region.imageExtent.depth==1);
        if(borrowed){
            assert(borrowed!=frame && layout.at(frame)==VK_IMAGE_LAYOUT_GENERAL);
            assert(q.restored.image==borrowed && q.restored.newLayout==VK_IMAGE_LAYOUT_GENERAL);
            assert(q.restored.oldLayout==(convert?VK_IMAGE_LAYOUT_GENERAL:VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL));
            assert(q.restored.srcAccessMask==VK_ACCESS_TRANSFER_READ_BIT);
            assert(q.restored.dstAccessMask==(VK_ACCESS_MEMORY_READ_BIT|VK_ACCESS_MEMORY_WRITE_BIT));
        }
    }
    return q;
}
void failure(bool touched,bool submitted,bool lost) {
    using UINT64=uint64_t;
    struct NrError { enum Kind{Other,DeviceLost}; };
    struct {bool renoTouched,submitted;} sub{touched,submitted};
    auto kind=lost?NrError::DeviceLost:NrError::Other;
    bool resetPending=false, retired=false;
    auto TakeNetwork=[](const char*,UINT64& finished){finished=81;return 26;};
    auto ReleaseLater=[&](int n,UINT64 fence){assert(n==26 && fence==81); retired=true;};
@failure@
    assert(retired==(touched && !submitted && !lost) && resetPending==retired);
}

int main(int argc,char**){
    for(int mask=0;mask<8;++mask) failure(mask&1, mask&2, mask&4);
    nr::set_log_sink([](const char* line){if(std::strstr(line,"RenoDX stage time"))timing=line;});
    const bool enabled=argc==1;
    nr::HostDevice host{};
    host.physical=fresh<VkPhysicalDevice>(); host.device=fresh<VkDevice>();
    unsigned cases=0, saved=0, converted=0, avoided=0;
    for(auto fmt:{VK_FORMAT_B8G8R8A8_UNORM,VK_FORMAT_R8G8B8A8_UNORM,VK_FORMAT_A2B10G10R10_UNORM_PACK32,
                  VK_FORMAT_R16G16B16A16_SFLOAT,VK_FORMAT_B10G11R11_UFLOAT_PACK32}){
        StageConfig config{};
        config.frame_format=fmt; config.shaders=".";
        config.width=config.nr_width=3840; config.height=config.nr_height=2160;
        StageFrame sf;
        sf.colour.image=frame; sf.colour.width=config.width; sf.colour.height=config.height;
        sf.colour.format=fmt; sf.colour.usage=kImageUsage;
        sf.output=sf.colour;
        Stage stage(host,config);
        auto first=record(stage,sf,false);
        assert(bool(first.copiedIn)==!enabled && bool(first.copiedOut)==!enabled);
        assert(first.sampled==(enabled?frame:first.copiedIn));
        for(unsigned pass:{1u,2u,3u,4u,1u}){
            auto s=config.settings; s.passes=pass; s.debug_view=pass==3?1u:0u;
            stage.set(s);
            auto a=record(stage,sf,true);
            assert(a.copiedIn && a.copiedOut && a.bufferSource==frame && a.sampled==a.copiedIn);
            for(int i=0;i<72;i++){
                auto b=record(stage,sf,false);
                assert(a.network==b.network && a.shaders==b.shaders);
                assert(b.sampled==(b.copiedIn?b.copiedIn:frame));
                if(b.decoded) assert(b.decoded==a.copiedOut);
                if(enabled){
                    assert(!b.copiedOut && b.bufferSource==a.copiedOut);
                    assert(!b.copiedIn);
                    saved+=1+!b.copiedIn;
                } else assert(b.copiedIn && b.copiedOut && b.bufferSource==frame);
                ++cases;
            }
            if(fmt==VK_FORMAT_R16G16B16A16_SFLOAT) {
                auto ref=record(stage,sf,true,true,true);
                assert(ref.copiedIn && ref.copiedOut && ref.conversionSource==frame);
                for(int i=0;i<72;i++){
                    auto direct=record(stage,sf,false,true,true);
                    assert(ref.shaders==direct.shaders && ref.network==direct.network);
                    assert(direct.bufferSource==packed && direct.conversionSource==(enabled?ref.copiedOut:frame));
                    assert(bool(direct.copiedIn)==!enabled && bool(direct.copiedOut)==!enabled);
                    assert(direct.sampled==(enabled?frame:direct.copiedIn));
                    avoided+=!direct.copiedIn+!direct.copiedOut;
                    ++converted;
                }
                auto bypass=record(stage,sf,false,false,true);
                assert(bypass.copiedOut && bypass.conversionSource==frame && bypass.bypass==1);
            }
        }
        auto rich=config.settings;
        rich.passes=2; rich.sdr_black_restore=2; rich.look_mode=true; rich.look_strength=0.8f;
        sf.preprocess.enabled=true;
        stage.set(rich);
        auto x=record(stage,sf,true), y=record(stage,sf,false);
        assert(x.network==y.network && x.shaders==y.shaders);
        assert(y.bufferSource==(enabled?x.copiedOut:frame));
        sf.preprocess.enabled=false;
        stage.set(config.settings);
        failView=true; auto f=record(stage,sf,false); failView=false;
        assert(f.copiedIn && f.sampled==f.copiedIn);
        assert(record(stage,sf,false,false).copiedOut);           // passthrough buffer
        if(fmt!=VK_FORMAT_R16G16B16A16_SFLOAT)
            assert(record(stage,sf,false,true,true).copiedOut);   // unknown conversion retains old route
        auto region=sf; region.colour.image_width=4096;
        assert(record(stage,region,false).copiedOut);
        auto writable=sf; writable.colour.usage|=VK_IMAGE_USAGE_STORAGE_BIT; writable.output=writable.colour;
        auto inPlace=record(stage,writable,false);
        assert(inPlace.bufferSource==frame && !inPlace.copiedIn && !inPlace.copiedOut);
        auto missing=sf; missing.colour.usage=0;
        assert(record(stage,missing,false).copiedOut);
        auto s=config.settings; s.nr_enabled=false; stage.set(s);
        auto off=record(stage,sf,false);
        assert(off.network.empty() && !off.copiedOut && off.bufferSource==frame);
        auto small=config;
        small.nr_width=2560; small.nr_height=1440;
        small.settings.passes=2; small.settings.look_upsample=1;
        Stage scaled(host,small);
        auto before=record(scaled,sf,true), after=record(scaled,sf,false);
        assert(before.network==after.network && before.shaders==after.shaders);
        assert(after.bufferSource==(enabled?before.copiedOut:frame));
        noStorage=true;
        Stage blit(host,config);
        auto b=record(blit,sf,false);
        assert(b.copiedIn && !b.copiedOut && b.bufferSource==frame);
        noStorage=false;
        timeQueries=true;
        timing.clear();
        Stage measured(host,config);
        for(unsigned i=0;i<12;i++){
            auto cfg=config.settings;
            cfg.passes=i%2+1;
            measured.set(cfg);
            record(measured,sf,i%2);
        }
        assert(timing.find("total 1.000")!=std::string::npos);
        timeQueries=false;
    }
    assert(views.empty());
    std::printf("PASS direct=%d, %u Cronos R11G11B10 to RGBA16F recordings, %u copies avoided, "
                "both NEAREST blits retained, stage restored before packed output\n",enabled,converted,avoided);
    std::printf("PASS direct=%d, %u 4K recordings, %u image copies avoided, original shader sequence, "
                "view lifetime, crop, pitch, barriers and fallbacks (Vulkan stub)\n",enabled,cases,saved);
}
"""
cpp = (cpp.replace("@usage@", cut("constexpr VkImageUsageFlags kImageUsage", "struct Image"))
       .replace("@barrier@", cut("void ImageBarrier(", "// A transfer's writes"))
       .replace("@blit@", cut("void Blit(", "// The part of `image`"))
       .replace("@ready@", cut("auto ready = [&](VkImage image)", "        // The frame goes up"))
       .replace("@upload@", cut("// Geometry::netFormat: the network runs", "        const bool motion ="))
       .replace("@failure@", cut("if (sub.renoTouched &&", "            if (!zeroOutputFallback"))
       .replace("@choose@", cut("else if (job.controls.apply_model &&", "        dispatches.store"))
       .replace("@transfer@", cut("if (netImage.image)\n        {\n            // Keep both float conversions",
                                 "        // Person protection's first pass")))

with tempfile.TemporaryDirectory() as temp:
    work = Path(temp)
    for name in re.findall(r'load\([^\n]*?, "([a-z0-9_]+)",', stage.read_text(encoding="utf8")):
        (work / f"renodx_{name}.spv").write_bytes(fixture(name))
    test = work / "test.cpp"
    test.write_text(cpp, encoding="utf8")
    exe = work / "test"
    subprocess.run(["g++", "-std=c++20", "-O0", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                    "-no-pie", "-I", os.environ["LEMMYLEVNI_VULKAN_HEADERS"], "-I", str(core), "-I",
                    str(here / "frame_reuse_anchor"), str(stage), str(test), "-o", str(exe)], check=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith("NR_")}
    for flag in ("0", "1"):
        result = subprocess.run([exe] + (["baseline"] if flag == "0" else []), cwd=temp, check=True,
                                env=dict(env, NR_RDX_DIRECT_READBACK=flag, NR_RENODX_PROF="6"), stdout=subprocess.PIPE, text=True)
        print(result.stdout.strip())
