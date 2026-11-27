#pragma once
// Deterministic Vulkan ownership boundary. No device or shader is executed.
#include <vulkan/vulkan.h>
#include <array>
#include <atomic>
#include <condition_variable>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <mutex>
#include <new>
#include <stdexcept>
#include <string>
#include <type_traits>
#include <vector>

namespace alloc_test {
inline long cpp_at=-1, cpp_calls=0;
inline bool cpp_failed=false;
inline void allocation() {
    if(cpp_at<0)return;
    ++cpp_calls;
    if(cpp_at && cpp_calls==cpp_at){cpp_failed=true;cpp_at=-1;throw std::bad_alloc();}
}
enum class Kind { None, Image, Memory, View, Sampler, Buffer, Pool, Cmd, Fence, DescriptorPool, Dsl, Layout, Module, Pipeline };
struct Object {Kind kind=Kind::None;bool alive=false;uint64_t parent=0;VkDeviceSize size=0;};
struct Ledger {
    std::array<Object,4096> objects{};
    size_t next=0, api_calls=0, fail_api=0;
    unsigned violations=0, submits=0, waits=0;
    bool injected=false, no_type=false, arm_cpp_after_sampler=false, pending=false, unknown_wait=false;
    bool allow=false, parked=false, ended=false, lost=false;
    std::mutex mutex;
    std::condition_variable changed;
    void reset(size_t fail=0) {
        objects={};next=api_calls=0;fail_api=fail;violations=submits=waits=0;
        injected=no_type=arm_cpp_after_sampler=pending=unknown_wait=allow=parked=ended=lost=false;
        cpp_at=-1;cpp_calls=0;cpp_failed=false;
    }
    void check(bool okay){if(!okay)++violations;}
    size_t live()const{size_t n=0;for(const auto& o:objects)n+=o.alive;return n;}
};
inline Ledger s;
template<class T>T handle(uint64_t id){if constexpr(std::is_pointer_v<T>)return reinterpret_cast<T>(uintptr_t(id));else return static_cast<T>(id);}
template<class T>uint64_t id(T value){if constexpr(std::is_pointer_v<T>)return reinterpret_cast<uintptr_t>(value);else return static_cast<uint64_t>(value);}
inline constexpr uint64_t poison=0xdeadf00d,base=0x1000;
inline size_t index(uint64_t value){return value>=base&&value<base+s.objects.size()?size_t(value-base):s.objects.size();}
inline Object* get(uint64_t value,Kind kind){const auto i=index(value);if(i>=s.objects.size()||!s.objects[i].alive||s.objects[i].kind!=kind){++s.violations;return nullptr;}return &s.objects[i];}
template<class T>T make(Kind kind,uint64_t parent=0,VkDeviceSize bytes=0){const size_t i=++s.next;if(i>=s.objects.size())throw std::runtime_error("ledger exhausted");s.objects[i]={kind,true,parent,bytes};return handle<T>(base+i);}
inline void kill(uint64_t value,Kind kind){if(!value)return;auto* object=get(value,kind);if(!object)return;
    s.check(!s.pending);
    for(const auto& child:s.objects)if(child.alive&&child.parent==value)++s.violations;
    object->alive=false;
}
inline bool fail(){++s.api_calls;if(s.fail_api&&s.api_calls==s.fail_api){s.injected=true;return true;}return false;}
template<class T>VkResult create(T* out,Kind kind,uint64_t parent=0,VkDeviceSize bytes=0){
    if(fail()){*out=handle<T>(poison);return VK_ERROR_OUT_OF_DEVICE_MEMORY;}
    *out=make<T>(kind,parent,bytes);return VK_SUCCESS;
}
inline VkDevice device(){return handle<VkDevice>(11);}
inline VkQueue queue(){return handle<VkQueue>(12);}
inline void require(bool value,const char* why){if(!value)throw std::runtime_error(why);}
inline void empty(){require(s.violations==0,"invalid release, premature release, or destruction order");require(s.live()==0,"Vulkan object leaked");}
}
void* operator new(std::size_t size){alloc_test::allocation();if(void* p=std::malloc(size?size:1))return p;throw std::bad_alloc();}
void* operator new[](std::size_t size){return ::operator new(size);}
void operator delete(void* p) noexcept{std::free(p);}
void operator delete(void* p,std::size_t) noexcept{std::free(p);}
void operator delete[](void* p) noexcept{std::free(p);}
void operator delete[](void* p,std::size_t) noexcept{std::free(p);}

