"""Exercise the real admission and version decisions, then audit every FFX call site."""
from pathlib import Path
import re, subprocess, tempfile

root = Path(__file__).resolve().parents[2]
op = root / "OptiScaler"
for path in ("DxgiFactory_Hooks.cpp", "DxgiFactory_WrappedCalls.cpp"):
    hooks = (op/"hooks"/path).read_text()
    guards = re.findall(r"LemmyAmd22::ScopedDx11Bridge dx11Bridge \{\};\s*"
                        r"fgScResult = FGHooks::CreateSwapChain(ForHwnd)?\(\s*\w+, dx12Queue,", hooks)
    assert guards == ["", "ForHwnd"] and hooks.count("ScopedDx11Bridge") == 2, path
with tempfile.TemporaryDirectory() as d:
    (Path(d)/"Util.h").write_text(r'''
struct OSVERSIONINFOW { unsigned dwMajorVersion, dwMinorVersion, dwBuildNumber; };
namespace Util {
inline bool GetRealWindowsVersion(OSVERSIONINFOW& os) { os = {10,0,22621}; return true; }
}
''')
    test = Path(d)/"amd22.cpp"
    test.write_text(r'''
#include "dlssnr/AmdMfgHost22.h"
#include <cassert>
#include <thread>
#include <cstdint>
int main() {
    using namespace LemmyAmd22;
    assert(!Windows11Version(false,10,0,26100));
    assert(!Windows11Version(true,10,0,21999));
    assert(!Windows11Version(true,6,3,26100));
    assert(!Windows11Version(true,10,1,26100));
    assert(Windows11Version(true,10,0,22000));
    assert(NativeWindows11(false) && !NativeWindows11(true));
    for (int i=0; i<128; ++i) {
        bool amd=i&1, enabled=i&2, waiting=i&4, own=i&8, bound=i&16, active=i&32, paused=i&64;
        auto status=Explain(amd,enabled,waiting,own,bound,active,paused);
        assert((status==FgStatus::Ready) == (enabled && !waiting && own && (!amd || bound) && active && !paused));
        if (!enabled) assert(status==FgStatus::Off);
        else if (waiting) assert(status==FgStatus::MissingInput);
        else if (!own) assert(status==FgStatus::MissingSwapchain);
        else if (amd && !bound) assert(status==FgStatus::Stock);
        else if (!active) assert(status==FgStatus::Idle);
        else if (paused) assert(status==FgStatus::Paused);
    }
    auto admit = [] { return Eligible(true,true,true,0x1002,0x7550); };
    assert(admit());
    {
        ScopedDx11Bridge outer;
        assert(!admit());
        { ScopedDx11Bridge inner; assert(!admit()); }
        assert(!admit());
        std::thread native([&]{ assert(admit()); });
        native.join();
        assert(!admit());
    }
    assert(admit());
    for (unsigned v=0; v<65536; ++v) {
        for (unsigned flags=0; flags<16; ++flags) {
            bool expected = v>=0x7550 && v<=0x759f && flags==15;
            assert(Eligible(flags&1,flags&2,flags&4,flags&8?0x1002:0x10de,v)==expected);
        }
    }
    uint64_t ids[] = {0xf600000000c01006ULL,0xf600000001000002ULL};
    const char* names[] = {"3.1.6", "4.0.2"};
    assert(Select(ids,names,2,true,0)==1);
    assert(Select(ids,names,2,false,0)==0);
    assert(Select(ids,names,2,false,1)==1);
    assert(Select(ids,names,2,false,INT32_MAX)==0);
    assert(Select(ids,names,2,false,-1)==0);
    assert(Select(ids,names,1,true,0)==-1);
    assert(Select(ids,names,0,false,0)==-1);
    assert(Select(nullptr,names,1,true,0)==-1);
    assert(Select(ids,nullptr,1,true,0)==-1);
    names[1] = nullptr;
    assert(Select(ids,names,2,true,0)==-1);
    assert(Select(ids,names,2,false,1)==-1);
    names[1] = "4.0.2";
    ids[1] = 0xf600000001000003ULL;
    assert(Select(ids,names,2,true,1)==-1);
    assert(!ValidCount(0) && !ValidCount(UINT64_MAX) && ValidCount(2));
}
''')
    exe = Path(d)/"amd22"
    subprocess.run(["g++","-I",str(d),"-I",str(op),"-pthread","-Wall","-Wextra","-Werror","-O2","-std=c++20",
                    "-fsanitize=address,undefined","-fno-sanitize-recover=all","-no-pie",str(test),"-o",str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
cpp = (op/"framegen/ffx/FSRFG_Dx12.cpp").read_text()
cpp += (op/"dlssnr/AmdMfg22.inl").read_text()
assert cpp.count("BindAmdMfg22(realFactory, realQueue)") == 2
assert cpp.count("Api22().") == 17
assert cpp.count("FfxApiProxy::D3D12_") == 5
assert "LemmyAmdReady22" in cpp and "LOAD_LIBRARY_SEARCH_SYSTEM32" in cpp
menu = (op/"menu/menu_common.cpp").read_text()
assert "FGOutput::AmdMfg" in menu
assert re.search(r"if \(_amd22 && dispatchResult != FFX_API_RETURN_OK\)\s+params->numGeneratedFrames = 0;", cpp)
assert "fgConfig.onlyPresentGenerated = !_amd22 && state.fgOnlyGenerated;" in cpp
assert 'ImGui::BeginDisabled(state.amdMfgBound22.load());' in menu
assert 'proc(dll, "LemmyAmdMultiplier22")' in cpp
for site in (cpp, menu):
    assert "LemmyAmd22::Eligible(LemmyAmd22::NativeWindows11(state.isRunningOnLinux)" in site
assert "primaryGpu.vendorId, primaryGpu.deviceId" in menu
assert "desc.VendorId, desc.DeviceId" in cpp
assert "ID3D12DXVKInteropDevice" in cpp and "!primaryGpu.d3d12IsVkd3dProton" in menu
assert "FGOutput::AmdMfg" in (op/"dllmain.cpp").read_text()
print("PASS AMD MFG 1,048,576 combinations, Windows 11, 4 DX11 bridges, provider identity and all 17 FFX calls")
