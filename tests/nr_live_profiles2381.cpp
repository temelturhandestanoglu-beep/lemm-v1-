#include "dlssnr/backend/NrEngineProfiles.h"
#include <iostream>
#include <optional>
#include <stdexcept>
#include <string>
namespace B=DlssNr::Backend;
namespace P=B::Profiles;
struct Config {std::string NrBackend="mochizuki";};
void Need(bool condition,const char* why){if(!condition)throw std::runtime_error(why);}
int main(){try{
    const auto empty=[](const char*)->std::optional<bool>{return {};};
    P::State state;Config config;
    Need(state.Load(B::Kind::Mochizuki,{true,false,true},0,empty).has_value(),"initial profile unavailable");
    Need(P::Queue(config,B::Kind::Off,false,state),"Off cannot be requested without optional model assets");
    Need(config.NrBackend=="off","Off request was not persisted canonically");
    Need(state.Running()==B::Kind::Mochizuki,"request changed the accepted profile before preparation");
    P::State initiallyOff;
    Need(initiallyOff.Load(B::Kind::Off,{false,false,false},1,empty).has_value(),"Off-start cannot initialize live profile state");
    Need(initiallyOff.CanSelect(),"Off-start permanently disables motor selection");
    Need(P::Queue(config,B::Kind::Daniel,true,initiallyOff),"Off-start cannot request a verified Daniel target");
    P::State future;future.Load(B::Kind::Off,{},2,empty);
    Need(!P::Queue(config,B::Kind::Off,true,future),"unknown schema was downgraded");
    std::cout<<"PASS live Off/profile request boundaries\n";
}catch(const std::exception& error){std::cerr<<"FAIL "<<error.what()<<'\n';return 1;}}
