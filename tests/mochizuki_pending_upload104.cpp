// Actual complete production nrvk.hpp; only the native Vulkan boundary is fake.
// No GPU, Windows or game reproduction. A pending copy owns all source bytes
// until the test-controlled fence succeeds or Vulkan reports device loss.
#include "nrvk_under_test.hpp"
#if __has_include("nr_owned_build104.hpp")
#include "nr_owned_build104.hpp"
#define HAS_OWNED_BUILD104 1
#else
#define HAS_OWNED_BUILD104 0
#endif
#include <condition_variable>
#include <iostream>
#include <thread>
#include <type_traits>

namespace {
template<class T> T h(uintptr_t n) {
    if constexpr(std::is_pointer_v<T>) return reinterpret_cast<T>(n);
    else return static_cast<T>(n);
}
const VkDevice dev=h<VkDevice>(1);
const VkQueue queue=h<VkQueue>(2);
const VkBuffer stageHandle=h<VkBuffer>(3), targetHandle=h<VkBuffer>(4);
const VkDeviceMemory stageMemory=h<VkDeviceMemory>(5);
constexpr VkDeviceSize totalBytes=186200000;
struct State {
    std::mutex mutex;
    std::condition_variable changed;
    std::string name;
    bool pending=false, stageLive=false, memoryLive=false, stackLive=false;
    bool releasedPending=false, parked=false, allow=false, returned=false, threw=false;
    bool deviceLostObserved=false, submitLost=false, parkFirst=false, runnerMode=false;
    unsigned submits=0, waits=0, stageCreates=0, stageDestroys=0;
    uintptr_t next=32;
    std::vector<uint64_t> waitBudgets;
    std::vector<uint8_t> stage,target;
    std::set<VkCommandPool> pools;
    std::set<VkFence> fences;
    VkBufferCopy copy{};
    std::string error;
    std::atomic<bool> cancel{false};
} s;
void require(bool yes,const char* message) { if(!yes) throw std::runtime_error(message); }
uint8_t value(VkDeviceSize n) { return uint8_t((n*13u+97u)&255u); }
struct StackOwner {
    StackOwner(){ std::lock_guard lock(s.mutex);s.stackLive=true; }
    ~StackOwner(){ std::lock_guard lock(s.mutex);if(s.pending)s.releasedPending=true;s.stackLive=false; }
};
void upload(bool owned) {
    StackOwner owner;
    nrvk::Context ctx;ctx.device=dev;ctx.queue=queue;ctx.family=0;
    ctx.mem.memoryTypeCount=1;
    ctx.mem.memoryTypes[0]={VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT,0};
    nrvk::Buffer target{};target.handle=targetHandle;target.bytes=totalBytes;
    auto run=[&] {
        ctx.upload_with(target,0,totalBytes,[](VkDeviceSize offset,VkDeviceSize bytes,uint8_t* output){
            for(VkDeviceSize i=0;i<bytes;++i)output[i]=value(offset+i);
        });
    };
#if HAS_OWNED_BUILD104
    if(owned) {
        auto lease=nr::OwnedBuildLease104::TryAcquire();
        require(bool(lease),"test worker admission failed");
        const nr::OwnedBuildScope104 scope(lease,&s.cancel,&s.deviceLostObserved);
        run();
    } else run();
#else
    (void)owned;run();
#endif
}
void worker(bool owned) {
    bool threw=false;std::string error;
    try {upload(owned);} catch(const std::exception& e){threw=true;error=e.what();}
    std::lock_guard lock(s.mutex);s.threw=threw;s.error=error;s.returned=true;s.changed.notify_all();
}
}

