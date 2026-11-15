#include "../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiStageQueries.h"
#include <cassert>
#include <iostream>
namespace {uint32_t bits=64,creates=0,writes=0,resets=0,reads=0,destroys=0,readCount=0;float period=1;VkResult createResult=VK_SUCCESS,readResult=VK_SUCCESS;}
extern "C" {
VKAPI_ATTR void VKAPI_CALL vkGetPhysicalDeviceQueueFamilyProperties(VkPhysicalDevice,uint32_t* n,VkQueueFamilyProperties* p){*n=1;if(p){*p={};p->timestampValidBits=bits;}}
VKAPI_ATTR void VKAPI_CALL vkGetPhysicalDeviceProperties(VkPhysicalDevice,VkPhysicalDeviceProperties* p){*p={};p->limits.timestampPeriod=period;}
VKAPI_ATTR VkResult VKAPI_CALL vkCreateQueryPool(VkDevice,const VkQueryPoolCreateInfo* ci,const VkAllocationCallbacks*,VkQueryPool* pool){++creates;assert(ci->queryCount==12);if(createResult==VK_SUCCESS)*pool=reinterpret_cast<VkQueryPool>(1);return createResult;}
VKAPI_ATTR void VKAPI_CALL vkDestroyQueryPool(VkDevice,VkQueryPool,const VkAllocationCallbacks*){++destroys;}
VKAPI_ATTR void VKAPI_CALL vkCmdResetQueryPool(VkCommandBuffer,VkQueryPool,uint32_t first,uint32_t n){++resets;assert(first==8&&n==4);}
VKAPI_ATTR void VKAPI_CALL vkCmdWriteTimestamp(VkCommandBuffer,VkPipelineStageFlagBits,VkQueryPool,uint32_t query){++writes;assert(query==11);}
VKAPI_ATTR VkResult VKAPI_CALL vkGetQueryPoolResults(VkDevice,VkQueryPool,uint32_t first,uint32_t count,size_t,void* data,VkDeviceSize stride,VkQueryResultFlags flags){
 ++reads;readCount=count;assert(first==8&&stride==sizeof(MochizukiTiming::Stamp)&&!(flags&VK_QUERY_RESULT_WAIT_BIT));
 auto stamps=static_cast<MochizukiTiming::Stamp*>(data);for(unsigned i=0;i<count;++i)stamps[i]={100+i,1};return readResult;
}
}
int main(){
 using namespace MochizukiTiming;
 for(int mode=0;mode<4;++mode){QueryPool q;bits=mode==0?0:64;period=mode==1?NAN:1;createResult=mode==2?VK_ERROR_OUT_OF_DEVICE_MEMORY:VK_SUCCESS;
  bool ok=q.Create({}, {},mode==3?3:0);assert(!ok&&!q.Available());
  q.Reset({},2);q.Write({},2,3,VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT);assert(!q.Read(2,true).bridgeStart.available);q.Destroy();
 }
 assert(creates==1&&!writes&&!resets&&!reads&&!destroys); // no optional failure records GPU work
 bits=64;period=1;createResult=VK_SUCCESS;QueryPool q;assert(q.Create({},{},0));
 q.Reset({},2);q.Write({},2,3,VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT);assert(writes==1&&resets==1);
 auto native=q.Read(2,false);assert(readCount==2&&native.bridgeEnd.available&&!native.stageStart.available);
 auto stage=q.Read(2,true);assert(readCount==4&&stage.stageEnd.available);
 readResult=VK_ERROR_DEVICE_LOST;assert(!q.Read(2,true).stageEnd.available);
 q.Destroy();assert(destroys==1);
 std::cout<<"optional timing: zero bits, invalid period/family, allocation failure, native endpoint count, read loss passed\n";
}