extern "C" {
VKAPI_ATTR void VKAPI_CALL vkGetPhysicalDeviceMemoryProperties(VkPhysicalDevice,VkPhysicalDeviceMemoryProperties* out){*out={};out->memoryTypeCount=1;out->memoryTypes[0]={VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT,0};}
VKAPI_ATTR void VKAPI_CALL vkGetPhysicalDeviceFormatProperties(VkPhysicalDevice,VkFormat,VkFormatProperties* out){*out={};out->optimalTilingFeatures=VK_FORMAT_FEATURE_STORAGE_IMAGE_BIT|VK_FORMAT_FEATURE_SAMPLED_IMAGE_BIT|VK_FORMAT_FEATURE_BLIT_SRC_BIT|VK_FORMAT_FEATURE_BLIT_DST_BIT;}
VKAPI_ATTR VkResult VKAPI_CALL vkCreateImage(VkDevice,const VkImageCreateInfo* info,const VkAllocationCallbacks*,VkImage* out){return alloc_test::create(out,alloc_test::Kind::Image,0,VkDeviceSize(info->extent.width)*info->extent.height);}
VKAPI_ATTR void VKAPI_CALL vkGetImageMemoryRequirements(VkDevice,VkImage image,VkMemoryRequirements* out){alloc_test::get(alloc_test::id(image),alloc_test::Kind::Image);*out={4096,256,alloc_test::s.no_type?0u:1u};}
VKAPI_ATTR VkResult VKAPI_CALL vkAllocateMemory(VkDevice,const VkMemoryAllocateInfo* info,const VkAllocationCallbacks*,VkDeviceMemory* out){return alloc_test::create(out,alloc_test::Kind::Memory,0,info->allocationSize);}
VKAPI_ATTR VkResult VKAPI_CALL vkBindImageMemory(VkDevice,VkImage image,VkDeviceMemory memory,VkDeviceSize offset){using namespace alloc_test;auto* object=get(id(image),Kind::Image);auto* mem=get(id(memory),Kind::Memory);s.check(mem&&offset+4096<=mem->size);if(fail())return VK_ERROR_OUT_OF_DEVICE_MEMORY;if(object)object->parent=id(memory);return VK_SUCCESS;}
VKAPI_ATTR VkResult VKAPI_CALL vkCreateImageView(VkDevice,const VkImageViewCreateInfo* info,const VkAllocationCallbacks*,VkImageView* out){alloc_test::get(alloc_test::id(info->image),alloc_test::Kind::Image);return alloc_test::create(out,alloc_test::Kind::View,alloc_test::id(info->image));}
VKAPI_ATTR VkResult VKAPI_CALL vkCreateSampler(VkDevice,const VkSamplerCreateInfo*,const VkAllocationCallbacks*,VkSampler* out){const auto result=alloc_test::create(out,alloc_test::Kind::Sampler);if(result==VK_SUCCESS&&alloc_test::s.arm_cpp_after_sampler){alloc_test::cpp_at=1;alloc_test::cpp_calls=0;}return result;}
VKAPI_ATTR void VKAPI_CALL vkDestroySampler(VkDevice,VkSampler object,const VkAllocationCallbacks*){alloc_test::kill(alloc_test::id(object),alloc_test::Kind::Sampler);}
VKAPI_ATTR void VKAPI_CALL vkDestroyImageView(VkDevice,VkImageView object,const VkAllocationCallbacks*){alloc_test::kill(alloc_test::id(object),alloc_test::Kind::View);}
VKAPI_ATTR void VKAPI_CALL vkDestroyImage(VkDevice,VkImage object,const VkAllocationCallbacks*){alloc_test::kill(alloc_test::id(object),alloc_test::Kind::Image);}
VKAPI_ATTR void VKAPI_CALL vkFreeMemory(VkDevice,VkDeviceMemory object,const VkAllocationCallbacks*){alloc_test::kill(alloc_test::id(object),alloc_test::Kind::Memory);}
VKAPI_ATTR VkResult VKAPI_CALL vkCreateBuffer(VkDevice,const VkBufferCreateInfo* info,const VkAllocationCallbacks*,VkBuffer* out){return alloc_test::create(out,alloc_test::Kind::Buffer,0,info->size);}
VKAPI_ATTR void VKAPI_CALL vkGetBufferMemoryRequirements(VkDevice,VkBuffer buffer,VkMemoryRequirements* out){const auto* object=alloc_test::get(alloc_test::id(buffer),alloc_test::Kind::Buffer);*out={object?std::max(VkDeviceSize(4096),object->size):4096,256,1};}
VKAPI_ATTR VkResult VKAPI_CALL vkBindBufferMemory(VkDevice,VkBuffer buffer,VkDeviceMemory memory,VkDeviceSize){using namespace alloc_test;auto* object=get(id(buffer),Kind::Buffer);get(id(memory),Kind::Memory);if(fail())return VK_ERROR_OUT_OF_DEVICE_MEMORY;if(object)object->parent=id(memory);return VK_SUCCESS;}
VKAPI_ATTR void VKAPI_CALL vkDestroyBuffer(VkDevice,VkBuffer object,const VkAllocationCallbacks*){alloc_test::kill(alloc_test::id(object),alloc_test::Kind::Buffer);}
VKAPI_ATTR void VKAPI_CALL vkUnmapMemory(VkDevice,VkDeviceMemory){++alloc_test::s.violations;}
VKAPI_ATTR VkResult VKAPI_CALL vkCreateDescriptorPool(VkDevice,const VkDescriptorPoolCreateInfo*,const VkAllocationCallbacks*,VkDescriptorPool* out){return alloc_test::create(out,alloc_test::Kind::DescriptorPool);}
VKAPI_ATTR void VKAPI_CALL vkDestroyDescriptorPool(VkDevice,VkDescriptorPool object,const VkAllocationCallbacks*){alloc_test::kill(alloc_test::id(object),alloc_test::Kind::DescriptorPool);}
VKAPI_ATTR VkResult VKAPI_CALL vkCreateDescriptorSetLayout(VkDevice,const VkDescriptorSetLayoutCreateInfo*,const VkAllocationCallbacks*,VkDescriptorSetLayout* out){return alloc_test::create(out,alloc_test::Kind::Dsl);}
VKAPI_ATTR void VKAPI_CALL vkDestroyDescriptorSetLayout(VkDevice,VkDescriptorSetLayout object,const VkAllocationCallbacks*){alloc_test::kill(alloc_test::id(object),alloc_test::Kind::Dsl);}
VKAPI_ATTR VkResult VKAPI_CALL vkCreatePipelineLayout(VkDevice,const VkPipelineLayoutCreateInfo*,const VkAllocationCallbacks*,VkPipelineLayout* out){return alloc_test::create(out,alloc_test::Kind::Layout);}
VKAPI_ATTR void VKAPI_CALL vkDestroyPipelineLayout(VkDevice,VkPipelineLayout object,const VkAllocationCallbacks*){alloc_test::kill(alloc_test::id(object),alloc_test::Kind::Layout);}
VKAPI_ATTR VkResult VKAPI_CALL vkCreateShaderModule(VkDevice,const VkShaderModuleCreateInfo* info,const VkAllocationCallbacks*,VkShaderModule* out){alloc_test::s.check(info->codeSize==20&&info->pCode[0]==0x07230203);return alloc_test::create(out,alloc_test::Kind::Module);}
VKAPI_ATTR void VKAPI_CALL vkDestroyShaderModule(VkDevice,VkShaderModule object,const VkAllocationCallbacks*){alloc_test::kill(alloc_test::id(object),alloc_test::Kind::Module);}
VKAPI_ATTR VkResult VKAPI_CALL vkCreateComputePipelines(VkDevice,VkPipelineCache,uint32_t count,const VkComputePipelineCreateInfo* info,const VkAllocationCallbacks*,VkPipeline* out){using namespace alloc_test;s.check(count==1);get(id(info->layout),Kind::Layout);get(id(info->stage.module),Kind::Module);return create(out,Kind::Pipeline,id(info->layout));}
VKAPI_ATTR void VKAPI_CALL vkDestroyPipeline(VkDevice,VkPipeline object,const VkAllocationCallbacks*){alloc_test::kill(alloc_test::id(object),alloc_test::Kind::Pipeline);}
VKAPI_ATTR void VKAPI_CALL vkDestroyQueryPool(VkDevice,VkQueryPool,const VkAllocationCallbacks*){++alloc_test::s.violations;}
VKAPI_ATTR VkResult VKAPI_CALL vkCreateCommandPool(VkDevice,const VkCommandPoolCreateInfo*,const VkAllocationCallbacks*,VkCommandPool* out){return alloc_test::create(out,alloc_test::Kind::Pool);}
VKAPI_ATTR VkResult VKAPI_CALL vkAllocateCommandBuffers(VkDevice,const VkCommandBufferAllocateInfo* info,VkCommandBuffer* out){return alloc_test::create(out,alloc_test::Kind::Cmd,alloc_test::id(info->commandPool));}
VKAPI_ATTR VkResult VKAPI_CALL vkBeginCommandBuffer(VkCommandBuffer,const VkCommandBufferBeginInfo*){return alloc_test::fail()?VK_ERROR_OUT_OF_HOST_MEMORY:VK_SUCCESS;}
VKAPI_ATTR VkResult VKAPI_CALL vkEndCommandBuffer(VkCommandBuffer){return alloc_test::fail()?VK_ERROR_OUT_OF_HOST_MEMORY:VK_SUCCESS;}
VKAPI_ATTR VkResult VKAPI_CALL vkCreateFence(VkDevice,const VkFenceCreateInfo*,const VkAllocationCallbacks*,VkFence* out){return alloc_test::create(out,alloc_test::Kind::Fence);}
VKAPI_ATTR void VKAPI_CALL vkDestroyFence(VkDevice,VkFence object,const VkAllocationCallbacks*){alloc_test::kill(alloc_test::id(object),alloc_test::Kind::Fence);}
VKAPI_ATTR void VKAPI_CALL vkDestroyCommandPool(VkDevice,VkCommandPool object,const VkAllocationCallbacks*){using namespace alloc_test;for(auto& child:s.objects)if(child.alive&&child.parent==id(object)&&child.kind==Kind::Cmd)child.alive=false;kill(id(object),Kind::Pool);}
VKAPI_ATTR void VKAPI_CALL vkCmdPipelineBarrier(VkCommandBuffer,VkPipelineStageFlags,VkPipelineStageFlags,VkDependencyFlags,uint32_t,const VkMemoryBarrier*,uint32_t,const VkBufferMemoryBarrier*,uint32_t,const VkImageMemoryBarrier*){}
VKAPI_ATTR VkResult VKAPI_CALL vkQueueSubmit(VkQueue,uint32_t,const VkSubmitInfo*,VkFence){using namespace alloc_test;if(fail())return VK_ERROR_OUT_OF_DEVICE_MEMORY;++s.submits;s.pending=true;return VK_SUCCESS;}
VKAPI_ATTR VkResult VKAPI_CALL vkWaitForFences(VkDevice,uint32_t,const VkFence*,VkBool32,uint64_t){using namespace alloc_test;std::unique_lock lock(s.mutex);++s.waits;
    if(s.unknown_wait){if(s.waits==1)return VK_TIMEOUT;s.parked=true;s.changed.notify_all();s.changed.wait(lock,[]{return s.allow;});}
    s.pending=false;return s.lost?VK_ERROR_DEVICE_LOST:VK_SUCCESS;
}
}
