// Build through vulkan_life223.sh so that the Vulkan lifetime probes are linked.
// The real stage and its command buffers run with the deterministic fast217 network.
#include "fast217_fixture.inc"
#include "nr_gpu_completion.hpp"
#include <chrono>
#include <dirent.h>
#include <map>
#include <malloc.h>
#include <set>

// Count calls made by the stage and the test host only. The loader and ICD are not wrapped.
// The fixture uses one recording thread. Every submission is fenced before readback.
namespace track {
uint64_t bytes=0, peak=0, creates=0, frees=0;
unsigned frames=0, submissions=0, done=0, calls=0, resets=0;
std::map<VkDeviceMemory,VkDeviceSize> memory;
std::map<VkDescriptorSet,VkDescriptorPool> sets;
std::map<std::string,int> objects;
void released(VkDescriptorPool pool) {
    for(auto i=sets.begin();i!=sets.end();) {
        if(i->second==pool)i=sets.erase(i);
        else ++i;
    }
}
using Time=std::chrono::steady_clock;
const auto start=Time::now();
FILE* csv;
unsigned os_value(const char* key) {
    std::ifstream input("/proc/self/status");
    std::string line;
    while(std::getline(input,line))if(line.rfind(key,0)==0)
        return unsigned(std::stoul(line.substr(std::strlen(key))));
    throw std::runtime_error(key);
}
unsigned handles() {
    auto* p=opendir("/proc/self/fd");
    require(p,"missing fd directory");
    unsigned n=0;
    while(auto* f=readdir(p)) if(f->d_name[0]!='.') ++n;
    closedir(p);
    return n-1;
}
void sample(const char* phase,int cycle){
    const auto ms=std::chrono::duration<double,std::milli>(Time::now()-start).count();
    std::fprintf(csv,"%s,%d,%.3f,%u,%u,%u,%u,%u,%u,%u,%u,%u,%zu,%llu,%llu,%llu,%llu,%zu,%zu",
                 phase,cycle,ms,frames,submissions,done,calls,resets,os_value("VmRSS:"),os_value("VmHWM:"),
                 os_value("Threads:"),handles(),memory.size(),(unsigned long long)bytes,(unsigned long long)peak,
                 (unsigned long long)creates,(unsigned long long)frees,sets.size(),nr::gpu::recordings.size());
    for(const char* key:{"Image","ImageView","Buffer","DescriptorPool","DescriptorSetLayout","Pipeline",
                         "PipelineLayout","ShaderModule","CommandPool","Fence"})
        std::fprintf(csv,",%d",objects[key]);
    std::fprintf(csv,"\n");
    std::fflush(csv);
}
}

