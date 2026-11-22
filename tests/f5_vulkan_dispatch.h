#pragma once
// Software Vulkan harness for F5 Match, Smooth and NR Trust readbacks.
#include <vulkan/vulkan.h>
#include <vector>
#include <string>
#include <fstream>
#include <iostream>
#include <cmath>
#include <cstring>
#include <stdexcept>
#include <bit>
#include <algorithm>
#include <array>
#include <cstdint>
#include <iomanip>
void ck(VkResult r){if(r)throw std::runtime_error("Vulkan "+std::to_string(r));}
void need(bool yes,const char* msg){if(!yes)throw std::runtime_error(msg);}
struct Buf{VkBuffer b{};VkDeviceMemory mem{};void* data{};size_t bytes=0;};
struct Img{VkImage i{};VkDeviceMemory mem{};VkImageView view{};unsigned w,h,bytes;Buf transfer;};
struct Run{
 VkInstance instance{};VkPhysicalDevice physical{};VkDevice dev{};VkQueue queue{};unsigned family=0;
 VkCommandPool pool{};VkCommandBuffer cmd{};VkDescriptorSetLayout sl{};VkPipelineLayout pl{};VkPipeline pipe{};VkDescriptorPool dp{};VkDescriptorSet ds{};VkSampler sampler{};
 std::vector<Img> images;std::vector<Buf> buffers;
 unsigned memtype(unsigned bits,VkMemoryPropertyFlags flags){VkPhysicalDeviceMemoryProperties p;vkGetPhysicalDeviceMemoryProperties(physical,&p);for(unsigned i=0;i<p.memoryTypeCount;++i)if((bits&(1u<<i))&&(p.memoryTypes[i].propertyFlags&flags)==flags)return i;throw std::runtime_error("memory");}
 Buf buffer(size_t bytes,VkBufferUsageFlags usage){Buf b;b.bytes=bytes;VkBufferCreateInfo c{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};c.size=bytes;c.usage=usage;ck(vkCreateBuffer(dev,&c,0,&b.b));VkMemoryRequirements r;vkGetBufferMemoryRequirements(dev,b.b,&r);VkMemoryAllocateInfo a{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};a.allocationSize=r.size;a.memoryTypeIndex=memtype(r.memoryTypeBits,VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT);ck(vkAllocateMemory(dev,&a,0,&b.mem));ck(vkBindBufferMemory(dev,b.b,b.mem,0));ck(vkMapMemory(dev,b.mem,0,bytes,0,&b.data));std::memset(b.data,0,bytes);return b;}
 void image(unsigned w,unsigned h,VkFormat fmt,unsigned bytes){Img i{};i.w=w;i.h=h;i.bytes=bytes;VkImageCreateInfo c{VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO};c.imageType=VK_IMAGE_TYPE_2D;c.format=fmt;c.extent={w,h,1};c.mipLevels=c.arrayLayers=1;c.samples=VK_SAMPLE_COUNT_1_BIT;c.tiling=VK_IMAGE_TILING_OPTIMAL;c.usage=VK_IMAGE_USAGE_STORAGE_BIT|VK_IMAGE_USAGE_SAMPLED_BIT|VK_IMAGE_USAGE_TRANSFER_SRC_BIT|VK_IMAGE_USAGE_TRANSFER_DST_BIT;ck(vkCreateImage(dev,&c,0,&i.i));VkMemoryRequirements r;vkGetImageMemoryRequirements(dev,i.i,&r);VkMemoryAllocateInfo a{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};a.allocationSize=r.size;a.memoryTypeIndex=memtype(r.memoryTypeBits,0);ck(vkAllocateMemory(dev,&a,0,&i.mem));ck(vkBindImageMemory(dev,i.i,i.mem,0));VkImageViewCreateInfo v{VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO};v.image=i.i;v.viewType=VK_IMAGE_VIEW_TYPE_2D;v.format=fmt;v.subresourceRange={VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1};ck(vkCreateImageView(dev,&v,0,&i.view));i.transfer=buffer(size_t(w)*h*bytes,VK_BUFFER_USAGE_TRANSFER_SRC_BIT|VK_BUFFER_USAGE_TRANSFER_DST_BIT);images.push_back(i);}
 Run(){VkApplicationInfo a{VK_STRUCTURE_TYPE_APPLICATION_INFO};a.apiVersion=VK_API_VERSION_1_1;VkInstanceCreateInfo c{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};c.pApplicationInfo=&a;ck(vkCreateInstance(&c,0,&instance));unsigned n=0;ck(vkEnumeratePhysicalDevices(instance,&n,0));need(n,"no Vulkan device");std::vector<VkPhysicalDevice> devices(n);ck(vkEnumeratePhysicalDevices(instance,&n,devices.data()));physical=devices[0];VkPhysicalDeviceProperties props;vkGetPhysicalDeviceProperties(physical,&props);need(props.deviceType==VK_PHYSICAL_DEVICE_TYPE_CPU,"test requires software Vulkan");std::cout<<"device="<<props.deviceName<<" driver="<<props.driverVersion<<" api="<<props.apiVersion<<" software_vulkan=true physical_gpu=false\n";
 vkGetPhysicalDeviceQueueFamilyProperties(physical,&n,0);std::vector<VkQueueFamilyProperties> families(n);vkGetPhysicalDeviceQueueFamilyProperties(physical,&n,families.data());while(!(families[family].queueFlags&VK_QUEUE_COMPUTE_BIT))++family;float priority=1;VkDeviceQueueCreateInfo q{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};q.queueFamilyIndex=family;q.queueCount=1;q.pQueuePriorities=&priority;VkPhysicalDeviceFeatures features;vkGetPhysicalDeviceFeatures(physical,&features);VkDeviceCreateInfo d{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};d.queueCreateInfoCount=1;d.pQueueCreateInfos=&q;d.pEnabledFeatures=&features;ck(vkCreateDevice(physical,&d,0,&dev));vkGetDeviceQueue(dev,family,0,&queue);VkCommandPoolCreateInfo p{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};p.flags=VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT;p.queueFamilyIndex=family;ck(vkCreateCommandPool(dev,&p,0,&pool));VkCommandBufferAllocateInfo ca{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};ca.commandPool=pool;ca.level=VK_COMMAND_BUFFER_LEVEL_PRIMARY;ca.commandBufferCount=1;ck(vkAllocateCommandBuffers(dev,&ca,&cmd));}

