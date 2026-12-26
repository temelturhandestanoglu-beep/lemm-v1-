// CPU only. Test the actual collector independently from the DX12 device and logger.
#include "../OptiScaler/dlssnr/amd/Trace220.h"
#include <cassert>
#include <cstdio>
#include <cstring>
int main()
{
    using namespace DlssNr::Trace220;
    static_assert(Mode(nullptr)==0 && Mode("0")==0 && Mode("2x")==0 && Mode("1")==1 && Mode("2")==2);
    Window w;
    for (int run = 0; run < 4096; ++run)
    {
        for (unsigned i=0;i<64;i++)
        {
            const auto code=Flags(true, i==0, i==1, i==2, i==3, i==4, i==5, i==6);
            auto result = i==0 ? Result::NoRecord : i==4 ? Result::Consumer : i==9 ? Result::Unconfirmed : Result::Current;
            assert(w.Add(code,result,i<2 ? 299 : 300)==(i==63));
        }
        assert(w.lowRoom==2 && w.current==61 && w.missing==2 && w.unconfirmed==1);
        assert(w.low==299 && w.high==300 && w.us==19198 && w.count==64);
        assert(std::strlen(w.line)==192 && w.line[2]=='R' && w.line[14]=='C' && w.line[29]=='U');
        assert(std::strncmp(w.line,"03R05N09N",9)==0);
        w.Clear();
        assert(!w.count && !w.line[0]);
    }
    std::puts("PASS trace220: 262144 observations, 4096 boundaries, isolated missing calls and fallback");
}
