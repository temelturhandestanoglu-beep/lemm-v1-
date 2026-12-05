// The host sees FFX entry points of the carrier only, and none of the loader functions through a kernel module.
#include "common.h"
#include "dlssnr/daniel010/HostScopePolicy.h"
using namespace Daniel010::Scope;
int main()
{
    CHECK(ResolveName(false, false, "ffxDispatch") == Resolve::Deny);
    CHECK(ResolveName(false, true, "ffxDispatch") == Resolve::Forward);
    CHECK(ResolveName(false, true, "ffxCreateContext") == Resolve::Forward);
    CHECK(ResolveName(true, false, "GetProcAddress") == Resolve::Deny);
    CHECK(ResolveName(true, false, "LoadLibraryExW") == Resolve::Deny);
    CHECK(ResolveName(true, false, "GetModuleHandleW") == Resolve::Deny);
    CHECK(ResolveName(true, false, "CreateFileW") == Resolve::Forward);
    CHECK(ResolveName(false, false, "GetProcAddress") == Resolve::Forward);
    CHECK(ResolveName(false, false, "NVSDK_NGX_D3D12_Init") == Resolve::Forward);
    PASS("daniel010_scope_policy");
}
