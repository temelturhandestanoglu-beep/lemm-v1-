// Portable ownership regression. The D3D12 drain itself is tested on Windows.
#include <array>
#include <cassert>
#include <utility>

struct Work {
    bool armed=true;
    unsigned drains=0;
    void DrainIfArmed() noexcept {
        if(armed) { ++drains; armed=false; }
    }
};
struct Queue {
    Work& work;
    unsigned releases=0;
    void Release() noexcept { assert(!work.armed); ++releases; }
};
struct Session {
    Work& work;
    unsigned& deletes;
    ~Session() { assert(!work.armed); ++deletes; }
};
struct LmxxfBackend {
    void* session{};
    std::array<Queue*,2> idleQueues{};
    unsigned idleQueueCount{};
    struct { void* retainedSession{}; std::array<Queue*,2> retainedQueues{}; } node;
};
#include "fixture_cleanup.h"

enum class Owner { Live, Quarantined, Released };
static void Check(Owner owner,bool exceptional) {
    Work work;
    Queue q1{work},q2{work};
    unsigned deletes=0;
    LmxxfBackend host;
    try {
        FixtureCleanup cleanup{work,host};
        host.session=new Session{work,deletes};
        host.idleQueues={&q1,&q2};
        host.idleQueueCount=2;
        if(owner==Owner::Quarantined) {
            host.node.retainedSession=std::exchange(host.session,nullptr);
            host.node.retainedQueues=std::exchange(host.idleQueues,{});
            host.idleQueueCount=0;
        } else if(owner==Owner::Released) {
            work.DrainIfArmed();
            delete static_cast<Session*>(std::exchange(host.session,nullptr));
            for(auto& queue:host.idleQueues) std::exchange(queue,nullptr)->Release();
            host.idleQueueCount=0;
        }
        if(exceptional) throw 1;
    } catch(int) { assert(exceptional); }
    assert(!host.session && !host.node.retainedSession && !host.idleQueueCount);
    for(auto* queue:host.idleQueues) assert(!queue);
    for(auto* queue:host.node.retainedQueues) assert(!queue);
    assert(work.drains==1 && q1.releases==1 && q2.releases==1 && deletes==1);
}
int main() {
    for(auto owner:{Owner::Live,Owner::Quarantined,Owner::Released})
        for(bool exceptional:{true,false}) Check(owner,exceptional);
}
