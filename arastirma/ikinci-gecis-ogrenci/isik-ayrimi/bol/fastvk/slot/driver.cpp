// SPDX-License-Identifier: GPL-3.0-or-later
// Numeric test of 470134b9 Interleaved shaders only. CPU NN supplied by the caller.
// Fixed resolution, no depth or style. All transfers are synchronous.
#include <vulkan/vulkan.h>
#include <algorithm>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <stdexcept>
#include <string>
#include <vector>
#include <cstdint>
#define VK(call) do {auto r=(call); if(r!=VK_SUCCESS) throw std::runtime_error(std::string(#call)+" error "+std::to_string(r));}while(0)
using U=uint32_t;
constexpr U N=256, B=N*N*8;
constexpr auto ST=VK_DESCRIPTOR_TYPE_STORAGE_IMAGE, SA=VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE;
constexpr auto CS=VK_SHADER_STAGE_COMPUTE_BIT;
constexpr auto GENERAL=VK_IMAGE_LAYOUT_GENERAL;
constexpr VkImageSubresourceRange RANGE={VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1};
struct Push {
 U size[2]={N,N},mbase[2]={},mgrid[2]={N,N}; float mscale[2]={1,1};
 U mode=0,slot=0,n=2,flags=0;float k0=.02f,k1=.06f;U dbase[2]={},dgrid[2]={1,1},styles=0;
 float strength=0,inten[4]={1,1,1,1};
};
static_assert(sizeof(Push)==96);
struct Image {VkImage h{};VkDeviceMemory m{};VkImageView v{};};
struct Program {
 VkDescriptorSetLayout sl{};VkPipelineLayout pl{};VkPipeline pipe[14]{};VkDescriptorSet set[6]{};
};
struct Driver {
 VkInstance instance{};VkPhysicalDevice pd{};VkDevice d{};VkQueue q{};
 VkCommandPool cmdPool{};VkCommandBuffer c{};VkDescriptorPool desc{};
 VkBuffer buf{};VkDeviceMemory mem{};char* map{};
 Program mainprog,pp;
 enum {PROXY,ANSWER,MV,HIST,TRUST,BASE,BASE1,INC,INC1,INC2,INC3,LF,LF1,DEPTH,RG,DEBUG,PYR,TOTAL=PYR+6};
 Image im[TOTAL];U parity=0,slot=0,tiles=2,frame=0;
 bool stable=false;
 ~Driver(){
  if(d){
   vkDeviceWaitIdle(d);
   vkDestroyCommandPool(d,cmdPool,nullptr);vkDestroyDescriptorPool(d,desc,nullptr);
   for(Program *p:{&mainprog,&pp}){
    for(auto a:p->pipe)vkDestroyPipeline(d,a,nullptr);
    vkDestroyPipelineLayout(d,p->pl,nullptr);vkDestroyDescriptorSetLayout(d,p->sl,nullptr);
   }
   for(auto a:im){vkDestroyImageView(d,a.v,nullptr);vkDestroyImage(d,a.h,nullptr);vkFreeMemory(d,a.m,nullptr);}
   if(map) vkUnmapMemory(d,mem);
   vkDestroyBuffer(d,buf,nullptr);vkFreeMemory(d,mem,nullptr);vkDestroyDevice(d,nullptr);
  }
  if(instance)vkDestroyInstance(instance,nullptr);
 }
 void begin(){
  VK(vkResetCommandPool(d,cmdPool,0));
  VkCommandBufferBeginInfo b{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
  VK(vkBeginCommandBuffer(c,&b));
 }
 void sync(){
  VkMemoryBarrier m{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
  m.srcAccessMask=VK_ACCESS_MEMORY_WRITE_BIT;
  m.dstAccessMask=VK_ACCESS_MEMORY_READ_BIT|VK_ACCESS_MEMORY_WRITE_BIT;
  vkCmdPipelineBarrier(c,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,0,1,&m,0,nullptr,0,nullptr);
 }
 void end(){
  VkMemoryBarrier m{VK_STRUCTURE_TYPE_MEMORY_BARRIER};m.srcAccessMask=VK_ACCESS_MEMORY_WRITE_BIT;m.dstAccessMask=VK_ACCESS_HOST_READ_BIT;
  vkCmdPipelineBarrier(c,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&m,0,nullptr,0,nullptr);
  VK(vkEndCommandBuffer(c));
  VkSubmitInfo s{VK_STRUCTURE_TYPE_SUBMIT_INFO};s.commandBufferCount=1;s.pCommandBuffers=&c;
  VK(vkQueueSubmit(q,1,&s,VK_NULL_HANDLE));VK(vkQueueWaitIdle(q));
 }
 void alloc(VkDeviceMemory& m,VkMemoryRequirements r,U prop){
  VkPhysicalDeviceMemoryProperties p;vkGetPhysicalDeviceMemoryProperties(pd,&p);
  for(U i=0;i<p.memoryTypeCount;++i)if((r.memoryTypeBits&(1u<<i))&&(p.memoryTypes[i].propertyFlags&prop)==prop){
   VkMemoryAllocateInfo a{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,nullptr,r.size,i};
   VK(vkAllocateMemory(d,&a,nullptr,&m));return;
  }
  throw std::runtime_error("memory type missing");
 }
 void make(U i,U w=N,U h=N,VkFormat fmt=VK_FORMAT_R16G16B16A16_SFLOAT){
  auto &a=im[i];
  VkImageCreateInfo s{VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO};
  s.imageType=VK_IMAGE_TYPE_2D;s.format=fmt;s.extent={w,h,1};s.mipLevels=1;s.arrayLayers=1;s.samples=VK_SAMPLE_COUNT_1_BIT;
  s.usage=VK_IMAGE_USAGE_TRANSFER_SRC_BIT|VK_IMAGE_USAGE_TRANSFER_DST_BIT|VK_IMAGE_USAGE_SAMPLED_BIT|VK_IMAGE_USAGE_STORAGE_BIT;
  VK(vkCreateImage(d,&s,nullptr,&a.h));
  VkMemoryRequirements r;vkGetImageMemoryRequirements(d,a.h,&r);alloc(a.m,r,0);
  VK(vkBindImageMemory(d,a.h,a.m,0));
  VkImageViewCreateInfo v{VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO};v.image=a.h;v.viewType=VK_IMAGE_VIEW_TYPE_2D;v.format=fmt;v.subresourceRange=RANGE;
  VK(vkCreateImageView(d,&v,nullptr,&a.v));
  VkImageMemoryBarrier t{VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER};
  t.dstAccessMask=VK_ACCESS_MEMORY_READ_BIT|VK_ACCESS_MEMORY_WRITE_BIT;t.newLayout=GENERAL;
  t.srcQueueFamilyIndex=t.dstQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED;t.image=a.h;t.subresourceRange=RANGE;
  vkCmdPipelineBarrier(c,VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,0,0,nullptr,0,nullptr,1,&t);
 }
 void program(Program& p,const std::string& path,bool pyramid){
  std::vector<VkDescriptorSetLayoutBinding> b;
  for(U i=0;i<(pyramid?14u:48u);++i){
   if(!pyramid&&i>=32&&i<36)continue;
   bool storage=pyramid?(i==10||i==13):(i<=2||(i>=12&&i<=20)||i==22||i==30||(i>=43&&i<=45)||i==47);
   b.push_back({i,storage?ST:SA,1,CS,nullptr});
  }
  VkDescriptorSetLayoutCreateInfo dci{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO,nullptr,0,U(b.size()),b.data()};
  VK(vkCreateDescriptorSetLayout(d,&dci,nullptr,&p.sl));
  VkPushConstantRange range{CS,0,pyramid?28u:96u};
  VkPipelineLayoutCreateInfo lci{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO,nullptr,0,1,&p.sl,1,&range};
  VK(vkCreatePipelineLayout(d,&lci,nullptr,&p.pl));
  for(U i:{0u,1u,2u,3u,4u,6u,7u,8u,9u,10u,11u,13u}){
   if(pyramid&&i)continue;
   if(i%7==6&&!stable)continue;
  const auto file=pyramid?path:path.substr(0,path.size()-4)+"."+std::to_string(i)+".spv";
   std::ifstream f(file,std::ios::binary|std::ios::ate);if(!f)throw std::runtime_error(path);
  size_t len=f.tellg();std::vector<U> spv(len/4);f.seekg(0);f.read((char*)spv.data(),len);
  VkShaderModule mod;VkShaderModuleCreateInfo m{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO,nullptr,0,len,spv.data()};
  VK(vkCreateShaderModule(d,&m,nullptr,&mod));

   VkComputePipelineCreateInfo s{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};
   s.stage={VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,nullptr,0,CS,mod,"main",nullptr};s.layout=p.pl;
   VK(vkCreateComputePipelines(d,VK_NULL_HANDLE,1,&s,nullptr,&p.pipe[i]));
   vkDestroyShaderModule(d,mod,nullptr);
  }
  for(U k=0;k<(pyramid?5u:2u);++k){
   VkDescriptorSetAllocateInfo ai{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO,nullptr,desc,1,&p.sl};
   VK(vkAllocateDescriptorSets(d,&ai,&p.set[k]));
   U idx[48]={};U prev=k^1;
   if(pyramid){
    idx[0]=TRUST;for(U i=1;i<=8;i++)idx[i]=INC;
    idx[9]=PYR+k;idx[10]=PYR+k+1;idx[11]=DEPTH;idx[12]=RG;idx[13]=RG;
   }else{
    idx[0]=PROXY;idx[1]=ANSWER;idx[2]=BASE+k;idx[3]=MV;
    for(U j=0;j<8;++j){idx[4+j]=INC+prev*2+(j==1);idx[12+j]=INC+k*2+(j==1);}
    idx[20]=HIST;idx[21]=BASE+prev;idx[22]=TRUST;
    for(U j=0;j<6;j++){idx[23+j]=PYR+j;idx[37+j]=RG;}
    idx[29]=TRUST;idx[30]=idx[31]=DEPTH;idx[36]=MV;idx[43]=DEBUG;
    idx[44]=PYR;idx[45]=RG;idx[46]=LF+prev;idx[47]=LF+k;
   }
   for(auto bind:b){
    VkDescriptorImageInfo info{VK_NULL_HANDLE,im[idx[bind.binding]].v,GENERAL};
    VkWriteDescriptorSet update{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET,nullptr,p.set[k],bind.binding,0,1,bind.descriptorType,&info};
    vkUpdateDescriptorSets(d,1,&update,0,nullptr);
   }
  }
 }
 void init(const std::string& dir,const std::string& name){
  tiles=name=="bolgesel"?3u:2u;stable=name=="ortak";
  VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO};app.apiVersion=VK_API_VERSION_1_2;
  VkInstanceCreateInfo a{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};a.pApplicationInfo=&app;VK(vkCreateInstance(&a,nullptr,&instance));
  U count=1;VK(vkEnumeratePhysicalDevices(instance,&count,&pd));if(!count)throw std::runtime_error("no device");
  VkPhysicalDeviceProperties props;vkGetPhysicalDeviceProperties(pd,&props);
  if(props.deviceType!=VK_PHYSICAL_DEVICE_TYPE_CPU)throw std::runtime_error("test expects software Vulkan CPU");
  float pr=1;VkDeviceQueueCreateInfo qci{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,nullptr,0,0,1,&pr};
  VkPhysicalDeviceFeatures feats{};feats.shaderStorageImageExtendedFormats=1;
  VkDeviceCreateInfo dc{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO,nullptr,0,1,&qci};dc.pEnabledFeatures=&feats;
  VK(vkCreateDevice(pd,&dc,nullptr,&d));vkGetDeviceQueue(d,0,0,&q);
  VkCommandPoolCreateInfo cp{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};VK(vkCreateCommandPool(d,&cp,nullptr,&cmdPool));
  VkCommandBufferAllocateInfo cb{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,nullptr,cmdPool,VK_COMMAND_BUFFER_LEVEL_PRIMARY,1};
  VK(vkAllocateCommandBuffers(d,&cb,&c));
  VkDescriptorPoolSize sizes[]={{ST,128},{SA,256}};
  VkDescriptorPoolCreateInfo dp{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO,nullptr,0,8,2,sizes};
  VK(vkCreateDescriptorPool(d,&dp,nullptr,&desc));
  VkBufferCreateInfo bi{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO,nullptr,0,6*B,VK_BUFFER_USAGE_TRANSFER_SRC_BIT|VK_BUFFER_USAGE_TRANSFER_DST_BIT};
  VK(vkCreateBuffer(d,&bi,nullptr,&buf));VkMemoryRequirements r;vkGetBufferMemoryRequirements(d,buf,&r);
  alloc(mem,r,VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT);VK(vkBindBufferMemory(d,buf,mem,0));
  VK(vkMapMemory(d,mem,0,VK_WHOLE_SIZE,0,(void**)&map));
  begin();
  for(U i=0;i<LF;i++)make(i,N,N,i==TRUST?VK_FORMAT_R16_SFLOAT:VK_FORMAT_R16G16B16A16_SFLOAT);
  for(U i:{LF,LF1})make(i,2*N/8,N/8);
  make(DEPTH,N,N,VK_FORMAT_R32_SFLOAT);make(RG,1,1,VK_FORMAT_R32G32_SFLOAT);make(DEBUG,1,1);
  for(U i=0;i<6;i++)make(PYR+i,tiles*(N>>(i+1)),N>>(i+1));
  end();
  program(pp,dir+"/pp.spv",true);
  program(mainprog,dir+"/"+name+".spv",false);
 }
 void dispatch(Program &p,U index,U mode,void *push,U len,U w=N,U h=N){
  vkCmdBindPipeline(c,VK_PIPELINE_BIND_POINT_COMPUTE,p.pipe[mode]);
  vkCmdBindDescriptorSets(c,VK_PIPELINE_BIND_POINT_COMPUTE,p.pl,0,1,&p.set[index],0,nullptr);
  vkCmdPushConstants(c,p.pl,CS,0,len,push);vkCmdDispatch(c,(w+15)/16,(h+15)/16,1);sync();
 }
 void step(U mode,U flags){
  Push a;a.mode=mode;a.slot=slot;a.flags=flags|268435456u;
  dispatch(mainprog,parity,((mode<=1&&flags==0)?mode+2:mode)+slot*7,&a,96);
 }
 void copy(U img,U region,bool toHost){
  VkBufferImageCopy t{};t.bufferOffset=B*region;t.imageSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1};t.imageExtent={N,N,1};
  if(toHost)vkCmdCopyImageToBuffer(c,im[img].h,GENERAL,buf,1,&t);
  else vkCmdCopyBufferToImage(c,buf,im[img].h,GENERAL,1,&t);
 }
 void clear(){
  frame=0;parity=0;
  VkClearColorValue z{};
  for(auto a:im)vkCmdClearColorImage(c,a.h,GENERAL,&z,1,&RANGE);
  sync();
 }
 void pre(U j,bool reset){
  parity^=1;slot=j;
  copy(PROXY,0,false);copy(MV,1,false);sync();
  U base=1u|8u|64u|128u|524288u|1048576u|33554432u;
  step(0,reset?0u:base|2u|536870912u);
  if(!reset){
   for(U k=0;k<5;k++){
    U w=N>>(k+1),t=w/2;
    U p[]={w,w,t,t,1,tiles,0};
    dispatch(pp,k,0,p,28,t*tiles,t);
   }
   step(4,base);
   copy(BASE+parity,2,true);copy(HIST,3,true);copy(INC+2*parity+1-slot,4,true);copy(TRUST,5,true);sync();
  }
 }
 void post(bool reset){
  copy(ANSWER,0,false);sync();
  U bits=reset?0u:(64u|(stable&&frame?16u:0u));
  if(!reset&&stable)step(6,bits);
  step(1,reset?0u:bits|65536u|(stable?16u:0u));
  copy(ANSWER,2,true);sync();if(!reset)frame++;
 }
};
static thread_local std::string error;
#define GUARD(stmt) try{stmt;return 0;}catch(const std::exception& e){error=e.what();return -1;}
extern "C" {
const char* lastError(){return error.c_str();}
int createCtx(Driver** p,const char* dir,const char* arm){GUARD(*p=new Driver;(*p)->init(dir,arm))}
void releaseCtx(Driver* p){delete p;}
int preCall(Driver* p,U slot,const void* base,const void* mv,void* g,void* h,void* inc,void* trust){
 GUARD(memcpy(p->map,base,B);memcpy(p->map+B,mv,B);p->begin();p->pre(slot,false);p->end();
 memcpy(g,p->map+2*B,B);memcpy(h,p->map+3*B,B);memcpy(inc,p->map+4*B,B);memcpy(trust,p->map+5*B,B/4))
}
int postCall(Driver* p,const void* y,void* out){GUARD(memcpy(p->map,y,B);p->begin();p->post(false);p->end();memcpy(out,p->map+2*B,B))}
int resetCtx(Driver* p,const void* base,const void* first,const void* second,void* out){
 GUARD(memset(p->map+B,0,B);
  for(U slot=0;slot<2;slot++){
   memcpy(p->map,base,B);p->begin();if(!slot)p->clear();p->pre(slot,true);p->end();
   memcpy(p->map,slot?second:first,B);p->begin();p->post(true);p->end();
  }
  memcpy(out,p->map+2*B,B))
}
}
