// Link wrappers forward to real software Vulkan. Only optional borrowed allocations can fail.
#include <map>
#include <set>
static VkImage spy_source{};
static int spy_fault=0, spy_allocation=0, spy_required_sets=4, spy_borrow_binds=0;
static VkDescriptorPool spy_current_pool{};
static bool spy_recording=false, spy_retirement_proven=false, spy_final_barrier=false;
static std::map<VkImageView,nr::gpu::Ticket> spy_views;
static std::set<VkDescriptorPool> spy_pools;
static std::map<VkDescriptorSet,VkDescriptorPool> spy_sets;
static bool spy_fail(){return ++spy_allocation==spy_fault;}
extern "C" {
VKAPI_ATTR VkResult VKAPI_CALL __real_vkCreateImageView(VkDevice,const VkImageViewCreateInfo*,const VkAllocationCallbacks*,VkImageView*);
VKAPI_ATTR VkResult VKAPI_CALL __wrap_vkCreateImageView(VkDevice d,const VkImageViewCreateInfo* i,const VkAllocationCallbacks* a,VkImageView* v){
 const bool borrowed=spy_recording && i->image==spy_source;
 if(borrowed&&spy_fail())return VK_ERROR_OUT_OF_DEVICE_MEMORY;
 const auto r=__real_vkCreateImageView(d,i,a,v);
 if(borrowed&&r==VK_SUCCESS)spy_views.emplace(*v,nr::gpu::current());return r;
}
VKAPI_ATTR void VKAPI_CALL __real_vkDestroyImageView(VkDevice,VkImageView,const VkAllocationCallbacks*);
VKAPI_ATTR void VKAPI_CALL __wrap_vkDestroyImageView(VkDevice d,VkImageView v,const VkAllocationCallbacks* a){
 auto it=spy_views.find(v);
 if(it!=spy_views.end()){
   // Failed preflight is unrecorded. Otherwise only ticket proof or owner retirement.
   assert(spy_fault || spy_retirement_proven || it->second->ready());spy_views.erase(it);
 }
 __real_vkDestroyImageView(d,v,a);
}
VKAPI_ATTR VkResult VKAPI_CALL __real_vkCreateDescriptorPool(VkDevice,const VkDescriptorPoolCreateInfo*,const VkAllocationCallbacks*,VkDescriptorPool*);
VKAPI_ATTR VkResult VKAPI_CALL __wrap_vkCreateDescriptorPool(VkDevice d,const VkDescriptorPoolCreateInfo* i,const VkAllocationCallbacks* a,VkDescriptorPool* p){
 const bool borrowed=spy_recording&&i->maxSets==4&&i->poolSizeCount==2;
 if(borrowed&&spy_fail())return VK_ERROR_OUT_OF_DEVICE_MEMORY;
 auto r=__real_vkCreateDescriptorPool(d,i,a,p);
 if(borrowed&&r==VK_SUCCESS){spy_pools.insert(*p);spy_current_pool=*p;}return r;
}
VKAPI_ATTR void VKAPI_CALL __real_vkDestroyDescriptorPool(VkDevice,VkDescriptorPool,const VkAllocationCallbacks*);
VKAPI_ATTR void VKAPI_CALL __wrap_vkDestroyDescriptorPool(VkDevice d,VkDescriptorPool p,const VkAllocationCallbacks* a){
 spy_pools.erase(p);if(p==spy_current_pool)spy_current_pool={};
 for(auto i=spy_sets.begin();i!=spy_sets.end();)if(i->second==p)i=spy_sets.erase(i);else ++i;
 __real_vkDestroyDescriptorPool(d,p,a);
}
VKAPI_ATTR VkResult VKAPI_CALL __real_vkAllocateDescriptorSets(VkDevice,const VkDescriptorSetAllocateInfo*,VkDescriptorSet*);
VKAPI_ATTR VkResult VKAPI_CALL __wrap_vkAllocateDescriptorSets(VkDevice d,const VkDescriptorSetAllocateInfo* i,VkDescriptorSet* s){
 const bool borrowed=spy_pools.count(i->descriptorPool);
 if(borrowed&&spy_fail())return VK_ERROR_OUT_OF_POOL_MEMORY;
 auto r=__real_vkAllocateDescriptorSets(d,i,s);
 if(borrowed&&r==VK_SUCCESS)for(unsigned k=0;k<i->descriptorSetCount;++k)spy_sets.emplace(s[k],i->descriptorPool);
 return r;
}
VKAPI_ATTR void VKAPI_CALL __real_vkUpdateDescriptorSets(VkDevice,uint32_t,const VkWriteDescriptorSet*,uint32_t,const VkCopyDescriptorSet*);
VKAPI_ATTR void VKAPI_CALL __wrap_vkUpdateDescriptorSets(VkDevice d,uint32_t n,const VkWriteDescriptorSet* w,uint32_t c,const VkCopyDescriptorSet* cp){
 for(unsigned i=0;i<n;++i)if(w[i].pImageInfo&&spy_views.count(w[i].pImageInfo->imageView)){
   assert(w[i].descriptorType==VK_DESCRIPTOR_TYPE_SAMPLED_IMAGE);
   assert(spy_sets.count(w[i].dstSet)); // no persistent S() cache descriptor
 }
 __real_vkUpdateDescriptorSets(d,n,w,c,cp);
}
VKAPI_ATTR void VKAPI_CALL __real_vkCmdBindDescriptorSets(VkCommandBuffer,VkPipelineBindPoint,VkPipelineLayout,uint32_t,uint32_t,const VkDescriptorSet*,uint32_t,const uint32_t*);
VKAPI_ATTR void VKAPI_CALL __wrap_vkCmdBindDescriptorSets(VkCommandBuffer c,VkPipelineBindPoint b,VkPipelineLayout l,uint32_t first,uint32_t n,const VkDescriptorSet* sets,uint32_t offsets,const uint32_t* values){
 if(spy_recording)for(unsigned k=0;k<n;++k)if(spy_sets.count(sets[k])){
   ++spy_borrow_binds;
   int prepared=0;for(auto [set,pool]:spy_sets)prepared+=pool==spy_sets.at(sets[k]);
   assert(prepared==spy_required_sets); // preflight every set before first dispatch
 }
 __real_vkCmdBindDescriptorSets(c,b,l,first,n,sets,offsets,values);
}
VKAPI_ATTR void VKAPI_CALL __real_vkCmdPipelineBarrier(VkCommandBuffer,VkPipelineStageFlags,VkPipelineStageFlags,VkDependencyFlags,uint32_t,const VkMemoryBarrier*,uint32_t,const VkBufferMemoryBarrier*,uint32_t,const VkImageMemoryBarrier*);
VKAPI_ATTR void VKAPI_CALL __wrap_vkCmdPipelineBarrier(VkCommandBuffer c,VkPipelineStageFlags src,VkPipelineStageFlags dst,VkDependencyFlags dep,uint32_t nm,const VkMemoryBarrier* m,uint32_t nb,const VkBufferMemoryBarrier* b,uint32_t ni,const VkImageMemoryBarrier* im){
 if(spy_recording&&spy_current_pool)for(unsigned i=0;i<ni;++i)if(im[i].image==spy_source&&im[i].newLayout==VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL){
   assert(src&VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT);assert(im[i].srcAccessMask&VK_ACCESS_SHADER_READ_BIT);
   assert(dst&VK_PIPELINE_STAGE_TRANSFER_BIT);assert(im[i].dstAccessMask&VK_ACCESS_TRANSFER_WRITE_BIT);
   spy_final_barrier=true;
 }
 __real_vkCmdPipelineBarrier(c,src,dst,dep,nm,m,nb,b,ni,im);
}
}
