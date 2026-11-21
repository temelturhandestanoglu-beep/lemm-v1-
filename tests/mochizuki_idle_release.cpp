#include "OptiScaler/dlssnr/backend/MochizukiIdle.h"
#include "OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrControls.h"
#include <array>
#include <cassert>
#include <memory>
using namespace DlssNr::Idle;
int main()
{
    Policy p;
    p.Set(false,true,100);
    p.Set(false,true,9000);
    assert(!p.Due(10099) && p.Due(10100));
    p.Set(true,true,10100);
    p.Set(false,true,10200);
    assert(!p.Due(20199) && p.Due(20200));
    p.Set(false,false,20200);
    assert(!p.Due(30200));
    p.Set(false,true,40000);
    assert(!p.Due(49999));
    assert(!Supported(0,true) && !Supported(MOCHIZUKI_NR_FEATURE_IDLE_RELEASE,false));
    assert(Supported(MOCHIZUKI_NR_FEATURE_IDLE_RELEASE,true));

    unsigned destroys=0;
    struct Session { unsigned& destroys; ~Session(){++destroys;} };
    auto* session=new Session{destroys};
    std::array<bool,2> completed{true,false};
    auto proof=[&](bool builder,bool safe,bool vk,bool healthy) {
        return ProveAndRelease(builder,safe,completed,[&](bool done){return done;},
            [&]{return vk;},[&]{return healthy;},[&]{delete session;session=nullptr;});
    };
    assert(proof(false,true,true,true)==Reason::Builder && destroys==0);
    assert(proof(true,false,true,true)==Reason::Untracked && destroys==0);
    assert(proof(true,true,true,true)==Reason::Queue && destroys==0);
    completed[1]=true;
    assert(proof(true,true,false,true)==Reason::Vulkan && destroys==0);
    assert(proof(true,true,true,false)==Reason::Device && destroys==0);
    assert(proof(true,true,true,true)==Reason::None && destroys==1);
    assert(!FenceComplete(UINT64_MAX,1) && !FenceComplete(0,1) && FenceComplete(1,1));
}
