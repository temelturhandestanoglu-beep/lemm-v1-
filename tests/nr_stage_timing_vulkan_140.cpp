#include "../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiStageQueries.h"
#include <cassert>
#include <iostream>
using namespace MochizukiTiming;
void Check(VkResult r){assert(r==VK_SUCCESS);}
int main(){
 VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO};app.apiVersion=VK_API_VERSION_1_1;
 VkInstanceCreateInfo ici{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};ici.pApplicationInfo=&app;
 VkInstance instance{};Check(vkCreateInstance(&ici,nullptr,&instance));
 uint32_t n=0;Check(vkEnumeratePhysicalDevices(instance,&n,nullptr));assert(n);
 std::vector<VkPhysicalDevice> devices(n);Check(vkEnumeratePhysicalDevices(instance,&n,devices.data()));auto physical=devices[0];
 VkPhysicalDeviceProperties props{};vkGetPhysicalDeviceProperties(physical,&props);
 vkGetPhysicalDeviceQueueFamilyProperties(physical,&n,nullptr);std::vector<VkQueueFamilyProperties> families(n);
 vkGetPhysicalDeviceQueueFamilyProperties(physical,&n,families.data());uint32_t family=0;
 while(family<n&&!(families[family].queueFlags&VK_QUEUE_COMPUTE_BIT))++family;assert(family<n);
 float priority=1;VkDeviceQueueCreateInfo qci{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};qci.queueFamilyIndex=family;qci.queueCount=1;qci.pQueuePriorities=&priority;
 VkDeviceCreateInfo dci{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};dci.queueCreateInfoCount=1;dci.pQueueCreateInfos=&qci;
 VkDevice device{};Check(vkCreateDevice(physical,&dci,nullptr,&device));VkQueue queue{};vkGetDeviceQueue(device,family,0,&queue);
 QueryPool queries;assert(queries.Create(device,physical,family));
 VkCommandPoolCreateInfo pci{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};pci.queueFamilyIndex=family;pci.flags=VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT;
 VkCommandPool pool{};Check(vkCreateCommandPool(device,&pci,nullptr,&pool));
 VkCommandBufferAllocateInfo ai{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};ai.commandPool=pool;ai.level=VK_COMMAND_BUFFER_LEVEL_PRIMARY;ai.commandBufferCount=3;
 VkCommandBuffer commands[3]{};Check(vkAllocateCommandBuffers(device,&ai,commands));
 VkFenceCreateInfo fci{VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};VkFence fences[3]{};for(auto& f:fences)Check(vkCreateFence(device,&fci,nullptr,&f));
 VkBufferCreateInfo bci{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};bci.size=1024*1024;bci.usage=VK_BUFFER_USAGE_TRANSFER_DST_BIT;
 VkBuffer buffer{};Check(vkCreateBuffer(device,&bci,nullptr,&buffer));VkMemoryRequirements req{};vkGetBufferMemoryRequirements(device,buffer,&req);
 VkMemoryAllocateInfo mai{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};mai.allocationSize=req.size;
 while(!(req.memoryTypeBits&(1u<<mai.memoryTypeIndex)))++mai.memoryTypeIndex;
 VkDeviceMemory memory{};Check(vkAllocateMemory(device,&mai,nullptr,&memory));Check(vkBindBufferMemory(device,buffer,memory,0));
 Identity id{1,2,3,512,512,1,1,0,true};Window window;window.Select(id);Pending pending[3];
 auto record=[&](unsigned slot){auto c=commands[slot];Check(vkResetCommandBuffer(c,0));VkCommandBufferBeginInfo bi{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};Check(vkBeginCommandBuffer(c,&bi));
  queries.Reset(c,slot);queries.Write(c,slot,0,VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT);
  queries.Write(c,slot,2,VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT);vkCmdFillBuffer(c,buffer,0,bci.size,0x140);
  queries.Write(c,slot,3,VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT);queries.Write(c,slot,1,VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT);Check(vkEndCommandBuffer(c));};
 auto submit=[&](unsigned slot,uint64_t serial){VkSubmitInfo si{VK_STRUCTURE_TYPE_SUBMIT_INFO};si.commandBufferCount=1;si.pCommandBuffers=&commands[slot];auto start=ClockNs();Check(vkQueueSubmit(queue,1,&si,fences[slot]));pending[slot].Submitted(id,serial,serial+100,serial,start);};
 auto consume=[&](unsigned slot){Check(vkWaitForFences(device,1,&fences[slot],VK_TRUE,1000000000));auto raw=queries.Read(slot,true);auto sample=pending[slot].Complete(true,raw,queries.validBits,queries.period,ClockNs());assert(sample&&sample->stageValid&&sample->bridgeValid);window.Add(*sample);assert(!pending[slot].Complete(true,raw,queries.validBits,queries.period,ClockNs()));return raw;};
 // First actual command slot completes and its old values remain available.
 record(0);submit(0,1);auto old=consume(0);assert(window.Get().stageCount==1);
 Check(vkResetFences(device,1,&fences[0]));record(0); // reset is only RECORDED
 auto stale=queries.Read(0,true);
 assert(stale.stageStart.available&&stale.stageEnd.available&&stale.stageStart.ticks==old.stageStart.ticks&&stale.stageEnd.ticks==old.stageEnd.ticks);
 // Dropped/cancelled submission cannot acquire identity from stale availability.
 assert(vkGetFenceStatus(device,fences[0])==VK_NOT_READY);
 assert(!pending[0].Complete(false,stale,queries.validBits,queries.period,ClockNs()));
 assert(!pending[0].Complete(true,stale,queries.validBits,queries.period,ClockNs()));
 assert(window.Get().stageCount==1);
 submit(0,2);consume(0);assert(window.Get().stageCount==2);
 // The same production query helper operates all three real slots.
 record(1);submit(1,3);record(2);submit(2,4);consume(1);consume(2);
 assert(window.Get().stageCount==4&&window.Get().bridgeCount==4);
 for(unsigned i=0;i<100;++i)assert(window.Get().stageCount==4);
 auto stats=window.Get();std::cout<<"device="<<props.deviceName<<" bits="<<queries.validBits<<" period_ns="<<queries.period
  <<" completed_unique="<<stats.stageCount<<" stage_median_ms="<<stats.stageMedian<<" bridge_median_ms="<<stats.bridgeMedian
  <<" stale_ready_before_submit=confirmed\n";
 queries.Destroy();vkDestroyBuffer(device,buffer,nullptr);vkFreeMemory(device,memory,nullptr);
 for(auto f:fences)vkDestroyFence(device,f,nullptr);vkDestroyCommandPool(device,pool,nullptr);vkDestroyDevice(device,nullptr);vkDestroyInstance(instance,nullptr);
}
