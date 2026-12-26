#include "direct.hpp"
#include <cmath>
#include <bit>
#include <iostream>
#include <limits>
#include <stdexcept>
int main(){
    long cases=0,taken=0;
    for(bool request:{false,true})for(bool enabled:{false,true})
    for(auto mode:{0u,1u,2u})for(auto method:{0u,1u,2u,3u,4u})
    for(auto count:{1u,2u,3u,8u})for(auto preset:{1u,2u})
    for(auto version:{0u,1u,2u,3u,4u})for(bool reuse:{true,false})
    for(auto strength:{1.f,std::nextafter(1.f,2.f),std::nextafter(1.f,0.f),
             1.01f,1.5f,1.99f,2.f,2.01f,3.f,0.f,-1.f,
             std::numeric_limits<float>::infinity(),std::numeric_limits<float>::quiet_NaN()}){
        study::Settings s{};
        s.passes=4;s.passes_mode=mode;s.fast_method=method;s.nr_enabled=enabled;
        s.fast_interleaved_passes=count;s.fast_interleaved_preset=preset;s.fast_sade=version;
        s.fast_strength=strength;s.style=2;s.frame_reuse=reuse;s.frame_reuse_mode=2;
        const auto p=study::direct(s,request);
        const bool yes=enabled&&request&&mode==1&&method==0&&count==2&&preset==2&&version==3&&strength==1.f;
        if(p.passes!=(yes?1u:4u)||p.passes_mode!=(yes?0u:mode)||p.fast_sade!=(yes?0u:version)
        ||p.frame_reuse!=(!yes&&reuse)||s.passes!=4||s.frame_reuse!=reuse||s.fast_sade!=version
        ||p.fast_method!=method||p.nr_enabled!=enabled||p.style!=2||p.frame_reuse_mode!=2
        ||p.fast_interleaved_passes!=count||p.fast_interleaved_preset!=preset
        ||std::bit_cast<unsigned>(p.fast_strength)!=std::bit_cast<unsigned>(strength))
            throw std::runtime_error("wrong control");
        ++cases;taken+=yes;
    }
    if(taken!=2)throw std::runtime_error("wrong gate");
    std::cout<<cases<<" controls, "<<taken<<" direct (reuse requested on/off)\n";
}
