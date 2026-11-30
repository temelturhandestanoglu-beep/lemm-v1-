// Software Vulkan execution of the ACTUAL HLSL Tiles/Reduce/Apply entries.
// This test's readbacks and queue waits are test oracles, not production behavior.
#include <vulkan/vulkan.h>
#include "../OptiScaler/dlssnr/amd/NrColourGuardPalette.h"
#include "../OptiScaler/dlssnr/amd/NrColourGuardState.h"
#include <array>
#include <vector>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <cstring>
#include <cassert>
#include <chrono>
void check(VkResult r){if(r!=VK_SUCCESS)throw std::runtime_error("Vulkan error "+std::to_string(r));}
struct Buffer {VkBuffer handle{};VkDeviceMemory memory{};void* mapped{};VkDeviceSize bytes{};};
struct Image {VkImage handle{};VkImageView view{};VkDeviceMemory memory{};};
struct Params {uint32_t width,height,tilesX,capture,epoch,reset;float limit,dt,chromaFidelity;};
static_assert(sizeof(Params)==36);
struct Harness {
 VkInstance instance{};VkPhysicalDevice physical{};VkDevice device{};VkQueue queue{};uint32_t family{};
 VkCommandPool pool{};VkCommandBuffer cmd{};VkDescriptorSetLayout setLayout{};VkPipelineLayout layout{};
 VkDescriptorPool descriptorPool{};VkDescriptorSet set{};VkPipeline pipelines[3]{};
 Buffer sourceUpload,modelUpload,readback,state,stats,uniform,admission;Image source,model,output;
 uint32_t width=256,height=128,executedFrames=0;bool initialized=false,halfOutput=false;std::string name;
 uint32_t MemoryType(uint32_t bits,VkMemoryPropertyFlags flags){VkPhysicalDeviceMemoryProperties p{};vkGetPhysicalDeviceMemoryProperties(physical,&p);for(uint32_t i=0;i<p.memoryTypeCount;++i)if((bits&(1u<<i))&&(p.memoryTypes[i].propertyFlags&flags)==flags)return i;throw std::runtime_error("memory type");}
 Buffer buffer(VkDeviceSize bytes,VkBufferUsageFlags usage){Buffer b{};b.bytes=bytes;VkBufferCreateInfo ci{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};ci.size=bytes;ci.usage=usage;check(vkCreateBuffer(device,&ci,nullptr,&b.handle));VkMemoryRequirements r{};vkGetBufferMemoryRequirements(device,b.handle,&r);VkMemoryAllocateInfo a{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};a.allocationSize=r.size;a.memoryTypeIndex=MemoryType(r.memoryTypeBits,VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT);check(vkAllocateMemory(device,&a,nullptr,&b.memory));check(vkBindBufferMemory(device,b.handle,b.memory,0));check(vkMapMemory(device,b.memory,0,bytes,0,&b.mapped));std::memset(b.mapped,0,size_t(bytes));return b;}
 Image image(VkImageUsageFlags usage,VkFormat format=VK_FORMAT_R32G32B32A32_SFLOAT){Image i{};VkImageCreateInfo c{VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO};c.imageType=VK_IMAGE_TYPE_2D;c.format=format;c.extent={width,height,1};c.mipLevels=1;c.arrayLayers=1;c.samples=VK_SAMPLE_COUNT_1_BIT;c.tiling=VK_IMAGE_TILING_OPTIMAL;c.usage=usage;check(vkCreateImage(device,&c,nullptr,&i.handle));VkMemoryRequirements r{};vkGetImageMemoryRequirements(device,i.handle,&r);VkMemoryAllocateInfo a{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};a.allocationSize=r.size;a.memoryTypeIndex=MemoryType(r.memoryTypeBits,0);check(vkAllocateMemory(device,&a,nullptr,&i.memory));check(vkBindImageMemory(device,i.handle,i.memory,0));VkImageViewCreateInfo v{VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO};v.image=i.handle;v.viewType=VK_IMAGE_VIEW_TYPE_2D;v.format=c.format;v.subresourceRange={VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1};check(vkCreateImageView(device,&v,nullptr,&i.view));return i;}
 void barrier(){VkMemoryBarrier b{VK_STRUCTURE_TYPE_MEMORY_BARRIER};b.srcAccessMask=VK_ACCESS_MEMORY_WRITE_BIT;b.dstAccessMask=VK_ACCESS_MEMORY_READ_BIT|VK_ACCESS_MEMORY_WRITE_BIT;vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,0,1,&b,0,nullptr,0,nullptr);}
 Harness(const std::string& path,bool half=false):halfOutput(half){VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO};app.apiVersion=VK_API_VERSION_1_1;VkInstanceCreateInfo ci{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};ci.pApplicationInfo=&app;check(vkCreateInstance(&ci,nullptr,&instance));uint32_t count=0;check(vkEnumeratePhysicalDevices(instance,&count,nullptr));std::vector<VkPhysicalDevice> devices(count);check(vkEnumeratePhysicalDevices(instance,&count,devices.data()));if(!count)throw std::runtime_error("no software Vulkan device");physical=devices[0];VkPhysicalDeviceProperties props{};vkGetPhysicalDeviceProperties(physical,&props);name=props.deviceName;std::cout<<"device="<<name<<"\n";
 vkGetPhysicalDeviceQueueFamilyProperties(physical,&count,nullptr);std::vector<VkQueueFamilyProperties> families(count);vkGetPhysicalDeviceQueueFamilyProperties(physical,&count,families.data());for(;family<count;++family)if(families[family].queueFlags&VK_QUEUE_COMPUTE_BIT)break;
 float priority=1;VkDeviceQueueCreateInfo q{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};q.queueFamilyIndex=family;q.queueCount=1;q.pQueuePriorities=&priority;VkPhysicalDeviceFeatures features{};vkGetPhysicalDeviceFeatures(physical,&features);VkDeviceCreateInfo d{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};d.queueCreateInfoCount=1;d.pQueueCreateInfos=&q;d.pEnabledFeatures=&features;check(vkCreateDevice(physical,&d,nullptr,&device));vkGetDeviceQueue(device,family,0,&queue);
 VkCommandPoolCreateInfo p{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};p.queueFamilyIndex=family;p.flags=VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT;check(vkCreateCommandPool(device,&p,nullptr,&pool));VkCommandBufferAllocateInfo ca{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};ca.commandPool=pool;ca.level=VK_COMMAND_BUFFER_LEVEL_PRIMARY;ca.commandBufferCount=1;check(vkAllocateCommandBuffers(device,&ca,&cmd));
 source=image(VK_IMAGE_USAGE_SAMPLED_BIT|VK_IMAGE_USAGE_TRANSFER_DST_BIT);model=image(VK_IMAGE_USAGE_SAMPLED_BIT|VK_IMAGE_USAGE_TRANSFER_DST_BIT);output=image(VK_IMAGE_USAGE_STORAGE_BIT|VK_IMAGE_USAGE_TRANSFER_SRC_BIT,half?VK_FORMAT_R16G16B16A16_SFLOAT:VK_FORMAT_R32G32B32A32_SFLOAT);
 auto bytes=VkDeviceSize(width)*height*sizeof(NcgColour);sourceUpload=buffer(bytes,VK_BUFFER_USAGE_TRANSFER_SRC_BIT);modelUpload=buffer(bytes,VK_BUFFER_USAGE_TRANSFER_SRC_BIT);readback=buffer(bytes,VK_BUFFER_USAGE_TRANSFER_DST_BIT);state=buffer(8192,VK_BUFFER_USAGE_STORAGE_BUFFER_BIT);stats=buffer(((width+31)/32)*((height+31)/32)*50*16,VK_BUFFER_USAGE_STORAGE_BUFFER_BIT);uniform=buffer(sizeof(Params),VK_BUFFER_USAGE_UNIFORM_BUFFER_BIT);admission=buffer(16,VK_BUFFER_USAGE_UNIFORM_BUFFER_BIT);*static_cast<uint32_t*>(admission.mapped)=1;
 VkDescriptorSetLayoutBinding bindings[7]{};VkDescriptorType types[]={VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE,VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE,VK_DESCRIPTOR_TYPE_STORAGE_IMAGE,VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER,VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER};for(int i=0;i<7;++i)bindings[i]={uint32_t(i),types[i],1,VK_SHADER_STAGE_COMPUTE_BIT,nullptr};VkDescriptorSetLayoutCreateInfo sl{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO};sl.bindingCount=7;sl.pBindings=bindings;check(vkCreateDescriptorSetLayout(device,&sl,nullptr,&setLayout));VkPipelineLayoutCreateInfo pl{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};pl.setLayoutCount=1;pl.pSetLayouts=&setLayout;check(vkCreatePipelineLayout(device,&pl,nullptr,&layout));
 VkDescriptorPoolSize sizes[]={{VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE,2},{VK_DESCRIPTOR_TYPE_STORAGE_IMAGE,1},{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,2},{VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER,2}};VkDescriptorPoolCreateInfo dp{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};dp.maxSets=1;dp.poolSizeCount=4;dp.pPoolSizes=sizes;check(vkCreateDescriptorPool(device,&dp,nullptr,&descriptorPool));VkDescriptorSetAllocateInfo da{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};da.descriptorPool=descriptorPool;da.descriptorSetCount=1;da.pSetLayouts=&setLayout;check(vkAllocateDescriptorSets(device,&da,&set));
 VkDescriptorImageInfo images[]={{VK_NULL_HANDLE,source.view,VK_IMAGE_LAYOUT_GENERAL},{VK_NULL_HANDLE,model.view,VK_IMAGE_LAYOUT_GENERAL},{VK_NULL_HANDLE,output.view,VK_IMAGE_LAYOUT_GENERAL}};VkDescriptorBufferInfo buffers[]={{state.handle,0,state.bytes},{stats.handle,0,stats.bytes},{uniform.handle,0,uniform.bytes},{admission.handle,0,admission.bytes}};VkWriteDescriptorSet writes[7]{};for(int i=0;i<7;++i){writes[i]={VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};writes[i].dstSet=set;writes[i].dstBinding=i;writes[i].descriptorCount=1;writes[i].descriptorType=types[i];if(i<3)writes[i].pImageInfo=&images[i];else writes[i].pBufferInfo=&buffers[i-3];}vkUpdateDescriptorSets(device,7,writes,0,nullptr);
 const char* entries[]={"Tiles","Reduce","Apply"};for(int i=0;i<3;++i){std::ifstream f(path+"/"+entries[i]+".spv",std::ios::binary|std::ios::ate);if(!f)throw std::runtime_error("missing SPIR-V");size_t bytes=size_t(f.tellg());std::vector<uint32_t> code(bytes/4);f.seekg(0);f.read(reinterpret_cast<char*>(code.data()),bytes);VkShaderModuleCreateInfo sm{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO};sm.codeSize=bytes;sm.pCode=code.data();VkShaderModule module{};check(vkCreateShaderModule(device,&sm,nullptr,&module));VkComputePipelineCreateInfo pc{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};pc.layout=layout;pc.stage={VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO};pc.stage.stage=VK_SHADER_STAGE_COMPUTE_BIT;pc.stage.module=module;pc.stage.pName=entries[i];check(vkCreateComputePipelines(device,VK_NULL_HANDLE,1,&pc,nullptr,&pipelines[i]));vkDestroyShaderModule(device,module,nullptr);}
 }
 std::vector<NcgColour> run(const std::vector<NcgColour>& s,const std::vector<NcgColour>& n,uint32_t capture=0,uint32_t epoch=1,bool reset=false,float dt=1.f/60.f,bool manual=false,float limit=1.f,float chromaFidelity=0.f){++executedFrames;assert(s.size()==width*height&&n.size()==s.size());std::memcpy(sourceUpload.mapped,s.data(),sourceUpload.bytes);std::memcpy(modelUpload.mapped,n.data(),modelUpload.bytes);Params p{width,height,(width+31)/32,capture,epoch,(reset?1u:0u)|(manual?2u:0u),limit,dt,chromaFidelity};std::memcpy(uniform.mapped,&p,sizeof p);check(vkResetCommandBuffer(cmd,0));VkCommandBufferBeginInfo begin{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};check(vkBeginCommandBuffer(cmd,&begin));
 if(!initialized){for(Image* i:{&source,&model,&output}){VkImageMemoryBarrier b{VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER};b.image=i->handle;b.oldLayout=VK_IMAGE_LAYOUT_UNDEFINED;b.newLayout=VK_IMAGE_LAYOUT_GENERAL;b.srcQueueFamilyIndex=b.dstQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED;b.subresourceRange={VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1};b.dstAccessMask=VK_ACCESS_MEMORY_READ_BIT|VK_ACCESS_MEMORY_WRITE_BIT;vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,0,0,nullptr,0,nullptr,1,&b);}initialized=true;}
 VkBufferImageCopy copy{};copy.imageSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1};copy.imageExtent={width,height,1};vkCmdCopyBufferToImage(cmd,sourceUpload.handle,source.handle,VK_IMAGE_LAYOUT_GENERAL,1,&copy);vkCmdCopyBufferToImage(cmd,modelUpload.handle,model.handle,VK_IMAGE_LAYOUT_GENERAL,1,&copy);barrier();vkCmdBindDescriptorSets(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,layout,0,1,&set,0,nullptr);
 vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pipelines[0]);vkCmdDispatch(cmd,(width+31)/32,(height+31)/32,1);barrier();vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pipelines[1]);vkCmdDispatch(cmd,1,1,1);barrier();vkCmdBindPipeline(cmd,VK_PIPELINE_BIND_POINT_COMPUTE,pipelines[2]);vkCmdDispatch(cmd,(width+7)/8,(height+7)/8,1);barrier();vkCmdCopyImageToBuffer(cmd,output.handle,VK_IMAGE_LAYOUT_GENERAL,readback.handle,1,&copy);barrier();check(vkEndCommandBuffer(cmd));VkSubmitInfo submit{VK_STRUCTURE_TYPE_SUBMIT_INFO};submit.commandBufferCount=1;submit.pCommandBuffers=&cmd;check(vkQueueSubmit(queue,1,&submit,VK_NULL_HANDLE));check(vkQueueWaitIdle(queue));std::vector<NcgColour> out(s.size());if(!halfOutput)std::memcpy(out.data(),readback.mapped,readback.bytes);
 else{auto* input=static_cast<uint16_t*>(readback.mapped);auto* target=reinterpret_cast<float*>(out.data());for(size_t i=0;i<out.size()*4;++i)target[i]=float(std::bit_cast<_Float16>(input[i]));}return out;
 }
 ~Harness(){if(device)vkDeviceWaitIdle(device);for(auto p:pipelines)if(p)vkDestroyPipeline(device,p,nullptr);if(device){vkDestroyPipelineLayout(device,layout,nullptr);vkDestroyDescriptorPool(device,descriptorPool,nullptr);vkDestroyDescriptorSetLayout(device,setLayout,nullptr);for(Buffer* b:{&sourceUpload,&modelUpload,&readback,&state,&stats,&uniform,&admission}){vkUnmapMemory(device,b->memory);vkDestroyBuffer(device,b->handle,nullptr);vkFreeMemory(device,b->memory,nullptr);}for(Image* i:{&source,&model,&output}){vkDestroyImageView(device,i->view,nullptr);vkDestroyImage(device,i->handle,nullptr);vkFreeMemory(device,i->memory,nullptr);}vkDestroyCommandPool(device,pool,nullptr);vkDestroyDevice(device,nullptr);}if(instance)vkDestroyInstance(instance,nullptr);}
};
NcgColour encode(float r,float g,float b){return {NcgEncode(r),NcgEncode(g),NcgEncode(b),.37f};}
NcgColour grade(NcgColour s,float dx=0,float dy=0,float exposure=1){float r=NcgDecode(s.r),g=NcgDecode(s.g),b=NcgDecode(s.b);float sx=std::log2(r/g),sy=std::log2(b/g);return encode(r*std::exp2(.06f*sx+.025f*sx*sx+.08f+dx)*exposure,g*exposure,b*std::exp2(-.05f*sy+.02f*sy*sy-.04f+dy)*exposure);}
// Execute C4 against the actual compiled HLSL, with no CPU implementation of
// NcgChromaFidelity in the oracle. The same fixture must fail on baseline HLSL.
void ChromaFidelity114(const char* path,const char* zeroOutput){
 Harness h(path);const std::array<NcgColour,7> colours={encode(.16f,.2f,.16f),encode(.24f,.16f,.14f),encode(.1f,.2f,.26f),encode(.14f,.14f,.14f),encode(.3f,.17f,.28f),encode(.08f,.2f,.1f),encode(.1f,.18f,.32f)};
 auto require=[](bool yes,const char* what){if(!yes)throw std::runtime_error(what);};
 auto linear=[](NcgColour c){auto d=[](float x){return x<=.04045f?double(x)/12.92:std::pow((double(x)+.055)/1.055,2.4);};return std::array<double,3>{d(c.r),d(c.g),d(c.b)};};
 auto luma=[](const std::array<double,3>& c){return .2126*c[0]+.7152*c[1]+.0722*c[2];};
 std::vector<NcgColour>s(h.width*h.height),n(s.size());for(size_t i=0;i<s.size();++i){s[i]=colours[i%7];n[i]=grade(s[i]);}
 h.run(s,n,1,900,true,1.f/60.f,true);
 for(size_t i=0;i<s.size();++i)n[i]=grade(s[i],.35f,-.25f);
 auto zero=h.run(s,n,0,900,false,1.f/60.f,true,1.f,0.f);
 const auto* shift=reinterpret_cast<const float*>(h.state.mapped)+255*4;
 require(shift[2]>.98f&&std::abs(shift[0]-.35f)<.001f&&std::abs(shift[1]+.25f)<.001f,"C4 fixture did not establish a real nonzero NR correction");
 if(zeroOutput){std::ofstream f(zeroOutput,std::ios::binary);f.write(reinterpret_cast<const char*>(zero.data()),zero.size()*sizeof(NcgColour));if(!f)throw std::runtime_error("cannot save C4 zero-fidelity evidence");}
 auto again=h.run(s,n,0,900,false,1.f/60.f,true,1.f,0.f);
 require(std::memcmp(zero.data(),again.data(),zero.size()*sizeof(NcgColour))==0,"C4 fidelity=0 output changed bits");
 std::cout<<"chroma114_zero_identical=true\n"<<std::flush;
 auto full=h.run(s,n,0,900,false,1.f/60.f,true,1.f,1.f);
 double worstLuma=0,worstChroma=0,worstMiddle=0;
 for(size_t i=0;i<s.size();++i){auto src=linear(s[i]),before=linear(zero[i]),after=linear(full[i]);double sy=luma(src),ny=luma(before),oy=luma(after);
   worstLuma=std::max(worstLuma,std::abs(oy-ny));worstChroma=std::max({worstChroma,std::abs(after[0]/oy-src[0]/sy),std::abs(after[2]/oy-src[2]/sy)});
   require(std::abs(oy-ny)<=1e-5,"C4 fidelity=1 changed corrected NR luminance");
   if(std::abs(after[0]/oy-src[0]/sy)>1e-4||std::abs(after[2]/oy-src[2]/sy)>1e-4){std::cerr<<"C4 chromaticity mismatch pixel="<<i<<" r/y="<<after[0]/oy<<" expected="<<src[0]/sy<<" b/y="<<after[2]/oy<<" expected="<<src[2]/sy<<'\n';throw std::runtime_error("C4 fidelity=1 did not retain source chromaticity");}
   require(full[i].a==n[i].a,"C4 fidelity=1 changed alpha");}
 auto middle=h.run(s,n,0,900,false,1.f/60.f,true,1.f,.5f);
 for(size_t i=0;i<s.size();++i){auto a=linear(zero[i]),b=linear(full[i]),m=linear(middle[i]);for(unsigned c=0;c<3;++c){const auto error=std::abs(m[c]-.5*(a[c]+b[c]));worstMiddle=std::max(worstMiddle,error);require(error<=1e-5,"C4 fidelity=.5 is not the linear midpoint");}}
 // Single-colour, manual/no-reference inputs isolate gamut and exact bypasses.
 for(auto saturated:{std::array<float,3>{.95f,.001f,.001f},std::array<float,3>{.001f,.95f,.001f},std::array<float,3>{.001f,.001f,.95f}}){
   std::fill(s.begin(),s.end(),encode(saturated[0],saturated[1],saturated[2]));std::fill(n.begin(),n.end(),encode(.8f,.8f,.8f));
   auto result=h.run(s,n,0,901,true,1.f/60.f,true,1.f,1.f);
   for(size_t i=0;i<result.size();++i){auto c=result[i];require(c.r>=0&&c.r<=1&&c.g>=0&&c.g<=1&&c.b>=0&&c.b<=1,"C4 gamut channel exceeds [0,1]");require(std::abs(luma(linear(c))-luma(linear(n[i])))<=1e-5,"C4 gamut limiting changed luminance");}}
 std::fill(s.begin(),s.end(),encode(0,0,0));std::fill(n.begin(),n.end(),encode(.21f,.16f,.27f));
 auto blackSource=h.run(s,n,0,902,true,1.f/60.f,true,1.f,1.f);require(std::memcmp(blackSource.data(),n.data(),n.size()*sizeof(NcgColour))==0,"C4 black source did not bypass exactly");
 std::fill(s.begin(),s.end(),encode(.21f,.16f,.27f));std::fill(n.begin(),n.end(),encode(0,0,0));
 auto blackModel=h.run(s,n,0,903,true,1.f/60.f,true,1.f,1.f);require(std::memcmp(blackModel.data(),n.data(),n.size()*sizeof(NcgColour))==0,"C4 black NR did not bypass exactly");
 std::fill(n.begin(),n.end(),encode(.29f,.12f,.18f));std::array<unsigned char,4384>stateBefore{};std::memcpy(stateBefore.data(),h.state.mapped,stateBefore.size());*static_cast<uint32_t*>(h.admission.mapped)=0;
 auto refused=h.run(s,n,99,999,true,1.f/60.f,true,1.f,1.f);require(std::memcmp(refused.data(),n.data(),n.size()*sizeof(NcgColour))==0,"C4 admission=0 changed image");require(std::memcmp(stateBefore.data(),h.state.mapped,stateBefore.size())==0,"C4 admission=0 changed reference state");
 std::cout<<"chroma114_cases=7 chroma114_frames="<<h.executedFrames<<" chroma114_luma_error="<<worstLuma<<" chroma114_chroma_error="<<worstChroma<<" chroma114_midpoint_error="<<worstMiddle<<"\n";
}
int main(int argc,char**argv){if(argc!=2&&argc!=4)return 2;try{ChromaFidelity114(argv[1],argc==4?argv[3]:nullptr);}catch(const std::exception&e){std::cerr<<"C4 actual shader FAILED: "<<e.what()<<'\n';return 1;}if(argc==4&&std::string(argv[2])=="--chroma-only")return 0;Harness h(argv[1]);const std::array<NcgColour,7> colours={encode(.16f,.2f,.16f),encode(.24f,.16f,.14f),encode(.1f,.2f,.26f),encode(.14f,.14f,.14f),encode(.3f,.17f,.28f),encode(.08f,.2f,.1f),encode(.1f,.18f,.32f)};
 std::vector<NcgColour> s(h.width*h.height),n(s.size());for(size_t i=0;i<s.size();++i){s[i]=colours[i%colours.size()];n[i]=grade(s[i]);}
 auto out=h.run(s,n,1,1,true);auto* meta=reinterpret_cast<uint32_t*>(h.state.mapped)+254*4;assert(meta[2]==1&&meta[3]==1);assert(std::memcmp(out.data(),n.data(),n.size()*sizeof(NcgColour))==0);
 double worstLuma=0,worstReference=0;auto started=std::chrono::steady_clock::now();
 for(int frame=0;frame<32;++frame){for(size_t i=0;i<s.size();++i){s[i]=colours[i%100<92?size_t(frame%2?2:1):i%colours.size()];n[i]=grade(s[i],.35f,-.25f);}
 out=h.run(s,n);auto* shift=reinterpret_cast<float*>(h.state.mapped)+255*4;assert(shift[2]>.98f);assert(std::abs(shift[0]-.35f)<.001f&&std::abs(shift[1]+.25f)<.001f);
 for(size_t i=0;i<s.size();++i){float before=NcgLuma({NcgDecode(n[i].r),NcgDecode(n[i].g),NcgDecode(n[i].b),0});float after=NcgLuma({NcgDecode(out[i].r),NcgDecode(out[i].g),NcgDecode(out[i].b),0});worstLuma=std::max(worstLuma,double(std::abs(before-after)));auto ref=grade(s[i]);float x=std::log2(NcgDecode(out[i].r)/NcgDecode(out[i].g))-std::log2(NcgDecode(ref.r)/NcgDecode(ref.g));float y=std::log2(NcgDecode(out[i].b)/NcgDecode(out[i].g))-std::log2(NcgDecode(ref.b)/NcgDecode(ref.g));worstReference=std::max(worstReference,double(std::max(std::abs(x),std::abs(y))));assert(out[i].a==n[i].a);}}
 assert(worstLuma<2e-5&&worstReference<.002);
 // No palette overlap / black / invalid current evidence yields exact model.
 std::fill(s.begin(),s.end(),encode(0,0,0));out=h.run(s,n);assert(std::memcmp(out.data(),n.data(),n.size()*sizeof(NcgColour))==0);
 out=h.run(s,n,2);assert(meta[2]==2&&meta[3]>0); // Explicit rejected capture cannot poison old anchor.
 std::fill(s.begin(),s.end(),colours[3]);for(size_t i=0;i<s.size();++i)n[i]=grade(s[i]);out=h.run(s,n,3);assert(meta[2]==2&&meta[3]>0); // One-colour sky rejected.
 for(size_t i=0;i<s.size();++i){s[i]=colours[i%7];n[i]=grade(s[i]);}out=h.run(s,n,4);assert(meta[3]==1);
 out=h.run(s,n,0,2);assert(meta[3]==0&&std::memcmp(out.data(),n.data(),n.size()*sizeof(NcgColour))==0); // Context/model epoch reset.

 // Auto startup: black/loading and a single-colour sky must not become anchors.
 std::fill(s.begin(),s.end(),encode(0,0,0));std::fill(n.begin(),n.end(),encode(0,0,0));
 for(int f=0;f<60;++f)out=h.run(s,n,0,3,f==0,1.f/30.f);
 assert(meta[3]==0);
 std::fill(s.begin(),s.end(),colours[2]);for(size_t i=0;i<s.size();++i)n[i]=grade(s[i]);
 for(int f=0;f<60;++f)out=h.run(s,n,0,3,false,1.f/30.f);
 assert(meta[3]==0);
 // Continuous slow pan from startup; no intentional stand-still ritual.
 for(int f=0;f<120;++f){for(size_t i=0;i<s.size();++i){s[i]=colours[i%100<90?size_t(f%2?2:1):i%7];n[i]=grade(s[i],f*.004f,-f*.003f);}
    out=h.run(s,n,0,4,f==0,1.f/60.f);}
 std::cout<<"continuous_pan_auto_anchor_count="<<meta[3]<<std::endl;
 assert(meta[3]>0);

 // Accepted auto anchor stays immutable over >1000 repeated sky/ground loops.
 std::array<unsigned char,3200> bankBefore{};std::memcpy(bankBefore.data(),h.state.mapped,bankBefore.size());
 for(int f=0;f<1001;++f){for(size_t i=0;i<s.size();++i){s[i]=colours[i%100<92?size_t(f%2?2:1):i%7];n[i]=grade(s[i],.35f,-.25f);}
   out=h.run(s,n,0,4);auto* shift=reinterpret_cast<float*>(h.state.mapped)+255*4;assert(shift[2]>.99f);}
 assert(std::memcmp(bankBefore.data(),h.state.mapped,bankBefore.size())==0);
 // A different menu/world palette recovers automatically, retaining the old one.
 const std::array<NcgColour,5> other={encode(.35f,.08f,.025f),encode(.3f,.08f,.05f),encode(.2f,.08f,.12f),encode(.055f,.18f,.4f),encode(.2f,.07f,.35f)};
 for(size_t i=0;i<s.size();++i){s[i]=other[i%5];n[i]=grade(s[i]);}
 for(int f=0;f<200;++f)out=h.run(s,n,0,4,false,1.f/60.f);
 assert(meta[3]>=2);
 assert(std::memcmp(bankBefore.data(),h.state.mapped,50*16)==0);
 // Return to the old scene: no recapture and no cumulative target movement.
 for(size_t i=0;i<s.size();++i){s[i]=colours[i%7];n[i]=grade(s[i],.35f,-.25f);}
 out=h.run(s,n,0,4);auto* shift=reinterpret_cast<float*>(h.state.mapped)+255*4;
 assert(shift[2]>.99f);assert(std::memcmp(bankBefore.data(),h.state.mapped,50*16)==0);
 // I1: same elapsed-time trajectory at different sampling rates. The
 // transient extends beyond eligibility; high-FPS bursts must not own votes.
 float worstSettled=0;unsigned transientCases=0;
 const float irregular[]={.008f,.011f,.09f,.017f,.033f};
 for(int scenario=0;scenario<7;++scenario){float time=0;int f=0;float acquired=-1;
   for(;time<2.f;++f){float dt=scenario%3==0?1.f/30.f:scenario%3==1?1.f/60.f:irregular[f%5];
     if(scenario==6)dt=time<.55f?1.f/240.f:1.f/30.f;
     bool transient=scenario<3?f<10:time<.55f;
     for(size_t i=0;i<s.size();++i){s[i]=colours[i%7];n[i]=grade(s[i],transient?.7f:0,transient?-.4f:0);}
     out=h.run(s,n,0,20+scenario,f==0,dt);time+=dt;if(meta[3]&&acquired<0)acquired=time;
   }
   float error=std::abs(shift[0])+std::abs(shift[1]);worstSettled=std::max(worstSettled,error);
   std::cout<<"transient_case="<<scenario<<" acquired_seconds="<<acquired<<" settled_cast_error="<<error<<std::endl;
   assert(meta[3]==1&&error<.0001f);
   for(unsigned bucket=0;bucket<16;++bucket){auto* sample=static_cast<float*>(h.state.mapped)+(258+bucket)*4;
     assert(std::isfinite(sample[0])&&std::isfinite(sample[1])&&std::abs(sample[2]-.05f)<.000002f);}
   ++transientCases;
 }
 // A long stalled frame contributes only capped elapsed evidence, never
 // enough invented samples to accept a reference by itself.
 for(int f=0;f<17;++f)out=h.run(s,n,0,40,f==0,1.f/60.f);
 out=h.run(s,n,0,40,false,5.f);assert(meta[3]==0);
 for(int f=0;f<65;++f)out=h.run(s,n,0,40);assert(meta[3]==1);
 // Manual capture deliberately selects the current frame, not the automatic median.
 for(size_t i=0;i<s.size();++i)n[i]=grade(s[i],.4f,-.2f);
 out=h.run(s,n,77,26);assert(std::abs(shift[0])+std::abs(shift[1])<1e-5f);
 assert(std::memcmp(out.data(),n.data(),n.size()*sizeof(NcgColour))==0);
 for(size_t i=0;i<s.size();++i)n[i]=grade(s[i]);out=h.run(s,n,78,5);
 // A manual lock waits for explicit capture, never learns a replacement tone.
 for(size_t i=0;i<s.size();++i){s[i]=colours[i%7];n[i]=grade(s[i],.2f,-.1f);}
 for(int f=0;f<120;++f)out=h.run(s,n,0,70,f==0,1.f/60.f,true,2.f);
 assert(meta[3]==0);
 out=h.run(s,n,100,70,false,1.f/60.f,true,2.f);assert(meta[3]==1);
 std::array<unsigned char,800> manualBank{};std::memcpy(manualBank.data(),h.state.mapped,manualBank.size());
 for(size_t i=0;i<s.size();++i){s[i]=other[i%5];n[i]=grade(s[i]);}
 for(int f=0;f<300;++f)out=h.run(s,n,0,70,false,1.f/60.f,true,2.f);
 assert(meta[3]==1&&std::memcmp(manualBank.data(),h.state.mapped,manualBank.size())==0);
 // Returning to the captured scene restores the preferred cast, even after a long mismatch.
 for(size_t i=0;i<s.size();++i){s[i]=colours[i%7];n[i]=grade(s[i],1.f,-.7f);}
 out=h.run(s,n,0,70,false,1.f/60.f,true,2.f);
 assert(shift[2]>.99f&&std::abs(shift[0]-.8f)<.001f&&std::abs(shift[1]+.6f)<.001f);
 out=h.run(s,n,0,70,false,1.f/60.f,true,.25f);
 assert(std::abs(shift[0])+std::abs(shift[1])<.251f); // A weak bound cannot fully correct this cast.
 std::fill(s.begin(),s.end(),encode(0,0,0));out=h.run(s,n,101,70,false,1.f/60.f,true,2.f);
 assert(meta[2]==2&&meta[3]==1&&std::memcmp(manualBank.data(),h.state.mapped,manualBank.size())==0);
 // Explicit recapture replaces the sole lock; model/context epoch reset requires a new capture.
 for(size_t i=0;i<s.size();++i){s[i]=colours[i%7];n[i]=grade(s[i]);}
 out=h.run(s,n,102,70,false,1.f/60.f,true,2.f);assert(meta[3]==1&&std::abs(shift[0])+std::abs(shift[1])<.0001f);
 out=h.run(s,n,0,71,false,1.f/60.f,true,2.f);assert(meta[3]==0);
 for(int f=0;f<120;++f)out=h.run(s,n,0,71,false,1.f/60.f,true,2.f);
 assert(meta[3]==0);std::cout<<"manual_lock_preserved=true manual_strong_limit_verified=true\n";
 // Sampling the same continuously moving cast at 30/60/irregular intervals
 // acquires automatically. Small sampling error is bounded, not bit-identical.
 float acquiredTone[3][2]{};
 for(int rate=0;rate<3;++rate){float time=0;int f=0;
   while(time<1.6f){float dt=rate==0?1.f/30.f:rate==1?1.f/60.f:irregular[f%5];time+=dt;
     for(size_t i=0;i<s.size();++i){s[i]=colours[i%100<90?size_t(f%2?2:1):i%7];n[i]=grade(s[i],time*.2f,-time*.12f);}
     out=h.run(s,n,0,30+rate,f==0,dt);++f;}
   assert(meta[3]==1&&shift[2]>.99f);acquiredTone[rate][0]=time*.2f-shift[0];acquiredTone[rate][1]=-time*.12f-shift[1];
   std::cout<<"pan_sample_rate="<<rate<<" reference_tone="<<acquiredTone[rate][0]<<","<<acquiredTone[rate][1]<<std::endl;
 }
 for(int rate=1;rate<3;++rate)for(int c=0;c<2;++c)assert(std::abs(acquiredTone[rate][c]-acquiredTone[0][c])<.02f);
 for(size_t i=0;i<s.size();++i){s[i]=colours[i%7];n[i]=grade(s[i]);}out=h.run(s,n,79,5);
 std::cout<<"transient_cases="<<transientCases<<" worst_settled_cast_error="<<worstSettled<<"\n";
 // Real scalar illumination/exposure moves source and output together, not the NR cast.
 for(float light:{.5f,.8f,1.f,1.4f}){for(size_t i=0;i<s.size();++i){auto c=colours[i%7];s[i]=encode(NcgDecode(c.r)*light,NcgDecode(c.g)*light,NcgDecode(c.b)*light);n[i]=grade(s[i]);}
    out=h.run(s,n,0,5);assert(std::abs(shift[0])+std::abs(shift[1])<.0006f);}
 // A strong real coloured light change moves SOURCE chroma too. A source
 // palette mismatch must bypass rather than neutralize the lighting.
 for(size_t i=0;i<s.size();++i){auto c=colours[i%7];s[i]=encode(NcgDecode(c.r)*1.25f,NcgDecode(c.g),NcgDecode(c.b)*.75f);n[i]=grade(s[i]);}
 out=h.run(s,n,0,5);assert(shift[2]==0);assert(std::memcmp(out.data(),n.data(),n.size()*sizeof(NcgColour))==0);
 // Same source centroid but different within-bin spread, with a nonlinear
 // fixed colour grade, must not be mistaken for a common added cast.
 const float axes[7][2]={{0,0},{.625f,0},{-.625f,0},{.625f,.625f},{-.625f,.625f},{0,-.625f},{-.625f,-.625f}};
 for(int phase=0;phase<2;++phase){for(size_t i=0;i<s.size();++i){float spread=(i/7)%2?1.f:-1.f;spread*=phase?.2f:.02f;
    auto xy=axes[i%7];s[i]=encode(.14f*std::exp2(xy[0]+spread),.14f,.14f*std::exp2(xy[1]+spread));n[i]=grade(s[i]);}
    out=h.run(s,n,phase?0:6,6,!phase);
    if(phase){assert(shift[2]==0);assert(std::memcmp(out.data(),n.data(),n.size()*sizeof(NcgColour))==0);}}

 // M1: the actual CPU mode epoch fed to the actual shader. HDR does not
 // dispatch, retire, or mutate GPU state; return SDR cannot reuse the old bank.
 AmdPreSr::NrColourGuard::ReferenceMode mode;mode.Observe(true);
 for(size_t i=0;i<s.size();++i){s[i]=colours[i%7];n[i]=grade(s[i]);}
 out=h.run(s,n,80,mode.epoch,true);assert(meta[3]==1);
 mode.Observe(false);const auto unsupportedEpoch=mode.epoch;mode.Observe(false);
 assert(!mode.enabled&&mode.epoch==unsupportedEpoch);
 mode.Observe(true);out=h.run(s,n,0,mode.epoch);assert(meta[3]==0);
 assert(std::memcmp(out.data(),n.data(),n.size()*sizeof(NcgColour))==0);
 for(int f=0;f<80;++f)out=h.run(s,n,0,mode.epoch);
 assert(meta[3]==1);std::cout<<"sdr_hdr_sdr_reacquired=true\n";
 // Admission failure must neither apply an existing correction nor mutate its
 // bank, even if the consumer command list itself is actually executed.
 std::array<unsigned char,4384> stateBefore{};std::memcpy(stateBefore.data(),h.state.mapped,stateBefore.size());
 *static_cast<uint32_t*>(h.admission.mapped)=0;
 out=h.run(s,n,99,999,true);assert(std::memcmp(out.data(),n.data(),n.size()*sizeof(NcgColour))==0);
 assert(std::memcmp(stateBefore.data(),h.state.mapped,stateBefore.size())==0);
 *static_cast<uint32_t*>(h.admission.mapped)=1;
 // Actual RGBA16F storage: exhaustive SDR8/10-bit no-op round trips.
 Harness half(argv[1],true);*static_cast<uint32_t*>(half.admission.mapped)=0;
 for(unsigned bits:{8u,10u}){unsigned top=(1u<<bits)-1;
    for(size_t i=0;i<n.size();++i)n[i]={float(i% (top+1))/top,float((i*3)%(top+1))/top,float((i*7)%(top+1))/top,1};
    out=half.run(n,n);
    for(size_t i=0;i<n.size();++i){assert(std::lround(out[i].r*top)==std::lround(n[i].r*top));assert(std::lround(out[i].g*top)==std::lround(n[i].g*top));assert(std::lround(out[i].b*top)==std::lround(n[i].b*top));}}
 *static_cast<uint32_t*>(half.admission.mapped)=1;
 for(size_t i=0;i<s.size();++i){s[i]=colours[i%7];n[i]=grade(s[i]);}out=half.run(s,n,1,1,true);
 for(size_t i=0;i<s.size();++i)n[i]=grade(s[i],.35f,-.25f);out=half.run(s,n);
 double halfLuma=0,halfChroma=0;
 for(size_t i=0;i<n.size();++i){float before=NcgLuma({NcgDecode(n[i].r),NcgDecode(n[i].g),NcgDecode(n[i].b),0});float after=NcgLuma({NcgDecode(out[i].r),NcgDecode(out[i].g),NcgDecode(out[i].b),0});halfLuma=std::max(halfLuma,double(std::abs(before-after)));auto ref=grade(s[i]);float x=std::log2(NcgDecode(out[i].r)/NcgDecode(out[i].g))-std::log2(NcgDecode(ref.r)/NcgDecode(ref.g));float y=std::log2(NcgDecode(out[i].b)/NcgDecode(out[i].g))-std::log2(NcgDecode(ref.b)/NcgDecode(ref.g));halfChroma=std::max(halfChroma,double(std::max(std::abs(x),std::abs(y))));}
 assert(halfLuma<.0006&&halfChroma<.004);
 std::cout<<"half_storage_frames="<<half.executedFrames<<" half_luma_error="<<halfLuma<<" half_reference_chroma_stops="<<halfChroma<<"\n";
 auto ms=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-started).count();
 std::cout<<"software_vulkan_executed=true frames="<<h.executedFrames<<" dimensions=256x128 worst_luma_error="<<worstLuma<<" worst_reference_chroma_stops="<<worstReference<<" wall_ms_including_upload_wait_readback="<<ms<<"\n";
}
