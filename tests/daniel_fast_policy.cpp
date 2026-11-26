#include <cassert>
#include <cmath>
#include <limits>
#include <dlssnr/backend/NrFrameReceipt.h>
#include <framegen/nvngx/DanielSharedSettings.h>
#include <dlssnr/backend/DanielFastPolicy.h>
using namespace DlssNr::Backend;
int main()
{
    using namespace DanielFast;
    const auto nan=std::numeric_limits<float>::quiet_NaN(), inf=std::numeric_limits<float>::infinity();
    for (auto [input, expected] : {std::pair{nan,1.f},{inf,1.f},{-4.f,1.f},{1.f,1.f},{1.5f,1.385f},
                                  {2.f,1.77f},{2.5f,2.065f},{4.f,2.94f},{7.25f,4.825f},{20.f,5.26f}})
        assert(std::abs(Gain(input)-expected)<.00001f);
    for(auto value : {nan,inf,-inf}) {
        const auto s=DanielRuntime::Shared::Normalize({3,"FAST",value,value,"invalid",true,value});
        assert(s.strength==1.f && s.NetworkPasses()==3 && s.model=="Auto" && s.structure==1 && s.tone==0);
    }
    NrFrameReceipt r{};
    r.cookie=1;r.contextGeneration=2;r.listIdentity=3;r.queueIdentity=4;
    r.ReturnedDispatch(0);r.sourceSubstituted=true;r.copyRecorded=true;
    assert(Eligible(r,true,2));
    assert(!Eligible(r,false,2) && !Eligible(r,true,1) && !Eligible(r,true,nan));
    r.mustDiscard=true;assert(!Eligible(r,true,2));r.mustDiscard=false;
    r.sourceSubstituted=false;assert(!Eligible(r,true,2));r.sourceSubstituted=true;
    r.cookie=0;assert(!Eligible(r,true,2));
}
