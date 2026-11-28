// Actual RenoDX Stage with only Vulkan and the neural-network callback modeled.
// Catches first-use compilation/allocation on the recording thread, missing
// preset/grade preparation, prepared-resource retirement on a motion gap, and
// partial preparation leaks. No shader, GPU or Windows driver is executed.
#include <vulkan/vulkan.h>
#define vkCmdPipelineBarrier allocation_ledger_barrier
#define vkCreateImage allocation_ledger_create_image
#include "mochi110_allocation_ledger.hpp"
#undef vkCreateImage
#undef vkCmdPipelineBarrier
#include "nr_renodx.hpp"
#include "nr_gpu_completion.hpp"
#include <algorithm>
#include <memory>
#include <set>

namespace boundary {
inline size_t commands=0, descriptors=0;
inline std::array<unsigned,4096> initialized{};
inline bool preparing=false;
inline bool clearing=false;
inline unsigned last_clear_count=0,clear_batches=0;
inline std::set<VkImage> cleared;
inline unsigned pyramid_steps=0,pyramid_count=0,pyramid_groups=0;
inline bool pyramid_push=false;
struct TrustTrace {
    bool active=false, before=false, cleared=false, ready=false;
    VkImage image{};
    unsigned neutral=0, writer=0, fill=0, debug=0;
    void frame(){before=cleared=ready=false;neutral=writer=fill=debug=0;}
} trust;
void command(VkCommandBuffer cmd) {
    alloc_test::require(cmd!=VK_NULL_HANDLE,"a GPU command was recorded without a command buffer");
    alloc_test::require(!preparing,"preparation recorded GPU commands");
    ++commands;
}
}
extern "C" {
VKAPI_ATTR VkResult VKAPI_CALL vkCreateImage(VkDevice device,const VkImageCreateInfo* info,const VkAllocationCallbacks* callbacks,VkImage* image) {
    auto result=allocation_ledger_create_image(device,info,callbacks,image);
    if(result==VK_SUCCESS && boundary::trust.active && boundary::preparing && info->format==VK_FORMAT_R16_SFLOAT){
        alloc_test::require(!boundary::trust.image,"ambiguous prepared R16F Trust image");
        boundary::trust.image=*image;
    }
    return result;
}
VKAPI_ATTR void VKAPI_CALL vkCmdPipelineBarrier(VkCommandBuffer c,VkPipelineStageFlags src,VkPipelineStageFlags dst,VkDependencyFlags,uint32_t memory_count,const VkMemoryBarrier* memory,uint32_t,const VkBufferMemoryBarrier*,uint32_t count,const VkImageMemoryBarrier* barriers) {
    boundary::command(c);
    if(memory_count && src==VK_PIPELINE_STAGE_ALL_COMMANDS_BIT && dst==VK_PIPELINE_STAGE_TRANSFER_BIT &&
       memory->srcAccessMask==(VK_ACCESS_MEMORY_READ_BIT|VK_ACCESS_MEMORY_WRITE_BIT) &&
       memory->dstAccessMask==VK_ACCESS_TRANSFER_WRITE_BIT) {
        boundary::clearing=true;boundary::cleared.clear();
    }
    if(boundary::clearing && memory_count && src==VK_PIPELINE_STAGE_TRANSFER_BIT && dst==VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT &&
       memory->srcAccessMask==VK_ACCESS_TRANSFER_WRITE_BIT && memory->dstAccessMask==(VK_ACCESS_SHADER_READ_BIT|VK_ACCESS_SHADER_WRITE_BIT)) {
        boundary::last_clear_count=boundary::cleared.size();++boundary::clear_batches;boundary::clearing=false;
    }
    for(uint32_t n=0;n<count;++n){const auto& b=barriers[n];
        auto& t=boundary::trust;
        if(t.active && t.image && b.image==t.image && b.oldLayout==VK_IMAGE_LAYOUT_GENERAL && b.newLayout==VK_IMAGE_LAYOUT_GENERAL) {
            if(src==VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT && dst==VK_PIPELINE_STAGE_TRANSFER_BIT &&
               b.srcAccessMask==(VK_ACCESS_SHADER_READ_BIT|VK_ACCESS_SHADER_WRITE_BIT) && b.dstAccessMask==VK_ACCESS_TRANSFER_WRITE_BIT)t.before=true;
            if(t.cleared && src==VK_PIPELINE_STAGE_TRANSFER_BIT && dst==VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT &&
               b.srcAccessMask==VK_ACCESS_TRANSFER_WRITE_BIT && b.dstAccessMask==(VK_ACCESS_SHADER_READ_BIT|VK_ACCESS_SHADER_WRITE_BIT))t.ready=true;
        }
        if(b.oldLayout==VK_IMAGE_LAYOUT_UNDEFINED&&b.newLayout==VK_IMAGE_LAYOUT_GENERAL){
            alloc_test::require(alloc_test::get(alloc_test::id(b.image),alloc_test::Kind::Image)!=nullptr,"transition used a dead image");
            ++boundary::initialized[alloc_test::index(alloc_test::id(b.image))];
        }
    }
}
VKAPI_ATTR VkResult VKAPI_CALL vkAllocateDescriptorSets(VkDevice,const VkDescriptorSetAllocateInfo* info,VkDescriptorSet* out) {
    using namespace alloc_test;get(id(info->descriptorPool),Kind::DescriptorPool);
    for(uint32_t i=0;i<info->descriptorSetCount;++i){get(id(info->pSetLayouts[i]),Kind::Dsl);out[i]=handle<VkDescriptorSet>(0x100000+(++boundary::descriptors));}
    return VK_SUCCESS;
}
VKAPI_ATTR VkResult VKAPI_CALL vkFreeDescriptorSets(VkDevice,VkDescriptorPool,uint32_t,const VkDescriptorSet*) {return VK_SUCCESS;}
VKAPI_ATTR VkResult VKAPI_CALL vkResetDescriptorPool(VkDevice,VkDescriptorPool p,VkDescriptorPoolResetFlags) {alloc_test::get(alloc_test::id(p),alloc_test::Kind::DescriptorPool);return VK_SUCCESS;}
VKAPI_ATTR void VKAPI_CALL vkUpdateDescriptorSets(VkDevice,uint32_t,const VkWriteDescriptorSet*,uint32_t,const VkCopyDescriptorSet*) {}
VKAPI_ATTR void VKAPI_CALL vkCmdBindPipeline(VkCommandBuffer c,VkPipelineBindPoint,VkPipeline p) {boundary::command(c);alloc_test::get(alloc_test::id(p),alloc_test::Kind::Pipeline);}
VKAPI_ATTR void VKAPI_CALL vkCmdBindDescriptorSets(VkCommandBuffer c,VkPipelineBindPoint,VkPipelineLayout p,uint32_t,uint32_t,const VkDescriptorSet*,uint32_t,const uint32_t*) {boundary::command(c);alloc_test::get(alloc_test::id(p),alloc_test::Kind::Layout);}
VKAPI_ATTR void VKAPI_CALL vkCmdPushConstants(VkCommandBuffer c,VkPipelineLayout p,VkShaderStageFlags,uint32_t,uint32_t bytes,const void* data) {
    boundary::command(c);alloc_test::get(alloc_test::id(p),alloc_test::Kind::Layout);
    auto& t=boundary::trust;
    if(t.active && bytes==96){
        uint32_t ip[24];std::memcpy(ip,data,sizeof(ip));
        const uint32_t mode=ip[8],flags=ip[11];
        if(flags&268435456u){
            if(mode==0 && (flags&652u)){++t.writer;t.ready=true;}
            if((mode==0 && (flags&536870912u)) || mode==4){
                ++t.fill;alloc_test::require(t.ready,"fill/pyramid reads Trust without current-frame producer");
            }
            if(mode==1 && (flags&262144u) && !(flags&(2097152u|4194304u))){
                ++t.debug;alloc_test::require(t.ready,"debug reads Trust without current-frame producer");
            }
        }
    }
    uint32_t pp[7]{};
    if(bytes==sizeof(pp))std::memcpy(pp,data,sizeof(pp));
    boundary::pyramid_push=bytes==sizeof(pp) && pp[4]==1 && pp[2]==(pp[0]+1)/2 && pp[3]==(pp[1]+1)/2 && pp[5]>=1 && pp[5]<=8;
    if(boundary::pyramid_push){boundary::pyramid_count=pp[5];boundary::pyramid_groups=(pp[2]*pp[5]+15)/16;}
}
VKAPI_ATTR void VKAPI_CALL vkCmdDispatch(VkCommandBuffer c,uint32_t x,uint32_t y,uint32_t z) {
    boundary::command(c);alloc_test::require(x&&y&&z,"zero dispatch extent");
    if(boundary::pyramid_push){++boundary::pyramid_steps;alloc_test::require(x==boundary::pyramid_groups,"packed pyramid dispatched wrong slot width");}
}
VKAPI_ATTR void VKAPI_CALL vkCmdCopyImage(VkCommandBuffer c,VkImage,VkImageLayout,VkImage,VkImageLayout,uint32_t,const VkImageCopy*) {boundary::command(c);}
VKAPI_ATTR void VKAPI_CALL vkCmdClearColorImage(VkCommandBuffer c,VkImage image,VkImageLayout layout,const VkClearColorValue* value,uint32_t,const VkImageSubresourceRange*) {
    boundary::command(c);
    auto& t=boundary::trust;
    if(t.active && image==t.image){
        alloc_test::require(t.before && layout==VK_IMAGE_LAYOUT_GENERAL && value->float32[0]==1.f,"Trust clear missing prior dependency or neutral value");
        ++t.neutral;t.cleared=true;
    }
    if(boundary::clearing){
        alloc_test::require(layout==VK_IMAGE_LAYOUT_GENERAL && value->uint32[0]==0 && value->uint32[1]==0 && value->uint32[2]==0 && value->uint32[3]==0,"increment not cleared to neutral");
        alloc_test::require(boundary::cleared.insert(image).second,"same increment cleared twice");
    }
}
VKAPI_ATTR void VKAPI_CALL vkCmdBlitImage(VkCommandBuffer c,VkImage,VkImageLayout,VkImage,VkImageLayout,uint32_t,const VkImageBlit*,VkFilter) {boundary::command(c);}
VKAPI_ATTR void VKAPI_CALL vkCmdCopyBuffer(VkCommandBuffer c,VkBuffer,VkBuffer,uint32_t,const VkBufferCopy*) {boundary::command(c);}
VKAPI_ATTR void VKAPI_CALL vkCmdCopyImageToBuffer(VkCommandBuffer c,VkImage,VkImageLayout,VkBuffer,uint32_t,const VkBufferImageCopy*) {boundary::command(c);}
VKAPI_ATTR void VKAPI_CALL vkCmdFillBuffer(VkCommandBuffer c,VkBuffer,VkDeviceSize,VkDeviceSize,uint32_t) {boundary::command(c);}
VKAPI_ATTR void VKAPI_CALL vkCmdResetQueryPool(VkCommandBuffer c,VkQueryPool,uint32_t,uint32_t) {boundary::command(c);}
VKAPI_ATTR void VKAPI_CALL vkCmdWriteTimestamp(VkCommandBuffer c,VkPipelineStageFlagBits,VkQueryPool,uint32_t) {boundary::command(c);}
VKAPI_ATTR void VKAPI_CALL vkGetPhysicalDeviceProperties(VkPhysicalDevice,VkPhysicalDeviceProperties* out) {*out={};out->limits.timestampPeriod=1.f;}
VKAPI_ATTR VkResult VKAPI_CALL vkCreateQueryPool(VkDevice,const VkQueryPoolCreateInfo*,const VkAllocationCallbacks*,VkQueryPool*) {return VK_ERROR_FEATURE_NOT_PRESENT;}
VKAPI_ATTR VkResult VKAPI_CALL vkGetQueryPoolResults(VkDevice,VkQueryPool,uint32_t,uint32_t,size_t,void*,VkDeviceSize,VkQueryResultFlags) {return VK_NOT_READY;}
VKAPI_ATTR VkResult VKAPI_CALL vkMapMemory(VkDevice,VkDeviceMemory,VkDeviceSize,VkDeviceSize,VkMemoryMapFlags,void**) {return VK_ERROR_MEMORY_MAP_FAILED;}
}

