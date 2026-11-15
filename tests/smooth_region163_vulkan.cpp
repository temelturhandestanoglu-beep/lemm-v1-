// Dispatches unmodified production Smooth HLSL translated to SPIR-V.
// Real image/sampler/group execution on CPU Vulkan; not D3D12, a physical GPU, upstream Match or game FPS.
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

 void setup(const std::string& file){
  std::vector<VkDescriptorType> types(12,VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE);
  types[8]=types[9]=VK_DESCRIPTOR_TYPE_STORAGE_IMAGE;
  types[10]=VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER;types[11]=VK_DESCRIPTOR_TYPE_SAMPLER;
  std::vector<VkDescriptorSetLayoutBinding> binds;
  for(unsigned i=0;i<types.size();++i)binds.push_back({i,types[i],1,VK_SHADER_STAGE_COMPUTE_BIT,0});
  VkDescriptorSetLayoutCreateInfo s{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO};
  s.bindingCount=binds.size();s.pBindings=binds.data();ck(vkCreateDescriptorSetLayout(dev,&s,0,&sl));
  VkPipelineLayoutCreateInfo p{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};p.setLayoutCount=1;p.pSetLayouts=&sl;
  ck(vkCreatePipelineLayout(dev,&p,0,&pl));
  const VkDescriptorPoolSize sizes[]={{VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE,8},{VK_DESCRIPTOR_TYPE_STORAGE_IMAGE,2},
      {VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER,1},{VK_DESCRIPTOR_TYPE_SAMPLER,1}};
  VkDescriptorPoolCreateInfo d{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};d.maxSets=1;d.poolSizeCount=4;d.pPoolSizes=sizes;
  ck(vkCreateDescriptorPool(dev,&d,0,&dp));
  VkDescriptorSetAllocateInfo da{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};da.descriptorPool=dp;da.descriptorSetCount=1;da.pSetLayouts=&sl;
  ck(vkAllocateDescriptorSets(dev,&da,&ds));
  VkSamplerCreateInfo sc{VK_STRUCTURE_TYPE_SAMPLER_CREATE_INFO};sc.magFilter=sc.minFilter=VK_FILTER_LINEAR;
  sc.mipmapMode=VK_SAMPLER_MIPMAP_MODE_NEAREST;sc.addressModeU=sc.addressModeV=sc.addressModeW=VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE;
  sc.maxLod=100;ck(vkCreateSampler(dev,&sc,0,&sampler));
  std::array<VkDescriptorImageInfo,12> ii{};VkDescriptorBufferInfo bi{buffers[0].b,0,buffers[0].bytes};
  std::array<VkWriteDescriptorSet,12> writes{};
  for(unsigned i=0;i<types.size();++i){
   writes[i]={VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};writes[i].dstSet=ds;writes[i].dstBinding=i;
   writes[i].descriptorCount=1;writes[i].descriptorType=types[i];
   if(i<10){ii[i]={0,images[i<9?i:8].view,VK_IMAGE_LAYOUT_GENERAL};writes[i].pImageInfo=&ii[i];}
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
  pc.stage.module=module;pc.stage.pName="Smooth";ck(vkCreateComputePipelines(dev,0,1,&pc,0,&pipe));vkDestroyShaderModule(dev,module,0);
 }
 void barrier(){VkMemoryBarrier b{VK_STRUCTURE_TYPE_MEMORY_BARRIER};b.srcAccessMask=VK_ACCESS_MEMORY_WRITE_BIT;
  b.dstAccessMask=VK_ACCESS_MEMORY_READ_BIT|VK_ACCESS_MEMORY_WRITE_BIT;
  vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,0,1,&b,0,0,0,0);}
 void execute(){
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
  vkCmdBindDescriptorSets(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pl,0,1,&ds,0,0);vkCmdDispatch(cmd,1,1,1);barrier();
  auto& i=images[8];VkBufferImageCopy cp{};cp.imageSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1};cp.imageExtent={i.w,i.h,1};
  vkCmdCopyImageToBuffer(cmd,i.i,VK_IMAGE_LAYOUT_GENERAL,i.transfer.b,1,&cp);
  VkMemoryBarrier host{VK_STRUCTURE_TYPE_MEMORY_BARRIER};host.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;host.dstAccessMask=VK_ACCESS_HOST_READ_BIT;
  vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&host,0,0,0,0);
  ck(vkEndCommandBuffer(cmd));VkSubmitInfo submit{VK_STRUCTURE_TYPE_SUBMIT_INFO};submit.commandBufferCount=1;submit.pCommandBuffers=&cmd;
  ck(vkQueueSubmit(queue,1,&submit,0));ck(vkQueueWaitIdle(queue));
 }
 void destroy(Buf b){vkUnmapMemory(dev,b.mem);vkDestroyBuffer(dev,b.b,0);vkFreeMemory(dev,b.mem,0);}
 ~Run(){vkDeviceWaitIdle(dev);if(pipe)vkDestroyPipeline(dev,pipe,0);if(pl)vkDestroyPipelineLayout(dev,pl,0);if(dp)vkDestroyDescriptorPool(dev,dp,0);if(sl)vkDestroyDescriptorSetLayout(dev,sl,0);if(sampler)vkDestroySampler(dev,sampler,0);for(auto b:buffers)destroy(b);for(auto i:images){destroy(i.transfer);vkDestroyImageView(dev,i.view,0);vkDestroyImage(dev,i.i,0);vkFreeMemory(dev,i.mem,0);}vkDestroyCommandPool(dev,pool,0);vkDestroyDevice(dev,0);vkDestroyInstance(instance,0);}
};

