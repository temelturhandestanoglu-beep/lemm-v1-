// Actual Runner methods from the complete header; native command effects are
// modeled explicitly. This is a lifetime test, not a GPU shader-output test.
#define main upload_main104
#include "mochizuki_pending_upload104.cpp"
#undef main
static std::set<VkQueryPool> queryPools;
static unsigned queryReads=0,dispatches=0,fills=0;
extern "C" {
VKAPI_ATTR VkResult VKAPI_CALL vkCreateQueryPool(VkDevice,const VkQueryPoolCreateInfo* info,const VkAllocationCallbacks*,VkQueryPool* out){
    require(info->queryType==VK_QUERY_TYPE_TIMESTAMP,"wrong query type");*out=h<VkQueryPool>(s.next++);queryPools.insert(*out);return VK_SUCCESS;
}
VKAPI_ATTR void VKAPI_CALL vkDestroyQueryPool(VkDevice,VkQueryPool pool,const VkAllocationCallbacks*){
    std::lock_guard lock(s.mutex);if(s.pending)s.releasedPending=true;queryPools.erase(pool);
}
VKAPI_ATTR VkResult VKAPI_CALL vkResetCommandBuffer(VkCommandBuffer,VkCommandBufferResetFlags){require(!s.pending,"pending list reset");return VK_SUCCESS;}
VKAPI_ATTR VkResult VKAPI_CALL vkResetFences(VkDevice,uint32_t,const VkFence*){require(!s.pending,"pending fence reset");return VK_SUCCESS;}
VKAPI_ATTR void VKAPI_CALL vkCmdResetQueryPool(VkCommandBuffer,VkQueryPool,uint32_t,uint32_t){}
VKAPI_ATTR void VKAPI_CALL vkCmdBindPipeline(VkCommandBuffer,VkPipelineBindPoint,VkPipeline){}
VKAPI_ATTR void VKAPI_CALL vkCmdBindDescriptorSets(VkCommandBuffer,VkPipelineBindPoint,VkPipelineLayout,uint32_t,uint32_t,
    const VkDescriptorSet*,uint32_t,const uint32_t*){}
VKAPI_ATTR void VKAPI_CALL vkCmdPushConstants(VkCommandBuffer,VkPipelineLayout,VkShaderStageFlags,uint32_t,uint32_t,const void*){}
VKAPI_ATTR void VKAPI_CALL vkCmdWriteTimestamp(VkCommandBuffer,VkPipelineStageFlagBits,VkQueryPool,uint32_t){}
VKAPI_ATTR void VKAPI_CALL vkCmdDispatch(VkCommandBuffer,uint32_t x,uint32_t y,uint32_t z){require(x==1&&y==1&&z==1,"dispatch shape changed");++dispatches;}
VKAPI_ATTR void VKAPI_CALL vkCmdFillBuffer(VkCommandBuffer,VkBuffer buffer,VkDeviceSize off,VkDeviceSize bytes,uint32_t value){
    require(buffer==stageHandle&&off==0&&bytes==4096&&value==0,"activation clear changed");++fills;
}
VKAPI_ATTR void VKAPI_CALL vkCmdPipelineBarrier(VkCommandBuffer,VkPipelineStageFlags,VkPipelineStageFlags,VkDependencyFlags,
    uint32_t,const VkMemoryBarrier*,uint32_t,const VkBufferMemoryBarrier*,uint32_t,const VkImageMemoryBarrier*){}
VKAPI_ATTR void VKAPI_CALL vkCmdPipelineBarrier2(VkCommandBuffer,const VkDependencyInfo*){}
VKAPI_ATTR VkResult VKAPI_CALL vkGetQueryPoolResults(VkDevice,VkQueryPool pool,uint32_t,uint32_t count,size_t bytes,void* data,
    VkDeviceSize stride,VkQueryResultFlags){
    require(!s.pending&&queryPools.count(pool)&&count==2&&bytes>=16&&stride==8,"query read before completion");
    ++queryReads;auto* values=static_cast<uint64_t*>(data);values[0]=10;values[1]=30;return VK_SUCCESS;
}
}
struct GraphOwner104 {
    StackOwner lifetime;
    nrvk::Context ctx;
    nrvk::Buffer arena;
    nrvk::Runner runner;
    nrvk::Kernel kernel;
    GraphOwner104(){
        ctx.device=dev;ctx.queue=queue;ctx.family=0;ctx.timestamp_period=1.f;
        ctx.mem.memoryTypeCount=1;ctx.mem.memoryTypes[0]={VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT,0};
        arena=ctx.buffer(4096,true);std::memset(arena.mapped,0xa5,4096);
        runner.create(ctx);runner.zero_buffer=arena.handle;runner.zero_bytes=4096;
        kernel.pipeline=h<VkPipeline>(70);kernel.layout=h<VkPipelineLayout>(71);kernel.set=h<VkDescriptorSet>(72);
    }
    ~GraphOwner104(){runner.destroy();ctx.destroy(arena);}
};
void runOwned104(bool graph,bool owned){
    auto run=[&]{GraphOwner104 owner;if(graph)owner.runner.run_graph({},1);else owner.runner.run_once(owner.kernel,1,1,1,nullptr,0,1);};
    if(owned){auto lease=nr::OwnedBuildLease104::TryAcquire();require(bool(lease),"missing owner lease");
        const nr::OwnedBuildScope104 scope(lease,&s.cancel,&s.deviceLostObserved);run();}
    else run();
}
int main(int argc,char** argv){
    try{
        require(argc==2,"case required");const std::string name=argv[1];
        const bool graph=name.rfind("graph-",0)==0;const std::string which=name.substr(graph?6:7);
        const bool owned=which!="unowned",normal=which=="complete";
        s.name=which=="device-lost"?"pending-device-lost":which;s.runnerMode=true;
        std::thread t([&]{bool threw=false;std::string error;try{runOwned104(graph,owned);}catch(const std::exception& e){threw=true;error=e.what();}
            std::lock_guard lock(s.mutex);s.threw=threw;s.error=error;s.returned=true;s.changed.notify_all();});
        bool retained=true;
        if(owned&&!normal){
            std::unique_lock lock(s.mutex);
            const bool woke=s.changed.wait_for(lock,std::chrono::seconds(5),[]{return s.parked||s.returned;});
            retained=woke&&s.parked&&!s.returned&&s.stackLive&&s.stageLive&&s.memoryLive&&
                     s.pending&&s.submits==1&&s.pools.size()==1&&s.fences.size()==1&&queryPools.size()==1;
            s.allow=true;s.changed.notify_all();
        }
        t.join();
        std::cout<<"case="<<name<<" submits="<<s.submits<<" waits="<<s.waits<<" retained="<<retained
                 <<" released_pending="<<s.releasedPending<<" query_reads="<<queryReads<<" error="<<s.error<<'\n';
        require(s.submits==1&&(graph?(fills==1&&dispatches==0):(dispatches==1&&fills==0)),"work dropped/repeated");
        if(!owned){require(s.threw&&s.waits==1,"unowned call acquired unbounded policy");}
        else {
            require(retained&&!s.pending&&!s.releasedPending&&!s.stackLive&&!s.stageLive&&!s.memoryLive&&
                    queryPools.empty()&&s.pools.empty()&&s.fences.empty(),"graph/destination released before fence proof");
            require(s.waitBudgets[0]==30000000000ull,"initial budget changed");
            if(normal){require(!s.threw&&s.waits==1&&queryReads==1,"normal run changed");for(auto v:s.stage)require(v==0,"modeled command did not finish");}
            else {
                require(s.threw&&s.waits==2&&s.waitBudgets[1]<=250000000ull&&queryReads==0,"failure became successful timing result");
                require(s.error.find("VkResult=2")!=std::string::npos,"first timeout lost");
                require(s.deviceLostObserved==(which=="device-lost"),"device state misclassified");
            }
        }
        std::cout<<"PASS "<<name<<'\n';return 0;
    }catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}
}
