#include "third_party/mochizuki/windows/src/core/nr_runtime.hpp"
#include "third_party/mochizuki/windows/src/core/nr_renodx.hpp"
#include "third_party/mochizuki/windows/src/core/nr_gpu_completion.hpp"
#include <algorithm>
// Recording-only Vulkan boundaries. The production Reno callback below uses the
// real result types; these API doubles neither submit nor claim GPU execution.
extern "C" {
VKAPI_ATTR void VKAPI_CALL vkCmdPipelineBarrier(VkCommandBuffer,VkPipelineStageFlags,VkPipelineStageFlags,VkDependencyFlags,uint32_t,const VkMemoryBarrier*,uint32_t,const VkBufferMemoryBarrier*,uint32_t,const VkImageMemoryBarrier*){}
VKAPI_ATTR void VKAPI_CALL vkCmdCopyImage(VkCommandBuffer,VkImage,VkImageLayout,VkImage,VkImageLayout,uint32_t,const VkImageCopy*){}
VKAPI_ATTR void VKAPI_CALL vkCmdClearColorImage(VkCommandBuffer,VkImage,VkImageLayout,const VkClearColorValue*,uint32_t,const VkImageSubresourceRange*){}
}
constexpr unsigned kImageUsage=0;
template<class... T>void ImageBarrier(T...){}
struct Stage {
 nr::renodx::Settings settings;
 bool skip=false;
 // This double records only the normal stack; real Interleaved branch facts
 // are exercised by the production Stage fixture.
 nr::renodx::Stage::Facts facts()const{return {};}
 nr::renodx::Stage::NetworkMotion network_motion()const{return {};}
 void set(const nr::renodx::Settings& s){settings=s;}
 void record(VkCommandBuffer c,const nr::renodx::StageFrame& f,const nr::renodx::Stage::Network& network){
  auto cmd=c;const bool v6=true;
  struct Impl {static void copy_general(VkCommandBuffer,int,int){}};
  int executed=0;float final_transfer=1,final_color=1;bool final_shaped=false;
  for(unsigned k=0;k<nr::renodx::stack_passes(settings);++k){
   float transfer=skip?0.f:1.f,color=transfer;int ref=0,write=0;
#include "stage-skip.inc"
   network(k,f.colour,f.output,f.reset);
  }
  (void)executed;(void)final_transfer;(void)final_color;(void)final_shaped;
 }
};
namespace nr {
struct Runtime::Impl {};
Runtime::Runtime(const HostDevice&,const RuntimeConfig&){}
Runtime::~Runtime()=default;
void Runtime::set_style_grade(bool){}
bool Runtime::style_grade_active()const{return true;}
bool Runtime::style_grade_accelerated()const{return true;}
}
struct Core : nr::Runtime {
 Core():nr::Runtime(nr::HostDevice{},nr::RuntimeConfig{}){}
 Stage* reno=nullptr;unsigned renoPasses=0;struct {VkImage image=nullptr;} first,exposure;
 // Composition's observed pass count is a host result, not the removed
 // pre-0.1.0 RecordResult member. One Reno callback returns one actual core
 // RecordResult; the extracted production callback counts applied results.
 struct {unsigned network_dispatches=0;bool applied=false;unsigned passes=0;} observed;
 unsigned submittedCompositions=0;
 void release_feature(unsigned){}
 template<class... T> nr::EngineResult RecordNetwork(T...){
  nr::EngineResult r{};r.frame.network_dispatches=observed.network_dispatches;
  r.frame.applied=observed.applied;return r;
 }
 template<class Job>bool RecordWilsjo2(VkCommandBuffer,const nr::EngineFrame&,const Job&,
                                      uint32_t& calls,uint32_t& passes,bool&){
  calls=observed.network_dispatches;passes=observed.applied?observed.passes:0;return false;
 }
 void SubmittedComposition(const nr::gpu::Ticket& ticket){
  if(!ticket)throw std::runtime_error("missing composition ticket");
  ++submittedCompositions;
 }
};

// This fixture observes model work and admission. Actual query ownership and
// completion are independently executed by nr_stage_timing_140.
namespace MochizukiTiming { inline uint64_t ClockNs(){return 0;} }
