// rvstat SPV ADIM : AMD'nin acik derleyicisiyle (ACO, ekran karti olmadan) golgelendiriciyi derler, derleyicinin kendi sayilarini yazar
#include <vulkan/vulkan.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <map>
#include <vector>
#define C(x) do{VkResult r=(x);if(r){printf("HATA %s %d\n",#x,r);exit(1);}}while(0)
int main(int ac,char**av){
  std::ifstream f(av[1],std::ios::binary);std::vector<char> b((std::istreambuf_iterator<char>(f)),{});std::vector<uint32_t> w(b.size()/4);memcpy(w.data(),b.data(),b.size());uint32_t step=ac>2?atoi(av[2]):0xffff;
  std::map<uint32_t,uint32_t> bind,ptr,img,var;for(size_t i=5;i<w.size();){uint32_t op=w[i]&0xffff,n=w[i]>>16;if(op==71&&w[i+2]==33)bind[w[i+1]]=w[i+3];if(op==25)img[w[i+1]]=w[i+7];if(op==32)ptr[w[i+1]]=w[i+3];if(op==59)var[w[i+2]]=w[i+1];i+=n;}
  std::vector<VkDescriptorSetLayoutBinding> lb;for(auto[v,k]:bind){uint32_t t=ptr[var[v]];lb.push_back({k,img[t]==2?VK_DESCRIPTOR_TYPE_STORAGE_IMAGE:VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE,1,VK_SHADER_STAGE_COMPUTE_BIT,nullptr});}
  VkApplicationInfo ai{VK_STRUCTURE_TYPE_APPLICATION_INFO};ai.apiVersion=VK_API_VERSION_1_3;VkInstanceCreateInfo ii{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};ii.pApplicationInfo=&ai;VkInstance in;C(vkCreateInstance(&ii,0,&in));
  uint32_t n=1;VkPhysicalDevice pd;vkEnumeratePhysicalDevices(in,&n,&pd);if(!n){puts("aygit yok");return 1;}VkPhysicalDeviceProperties pp;vkGetPhysicalDeviceProperties(pd,&pp);
  VkPhysicalDevicePipelineExecutablePropertiesFeaturesKHR ef{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PIPELINE_EXECUTABLE_PROPERTIES_FEATURES_KHR};ef.pipelineExecutableInfo=VK_TRUE;VkPhysicalDeviceFeatures2 f2{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2};f2.pNext=&ef;f2.features.shaderStorageImageReadWithoutFormat=1;
  float pr=1;VkDeviceQueueCreateInfo qi{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};qi.queueCount=1;qi.pQueuePriorities=&pr;const char*ex[]={"VK_KHR_pipeline_executable_properties"};VkDeviceCreateInfo di{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};di.pNext=&f2;di.queueCreateInfoCount=1;di.pQueueCreateInfos=&qi;di.enabledExtensionCount=1;di.ppEnabledExtensionNames=ex;VkDevice d;C(vkCreateDevice(pd,&di,0,&d));
  VkDescriptorSetLayoutCreateInfo li{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO};li.bindingCount=lb.size();li.pBindings=lb.data();VkDescriptorSetLayout dl;C(vkCreateDescriptorSetLayout(d,&li,0,&dl));VkPushConstantRange pc{VK_SHADER_STAGE_COMPUTE_BIT,0,96};VkPipelineLayoutCreateInfo pl{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};pl.setLayoutCount=1;pl.pSetLayouts=&dl;pl.pushConstantRangeCount=1;pl.pPushConstantRanges=&pc;VkPipelineLayout pll;C(vkCreatePipelineLayout(d,&pl,0,&pll));
  VkShaderModuleCreateInfo si{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO};si.codeSize=b.size();si.pCode=w.data();VkShaderModule m;C(vkCreateShaderModule(d,&si,0,&m));VkSpecializationMapEntry me{0,0,4};VkSpecializationInfo sp{1,&me,4,&step};
  VkComputePipelineCreateInfo ci{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};ci.flags=VK_PIPELINE_CREATE_CAPTURE_STATISTICS_BIT_KHR;ci.stage={VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO};ci.stage.stage=VK_SHADER_STAGE_COMPUTE_BIT;ci.stage.module=m;ci.stage.pName="main";ci.stage.pSpecializationInfo=&sp;ci.layout=pll;VkPipeline p;C(vkCreateComputePipelines(d,0,1,&ci,0,&p));
  auto GP=(PFN_vkGetPipelineExecutablePropertiesKHR)vkGetDeviceProcAddr(d,"vkGetPipelineExecutablePropertiesKHR");auto GS=(PFN_vkGetPipelineExecutableStatisticsKHR)vkGetDeviceProcAddr(d,"vkGetPipelineExecutableStatisticsKHR");
  VkPipelineInfoKHR pi{VK_STRUCTURE_TYPE_PIPELINE_INFO_KHR};pi.pipeline=p;uint32_t c=0;GP(d,&pi,&c,0);std::vector<VkPipelineExecutablePropertiesKHR> ep(c,{VK_STRUCTURE_TYPE_PIPELINE_EXECUTABLE_PROPERTIES_KHR});GP(d,&pi,&c,ep.data());printf("%s | %s adim %u |",pp.deviceName,av[1]+(strlen(av[1])>60?strlen(av[1])-60:0),step);
  for(uint32_t i=0;i<c;i++){VkPipelineExecutableInfoKHR q{VK_STRUCTURE_TYPE_PIPELINE_EXECUTABLE_INFO_KHR};q.pipeline=p;q.executableIndex=i;uint32_t k=0;GS(d,&q,&k,0);std::vector<VkPipelineExecutableStatisticKHR> s(k,{VK_STRUCTURE_TYPE_PIPELINE_EXECUTABLE_STATISTIC_KHR});GS(d,&q,&k,s.data());printf(" alt grup %u",ep[i].subgroupSize);for(auto&x:s)printf(" | %s %llu",x.name,(unsigned long long)x.value.u64);puts("");}
}
