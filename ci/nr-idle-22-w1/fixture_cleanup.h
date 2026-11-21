#include <utility>

// Construct before acquiring any raw ownership. A later worker future joins
// before this guard runs. Work and host both outlive this object.
struct FixtureCleanup {
    Work& work;
    LmxxfBackend& host;
    ~FixtureCleanup() noexcept {
        work.DrainIfArmed();
        for(auto& queue:host.idleQueues)
            if(auto* owned=std::exchange(queue,nullptr)) owned->Release();
        for(auto& queue:host.node.retainedQueues)
            if(auto* owned=std::exchange(queue,nullptr)) owned->Release();
        host.idleQueueCount=0;
        delete static_cast<Session*>(std::exchange(host.session,nullptr));
        delete static_cast<Session*>(std::exchange(host.node.retainedSession,nullptr));
    }
};
