#include "scope_policy.h"
#include <cstdio>
using namespace LemmyHostScope;
int main() {
    struct Case { const char* label; bool kernel,owned; const char* name; Resolve want; };
    const Case cases[] {
        {"owned FFX visible",false,true,"ffxDispatch",Resolve::Forward},
        {"foreign FFX hidden",false,false,"ffxDispatch",Resolve::Deny},
        {"foreign legacy FSR hidden",false,false,"ffxFsr3UpscalerContextDispatch",Resolve::Deny},
        {"global loader detour target hidden",true,false,"LoadLibraryExW",Resolve::Deny},
        {"global GPA detour target hidden",true,false,"GetProcAddress",Resolve::Deny},
        {"global module redirect target hidden",true,false,"GetModuleHandleW",Resolve::Deny},
        {"graphics discovery preserved",false,false,"D3D12CreateDevice",Resolve::Forward},
        {"graphics factory preserved",false,false,"CreateDXGIFactory2",Resolve::Forward},
        {"direct host NGX preserved",false,false,"NVSDK_NGX_D3D12_CreateFeature",Resolve::Forward},
        {"model API unaffected",false,false,"NVSDK_NGX_D3D12_GetFeatureRequirements",Resolve::Forward},
        {"file access unaffected",true,false,"CreateFileW",Resolve::Forward},
        {"signature verification unaffected",false,false,"WinVerifyTrust",Resolve::Forward},
        {"cryptography unaffected",false,false,"CryptQueryObject",Resolve::Forward},
        {"nonkernel same-name export unaffected",false,false,"LoadLibraryExW",Resolve::Forward}
    };
    for(const auto& c:cases)if(ResolveName(c.kernel,c.owned,c.name)!=c.want) {
        std::fprintf(stderr,"FAIL %s\n",c.label);return 1;
    }
    std::puts("PASS scoped export policy: owned FFX only, loader targets hidden, normal APIs preserved");
}