 void setup(const std::string& file, const char* entry="Smooth", const Buf* counter=nullptr){
  std::vector<VkDescriptorType> types(12,VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE);
  types[8]=VK_DESCRIPTOR_TYPE_STORAGE_IMAGE;
  types[9]=counter?VK_DESCRIPTOR_TYPE_STORAGE_BUFFER:VK_DESCRIPTOR_TYPE_STORAGE_IMAGE;
  types[10]=VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER;types[11]=VK_DESCRIPTOR_TYPE_SAMPLER;
  std::vector<VkDescriptorSetLayoutBinding> binds;
  for(unsigned i=0;i<types.size();++i)binds.push_back({i,types[i],1,VK_SHADER_STAGE_COMPUTE_BIT,0});
  VkDescriptorSetLayoutCreateInfo s{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO};
  s.bindingCount=binds.size();s.pBindings=binds.data();ck(vkCreateDescriptorSetLayout(dev,&s,0,&sl));
  VkPipelineLayoutCreateInfo p{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};p.setLayoutCount=1;p.pSetLayouts=&sl;
  ck(vkCreatePipelineLayout(dev,&p,0,&pl));
  const VkDescriptorPoolSize sizes[]={{VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE,8},{VK_DESCRIPTOR_TYPE_STORAGE_IMAGE,2},
      {VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER,1},{VK_DESCRIPTOR_TYPE_SAMPLER,1},{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,1}};
  VkDescriptorPoolCreateInfo d{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};d.maxSets=1;d.poolSizeCount=counter?5:4;d.pPoolSizes=sizes;
  ck(vkCreateDescriptorPool(dev,&d,0,&dp));
  VkDescriptorSetAllocateInfo da{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};da.descriptorPool=dp;da.descriptorSetCount=1;da.pSetLayouts=&sl;
  ck(vkAllocateDescriptorSets(dev,&da,&ds));
  VkSamplerCreateInfo sc{VK_STRUCTURE_TYPE_SAMPLER_CREATE_INFO};sc.magFilter=sc.minFilter=VK_FILTER_LINEAR;
  sc.mipmapMode=VK_SAMPLER_MIPMAP_MODE_NEAREST;sc.addressModeU=sc.addressModeV=sc.addressModeW=VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE;
  sc.maxLod=100;ck(vkCreateSampler(dev,&sc,0,&sampler));
  std::array<VkDescriptorImageInfo,12> ii{};VkDescriptorBufferInfo bi{buffers[0].b,0,buffers[0].bytes};
  VkDescriptorBufferInfo counterInfo{};
  if(counter)counterInfo={counter->b,0,counter->bytes};
  std::array<VkWriteDescriptorSet,12> writes{};
  for(unsigned i=0;i<types.size();++i){
   writes[i]={VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};writes[i].dstSet=ds;writes[i].dstBinding=i;
   writes[i].descriptorCount=1;writes[i].descriptorType=types[i];
   if(i==9 && counter)writes[i].pBufferInfo=&counterInfo;
   else if(i<10){ii[i]={0,images[std::min<size_t>(i,images.size()-1)].view,VK_IMAGE_LAYOUT_GENERAL};writes[i].pImageInfo=&ii[i];}
   else if(i==10)writes[i].pBufferInfo=&bi;
   else{ii[i]={sampler,0,VK_IMAGE_LAYOUT_UNDEFINED};writes[i].pImageInfo=&ii[i];}
  }
  vkUpdateDescriptorSets(dev,writes.size(),writes.data(),0,0);
  std::ifstream input(file,std::ios::binary|std::ios::ate);need(bool(input),"missing spirv");
  size_t bytes=input.tellg();need(bytes%4==0,"invalid spirv size");std::vector<uint32_t> code(bytes/4);
  input.seekg(0);input.read(reinterpret_cast<char*>(code.data()),bytes);
  VkShaderModuleCreateInfo sm{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO};sm.codeSize=bytes;sm.pCode=code.data();VkShaderModule module;
  ck(vkCreateShaderModule(dev,&sm,0,&module));
  VkComputePipelineCreateInfo pc{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};pc.layout=pl;
  pc.stage={VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO};pc.stage.stage=VK_SHADER_STAGE_COMPUTE_BIT;
  pc.stage.module=module;pc.stage.pName=entry;ck(vkCreateComputePipelines(dev,0,1,&pc,0,&pipe));vkDestroyShaderModule(dev,module,0);
 }
 void barrier(){VkMemoryBarrier b{VK_STRUCTURE_TYPE_MEMORY_BARRIER};b.srcAccessMask=VK_ACCESS_MEMORY_WRITE_BIT;
  b.dstAccessMask=VK_ACCESS_MEMORY_READ_BIT|VK_ACCESS_MEMORY_WRITE_BIT;
  vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,0,1,&b,0,0,0,0);}
 void execute(unsigned groupsX=1, unsigned groupsY=1){
  ck(vkResetCommandBuffer(cmd,0));VkCommandBufferBeginInfo c{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};ck(vkBeginCommandBuffer(cmd,&c));
  for(auto& i:images){
   VkImageMemoryBarrier b{VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER};b.oldLayout=VK_IMAGE_LAYOUT_UNDEFINED;b.newLayout=VK_IMAGE_LAYOUT_GENERAL;
   b.srcQueueFamilyIndex=b.dstQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED;b.image=i.i;b.subresourceRange={VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1};
   b.dstAccessMask=VK_ACCESS_MEMORY_READ_BIT|VK_ACCESS_MEMORY_WRITE_BIT;
   vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,0,0,0,0,0,1,&b);
  }
  for(unsigned n=0;n<8;++n){auto& i=images[n];VkBufferImageCopy cp{};cp.imageSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1};
   cp.imageExtent={i.w,i.h,1};vkCmdCopyBufferToImage(cmd,i.transfer.b,i.i,VK_IMAGE_LAYOUT_GENERAL,1,&cp);}
  barrier();vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pipe);
  vkCmdBindDescriptorSets(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pl,0,1,&ds,0,0);vkCmdDispatch(cmd,groupsX,groupsY,1);barrier();
  for (size_t output=8;output<images.size();++output) {
  auto& i=images[output];VkBufferImageCopy cp{};cp.imageSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1};cp.imageExtent={i.w,i.h,1};
  vkCmdCopyImageToBuffer(cmd,i.i,VK_IMAGE_LAYOUT_GENERAL,i.transfer.b,1,&cp);
  }
  VkMemoryBarrier host{VK_STRUCTURE_TYPE_MEMORY_BARRIER};host.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;host.dstAccessMask=VK_ACCESS_HOST_READ_BIT;
  vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&host,0,0,0,0);
  ck(vkEndCommandBuffer(cmd));VkSubmitInfo submit{VK_STRUCTURE_TYPE_SUBMIT_INFO};submit.commandBufferCount=1;submit.pCommandBuffers=&cmd;
  ck(vkQueueSubmit(queue,1,&submit,0));ck(vkQueueWaitIdle(queue));
 }
 void destroy(Buf b){vkUnmapMemory(dev,b.mem);vkDestroyBuffer(dev,b.b,0);vkFreeMemory(dev,b.mem,0);}
 ~Run(){vkDeviceWaitIdle(dev);if(pipe)vkDestroyPipeline(dev,pipe,0);if(pl)vkDestroyPipelineLayout(dev,pl,0);if(dp)vkDestroyDescriptorPool(dev,dp,0);if(sl)vkDestroyDescriptorSetLayout(dev,sl,0);if(sampler)vkDestroySampler(dev,sampler,0);for(auto b:buffers)destroy(b);for(auto i:images){destroy(i.transfer);vkDestroyImageView(dev,i.view,0);vkDestroyImage(dev,i.i,0);vkFreeMemory(dev,i.mem,0);}vkDestroyCommandPool(dev,pool,0);vkDestroyDevice(dev,0);vkDestroyInstance(instance,0);}
};
