#include "dlssnr/backend/NrLiveSwitch.h"
#include <iostream>
#include <stdexcept>
using namespace DlssNr::Backend;
void Need(bool ok,const char* why){if(!ok)throw std::runtime_error(why);}
int main(){try{
    for(auto start:{Kind::Off,Kind::Mochizuki,Kind::Daniel})
    for(auto target:{Kind::Off,Kind::Mochizuki,Kind::Daniel}){
        Live::Owner owner; Live::Request first{start,1},next{target,2};
        owner.Follow({11,1});
        owner.Advance(first,true,[](Kind){return true;});
        Need(owner.Active()==start,"initial actual owner differs");
        const auto epoch=owner.Epoch();
        owner.Advance(next,true,[](Kind){return false;});
        Need(owner.Active()==(target==Kind::Off?target:start),"failed target destroyed the old engine");
        owner.Advance(next,false,[](Kind){return true;});
        if(start!=target && target!=Kind::Off) Need(owner.Active()==start&&owner.Draining(),"unproven old submission allowed commit");
        owner.Advance(next,false,[](Kind){return Live::Preparation::Deferred;});
        if(start!=target && target!=Kind::Off)Need(owner.Draining(),"temporary probe deferral rearmed old work and prevented its drain");
        owner.Advance(next,true,[](Kind){return true;});
        Need(owner.Active()==target,"prepared transition not accepted");
        Need((start==target)||owner.Epoch()>epoch,"old callback epoch survived a switch");
        const auto accepted=owner.Accepted();
        Need(!owner.Cancel({11,0})&&owner.Accepted()==accepted,"stale close retired a new source");
        Need(owner.Cancel({11,1})&&owner.Active()==Kind::Off,"confirmed source closure kept demand");
    }
    Live::Owner a,b; a.Follow({1,1});b.Follow({2,1});
    a.Advance({Kind::Mochizuki,1},true,[](Kind){return true;});
    b.Advance({Kind::Daniel,2},true,[](Kind){return false;});
    Need(a.Active()==Kind::Mochizuki&&b.Active()==Kind::Off,"candidate changed another owner");
    a.Advance({Kind::Daniel,2},true,[&](Kind){a.RequestChanged({Kind::Off,3});return true;});
    Need(a.Active()==Kind::Mochizuki,"stale completion won a rapid newer request");
    a.Advance({Kind::Daniel,4},false,[](Kind){return true;});
    Need(a.Draining(),"pending target did not stop new old-engine work");
    a.Advance({Kind::Mochizuki,5},true,[](Kind){return false;});
    Need(!a.Draining()&&a.Active()==Kind::Mochizuki,"cancelled target did not restore existing owner admission");
    a.Advance({Kind::Daniel,6},false,[](Kind){return Live::Preparation::Ready;});
    a.Advance({Kind::Daniel,6},true,[](Kind){return Live::Preparation::Failed;});
    Need(!a.Draining()&&a.Active()==Kind::Mochizuki,"hard target failure left the working engine suppressed");
    std::cout<<"PASS ordered transitions, failed preparation, fence drain, stale request/source, independent owners\n";
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}}
