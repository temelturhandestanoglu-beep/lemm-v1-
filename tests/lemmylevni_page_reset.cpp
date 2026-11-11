#include <cassert>
#include <iostream>
#if __has_include("../OptiScaler/dlssnr/backend/LemmylevniPageSettings.h")
#include "../OptiScaler/dlssnr/backend/LemmylevniPageSettings.h"
using namespace DlssNr::LemmylevniControls;
int main()
{
    Options value; value.model=3; value.fast.passes=8; value.warmup=0;
    bool original=true, int4=true; int hostResets=0;
    auto hostReset=[&] { ++hostResets; original=false; int4=false; };
    assert(!ResetPage(value, [](const Options&) {return false;}, hostReset));
    assert(value.model==3 && value.fast.passes==8 && value.warmup==0);
    assert(original && int4 && hostResets==0); // Failed persistence cannot change the host flags or local preview.
    bool persisted=false;
    auto persist=[&](const Options& saved) {
        assert(saved.model==1 && saved.fast.on && saved.fast.passes==2 && saved.fast.match);
        assert(saved.fast.halo_guard==1 && saved.fast.glow_guard==1 && saved.warmup==0);
        persisted=true; return true;
    };
    auto reset=[&] { assert(persisted); hostReset(); };
    assert(ResetPage(value,persist,reset));
    assert(value.model==1 && value.fast.on && value.warmup==0);
    assert(!original && !int4 && hostResets==1);
    std::cout << "Page reset preserves host/preview on write failure and restores both adapters on success\n";
}
#else
int main() { assert(false && "Unified Lemmylevni page reset is missing"); }
#endif