extern "C" {
VKAPI_ATTR VkResult VKAPI_CALL vkCreateBuffer(VkDevice,const VkBufferCreateInfo* info,
    const VkAllocationCallbacks*,VkBuffer* out) {
    std::lock_guard lock(s.mutex);require(!s.stageLive,"concurrent staging allocation");
    s.stageLive=true;++s.stageCreates;s.stage.resize(size_t(info->size));*out=stageHandle;return VK_SUCCESS;
}
VKAPI_ATTR void VKAPI_CALL vkGetBufferMemoryRequirements(VkDevice,VkBuffer,VkMemoryRequirements* out) {
    *out={s.stage.size(),1,1};
}
VKAPI_ATTR VkResult VKAPI_CALL vkAllocateMemory(VkDevice,const VkMemoryAllocateInfo*,
    const VkAllocationCallbacks*,VkDeviceMemory* out){s.memoryLive=true;*out=stageMemory;return VK_SUCCESS;}
VKAPI_ATTR VkResult VKAPI_CALL vkBindBufferMemory(VkDevice,VkBuffer,VkDeviceMemory,VkDeviceSize){return VK_SUCCESS;}
VKAPI_ATTR VkDeviceAddress VKAPI_CALL vkGetBufferDeviceAddress(VkDevice,const VkBufferDeviceAddressInfo*){return 0;}
VKAPI_ATTR VkResult VKAPI_CALL vkMapMemory(VkDevice,VkDeviceMemory,VkDeviceSize,VkDeviceSize,VkMemoryMapFlags,void** out){
    *out=s.stage.data();return VK_SUCCESS;
}
VKAPI_ATTR void VKAPI_CALL vkUnmapMemory(VkDevice,VkDeviceMemory){}
VKAPI_ATTR void VKAPI_CALL vkDestroyBuffer(VkDevice,VkBuffer buffer,const VkAllocationCallbacks*) {
    if(buffer!=stageHandle)return;std::lock_guard lock(s.mutex);
    if(s.pending)s.releasedPending=true;s.stageLive=false;++s.stageDestroys;
}
VKAPI_ATTR void VKAPI_CALL vkFreeMemory(VkDevice,VkDeviceMemory memory,const VkAllocationCallbacks*) {
    if(memory!=stageMemory)return;std::lock_guard lock(s.mutex);
    if(s.pending)s.releasedPending=true;s.memoryLive=false;
}
VKAPI_ATTR VkResult VKAPI_CALL vkCreateCommandPool(VkDevice,const VkCommandPoolCreateInfo*,
    const VkAllocationCallbacks*,VkCommandPool* out){*out=h<VkCommandPool>(s.next++);s.pools.insert(*out);return VK_SUCCESS;}
VKAPI_ATTR VkResult VKAPI_CALL vkAllocateCommandBuffers(VkDevice,const VkCommandBufferAllocateInfo*,VkCommandBuffer* out){
    *out=h<VkCommandBuffer>(s.next++);return VK_SUCCESS;
}
VKAPI_ATTR VkResult VKAPI_CALL vkBeginCommandBuffer(VkCommandBuffer,const VkCommandBufferBeginInfo*){return VK_SUCCESS;}
VKAPI_ATTR VkResult VKAPI_CALL vkEndCommandBuffer(VkCommandBuffer){return VK_SUCCESS;}
VKAPI_ATTR void VKAPI_CALL vkCmdCopyBuffer(VkCommandBuffer,VkBuffer src,VkBuffer dst,uint32_t count,const VkBufferCopy* copy){
    require(src==stageHandle&&dst==targetHandle&&count==1,"unexpected copy");
    require(!s.pending,"staging reused before completion");s.copy=*copy;
}
VKAPI_ATTR VkResult VKAPI_CALL vkCreateFence(VkDevice,const VkFenceCreateInfo*,const VkAllocationCallbacks*,VkFence* out){
    *out=h<VkFence>(s.next++);s.fences.insert(*out);return VK_SUCCESS;
}
VKAPI_ATTR VkResult VKAPI_CALL vkQueueSubmit(VkQueue actual,uint32_t count,const VkSubmitInfo* info,VkFence fence){
    require(actual==queue&&count==1&&info->commandBufferCount==1&&s.fences.count(fence),"unexpected submit");
    s.pending=true;++s.submits;return VK_SUCCESS;
}
VKAPI_ATTR VkResult VKAPI_CALL vkWaitForFences(VkDevice,uint32_t count,const VkFence* fences,VkBool32 all,uint64_t budget){
    std::unique_lock lock(s.mutex);
    require(count==1&&all==VK_TRUE&&s.fences.count(*fences)&&s.pending,"unexpected wait");
    require(s.stackLive&&s.stageLive&&s.memoryLive,"submitted dependency lost");
    s.waitBudgets.push_back(budget);++s.waits;
    if(s.parkFirst&&s.waits==1){s.parked=true;s.changed.notify_all();s.changed.wait(lock,[]{return s.allow;});}
    const auto complete=[&]{
        if(s.runnerMode)std::fill(s.stage.begin(),s.stage.end(),uint8_t(0));
        else std::memcpy(s.target.data()+s.copy.dstOffset,s.stage.data()+s.copy.srcOffset,size_t(s.copy.size));
    };
    if(s.name=="complete") {
        complete();
        s.pending=false;return VK_SUCCESS;
    }
    if(s.name=="initial-device-lost") {s.pending=false;return VK_ERROR_DEVICE_LOST;}
    if(s.waits==1) {
        if(s.name=="cancel-pending")s.cancel=true;
        return s.name=="pending-host-error"?VK_ERROR_OUT_OF_HOST_MEMORY:VK_TIMEOUT;
    }
    s.parked=true;s.changed.notify_all();
    s.changed.wait(lock,[]{return s.allow;});
    if(s.name=="pending-device-lost") {s.pending=false;return VK_ERROR_DEVICE_LOST;}
    complete();
    s.pending=false;return VK_SUCCESS;
}
VKAPI_ATTR void VKAPI_CALL vkDestroyFence(VkDevice,VkFence fence,const VkAllocationCallbacks*){
    std::lock_guard lock(s.mutex);if(s.pending)s.releasedPending=true;s.fences.erase(fence);
}
VKAPI_ATTR void VKAPI_CALL vkDestroyCommandPool(VkDevice,VkCommandPool pool,const VkAllocationCallbacks*){
    std::lock_guard lock(s.mutex);if(s.pending)s.releasedPending=true;s.pools.erase(pool);
}
}

