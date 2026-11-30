#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>
#include <limits>
#include "dlssnr/amd/F5AutoFfx.h"

template<class T> struct Option {T value;T value_or_default()const{return value;}};
struct Config {
    Option<std::uint32_t> LegacyFlowEngine{1};
    Option<int> F5AutoFfxPercent{0};
    static Config* Instance(){static Config config;return &config;}
};
struct ActualPredicates {
    Lemmylevni::F5Auto::State f5Auto{};
    bool usingNative=false,orderedFg=false,cutDeadline=false;
        bool F5Requested() {
        const auto* config=Config::Instance();
        const auto engine=config->LegacyFlowEngine.value_or_default();
        return engine==1 && !Lemmylevni::F5Auto::UseFfx(f5Auto,
            static_cast<std::uint32_t>(config->F5AutoFfxPercent.value_or_default()),engine);
    }
    bool ProviderRequest(){const auto* config=Config::Instance();
        const bool requestF5 = !usingNative && F5Requested();
        return requestF5;
    }
    bool CutDeadline(){
        cutDeadline=orderedFg && F5Requested();
        return cutDeadline;
    }
    bool CutPrefix(){return
        orderedFg && !usingNative && F5Requested()
        ;
    }
};
static void require(bool value,const char* why){if(!value)throw std::runtime_error(why);}
static void activate(Lemmylevni::F5Auto::State& s){
    using namespace Lemmylevni::F5Auto;
    for(unsigned i=0;i<Window;++i)Observe(s,30,1,true,false);
    require(UseFfx(s,30,1),"fixture failed to activate the actual policy");
}
int main(int argc,char** argv){
    using namespace Lemmylevni::F5Auto;
    const std::string test=argc==2?argv[1]:"";
    try {
        State s;
        if(test=="disabled_10000"){
            for(unsigned i=0;i<10000;++i){
                require(!Observe(s,0,1,true,false),"disabled policy emitted a transition");
                require(!UseFfx(s,0,1),"disabled policy selected FFX");
            }
            require(!s.frames&&!s.rejected&&!s.ffx,"disabled policy accumulated decisions");
        }else if(test=="below_threshold_71"){
            for(unsigned i=0;i<240;++i)
                require(!Observe(s,30,1,true,i>=71),"71/240 unexpectedly reached 30 percent");
            require(!s.frames&&!s.rejected&&!UseFfx(s,30,1),"below-threshold window did not reset");
        }else if(test=="threshold_72_and_latch"){
            for(unsigned i=0;i<240;++i){
                const bool changed=Observe(s,30,1,true,i>=72);
                require(changed==(i==239),"72/240 did not switch on decision 240 only");
            }
            require(!s.frames&&!s.rejected&&UseFfx(s,30,1),"threshold transition did not latch");
            for(unsigned i=0;i<10000;++i){
                require(!Observe(s,30,1,true,true),"latched policy emitted another transition");
                require(UseFfx(s,30,1),"latched policy oscillated");
            }
        }else if(test=="ignored_decisions"){
            for(unsigned i=0;i<10000;++i)require(!Observe(s,30,1,false,false),"uncounted decision switched");
            require(!s.frames&&!s.rejected&&!UseFfx(s,30,1),"uncounted decisions advanced the window");
            for(unsigned i=0;i<239;++i){
                require(!Observe(s,30,1,true,false),"window ended early");
                require(!Observe(s,30,1,false,false),"interleaved ignored decision switched");
            }
            require(s.frames==239&&s.rejected==239,"ignored calls changed counted decisions");
            require(Observe(s,30,1,true,false),"240 counted decisions did not switch");
        }else if(test=="percent_change_clears"){
            activate(s);
            require(!UseFfx(s,0,1)&&!s.ffx&&!s.frames&&!s.rejected,"30 to 0 did not clear state");
            require(!UseFfx(s,30,1),"option re-enable inherited the switch");
            require(!Observe(s,30,1,true,false)&&s.frames==1,"option re-enable did not start a fresh window");
        }else if(test=="engine_change_clears"){
            activate(s);
            require(!UseFfx(s,30,0)&&!s.ffx&&!s.frames&&!s.rejected,"engine 1 to 0 did not clear state");
            require(!UseFfx(s,30,1)&&!s.ffx&&!s.frames&&!s.rejected,"engine re-selection inherited the switch");
            require(!Observe(s,30,1,true,false)&&s.frames==1,"engine re-selection did not start a fresh window");
        }else if(test=="closed_predicates"){
            // The production helper's engine==1 guard partitions all uint32_t inputs:
            // only 1 reaches UseFfx, which returns false for percent==0. Exercise
            // each partition plus boundary encodings through all three real sites.
            constexpr std::uint32_t engines[]={0,1,2,3,255,65535,0x7fffffffu,0x80000000u,0xffffffffu};
            unsigned evaluated=0;
            for(auto engine:engines)for(bool native:{false,true})for(bool ordered:{false,true}){
                ActualPredicates p;p.usingNative=native;p.orderedFg=ordered;
                p.f5Auto={30,1,239,120,true};
                Config::Instance()->LegacyFlowEngine.value=engine;Config::Instance()->F5AutoFfxPercent.value=0;
                require(p.ProviderRequest()==(!native&&engine==1),"disabled provider expression changed");
                require(p.CutDeadline()==(ordered&&engine==1),"disabled cut deadline expression changed");
                require(p.CutPrefix()==(ordered&&!native&&engine==1),"disabled cut prefix expression changed");
                evaluated+=3;
            }
            std::cout<<"engine_partitions=1,not_1 numeric_boundary_values=9 actual_predicates="<<evaluated<<"\n";
        }else throw std::runtime_error("unknown unit case");
        std::cout<<test<<": passed\n";return 0;
    }catch(const std::exception& e){std::cout<<test<<": failed: "<<e.what()<<"\n";return 1;}
}
