#include "mochi110_allocation_ledger.hpp"
#include "nrvk_under_test.hpp"
#include <chrono>
#include <memory>
#include <thread>
using namespace alloc_test;

static nrvk::Context context() {
    nrvk::Context c;c.device=device();c.queue=queue();c.family=0;
    c.mem.memoryTypeCount=1;c.mem.memoryTypes[0]={VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT,0};return c;
}
static void attempt(size_t fail_api,bool sampled,bool settle,bool heap,bool overflow=false) {
    s.reset();auto c=context();std::unique_ptr<nrvk::ImageHeap> shared;
    if(heap){shared=std::make_unique<nrvk::ImageHeap>();shared->device=device();
        shared->memory=make<VkDeviceMemory>(Kind::Memory,0,16384);shared->type=0;shared->region_cap=overflow?256:8192;
        shared->cursor[0]=128;shared->need[0]=128;c.heap=shared.get();}
    s.fail_api=fail_api;bool caught=false;
    try {auto image=c.image(31,17,VK_FORMAT_R16G16B16A16_SFLOAT,sampled,settle);c.destroy(image);}
    catch(const std::exception&){caught=true;}
    require(caught==(fail_api!=0),"allocation failure did not preserve success/failure outcome");
    if(fail_api){require(s.injected,"allocation fault was not reached");require(c.image_bytes==0,"failed image changed byte accounting");
        if(shared)require(shared->cursor[0]==128&&shared->need[0]==128,"failed image consumed shared heap region");}
    else require(c.image_bytes==4096,"successful image accounting changed");
    if(shared){require(get(id(shared->memory),Kind::Memory)!=nullptr,"image stole its shared heap allocation");shared.reset();}
    empty();
}
static void image_faults(bool heap,bool settle,bool overflow=false) {
    attempt(0,true,settle,heap,overflow);const auto calls=s.api_calls;
    for(size_t fault=1;fault<=calls;++fault)attempt(fault,true,settle,heap,overflow);
    // Same process can retry the exact operation after all failure sites.
    attempt(0,true,settle,heap,overflow);
    std::cout<<"failure_sites="<<calls<<'\n';
}
static void pending(bool explicit_owner,bool lost) {
    s.reset();s.unknown_wait=true;s.lost=lost;std::atomic<bool> cancel{false};
    std::string error;bool deviceLost=false;
    std::thread worker([&]{
        auto c=context();auto lease=nr::OwnedBuildLease104::TryAcquire();
        std::unique_ptr<nr::OwnedBuildScope104> scope;
        if(explicit_owner)scope=std::make_unique<nr::OwnedBuildScope104>(lease,&cancel,&deviceLost);
        try {auto image=c.image(31,17,VK_FORMAT_R16G16B16A16_SFLOAT,true);c.destroy(image);}
        catch(const std::exception& e){error=e.what();}
        {std::lock_guard lock(s.mutex);s.ended=true;}s.changed.notify_all();
    });
    bool retained=false;
    {std::unique_lock lock(s.mutex);s.changed.wait_for(lock,std::chrono::seconds(3),[]{return s.parked||s.ended;});
        retained=s.parked&&!s.ended&&s.pending&&s.live()>=7&&s.violations==0;cancel=true;s.allow=true;s.changed.notify_all();}
    worker.join();
    require(retained,"accepted transition did not retain its constructor and image until its real fence settled");
    require(error.find("VkResult=2")!=std::string::npos,"settlement erased the original timeout error");
    require(s.submits==1,"pending transition resubmitted work");
    if(explicit_owner)require(deviceLost==lost,"owned device-loss classification changed");
    empty();
}
int main(int argc,char** argv){try{
    require(argc==2,"case required");const std::string name=argv[1];
    if(name=="image-faults")image_faults(false,false);
    else if(name=="shared-heap-faults")image_faults(true,false);
    else if(name=="shared-overflow-faults")image_faults(true,false,true);
    else if(name=="transition-faults")image_faults(false,true);
    else if(name=="no-memory-type"){
        s.reset();s.no_type=true;auto c=context();bool caught=false;
        try{(void)c.image(31,17,VK_FORMAT_R16G16B16A16_SFLOAT,true,false);}catch(const std::runtime_error&){caught=true;}
        require(caught,"missing memory type accepted");require(c.image_bytes==0,"missing type changed byte accounting");empty();
    } else if(name=="deferred-bad-alloc"){
        s.reset();s.arm_cpp_after_sampler=true;auto c=context();c.defer_transitions=true;bool caught=false;
        try{(void)c.image(31,17,VK_FORMAT_R16G16B16A16_SFLOAT,true);}catch(const std::bad_alloc&){caught=true;}
        cpp_at=-1;require(caught&&cpp_failed,"real deferred barrier growth did not throw");
        require(c.pending.empty()&&c.image_bytes==0,"failed deferred image changed barriers/accounting");empty();
    } else if(name=="owned-timeout")pending(true,false);
    else if(name=="owned-device-lost")pending(true,true);
    else if(name=="native-timeout")pending(false,false);
    else if(name=="native-device-lost")pending(false,true);
    else throw std::runtime_error("unknown case");
    std::cout<<"PASS "<<name<<'\n';return 0;
}catch(const std::exception& e){cpp_at=-1;std::cerr<<"FAIL "<<(argc>1?argv[1]:"case")<<": "<<e.what()<<" live="<<s.live()<<" invalid="<<s.violations<<'\n';return 1;}}