float Half(uint16_t bits){return float(std::bit_cast<_Float16>(bits));}
uint16_t Bits(float value){return std::bit_cast<uint16_t>(_Float16(value));}
float Stored(float value){return Half(Bits(value));}
float Luma(unsigned r,unsigned g,unsigned b){return float(r)/255.f*.299f+float(g)/255.f*.587f+float(b)/255.f*.114f;}
struct Case{const char* name;int mode;bool depth;int radius;};
int main(int argc,char** argv){try{
 need(argc==3,"SPIR-V file and bounded/reproduces expectation required");
 const std::string expected=argv[2];need(expected=="bounded"||expected=="reproduces","unknown expectation");
 const bool baseline=expected=="reproduces";
 Run run;
 // t0 FlowIn, t1 GuideLuma, t2 CameraPrevious, t3 History, t4 SceneDepth,
 // t5 GlobalFlow, t6 unused CutFlag, t7 LastAge, u0 OutFlow. All actual flow textures use FP16.
 run.image(16,16,VK_FORMAT_R16G16B16A16_SFLOAT,8);
 run.image(16,16,VK_FORMAT_R32_SFLOAT,4);run.image(16,16,VK_FORMAT_R32_SFLOAT,4);
 run.image(16,16,VK_FORMAT_R16G16B16A16_SFLOAT,8);run.image(16,16,VK_FORMAT_R32_SFLOAT,4);
 run.image(4,1,VK_FORMAT_R16G16B16A16_SFLOAT,8);run.image(1,1,VK_FORMAT_R32_UINT,4);
 run.image(16,16,VK_FORMAT_R8_UINT,1);run.image(16,16,VK_FORMAT_R16G16B16A16_SFLOAT,8);
 run.buffers.push_back(run.buffer(128,VK_BUFFER_USAGE_UNIFORM_BUFFER_BIT));
 run.setup(argv[1]);
 const Case cases[]={{"tiny-weight",0,false,4},{"tiny-weight-depth",0,true,4},{"tiny-weight-radius1",0,false,1},
   {"mixed-subthreshold",1,false,4},{"normal-coherent",2,false,4},{"hole-fill-four",3,false,4},
   {"opposite-cancel",4,false,4},{"zero-weight",5,false,4},{"threshold-below",6,false,4},{"threshold-above",7,false,4}};
 unsigned checks=0;
 for(const auto& test:cases){
  for(auto& image:run.images)std::memset(image.transfer.data,0,image.transfer.bytes);
  auto* flow=static_cast<uint16_t*>(run.images[0].transfer.data);
  auto* luma=static_cast<float*>(run.images[1].transfer.data);
  auto* previous=static_cast<float*>(run.images[2].transfer.data);
  auto* depth=static_cast<float*>(run.images[4].transfer.data);
  const float below=Stored(.049f),above=Stored(.0501f),tiny=(Luma(0,79,255)+Luma(0,0,54))*.25f;
  auto set=[&](unsigned x,unsigned y,float vx,float vy,float z,float support){size_t i=(y*16+x)*4;
   flow[i]=Bits(vx);flow[i+1]=Bits(vy);flow[i+2]=Bits(z);flow[i+3]=Bits(support);};
  for(unsigned y=0;y<16;++y)for(unsigned x=0;x<16;++x){
   if(test.mode==2)set(x,y,8,3,.5f,.8f);
   else set(x,y,(test.mode==3||test.mode==4||test.mode==6||test.mode==7)?0:below,0,0,0);
   previous[y*16+x]=2.f/255.f;depth[y*16+x]=1;
  }
  const int offsets[8][2]={{-4,-4},{0,-4},{4,-4},{-4,0},{4,0},{-4,4},{0,4},{4,4}};
  if(test.mode!=2)for(int k=0;k<8;++k){unsigned x=8+offsets[k][0],y=8+offsets[k][1];
   if(test.mode==0){set(x,y,k<4?above:below,0,k<4?0:.25f,.5f);luma[y*16+x]=k<4?tiny:0;}
   if(test.mode==1)set(x,y,k<4?Stored(.06f):below,0,.25f,.5f);
   if(test.mode==3)set(x,y,k<4?2:0,0,.25f,.5f);
   if(test.mode==4)set(x,y,k<4?2:-2,0,.25f,.5f);
   if(test.mode==5){set(x,y,2,0,.25f,.5f);luma[y*16+x]=.08f;}
   if(test.mode==6||test.mode==7)set(x,y,k<4?Stored(test.mode==6?.05f:.05002f):0,0,.25f,.5f);
  }
  std::memcpy(run.images[3].transfer.data,flow,run.images[0].transfer.bytes);
  std::array<uint32_t,32> constants{};
  auto u=[&](unsigned slot,uint32_t value){constants[slot]=value;};
  auto f=[&](unsigned slot,float value){constants[slot]=std::bit_cast<uint32_t>(value);};
  u(0,16);u(1,16);u(2,16);u(3,16);u(4,test.radius);f(7,1);u(11,test.depth);u(12,16);u(13,16);
  u(14,1);u(15,2);u(21,8);u(22,1);f(23,1.f/255.f);u(25,1);f(26,.06f);f(27,8);
  std::memcpy(run.buffers[0].data,constants.data(),sizeof constants);
  run.execute();
  const auto* out=static_cast<const uint16_t*>(run.images[8].transfer.data);
  const size_t centre=(8*16+8)*4;const float x=Half(out[centre]),y=Half(out[centre+1]);
  const bool finite=std::isfinite(x)&&std::isfinite(y);
  const bool bounded=finite&&std::abs(x)<=32&&std::abs(y)<=32;
  unsigned invalid=0;float maximum=0;
  for(size_t i=0;i<256;++i){float a=Half(out[i*4]),b=Half(out[i*4+1]);
   if(!std::isfinite(a)||!std::isfinite(b)||std::abs(a)>32||std::abs(b)>32)++invalid;
   if(std::isfinite(a)&&std::isfinite(b))maximum=std::max(maximum,std::max(std::abs(a),std::abs(b)));
  }
  std::cout<<std::setprecision(10)<<"case="<<test.name<<" x="<<x<<" y="<<y<<" structure="<<Half(out[centre+2])
    <<" support="<<Half(out[centre+3])<<" finite="<<(finite?"true":"false")<<" bounded="<<(bounded?"true":"false")
    <<" invalid_pixels="<<invalid<<" max_abs="<<maximum<<" regional_luma="<<(test.mode==0?tiny:(test.mode==5?.08f:0))<<"\n";
  if(test.mode==0){
   if(baseline)need(finite&&!bounded&&x>2560,"baseline did not reproduce finite raw flow escape");
   else need(bounded&&invalid==0&&std::abs(x)<=above+2e-5f,"fixed Smooth escaped the input envelope");
  }else if(test.mode==1){
   if(baseline)need(x>Stored(.06f)+1e-3f,"baseline did not reproduce mixed-subthreshold speed inflation");
   else need(bounded&&x<=Stored(.06f)+2e-5f,"fixed mixed-subthreshold result exceeds input speed");
  }else{
   need(bounded&&invalid==0,"control produced invalid flow");
   if(test.mode==2)need(x==8&&y==3,"normal coherent motion changed");
   if(test.mode==3)need(x==2&&y==0,"coherent hole fill lost its speed");
   if(test.mode==4)need(std::abs(x)<1e-5f&&std::abs(y)<1e-5f,"opposing directions did not cancel");
   if(test.mode==5)need(x==below,"zero-weight fallback changed");
   if(test.mode==6)need(std::abs(x-.02169799805f)<.0001f,"below-threshold control changed");
   if(test.mode==7)need(std::abs(x-.03588867188f)<.0001f,"above-threshold control changed");
  }
  ++checks;
 }
 std::cout<<"PASS expectation="<<expected<<" cases="<<checks<<" software_vulkan=true physical_gpu=false upstream_match=false game_fps=false\n";
 return 0;
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}}
