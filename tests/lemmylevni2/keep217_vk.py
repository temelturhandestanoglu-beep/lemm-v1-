"""Compile production continuity uploads and copy-out, then compare pixels on Vulkan (CI uses lavapipe).

The network is deliberately an identity here. Texture extents, edge replication, motion scaling and
the active return rectangle are tested independently of any neural model. No game or D3D12 device needed.
"""
from pathlib import Path
import os
import re
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
runtime = root / 'OptiScaler/dlssnr/backend/mochizuki_runtime'
core = root / 'third_party/mochizuki/windows/src/core'
source = (runtime / 'MochizukiNrRuntime.cpp').read_text(encoding='utf-8-sig')
fixture = (root / 'tests/reno_gpu216_vk.cpp').read_text(encoding='utf-8-sig')


def cut(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


# Reuse the same Vulkan device, images, aligned staging memory and teardown as the RenoDX comparison.
setup = (fixture[:fixture.index('void transition(VkCommandBuffer')] +
         cut(fixture, 'struct Frame\n{', '    double run(Stage&') +
         cut(fixture, '    ~Frame()', 'void test(Gpu& gpu'))
cpp = r"""
#include "ContinuityStrip.h"
@SETUP@
@TRANSFERS@
struct Job {
    enum MotionPath { Uploaded, Padded, Rescaled };
    uint32_t width, height, motionWidth, motionHeight;
    MotionPath motionPath;
    bool continuity=true, motion=true;
};
struct Geometry {uint32_t width,height,motionWidth,motionHeight; VkFormat colourFormat;};
struct Image {VkImage image;};
struct SharedBuffer {VkBuffer buffer;};
struct Footprint {VkBufferImageCopy vk{}; VkDeviceSize bytes{};};
struct Pixel {uint32_t bytes;};
Pixel ColourFormat(VkFormat f){return {f==VK_FORMAT_R16G16B16A16_SFLOAT ? 8u : 4u};}

Footprint region(const Frame& f) {
    Footprint p;
    p.vk.imageSubresource=layer;
    p.vk.bufferRowLength=f.pitch/f.texel;
    p.vk.bufferImageHeight=f.h;
    p.vk.imageExtent={f.w,f.h,1};
    p.bytes=f.plane;
    return p;
}
void readPlane(VkCommandBuffer cmd,VkImage src,Frame& dst) {
    ImageBarrier(cmd,src,VK_IMAGE_LAYOUT_GENERAL,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,
                 all,VK_ACCESS_MEMORY_WRITE_BIT,transfer,VK_ACCESS_TRANSFER_READ_BIT);
    auto fp=region(dst).vk;
    fp.bufferOffset=dst.plane;
    vkCmdCopyImageToBuffer(cmd,src,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,dst.staging,1,&fp);
}
struct Session {
    Job job;
    Geometry geometry;
    Image colourImage,motionImage,motionScaled,netImage{};
    SharedBuffer input,motionBuffer,output;
    Footprint colourFootprint,motionFootprint;
    @COPY_PLANE@
    void run(VkCommandBuffer c,Frame& rgb,Frame& mv) {
        @RECORD@
        require(motion && motionW==mv.w && motionH==mv.h,"unexpected motion extent");
        require(motionSource==mv.image,"unexpected motion image");
        readPlane(c,motionSource,mv);
        // One buffer, three disjoint planes. Preserve the upload at offset 0 and the padded image
        // in plane 1. Run the runtime's unmodified crop into plane 2, prefilled with 0x5A.
        const VkImage readback=VK_NULL_HANDLE;
        @READ_BARRIER@
        auto full=region(rgb).vk;
        full.bufferOffset=rgb.plane;
        vkCmdCopyImageToBuffer(c,source,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,output.buffer,1,&full);
        colourFootprint.vk.bufferOffset=2*rgb.plane;
        @CROP@
    }
};

void init(Frame& f,uint32_t W,uint32_t H,VkFormat fmt) {
    StageConfig cfg{};
    cfg.width=W;cfg.height=H;cfg.frame_format=fmt;
    f.create(cfg,fmt);
    std::memset(f.mapped,0xa5,f.plane*2);
    std::memset(f.mapped+2*f.plane,0x5a,f.plane);
}
void fillMotion(Frame& f,uint32_t mw,uint32_t mh) {
    for(uint32_t y=0;y<mh;++y)
        for(uint32_t x=0;x<mw;++x){
            const uint16_t pair[]={uint16_t(0x3000u+(x*31+y*17)%2048),
                                   uint16_t(0xb000u+(x*47+y*23)%2048)};
            std::memcpy(f.mapped+y*f.pitch+x*4,pair,4);
        }
}
void exact(const char* item,const uint8_t* a,const uint8_t* b,uint32_t x,uint32_t y,uint32_t bytes) {
    if(std::memcmp(a,b,bytes))
        throw std::runtime_error(std::string(item)+" mismatch at "+std::to_string(x)+","+std::to_string(y));
}
void check(const Frame& f,const Frame& ref,uint32_t w,uint32_t h,bool crop,bool scaled) {
    const auto* expected=ref.mapped+(scaled?ref.plane:0);
    for(uint32_t y=0;y<f.h;++y) {
        const auto* row=expected+std::min(y,h-1)*ref.pitch;
        const auto* out=f.mapped+f.plane+y*f.pitch;
        for(uint32_t x=0;x<f.w;++x)
            exact(crop?"colour":"motion",out+x*f.texel,row+std::min(x,w-1)*f.texel,x,y,f.texel);
        for(uint32_t i=f.w*f.texel;i<f.pitch;++i)
            if(out[i]!=0xa5)throw std::runtime_error("full row guard");
        if(crop) {
            const auto* returned=out+f.plane;
            const auto used=y<h?w*f.texel:0u;
            if(used)exact("crop",returned,row,0,y,used);
            for(uint32_t i=used;i<f.pitch;++i)
                if(returned[i]!=0x5a)throw std::runtime_error("outside crop or row pitch overwritten");
        }
    }
}

// A LINEAR blit on exact-size images is the independent reference for the padded motion path.
// Both arms use the same Vulkan device's interpolation precision. No tolerance on the returned bits.
void scaleReference(VkCommandBuffer c,Frame& raw,Frame& target) {
    const auto full=region(raw).vk;
    ImageBarrier(c,raw.image,VK_IMAGE_LAYOUT_UNDEFINED,VK_IMAGE_LAYOUT_GENERAL,
                 all,0,transfer,VK_ACCESS_TRANSFER_WRITE_BIT);
    vkCmdCopyBufferToImage(c,raw.staging,raw.image,VK_IMAGE_LAYOUT_GENERAL,1,&full);
    TransferBarrier(c,raw.image);
    ImageBarrier(c,target.image,VK_IMAGE_LAYOUT_UNDEFINED,VK_IMAGE_LAYOUT_GENERAL,
                 all,0,transfer,VK_ACCESS_TRANSFER_WRITE_BIT);
    VkImageBlit b{};
    b.srcSubresource=b.dstSubresource=layer;
    b.srcOffsets[1]={int32_t(raw.w),int32_t(raw.h),1};
    b.dstOffsets[1]={int32_t(target.w),int32_t(target.h),1};
    vkCmdBlitImage(c,raw.image,VK_IMAGE_LAYOUT_GENERAL,target.image,VK_IMAGE_LAYOUT_GENERAL,1,&b,VK_FILTER_LINEAR);
    readPlane(c,target.image,target);
}

void trial(Gpu& gpu,Job j,uint32_t W,uint32_t H,uint32_t MW,uint32_t MH,VkFormat fmt) {
    const bool native=j.motionPath==Job::Uploaded, scaled=j.motionPath==Job::Rescaled;
    const auto mvFmt=VK_FORMAT_R16G16_SFLOAT;
    Frame rgb{gpu},mv{gpu},bucket{gpu},raw{gpu},ref{gpu};
    init(rgb,W,H,fmt);
    init(mv,MW,MH,mvFmt);
    if(!native)init(bucket,W,H,mvFmt);
    rgb.fill(217);
    fillMotion(mv,j.motionWidth,j.motionHeight);
    if(scaled) {
        init(raw,j.motionWidth,j.motionHeight,mvFmt);
        init(ref,j.width,j.height,mvFmt);
        fillMotion(raw,j.motionWidth,j.motionHeight);
    }
    auto c=gpu.cmd;
    VK_OK(vkResetCommandBuffer(c,0));
    VkCommandBufferBeginInfo bi{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
    bi.flags=VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT;
    VK_OK(vkBeginCommandBuffer(c,&bi));
    Session session{j,{W,H,MW,MH,fmt},{rgb.image},{mv.image},{bucket.image},{},
                    {rgb.staging},{mv.staging},{rgb.staging},region(rgb),region(mv)};
    auto& dst=native?mv:bucket;
    session.run(c,rgb,dst);
    if(scaled)scaleReference(c,raw,ref);
    VkMemoryBarrier b{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
    b.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;
    b.dstAccessMask=VK_ACCESS_HOST_READ_BIT;
    vkCmdPipelineBarrier(c,transfer,VK_PIPELINE_STAGE_HOST_BIT,0,1,&b,0,nullptr,0,nullptr);
    VK_OK(vkEndCommandBuffer(c));
    VkSubmitInfo submit{VK_STRUCTURE_TYPE_SUBMIT_INFO};
    submit.commandBufferCount=1;submit.pCommandBuffers=&c;
    VK_OK(vkQueueSubmit(gpu.queue,1,&submit,VK_NULL_HANDLE));
    VK_OK(vkQueueWaitIdle(gpu.queue));
    check(rgb,rgb,j.width,j.height,true,false);
    check(dst,scaled?ref:mv,native?j.motionWidth:j.width,native?j.motionHeight:j.height,false,scaled);
    std::printf("PASS Vulkan colour %ux%u/%ux%u format %u, MV %ux%u/%ux%u path %d, exact crop and edges\n",
                j.width,j.height,W,H,unsigned(fmt),j.motionWidth,j.motionHeight,MW,MH,int(j.motionPath));
}
} // namespace

int main() {
    try {
        Gpu gpu;
        gpu.open(false);
        for(auto fmt:{VK_FORMAT_R16G16B16A16_SFLOAT,VK_FORMAT_B10G11R11_UFLOAT_PACK32,
                      VK_FORMAT_R8G8B8A8_UNORM,VK_FORMAT_B8G8R8A8_UNORM}) {
            // Original shared-plane route. Non-aligned pitches, X and Y independently.
            trial(gpu,{127,91,127,91,Job::Uploaded},159,91,159,91,fmt);
            trial(gpu,{127,72,127,72,Job::Uploaded},127,91,127,91,fmt);
            // Same guide grid, both axes change. Then separate proportional guide grids.
            trial(gpu,{112,70,112,70,Job::Uploaded},128,80,128,80,fmt);
            trial(gpu,{1708,720,2560,1080,Job::Uploaded},1708,960,2560,1440,fmt);
            trial(gpu,{1440,1080,1920,1440,Job::Uploaded},1920,1080,2560,1440,fmt);
            trial(gpu,{2240,1260,3360,1890,Job::Uploaded},2560,1440,3840,2160,fmt);
            // Bucketed DRS. Exercise edge-only, downsample and upsample including the one-pixel border.
            trial(gpu,{113,71,113,71,Job::Padded},129,81,201,141,fmt);
            // Dyadic ratios keep the interpolation sample positions exact for both allocation sizes.
            trial(gpu,{112,70,168,105,Job::Rescaled},128,80,336,210,fmt);
            trial(gpu,{112,70,56,35,Job::Rescaled},128,80,112,70,fmt);
        }
        std::puts("PASS keep217 Vulkan: 36 cases, raw-bit float and SDR colour, active crop, both MV grids, edge and pitch guards");
        return 0;
    }catch(const std::exception& e){
        std::fprintf(stderr,"keep217 Vulkan: %s\n",e.what());
        return 1;
    }
}
"""
for key, value in {
    'SETUP': setup,
    'TRANSFERS': cut(source, 'void ImageBarrier(VkCommandBuffer', 'void Transition(ID3D12GraphicsCommandList'),
    'COPY_PLANE': cut(source, '    nrfit::Plane CopyPlane(', '\n    }') + '\n    }',
    'RECORD': cut(source, "        // The frame's valid extent in the image the network runs on",
                  '        const bool depth = motion && job.depth && depthImage.image;'),
    'READ_BARRIER': cut(source, '        const VkImage source = readback ? readback : colour.image;',
                        '        // With application disabled'),
    'CROP': cut(source, '            VkBufferImageCopy out = colourFootprint.vk;', '            // A stage image stays'),
}.items():
    cpp = cpp.replace('@' + key + '@', value)

with tempfile.TemporaryDirectory() as tmp:
    binary = Path(tmp) / 'keep217_vk'
    subprocess.run([os.environ.get('CXX', 'g++'), '-std=c++20', '-O2', '-pthread',
                    '-I' + os.environ.get('LEMMYLEVNI_VULKAN_HEADERS', '/usr/include'), '-I' + str(core),
                    '-I' + str(runtime), '-x', 'c++', '-', '-l:libvulkan.so.1', '-o', str(binary)],
                   input=cpp, text=True, check=True)
    result = subprocess.run([str(binary)], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=150)
    print(result.stdout, end='')
    result.check_returncode()
    if re.search(r'Validation Error|SYNC-HAZARD|VUID-', result.stdout):
        raise SystemExit('Vulkan validation failed during continuity transfer')
