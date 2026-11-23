// Catches a carrier accepting a resize, an incompatible texture, or a zero-sized copy.
#include "copy_policy.h"
#include <cstdio>
using namespace LemmyFfxCopy;
int main() {
    const Shape source{32,24,10,1,1,1}, output{32,24,10,1,1,1};
    struct Case { const char* name; Shape a,b; unsigned rw,rh,ow,oh; Admission want; };
    const Case cases[] {
        {"identity",source,output,32,24,32,24,Admission::Copy},
        {"upscale-refused",source,{64,48,10,1,1,1},32,24,64,48,Admission::Scaling},
        {"downscale-refused",source,{16,12,10,1,1,1},32,24,16,12,Admission::Scaling},
        {"zero-refused",source,output,0,24,0,24,Admission::InvalidShape},
        {"format-refused",source,{32,24,28,1,1,1},32,24,32,24,Admission::DifferentFormat},
        {"multisample-refused",{32,24,10,1,1,2},output,32,24,32,24,Admission::InvalidShape},
        {"mip-chain-refused",{32,24,10,2,1,1},output,32,24,32,24,Admission::InvalidShape},
        {"array-refused",source,{32,24,10,1,2,1},32,24,32,24,Admission::InvalidShape},
        {"active-overrun-refused",source,output,33,24,33,24,Admission::InvalidShape},
        {"padded-source",{40,24,10,1,1,1},output,32,24,32,24,Admission::Copy}
    };
    for (const auto& c:cases) if (Admit(c.a,c.b,c.rw,c.rh,c.ow,c.oh)!=c.want) {
        std::fprintf(stderr,"FAIL %s\n",c.name); return 1;
    }
    std::puts("PASS copy policy: identity only, incompatible geometry refused");
}
