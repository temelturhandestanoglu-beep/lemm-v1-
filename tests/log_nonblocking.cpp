#include "../OptiScaler/LogAsyncPolicy.h"
#include <spdlog/sinks/base_sink.h>
#include <cassert>
#include <condition_variable>
#include <future>
#include <mutex>
struct BlockedSink final : spdlog::sinks::base_sink<std::mutex> {
    std::mutex gate;
    std::condition_variable cv;
    bool entered=false, released=false;
    std::vector<std::string> messages;
    void sink_it_(const spdlog::details::log_msg& msg) override {
        std::unique_lock<std::mutex> lock(gate); entered=true;cv.notify_all();
        cv.wait(lock,[&]{return released;});
        messages.emplace_back(msg.payload.data(),msg.payload.size());
    }
    void flush_() override {}
    void release(){std::lock_guard<std::mutex> lock(gate);released=true;cv.notify_all();}
};
int main(){
    using namespace Lemmylevni::Logging;
    assert(ChooseMode({},true)==Mode::DropOldest);
    assert(ChooseMode({},false)==Mode::Sync);
    assert(ChooseMode(false,true)==Mode::Sync);
    assert(ChooseMode(true,true)==Mode::Block);
    auto sink=std::make_shared<BlockedSink>();
    auto pool=std::make_shared<spdlog::details::thread_pool>(8,1);
    auto log=MakeLogger("test",{sink},Mode::DropOldest,pool);
    log->info("block worker");
    {std::unique_lock<std::mutex> lock(sink->gate);
     assert(sink->cv.wait_for(lock,std::chrono::seconds(2),[&]{return sink->entered;}));}
    auto producer=std::async(std::launch::async,[&]{for(int i=0;i<1000;++i)log->info("{}",i);log->flush();});
    const bool finished=producer.wait_for(std::chrono::seconds(2))==std::future_status::ready;
    const auto lost=pool->overrun_counter();
    sink->release(); producer.get();
    assert(finished);assert(lost>0);
    pool.reset(); // drain outside any sink/loader lock, all queued records now observed
    assert(sink->messages.front()=="block worker");
    int previous=-1;for(std::size_t i=1;i<sink->messages.size();++i){int n=std::stoi(sink->messages[i]);assert(n>previous);previous=n;}
    assert(previous==999); // no producer waits for the blocked disk sink
    assert(log->flush_level()==spdlog::level::err);
    auto sync=MakeLogger("sync",{sink},Mode::Sync,{});
    assert(sync->flush_level()==spdlog::level::trace); // explicit old behavior
}