namespace {
using namespace alloc_test;
using nr::renodx::Stage;
using nr::renodx::StageConfig;
using nr::renodx::StageFrame;
using nr::renodx::Settings;
constexpr uint32_t W=65,H=47;
// The baseline lacks this API. Keep the baseline's actual first-record behavior
// executable so RED is a behavioral assertion, not a compilation failure.
template<class T> bool prepare(T& stage,uint32_t slots,uint32_t preset) {
    if constexpr(requires(T& s){s.prepare_interleaved(slots,preset);}) {
        stage.prepare_interleaved(slots,preset);return true;
    } else return false;
}
struct Heavy {size_t pipelines=0,images=0,memory=0;size_t total()const{return pipelines+images+memory;}};
Heavy made_since(size_t first) {
    Heavy h;
    for(size_t i=first+1;i<=s.next;++i){const auto kind=s.objects[i].kind;
        h.pipelines+=kind==Kind::Pipeline;h.images+=kind==Kind::Image;h.memory+=kind==Kind::Memory;}
    return h;
}
void no_heavy_since(size_t first) {
    const auto h=made_since(first);
    if(h.total()) throw std::runtime_error("recording performed heavyweight first-use work: pipelines="+std::to_string(h.pipelines)+" images="+std::to_string(h.images)+" memory="+std::to_string(h.memory));
}
nr::HostDevice host() {nr::HostDevice h;h.device=device();h.physical=handle<VkPhysicalDevice>(13);return h;}
StageConfig config(const char* shaders,uint32_t slots,uint32_t preset) {
    StageConfig c;c.shaders=shaders;c.width=c.nr_width=W;c.height=c.nr_height=H;
    c.frame_format=VK_FORMAT_R8G8B8A8_UNORM;c.present=1;c.settings.passes=1;
    c.settings.passes_mode=slots?1:0;c.settings.fast_method=0;
    c.settings.fast_interleaved_passes=slots?slots:3;c.settings.fast_interleaved_preset=preset;
    c.settings.detail_stability=1;return c;
}
struct Input {
    VkImage colour=make<VkImage>(Kind::Image),motion=make<VkImage>(Kind::Image),depth=make<VkImage>(Kind::Image);
    ~Input(){kill(id(depth),Kind::Image);kill(id(motion),Kind::Image);kill(id(colour),Kind::Image);}
    StageFrame frame(bool vectors=true,bool grade=false)const {
        StageFrame f;f.colour.image=colour;f.colour.format=VK_FORMAT_R8G8B8A8_UNORM;f.colour.width=W;f.colour.height=H;
        f.colour.before=f.colour.after=VK_IMAGE_LAYOUT_GENERAL;
        f.colour.usage=VK_IMAGE_USAGE_STORAGE_BIT|VK_IMAGE_USAGE_SAMPLED_BIT|VK_IMAGE_USAGE_TRANSFER_SRC_BIT|VK_IMAGE_USAGE_TRANSFER_DST_BIT;
        f.output=f.colour;f.after_upscale=false;
        if(vectors){f.motion=f.colour;f.motion.image=motion;f.motion.format=VK_FORMAT_R16G16_SFLOAT;f.motion_scale_x=f.motion_scale_y=1.f;
            f.depth=f.colour;f.depth.image=depth;f.depth.format=VK_FORMAT_R32_SFLOAT;}
        f.style_grade=grade;f.style_grade_accel=grade;return f;
    }
};
struct FrameResult {unsigned calls=0,resets=0,histories=0;uint32_t ran=0,slot=0;};
FrameResult record(Stage& stage,StageFrame frame) {
    const auto ticket=std::make_shared<nr::gpu::Recording>();
    nr::gpu::Scope scope(ticket);FrameResult result;
    try {
        result.ran=stage.record(handle<VkCommandBuffer>(17),frame,[&](uint32_t slot,const nr::ColourFrame&,const nr::ColourFrame&,bool reset){
            result.slot=slot;
            ++result.calls;result.resets+=reset;result.histories+=(stage.network_motion().history.image!=VK_NULL_HANDLE || stage.network_motion().use);
        });
    } catch(...) {ticket->seal();throw;}
    // This boundary discards recorded GPU commands; sealing with no submission
    // is the production owner's explicit never-submitted receipt, not GPU proof.
    ticket->seal();return result;
}
void ready(Stage& stage,uint32_t slots,uint32_t preset) {
    const auto cmds=boundary::commands,submits=nr::gpu::submissions.load();
    boundary::preparing=true;
    try{const bool api=prepare(stage,slots,preset);(void)api;}
    catch(...){boundary::preparing=false;throw;}
    boundary::preparing=false;
    require(boundary::commands==cmds&&!s.submits&&!s.waits&&nr::gpu::submissions.load()==submits,"preparation fabricated GPU work or completion");
}
void first_record(const char* shaders,uint32_t slots,uint32_t preset,bool grade,bool gap,bool cold_gap,bool legacy) {
    s.reset();boundary::commands=boundary::descriptors=0;boundary::initialized={};
    {
        Input input;auto cfg=config(shaders,slots,preset);if(grade)cfg.settings.style=1;
        Stage stage(host(),cfg);const auto preparation_start=s.next;if(!legacy)ready(stage,slots,preset);
        const auto preparation_end=s.next;
        const auto prepared_transitions=[&](unsigned expected){
            for(size_t i=preparation_start+1;i<=preparation_end;++i)if(s.objects[i].kind==Kind::Image){
                require(s.objects[i].alive,"prepared image was retired during a motion gap");
                require(boundary::initialized[i]==expected,"prepared image did not receive exactly one first-record transition");
            }
        };
        prepared_transitions(0);
        if(cold_gap){const auto first=s.next;auto absent=record(stage,input.frame(false,grade));require(absent.calls==1,"missing motion did not preserve one-pass fallback");if(!legacy)no_heavy_since(first);}
        auto frame=input.frame(true,grade);if(legacy)frame.depth={};
        const auto first=s.next;const auto batches=boundary::clear_batches;auto result=record(stage,frame);
        require(boundary::clear_batches==batches+1 && boundary::last_clear_count==slots*2,"reset did not clear both increment banks with covering barriers");
        require(result.calls==1&&result.ran==1&&result.resets==1&&!result.histories&&!result.slot,"initial Interleaved frame must seed just slot zero");
        require(stage.facts().interleaved&&stage.facts().il_motion&&stage.facts().il_depth==!legacy,"Interleaved guide facts absent");
        if(legacy)require(made_since(first).total()>0,"unprepared consumer lost its legacy lazy path");else no_heavy_since(first);
        prepared_transitions(1);
        const auto steady_start=s.next;
        for(unsigned slot=1;slot<slots;++slot){
            auto seed=record(stage,frame);
            require(seed.calls==1 && seed.slot==slot && seed.resets==1 && !seed.histories && stage.facts().il_reset,"seed frame reused history or ran wrong slot");
        }
        auto steady=record(stage,frame);
        require(steady.calls==1&&steady.resets==0&&steady.histories==1&&!stage.facts().il_reset,"steady Interleaved frame did not use one scheduled slot and its history");
        if(!legacy)no_heavy_since(steady_start);
        prepared_transitions(1);
        if (!legacy) {
            auto cut=frame;cut.reset=true;
            auto first_after_cut=record(stage,cut);
            require(first_after_cut.calls==1 && first_after_cut.slot==0 && first_after_cut.resets==1 && !first_after_cut.histories,"explicit reset retained slot history");
            auto disabled=cfg.settings;disabled.nr_enabled=false;stage.set(disabled);
            auto bypass=record(stage,frame);
            require(!bypass.calls && !stage.facts().interleaved && !stage.facts().il_reset,"bypass claimed a previous IL submission");
            stage.set(cfg.settings);
            auto resumed=record(stage,frame);
            require(resumed.calls==1 && resumed.slot==0 && resumed.resets==1 && !resumed.histories,"bypass did not invalidate slot history");
            no_heavy_since(steady_start);
        }
        if(gap){
            const auto held=s.next;auto absent=record(stage,input.frame(false,grade));require(absent.calls==1,"motion gap lost fallback");no_heavy_since(held);
            const auto resumed=s.next;auto returned=record(stage,input.frame(true,grade));
            require(returned.calls==1&&returned.resets==1&&!returned.histories&&!returned.slot&&stage.facts().il_reset,"motion return reused stale Interleaved history");no_heavy_since(resumed);
            prepared_transitions(1);
            for(unsigned repeat=0;repeat<3;++repeat) {
                auto lost=record(stage,input.frame(false,grade));require(lost.calls==1 && !stage.facts().interleaved,"interrupted seed lost fallback");
                auto fresh=record(stage,input.frame(true,grade));require(fresh.calls==1 && fresh.slot==0 && fresh.resets==1 && !fresh.histories,"gap during seeding did not restart from zero");
            }
            no_heavy_since(resumed);
        }
    }
    empty();require(!s.submits,"Stage submitted GPU work");
}
void depth_borrow_cleanup(const char* shaders) {
    s.reset();{
        Input input;Stage stage(host(),config(shaders,3,1));record(stage,input.frame());
    }empty();
}
void preset_resolution(const char* shaders,uint32_t override_preset) {
    for(const uint32_t configured:{0u,1u,2u,99u}){
        const auto expected=override_preset?override_preset:configured==1u||configured==2u?configured:nr::fast::kDefaultInterleavedPreset;
        require(nr::renodx::resolve_interleaved_preset(configured)==expected,"effective preset changed the environment/default semantics");
        s.reset();{
            Input input;Stage stage(host(),config(shaders,3,configured));const auto start=s.next;ready(stage,3,configured);
            const auto made=made_since(start);
            require(made.pipelines==(expected==1u?14u:16u)&&made.images==(expected==1u?29u:31u),"preparation did not select exactly the effective preset and its grade variant");
            const auto first=s.next;auto result=record(stage,input.frame());require(result.calls==1&&result.resets==1,"resolved preset failed to record");no_heavy_since(first);
        }empty();
    }
}
void mismatch(const char* shaders,uint32_t initial,uint32_t requested,uint32_t first_preset,uint32_t new_preset) {
    s.reset();{
        Input input;auto cfg=config(shaders,initial,first_preset);Stage stage(host(),cfg);ready(stage,initial,first_preset);
        auto change=cfg.settings;change.passes_mode=requested?1:0;change.fast_interleaved_passes=requested;change.fast_interleaved_preset=new_preset;stage.set(change);
        const auto before=s.next,commands=boundary::commands;bool caught=false;
        try{record(stage,input.frame());}catch(const std::exception&){caught=true;}
        require(caught,"unprepared Interleaved request was accepted");no_heavy_since(before);
        require(boundary::commands==commands,"unprepared request recorded partial GPU work");
    }empty();
}
void after_record(const char* shaders) {
    s.reset();{
        Input input;auto cfg=config(shaders,3,1);Stage stage(host(),cfg);ready(stage,3,1);record(stage,input.frame());
        const auto before=s.next;bool caught=false;
        try{require(prepare(stage,2,2),"preparation API absent");}catch(const std::exception&){caught=true;}
        require(caught,"preparation accepted a stage that already recorded");no_heavy_since(before);
    }empty();
}
void preparation_fault(const char* shaders,uint32_t preset,size_t api_fault,long cpu_fault,bool need_fault,size_t* calls,long* cpp) {
    s.reset();{
        Stage stage(host(),config(shaders,3,preset));
        s.api_calls=0;s.fail_api=api_fault;cpp_at=cpu_fault;cpp_calls=0;bool caught=false;
        try{require(prepare(stage,3,preset),"preparation API absent");}catch(const std::exception&){caught=true;}
        cpp_at=-1;if(calls)*calls=s.api_calls;if(cpp)*cpp=cpp_calls;
        require(caught==need_fault,"preparation outcome did not match injected failure");
        if(api_fault)require(s.injected,"preparation Vulkan fault site not reached");
        if(cpu_fault>0)require(cpp_failed,"preparation CPU fault site not reached");
        require(!s.submits&&!s.waits,"preparation performed GPU work");
        if(caught){
            s.fail_api=0;const auto before=s.next,commands=boundary::commands;bool retry=false,recording=false;
            try{prepare(stage,3,preset);}catch(const std::exception&){retry=true;}
            try{record(stage,StageFrame{});}catch(const std::exception&){recording=true;}
            require(retry&&recording,"partially prepared stage admitted retry or recording");no_heavy_since(before);
            require(boundary::commands==commands,"partially prepared stage recorded GPU work");
        }
    }empty();
}
void faults(const char* shaders,uint32_t preset,bool cpu) {
    size_t sites=0;long allocations=0;preparation_fault(shaders,preset,0,0,false,&sites,&allocations);
    if(cpu)for(long n=1;n<=allocations;++n)preparation_fault(shaders,preset,0,n,true,nullptr,nullptr);
    else for(size_t n=1;n<=sites;++n)preparation_fault(shaders,preset,n,-1,true,nullptr,nullptr);
    preparation_fault(shaders,preset,0,-1,false,nullptr,nullptr);
    std::cout<<" fault_sites="<<(cpu?allocations:long(sites));
}
}
int main(int argc,char** argv){try{
    require(argc==3,"case and shader directory required");std::string name=argv[1];
    unsigned preset=1,slots=3;if(name.find("-2-")!=std::string::npos)preset=2;
    if(name.back()>='2' && name.back()<='8')slots=unsigned(name.back()-'0');
    if(name=="mismatch-off-on")mismatch(argv[2],0,3,1,1);
    else if(name=="mismatch-count")mismatch(argv[2],3,8,1,1);
    else if(name=="mismatch-preset")mismatch(argv[2],3,3,1,2);
    else if(name.starts_with("trust-")) {
        auto& t=boundary::trust;t.active=true;s.reset();{
            Input input;auto cfg=config(argv[2],3,preset);Stage stage(host(),cfg);ready(stage,3,preset);
            require(t.image!=VK_NULL_HANDLE,"missing prepared Trust input");
            const bool fill=name.find("debug-only")==std::string::npos && name.find("disabled")==std::string::npos;
            const bool debug=name.find("fill-only")==std::string::npos && name.find("disabled")==std::string::npos;
            bool previous=false;unsigned frame=0;
            for(bool depth:{false,true,true,false,true,true}) {
                t.frame();auto f=input.frame();if(!depth)f.depth={};
                record(stage,f);
                const bool moved=frame++>0,writer=moved && depth && previous;
                require(t.writer==unsigned(writer),"Trust depth producer consumed discontinuous depth");
                require(t.fill==(moved && fill?2u:0u) && t.debug==unsigned(moved && debug),"requested Trust readers missing");
                require(t.neutral==unsigned(moved && !writer && (fill||debug)),"missing or redundant neutral Trust initialization");
                previous=depth;
            }
        }empty();
    }
    else if(name.starts_with("capacity-")) {
        s.reset();{
            Input input;auto cfg=config(argv[2],3,preset);Stage stage(host(),cfg);ready(stage,3,preset);
            for(unsigned count:{3u,0u,3u,2u,0u,2u}) {
                auto settings=cfg.settings;settings.passes_mode=count?1:0;settings.fast_interleaved_passes=count;stage.set(settings);
                auto before=s.next;
                for(unsigned i=0;i<=count;++i){
                    auto steps=boundary::pyramid_steps;auto r=record(stage,input.frame());require(r.calls==1 && r.ran==1,"capacity transition burst");
                    if(count && i>0)require(boundary::pyramid_steps==steps+5 && boundary::pyramid_count==std::min(i+1,count),"packed pyramid used allocation capacity instead of active slots");
                    if(count)require(r.slot==i%count && r.resets==(i<count) && r.histories==(i==count),"capacity transition stale history or wrong slot");
                }
                no_heavy_since(before);
            }
        }empty();
    }
    else if(name=="after-record")after_record(argv[2]);
    else if(name=="depth-borrow-cleanup")depth_borrow_cleanup(argv[2]);
    else if(name.starts_with("preset-"))preset_resolution(argv[2],name=="preset-env-1"?1u:name=="preset-env-2"?2u:0u);
    else if(name.starts_with("fault-gpu"))faults(argv[2],preset,false);
    else if(name.starts_with("fault-cpu"))faults(argv[2],preset,true);
    else first_record(argv[2],slots,preset,name.find("grade")!=std::string::npos,name.find("gap")!=std::string::npos,name.find("cold-gap")!=std::string::npos,name.starts_with("legacy"));
    std::cout<<" PASS "<<name<<" commands="<<boundary::commands<<"\n";return 0;
}catch(const std::exception& e){cpp_at=-1;boundary::preparing=false;std::cerr<<"FAIL "<<(argc>1?argv[1]:"case")<<": "<<e.what()<<" live="<<s.live()<<" invalid="<<s.violations<<"\n";
    for(size_t n=1;n<=s.next;++n)if(s.objects[n].alive)std::cerr<<" live_handle="<<base+n<<" kind="<<int(s.objects[n].kind)<<" parent="<<s.objects[n].parent<<"\n";
    return 1;}}