extern "C" {
#define CREATED(Name) \
VkResult __real_vkCreate##Name(VkDevice,const Vk##Name##CreateInfo*,const VkAllocationCallbacks*,Vk##Name*); \
VkResult __wrap_vkCreate##Name(VkDevice d,const Vk##Name##CreateInfo* info,const VkAllocationCallbacks* a,Vk##Name* out){ \
    auto r=__real_vkCreate##Name(d,info,a,out); if(r==VK_SUCCESS)++track::objects[#Name]; return r; }
#define DESTROYED(Name,Extra) \
void __real_vkDestroy##Name(VkDevice,Vk##Name,const VkAllocationCallbacks*); \
void __wrap_vkDestroy##Name(VkDevice d,Vk##Name value,const VkAllocationCallbacks* a){ \
    if(value){ Extra; require(--track::objects[#Name]>=0,"duplicate destroy " #Name); } __real_vkDestroy##Name(d,value,a); }
#define PAIR(Name) CREATED(Name) DESTROYED(Name,(void)0)
PAIR(Image)
PAIR(ImageView)
PAIR(Buffer)
PAIR(DescriptorSetLayout)
PAIR(PipelineLayout)
PAIR(ShaderModule)
PAIR(CommandPool)
PAIR(Fence)
CREATED(DescriptorPool)
DESTROYED(DescriptorPool,track::released(value))
DESTROYED(Pipeline,(void)0)
VkResult __real_vkCreateComputePipelines(VkDevice,VkPipelineCache,uint32_t,const VkComputePipelineCreateInfo*,
                                        const VkAllocationCallbacks*,VkPipeline*);
VkResult __wrap_vkCreateComputePipelines(VkDevice d,VkPipelineCache p,uint32_t n,const VkComputePipelineCreateInfo* i,
                                        const VkAllocationCallbacks* a,VkPipeline* out) {
    auto r=__real_vkCreateComputePipelines(d,p,n,i,a,out);
    if(r==VK_SUCCESS)track::objects["Pipeline"]+=int(n);
    return r;
}
VkResult __real_vkAllocateMemory(VkDevice,const VkMemoryAllocateInfo*,const VkAllocationCallbacks*,VkDeviceMemory*);
VkResult __wrap_vkAllocateMemory(VkDevice d,const VkMemoryAllocateInfo* info,const VkAllocationCallbacks* a,VkDeviceMemory* out){
    auto r=__real_vkAllocateMemory(d,info,a,out);
    if(r==VK_SUCCESS) {
        require(track::memory.emplace(*out,info->allocationSize).second,"duplicate Vulkan allocation");
        track::bytes+=info->allocationSize;
        track::peak=std::max(track::peak,track::bytes);
        ++track::creates;
    }
    return r;
}
void __real_vkFreeMemory(VkDevice,VkDeviceMemory,const VkAllocationCallbacks*);
void __wrap_vkFreeMemory(VkDevice d,VkDeviceMemory m,const VkAllocationCallbacks* a){
    if(m){
        track::bytes-=track::memory.at(m);
        track::memory.erase(m);
        ++track::frees;
    }
    __real_vkFreeMemory(d,m,a);
}
VkResult __real_vkAllocateDescriptorSets(VkDevice,const VkDescriptorSetAllocateInfo*,VkDescriptorSet*);
VkResult __wrap_vkAllocateDescriptorSets(VkDevice d,const VkDescriptorSetAllocateInfo* i,VkDescriptorSet* out){
    auto r=__real_vkAllocateDescriptorSets(d,i,out);
    if(r==VK_SUCCESS)for(unsigned k=0;k<i->descriptorSetCount;++k)
        require(track::sets.emplace(out[k],i->descriptorPool).second,"recycled live descriptor");
    return r;
}
VkResult __real_vkResetDescriptorPool(VkDevice,VkDescriptorPool,VkDescriptorPoolResetFlags);
VkResult __wrap_vkResetDescriptorPool(VkDevice d,VkDescriptorPool p,VkDescriptorPoolResetFlags f){
    auto r=__real_vkResetDescriptorPool(d,p,f);
    if(r==VK_SUCCESS)track::released(p);
    return r;
}
VkResult __real_vkFreeDescriptorSets(VkDevice,VkDescriptorPool,uint32_t,const VkDescriptorSet*);
VkResult __wrap_vkFreeDescriptorSets(VkDevice d,VkDescriptorPool p,uint32_t n,const VkDescriptorSet* sets){
    auto r=__real_vkFreeDescriptorSets(d,p,n,sets);
    if(r==VK_SUCCESS)for(unsigned k=0;k<n;++k)if(sets[k])
        require(track::sets.at(sets[k])==p && track::sets.erase(sets[k]),"untracked set");
    return r;
}
}

namespace {
void exercise(Gpu& gpu,Surrogate& net,const char* shaders,const char* output) {
    StageConfig cfg{};
    cfg.shaders=shaders;
    cfg.width=cfg.nr_width=W;
    cfg.height=cfg.nr_height=H;
    Frame colour{gpu},motion{gpu},depth{gpu};
    for(auto* f:{&motion,&depth,&colour}) {
        cfg.frame_format=f==&motion ? VK_FORMAT_R16G16_SFLOAT :
                         f==&depth ? VK_FORMAT_R32_SFLOAT : VK_FORMAT_R8G8B8A8_UNORM;
        f->create(cfg,cfg.frame_format);
    }
    auto& s=cfg.settings;
    s.passes_mode=1;
    s.passes=2;
    s.fast_sade=3;
    s.fast_method=0;
    s.fast_interleaved_preset=s.fast_interleaved_passes=2;
    s.fast_passes[0]=2.f;
    s.fast_strength=2.f;
    Stage stage(gpu,cfg);
    VkFence fence{};
    VkFenceCreateInfo fi{VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};
    VK_OK(vkCreateFence(gpu.device,&fi,nullptr,&fence));
    std::ofstream raw(output,std::ios::binary);
    raw.exceptions(std::ios::badbit|std::ios::failbit);
    std::array<Image,12> expected;
    track::sample("stage",0);
    const auto frame=[&](int j,bool fixed){
        const bool boosted=!fixed && j>=3 && j<6;
        const bool extrapolated=!fixed && j>=6 && j<9;
        // Each triplet is an independent clip, with a real reset. Allocate look
        // history on the first boosted frame, then exercise its retirement.
        s.fast_method=extrapolated?1:0;
        s.fast_sade=extrapolated?0:3;
        s.fast_strength=boosted?3.f:2.f;
        s.look_mode=boosted;
        s.look_shadows=boosted?1.5f:0.f;
        s.detail_stability=boosted && j==3?2:1;
        stage.set(s);
        draw(colour,motion,depth,fixed?Length:2*Length+unsigned(j),{"probe",int(s.fast_method)});
        auto cmd=gpu.cmd;
        VK_OK(vkResetDescriptorPool(gpu.device,net.pool,0));
        VkCommandBufferBeginInfo bi{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
        bi.flags=VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT;
        VK_OK(vkBeginCommandBuffer(cmd,&bi));
        auto ticket=nr::gpu::recording(cmd);
        StageFrame f{};
        f.reset=fixed?j==0:j%3==0;
        f.after_upscale=false;
        f.output=f.colour=upload(colour);
        f.motion=upload(motion);
        f.fast_motion_available=true;
        f.motion_scale_x=1.f/W;
        f.motion_scale_y=1.f/H;
        unsigned calls=0;
        {
            nr::gpu::Scope scope(ticket);
            const auto count=stage.record(cmd,f,[&](uint32_t pass,const auto& p,const auto& n,bool) {
                require(pass<2 && ++calls<=2,"bad call");
                net.record(p,n);
            });
            require(count==calls && calls==(f.reset && !extrapolated?2u:1u),"incorrect pass count");
        }
        require(!stage.recordings_done(),"early release");
        require(stage.sade_active()==(extrapolated?0u:3u) && stage.pass_path()==(extrapolated?1u:2u) &&
                !stage.facts().fast_fallback && !stage.depth_path(),"unexpected path");
        transition(cmd,colour.image,VK_IMAGE_LAYOUT_GENERAL,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,all,
                   VK_ACCESS_MEMORY_WRITE_BIT,transfer,VK_ACCESS_TRANSFER_READ_BIT);
        VkBufferImageCopy copy{};
        copy.bufferOffset=colour.plane;
        copy.bufferRowLength=colour.pitch/4;
        copy.bufferImageHeight=H;
        copy.imageExtent={W,H,1};
        copy.imageSubresource=layer;
        vkCmdCopyImageToBuffer(cmd,colour.image,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,colour.staging,1,&copy);
        VkMemoryBarrier visible{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
        visible.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;
        visible.dstAccessMask=VK_ACCESS_HOST_READ_BIT;
        vkCmdPipelineBarrier(cmd,transfer,VK_PIPELINE_STAGE_HOST_BIT,0,1,&visible,0,nullptr,0,nullptr);
        VK_OK(vkEndCommandBuffer(cmd));
        VkSubmitInfo si{VK_STRUCTURE_TYPE_SUBMIT_INFO};
        si.commandBufferCount=1;
        si.pCommandBuffers=&cmd;
        VK_OK(vkQueueSubmit(gpu.queue,1,&si,fence));
        ++track::submissions;
        ticket->submitted([&] {
            auto state=vkGetFenceStatus(gpu.device,fence);
            require(state==VK_SUCCESS || state==VK_NOT_READY,"fence query");
            return nr::gpu::Recording::Completion(state==VK_SUCCESS);
        },true);
        require(!ticket->strict_ready(),"unsealed buffer reported complete");
        VK_OK(vkWaitForFences(gpu.device,1,&fence,VK_TRUE,60000000000ull));
        VK_OK(vkResetCommandBuffer(cmd,0));
        nr::gpu::reset(cmd);
        require(ticket->strict_ready() && ticket->ran_ready() && stage.recordings_done() &&
                nr::gpu::recordings.empty(),"missing GPU completion");
        ++track::done;
        VK_OK(vkResetFences(gpu.device,1,&fence));
        net.clear();
        ++track::frames;
        track::calls+=calls;
        track::resets+=f.reset;
        Image rgb;
        rgb.reserve(W*H*3);
        for(unsigned y=0;y<H;++y)for(unsigned x=0;x<W;++x){
            auto p=colour.mapped+colour.plane+y*colour.pitch+x*4;
            require(p[3]==255,"unexpected alpha");
            rgb.insert(rgb.end(),p,p+3);
        }
        raw.write(reinterpret_cast<const char*>(rgb.data()),rgb.size());
        if(!fixed) {
            auto& reference=expected.at(j);
            if(reference.empty()){
                reference=rgb;
            } else require(reference==rgb,"cycle image mismatch at "+std::to_string(j));
        }
    };
    for(int i=1;i<=120;++i){
        for(int j=0;j<12;++j)frame(j,false);
        track::sample(i<=20?"warm":"cycle",i<=20?i:i-20);
    }
    require(std::set<Image>(expected.begin(),expected.end()).size()==12,"repeated clip image");
    for(int i=0;i<8192;++i) {
        frame(i,true);
        if(i%32==31)track::sample("steady",i+1);
    }
    raw.close();
    vkDestroyFence(gpu.device,fence,nullptr);
}
}

int main(int argc,char** argv)
try {
    require(argc==5,"net.spv stage-dir csv rgb");
    track::csv=std::fopen(argv[3],"w");
    require(track::csv,"CSV open");
    std::fprintf(track::csv,"phase,index,elapsed_ms,frames,submits,completed,calls,resets,rss_kib,hwm_kib,threads,fds,"
                "memory_handles,bytes,peak_bytes,allocations,frees,sets,tickets,images,views,buffers,pools,"
                "set_layouts,pipelines,pipeline_layouts,modules,command_pools,fences\n");
    track::sample("start",0);
    option("NR_RENODX_ROBUST","1");
    option("NR_RDX_CD","0");
    option("NR_RENODX_PROF","0");
    {
        Gpu gpu;
        gpu.open(false);
        std::ifstream maps("/proc/self/maps");
        std::string line;
        bool validation=false;
        while(std::getline(maps,line))if(line.find("libVkLayer_khronos_validation.so")!=std::string::npos)
            validation=true;
        maps.close();
        require(validation,"Khronos validation library not loaded");
        const auto* enabled=std::getenv("VK_LAYER_ENABLES");
        require(enabled && *enabled,"missing validation settings");
        std::printf("validation library mapped, VK_LAYER_ENABLES=%s\n",enabled);
        track::sample("device",0);
        {
            Surrogate net(gpu,argv[1]);
            exercise(gpu,net,argv[2],argv[4]);
            track::sample("stage_released",0);
        }
        track::sample("network_released",0);
    }
    track::sample("released",0);
    // Diagnostics only. Preserve the original end sample before asking glibc
    // whether it can release unused arena pages to the operating system.
    std::printf("malloc_trim result=%d\n",malloc_trim(0));
    track::sample("exit",0);
    require(track::sets.empty() && track::memory.empty() && track::creates==track::frees &&
            !track::bytes && track::frames==9632 && track::submissions==track::frames &&
            track::submissions==track::done,"incomplete release or submission");
    for(const auto& [name,count]:track::objects)require(!count,"live "+name);
    require(!std::fclose(track::csv),"CSV close");
    std::puts("PASS 20 warm + 100 measured cycles, 8192 fixed frames, byte-identical repeats and all fence receipts");
    return 0;
} catch (const std::exception& e){
    std::fprintf(stderr,"FAIL %s\n",e.what());
    return 1;
}
