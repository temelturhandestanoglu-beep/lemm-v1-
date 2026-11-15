#include <array>
#include <bit>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <limits>
#include <random>

#if __has_include("dlssnr/amd/NrSourceDetailCore.h")
#include "dlssnr/amd/NrSourceDetailCore.h"
#else
// RED baseline: the previous production route forwards its model image.
float NrSourceDetailStops(const float[9],const float[9],float){return 0;}
bool NrSourceDetailValidSdr(float v){return std::isfinite(v)&&v>=0&&v<=1;}
float NrSourceDetailToLinear(float v){return v<=.04045f?v/12.92f:std::pow((v+.055f)/1.055f,2.4f);}
float NrSourceDetailToSrgb(float v){return v<=.0031308f?v*12.92f:1.055f*std::pow(v,1.f/2.4f)-.055f;}
float NrSourceDetailGain(float,float){return 1;}
float NrSourceDetailLog(float v){return std::log2(std::max(v,1.f/4096));}
#endif

int checks=0;
void require(bool value,const char* what){++checks;if(!value){std::fprintf(stderr,"FAILED: %s\n",what);std::exit(1);}}
bool near(float a,float b,float e=1e-5f){return std::abs(a-b)<=e;}
int main(){
    float s[9]={-2,-2,-2,-2,-1,-2,-2,-2,-2};
    float n[9]={-2,-2,-2,-2,-2,-2,-2,-2,-2};
    require(NrSourceDetailStops(s,n,1)>0.1f,"erased bright source detail must change model composition");
    require(NrSourceDetailStops(s,n,1)<=.350001f,"correction bound in stops");
    n[4]=-3;
    require(NrSourceDetailStops(s,n,1)>0,"inverted detail is corrected toward source");
    require(NrSourceDetailStops(s,n,0)==0,"zero strength exact bypass");
    require(NrSourceDetailStops(s,s,1)==0,"identical source/model exact bypass");
    for(float strength:{-1.f,2.f,std::numeric_limits<float>::infinity(),std::numeric_limits<float>::quiet_NaN()})
        require(NrSourceDetailStops(s,n,strength)==0,"unsupported strength bypass");
    float flatS[9],flatN[9];for(int i=0;i<9;++i){flatS[i]=-3;flatN[i]=-1;}
    require(NrSourceDetailStops(flatS,flatN,1)==0,"flat model tone must be retained");
    for(int i=0;i<9;++i)n[i]=s[i]+.5f;
    require(near(NrSourceDetailStops(s,n,1),0),"uniform exposure/tone gain does not become detail correction");
    float bad[9];for(int i=0;i<9;++i)bad[i]=s[i];bad[2]=std::numeric_limits<float>::quiet_NaN();
    require(NrSourceDetailStops(bad,n,1)==0,"invalid source neighbor rejects current correction");
    require(NrSourceDetailStops(n,bad,1)==0,"invalid model neighbor rejects current correction");
    float previous=-1;
    for(int i=0;i<=4096;++i){float x=i/4096.f;float linear=NrSourceDetailToLinear(x),again=NrSourceDetailToSrgb(linear);
        require(linear>=previous&&NrSourceDetailValidSdr(linear),"SDR ramp monotone and bounded");
        require(near(x,again,3e-6f),"SDR transfer roundtrip");previous=linear;}
    require(!NrSourceDetailValidSdr(-.01f)&&!NrSourceDetailValidSdr(1.01f),"unsupported SDR code rejected");
    require(!NrSourceDetailValidSdr(std::numeric_limits<float>::quiet_NaN()),"NaN bitwise rejection even with fast math");
    require(!NrSourceDetailValidSdr(std::numeric_limits<float>::infinity()),"Inf rejection");
    require(NrSourceDetailGain(.35f,1.f)==1,"white endpoint scalar gamut limit");
    require(near(NrSourceDetailGain(.35f,.5f),std::exp2(.35f)),"gain consumes real computed stops");
    std::mt19937 rng(17711);std::uniform_real_distribution<float> logs(-12,0),strength(0,1);
    for(int k=0;k<20000;++k){for(int i=0;i<9;++i){s[i]=logs(rng);n[i]=logs(rng);}
        const float a=NrSourceDetailStops(s,n,strength(rng));
        require(std::isfinite(a)&&a>=-.350001f&&a<=.350001f,"random finite/bounded correction");
        require(NrSourceDetailStops(s,s,1)==0,"random same model identity");
        const float remembered=NrSourceDetailStops(s,n,.75f);
        (void)NrSourceDetailStops(flatN,flatS,1);
        require(remembered==NrSourceDetailStops(s,n,.75f),"no temporal state survives scene/model/context changes");
    }
    std::printf("PASS %d behavior/property checks; shared production scalar core, CPU only\n",checks);
}
