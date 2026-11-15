// Real production admission/resource helpers; Vulkan calls are allocation spies, no GPU execution.
#include "nr_sdr_borrow.hpp"
#include "nr_fast_frame_plan.hpp"
#include <cassert>
#include <cstdio>
#include <set>
using namespace nr::renodx;
static uintptr_t next_handle=10;
static int calls=0, fail=0, allocated=0, freed=0;
static std::set<VkImageView> views;
static std::set<VkDescriptorPool> pools;
extern "C" {
VKAPI_ATTR VkResult VKAPI_CALL vkCreateImageView(VkDevice,const VkImageViewCreateInfo* i,const VkAllocationCallbacks*,VkImageView* out) {
 assert(i->components.r==VK_COMPONENT_SWIZZLE_IDENTITY && i->components.g==VK_COMPONENT_SWIZZLE_IDENTITY &&
        i->components.b==VK_COMPONENT_SWIZZLE_IDENTITY && i->components.a==VK_COMPONENT_SWIZZLE_IDENTITY);
 assert(i->subresourceRange.baseMipLevel==0 && i->subresourceRange.levelCount==1 &&
        i->subresourceRange.baseArrayLayer==0 && i->subresourceRange.layerCount==1);
 if(++calls==fail)return VK_ERROR_OUT_OF_DEVICE_MEMORY;
 *out=(VkImageView)++next_handle; views.insert(*out);++allocated;return VK_SUCCESS;
}
VKAPI_ATTR void VKAPI_CALL vkDestroyImageView(VkDevice,VkImageView v,const VkAllocationCallbacks*) {
 assert(views.erase(v)==1);++freed;
}
VKAPI_ATTR VkResult VKAPI_CALL vkCreateDescriptorPool(VkDevice,const VkDescriptorPoolCreateInfo* i,const VkAllocationCallbacks*,VkDescriptorPool* out) {
 assert(i->maxSets==4);if(++calls==fail)return VK_ERROR_OUT_OF_DEVICE_MEMORY;
 *out=(VkDescriptorPool)++next_handle;pools.insert(*out);++allocated;return VK_SUCCESS;
}
VKAPI_ATTR void VKAPI_CALL vkDestroyDescriptorPool(VkDevice,VkDescriptorPool p,const VkAllocationCallbacks*) {
 assert(pools.erase(p)==1);++freed;
}
}
static nr::gpu::Ticket ticket(bool& done) {
 auto t=std::make_shared<nr::gpu::Recording>();t->allow_fallback=false;
 t->submitted([&done]{return done;});return t;
}
int main(){
 StageConfig c;c.width=c.nr_width=65;c.height=c.nr_height=47;
 StageFrame f;f.owned_sdr_input=true;f.owned_queue_family=3;
 f.colour.image=(VkImage)1;f.colour.format=VK_FORMAT_R8G8B8A8_UNORM;
 f.colour.width=65;f.colour.height=47;f.colour.usage=VK_IMAGE_USAGE_SAMPLED_BIT|VK_IMAGE_USAGE_TRANSFER_DST_BIT;
 f.output=f.colour;
 auto accept=[&](const StageFrame& x,const StageConfig& y,uint8_t hdr=0,bool shape=false,VkFormat original=VK_FORMAT_R8G8B8A8_UNORM){
   return sdr::eligible(y,x,hdr,original,3,shape,y.settings.nr_enabled);};
 assert(accept(f,c));
 int gates=0;
 auto reject=[&](auto edit){auto x=f;edit(x);assert(!accept(x,c));++gates;};
 reject([](auto&x){x.owned_sdr_input=false;});
 reject([](auto&x){x.owned_queue_family=VK_QUEUE_FAMILY_IGNORED;});
 reject([](auto&x){x.owned_queue_family=4;});
 reject([](auto&x){x.colour.image=VK_NULL_HANDLE;});
 reject([](auto&x){x.output.image=(VkImage)2;});
 reject([](auto&x){x.colour.format=x.output.format=VK_FORMAT_R8G8B8A8_SRGB;});
 reject([](auto&x){x.colour.format=x.output.format=VK_FORMAT_R16G16B16A16_SFLOAT;});
 reject([](auto&x){x.output.format=VK_FORMAT_B8G8R8A8_UNORM;});
 reject([](auto&x){--x.colour.width;});reject([](auto&x){--x.colour.height;});
 reject([](auto&x){--x.output.width;});reject([](auto&x){--x.output.height;});
 reject([](auto&x){x.colour.before=VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL;});
 reject([](auto&x){x.colour.after=VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL;});
 reject([](auto&x){x.output.before=VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL;});
 reject([](auto&x){x.output.after=VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL;});
 reject([](auto&x){x.colour.usage=0;});reject([](auto&x){x.output.usage=VK_IMAGE_USAGE_SAMPLED_BIT;});
 reject([](auto&x){x.first=x.colour.image;});reject([](auto&x){x.motion.image=x.colour.image;});
 reject([](auto&x){x.exposure.image=x.colour.image;});
 auto cfg=c;cfg.present=1;assert(!accept(f,cfg));cfg=c;cfg.settings.nr_enabled=false;assert(!accept(f,cfg));
 cfg=c;--cfg.nr_width;assert(!accept(f,cfg));cfg=c;--cfg.nr_height;assert(!accept(f,cfg));
 assert(!accept(f,c,1));assert(!accept(f,c,0,true));assert(!accept(f,c,0,false,VK_FORMAT_B8G8R8A8_UNORM));
 auto bgra=f;bgra.colour.format=bgra.output.format=VK_FORMAT_B8G8R8A8_UNORM;
 assert(accept(bgra,c,0,false,VK_FORMAT_B8G8R8A8_UNORM));
 nr::fast::FramePlan plan;f.colour.fast_plan=&plan;
 for(unsigned method:{0u,3u}){plan.requested.method=method;assert(accept(f,c));}
 plan.requested.method=4;assert(!accept(f,c));f.colour.fast_plan=nullptr;
 bool done=false;auto t=ticket(done);
 assert(sdr::strict_recording(t));assert(!sdr::strict_recording({}));
 auto legacy=std::make_shared<nr::gpu::Recording>();assert(!sdr::strict_recording(legacy));
 legacy->allow_fallback=false;assert(!sdr::strict_recording(legacy));
 legacy->submitted({});assert(!sdr::strict_recording(legacy));
 auto prepare=[&](nr::gpu::Ticket proof){return sdr::Borrow::prepare((VkDevice)1,f.colour,proof,[&](auto& b){
   for(auto&set:b.sets){if(++calls==fail)throw std::runtime_error("set allocation");set=(VkDescriptorSet)++next_handle;}
 });};
 for(int failure=1;failure<=6;++failure){calls=0;fail=failure;assert(!prepare(t));assert(views.empty()&&pools.empty());assert(allocated==freed);}
 fail=0;calls=0;
 sdr::Borrows pending;
 auto first=prepare(t);assert(first);auto old=first->view;
 pending.push_back(std::move(first));
 // No source-handle-keyed descriptor cache: each recording owns distinct objects.
 auto second=prepare(t);assert(second && second->view!=old);pending.push_back(std::move(second));
 t->seal();assert(!sdr::strict_recording(t));
 sdr::collect(pending);assert(pending.size()==2);
 nr::gpu::submissions+=10000;t->touched-=std::chrono::hours(24);
 sdr::collect(pending);assert(pending.size()==2); // no age fallback
 done=true;
 bool retry=false;t->submitted([&retry]{return retry;});
 sdr::collect(pending);assert(pending.size()==2); // resubmission still owns both
 retry=true;sdr::collect(pending);assert(pending.empty());
 // Abandoned unsubmitted native recording releases only after its cancellation proof and seal.
 done=false;t=ticket(done);pending.push_back(prepare(t));done=true;
 sdr::collect(pending);assert(pending.size()==1);t->seal();sdr::collect(pending);assert(pending.empty());
 // Replacement's external completed finished-value proof authorizes Stage destruction even
 // when the slot completion atom was not polled again; no in-flight reuse is permitted.
 done=false;t=ticket(done);pending.push_back(prepare(t));t->seal();sdr::collect(pending);assert(pending.size()==1);
 pending.clear();assert(views.empty()&&pools.empty()&&allocated==freed);
 printf("PASS: %d single-frame rejection gates + cfg/shape/HDR/Fast/strict proof, 6 allocation failures, retry, abandon, strict age, collection, owner retirement\n",gates);
}