int main(int argc,char** argv) {
    try {
        require(argc==2,"case required");s.name=argv[1];
        if(s.name=="scope-local") {
#if HAS_OWNED_BUILD104
            require(!nr::OwnedBuildScope104::Current(),"scope initially active");
            auto lease=nr::OwnedBuildLease104::TryAcquire();
            { const nr::OwnedBuildScope104 scope(lease,&s.cancel,&s.deviceLostObserved);
              require(nr::OwnedBuildScope104::Current(),"owner scope absent");
              bool other=true;std::thread t([&]{other=nr::OwnedBuildScope104::Current()!=nullptr;});t.join();
              require(!other,"scope leaked to a different thread"); }
            require(!nr::OwnedBuildScope104::Current(),"scope leaked after construction");
            std::cout<<"PASS scope-local\n";return 0;
#else
            throw std::runtime_error("owned async scope absent");
#endif
        }
        s.target.assign(size_t(totalBytes),0xa5);
        if(s.name=="cancel-before-submit")s.cancel=true;
        const bool pending=s.name=="late-completion"||s.name=="cancel-pending"||s.name=="pending-device-lost"||s.name=="pending-host-error";
        std::thread t(worker,s.name!="unowned-bounded");
        bool retained=true;
        if(pending) {
            std::unique_lock lock(s.mutex);
            const bool woke=s.changed.wait_for(lock,std::chrono::seconds(5),[]{return s.parked||s.returned;});
            retained=woke&&s.parked&&!s.returned&&s.pending&&s.stackLive&&s.stageLive&&s.memoryLive&&
                     s.pools.size()==1&&s.fences.size()==1&&s.submits==1;
            if(s.name=="cancel-pending")s.cancel=true;
            s.allow=true;s.changed.notify_all();
        }
        t.join();
        std::cout<<"case="<<s.name<<" submits="<<s.submits<<" waits="<<s.waits<<" pending="<<s.pending
                 <<" retained_while_pending="<<retained<<" released_pending="<<s.releasedPending
                 <<" pools="<<s.pools.size()<<" fences="<<s.fences.size()<<" threw="<<s.threw
                 <<" observed_device_lost="<<s.deviceLostObserved<<" error="<<s.error<<'\n';
        if(s.name=="unowned-bounded") {
            // Deliberately outside the owned async policy. This asserts only
            // unchanged bounded behavior, NOT safe cleanup or a fixed sync path.
            require(s.threw&&s.waits==1&&s.submits==1&&s.waitBudgets[0]==30000000000ull,"unowned call acquired unbounded policy");
        } else {
            require(retained,"async owner unwound while accepted submission remained pending");
            require(!s.pending&&!s.releasedPending&&!s.stageLive&&!s.memoryLive&&s.pools.empty()&&s.fences.empty(),"owned cleanup/lifetime failure");
            if(s.name=="complete") {
                require(!s.threw&&s.submits==12&&s.waits==12&&s.stageCreates==1&&s.stageDestroys==1,"normal chunking changed");
                for(VkDeviceSize i=0;i<totalBytes;++i)require(s.target[size_t(i)]==value(i),"uploaded bytes differ");
            } else if(s.name=="cancel-before-submit")require(s.threw&&s.submits==0&&s.waits==0,"cancelled owner submitted work");
            else {
                require(s.threw&&s.submits==1,"failed build reported success or resubmitted");
                const char* original=s.name=="initial-device-lost"?"VkResult=-4":s.name=="pending-host-error"?"VkResult=-1":"VkResult=2";
                require(s.error.find(original)!=std::string::npos,"initial terminal failure changed");
                require(s.waitBudgets[0]==30000000000ull,"initial wait budget changed");
                if(pending)require(s.waits==2&&s.waitBudgets[1]>0&&s.waitBudgets[1]<=250000000ull,"pending poll not bounded");
                require(s.deviceLostObserved==(s.name=="initial-device-lost"||s.name=="pending-device-lost"),"device loss confused with timeout");
            }
        }
        std::cout<<"PASS "<<s.name<<'\n';return 0;
    } catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}
}
