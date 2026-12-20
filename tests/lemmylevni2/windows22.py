"""Hosted Streamline start, D3D11 size classification and D3D menu ownership. CPU doubles only."""
from pathlib import Path
import subprocess
import sys
import tempfile

root = (Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]) / "OptiScaler"
read = lambda path: (root / path).read_text(encoding="utf-8-sig")
sl = read("proxies/Streamline_Proxy.h")
state = read("State.h")
dx11 = read("hooks/D3D11_Hooks.cpp")
menu = read("menu/menu_overlay_dx.cpp")
sizing = read("hooks/DxgiSwapchainSizing.h")


def block(src, begin):
    start = src.index(begin)
    level = 0
    for i in range(src.index("{", start), len(src)):
        level += (src[i] == "{") - (src[i] == "}")
        if not level:
            return src[start:i+1]
    raise ValueError(begin)


def line(src, phrase):
    result, = [l for l in src.splitlines() if phrase in l]
    return result


# Give each iteration a separate proxy instead of resetting the process-wide flags.
def methods(*names):
    return "\n".join(block(sl, "static " + name)[7:] for name in names)


pre = r"""
#include <atomic>
#include <cassert>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <mutex>
#include <semaphore>
#include <thread>
using HMODULE=void*;
using UINT=unsigned;
using LONG=int;
struct RECT {LONG left,top,right,bottom;};
struct Window {RECT area; bool visible = true, valid = true;};
using HWND=Window*;
bool IsWindow(HWND hwnd){return hwnd && hwnd->valid;}
bool IsWindowVisible(HWND hwnd){return IsWindow(hwnd) && hwnd->visible;}
bool GetClientRect(HWND hwnd, RECT* r){if(!IsWindow(hwnd))return false;*r=hwnd->area;return true;}
struct DXGI_SWAP_CHAIN_DESC {struct { UINT Width,Height; } BufferDesc; HWND OutputWindow;};
namespace sl { enum class RenderAPI {eD3D12,eVulkan}; enum class Result {eOk,fail};struct VulkanInfo{}; }
enum GameQuirk {CreateSLOnThe2ndDevice=1};
struct State { unsigned gameQuirks=0;static State& Instance(){static State s;return s;}
""" + line(state, "bool skipParentWrapping =") + "\n};\n" + block(state,"class ScopedSkipParentWrapping") + ";\n"
pre += line(dx11, "bool _skipDx11Create =") + "\n" + block(sizing,"inline bool ResolveWindowSizedSwapchain")
pre += r"""
namespace MenuOverlayBase {
    HWND owner=nullptr;
    HWND Handle(){return owner;}
    bool IsInited(){return owner != nullptr;}
}
namespace FGHooks {
    HWND fg=nullptr;
    bool IsSecondWindow(HWND window){return fg && window && fg!=window && IsWindowVisible(fg);}
}
struct ID3D12Device {};
struct ID3D11Device {};
namespace sl {
using Feature=unsigned;
constexpr Feature kFeatureDLSS_G=1,kFeatureReflex=2,kFeaturePCL=3;
constexpr unsigned kSDKVersion=1;
enum class LogLevel { eVerbose };
namespace PreferenceFlags { constexpr unsigned eUseManualHooking=1,eUseFrameBasedResourceTagging=2; }
struct Preferences {bool showConsole{}; unsigned applicationId{},numFeaturesToLoad{},flags{};
    void (*logMessageCallback)();LogLevel logLevel{};Feature* featuresToLoad{};RenderAPI renderAPI{};};
}
static void slLogCallback(){}
#define LOG_ERROR(...)
#define LOG_INFO(...)
"""
# Base code has no window ownership gate and only bypasses a 2x2 surface.
if "static bool OtherMenuWindow(" in menu:
    pre += block(menu, "static bool OtherMenuWindow(")
else:
    # Original code always hands a new HWND to MenuOverlayBase::Init.
    old = block(menu, "if (MenuOverlayBase::Handle() != hWnd)")
    assert "MenuOverlayBase::Init(hWnd, isUWP)" in old
    pre += "bool OtherMenuWindow(HWND hWnd,bool){" + old[:old.index("{")] + "{return false;} return false;}"
if "static bool IsD3D11Helper(" in dx11:
    pre += block(dx11,"static bool IsD3D11Helper(")
else:
    pre += "\nbool IsD3D11Helper(const DXGI_SWAP_CHAIN_DESC* pSwapChainDesc, DXGI_SWAP_CHAIN_DESC&) {\n"
    pre += line(dx11,"pSwapChainDesc->BufferDesc.Height == 2") + "\n    return true;\nreturn false;}\n"

pre += r"""
struct Proxy {
    bool _slSetD3DDevice=true;
    auto Init(){return [this](sl::Preferences& pref,unsigned){
        return InitStreamline(pref.renderAPI)?sl::Result::eOk:sl::Result::fail;
    };}
    auto SetD3DDevice(){return [this](ID3D11Device*){return SetD3DDeviceAndBind(nullptr);};}
    void HookStreamlineDLSSG(){}
    std::atomic_int loads=0, starts=0, binds=0, refs=0, setups=0;
    bool recursive=false, failInit=false, failBind=false, failLoad=false;
    bool checkPublication=false, delay=false;
    std::binary_semaphore entered{0}, resume{0};
    bool LoadHostedModule(){
        ++loads;
        if(failLoad)return false;
        _dll=this;
        if(checkPublication){assert(Module()==nullptr);assert(!LoadStreamline());}
        return true;
    }
    bool InitStreamline(sl::RenderAPI api){
        auto i=++starts;
        if(recursive && i==1){
            assert(!InitWithD3D12(nullptr));
            assert(!InitWithVulkan());
        }
        if(delay && i==1){entered.release();resume.acquire();}
        return !failInit;
    }
    bool DisableReflex(){++refs;return true;}
    sl::Result SetD3DDeviceAndBind(ID3D12Device*){++binds;return failBind?sl::Result::fail:sl::Result::eOk;}
    bool BindActiveFeatures(){++binds;return true;}
    struct VkCall {
        int calls=0;
        bool operator==(std::nullptr_t) const {return false;}
        sl::Result operator()(const sl::VulkanInfo&){++calls;return sl::Result::eOk;}
    } _slSetVulkanInfo;
"""
fixed = "static bool LoadHostedModule()" in sl
if fixed:
    pre += block(sl, "class HostedStart") + ";\n"
    pre += methods("HMODULE Module()", "bool LoadStreamline()")
else:
    pre += "bool LoadStreamline(){return true;} HMODULE Module(){return _dll;}\n"
pre += sl[sl.index("    inline static HMODULE _dll ="):sl.index("    // Interposer\n",sl.index("    inline static HMODULE _dll ="))].replace("inline static ", "").replace("feature_version _slVersion {};", "")
pre += methods("bool InitWithD3D12(", "bool InitWithVulkan(", "bool SetVulkanInfo(", "bool IsD3D12Inited(")
pre += methods("bool InitWithD3D11(").replace("StreamlineProxy::","")
pre += r"""
};
static void startTests(){
    for(int i=0;i<512;i++){
        Proxy p; p.delay=true;
        const bool vk=i&1;
        auto init=[&](){return vk?p.InitWithVulkan():p.InitWithD3D12(nullptr);};
        std::thread first([&]{assert(init());});
        p.entered.acquire();
        std::binary_semaphore race{0},finished{0};
        std::thread second([&]{race.release(); assert(init()); finished.release();});
        race.acquire();
        if(i<8)finished.try_acquire_for(std::chrono::milliseconds(2));
        p.resume.release();
        first.join();second.join();
        assert(p.starts==1);
        assert(p.loads==1);
        if(vk){
            std::thread t1([&]{assert(p.SetVulkanInfo({}));});
            std::thread t2([&]{assert(p.SetVulkanInfo({}));});
            t1.join();t2.join();
            assert(p._slSetVulkanInfo.calls==1);
            assert(!p.InitWithD3D12(nullptr));
        }else assert(!p.InitWithVulkan());
        assert(p.binds==1 && p.refs==1);
        assert(p.IsD3D12Inited()==!vk);
    }
    {Proxy p; p.checkPublication=true; p.recursive=true;
     assert(p.InitWithD3D12(nullptr));assert(p.starts==1 && p.loads==1 && p.Module()==&p);}
    {Proxy p;p.failLoad=true;assert(!p.InitWithD3D12(nullptr));
     p.failLoad=false;assert(p.InitWithVulkan());assert(p.starts==1 && p.loads==2);}
    {Proxy p;p.failInit=true; assert(!p.InitWithD3D12(nullptr));assert(p.binds==0);
     p.failInit=false;assert(p.InitWithD3D12(nullptr));assert(p.starts==2 && p.binds==1);}
    {Proxy p;p.failBind=true;assert(!p.InitWithD3D12(nullptr));assert(!p.IsD3D12Inited());
     assert(!p.InitWithVulkan());p.failBind=false;
     assert(p.InitWithD3D12(nullptr));assert(p.starts==1 && p.binds==2 && p.refs==1);}
    {Proxy p; p.failBind=true;assert(!p.InitWithD3D11(nullptr));assert(!p.InitWithD3D12(nullptr));
     assert(!p.InitWithVulkan());p.failBind=false;assert(p.InitWithD3D11(nullptr));assert(p.starts==1 && p.binds==2);}
    for(int i=0;i<128;i++){
        Proxy p; p.delay=true;
        auto init=[&](int n){
            if(n==0)return p.InitWithD3D11(nullptr);
            if(n==1)return p.InitWithD3D12(nullptr);
            return p.InitWithVulkan();
        };
        std::thread first([&]{assert(init(i%3));});
        p.entered.acquire();
        std::thread second([&]{assert(!init((i+1)%3));});
        p.resume.release();first.join();second.join();assert(p.starts==1 && p.loads==1);
    }
    {Proxy p; State::Instance().gameQuirks=CreateSLOnThe2ndDevice;
     assert(p.InitWithD3D12(nullptr));assert(p.binds==0 && p.refs==0 && p.starts==1);}
    puts("PASS 512 overlapping starts, 128 cross-API pairs, reentry, publication, retries and 2nd-device quirk");
}
static void sizes(){
    Window game{{0,0,2560,1440},false},tiny{{0,0,16,16}},bad{{0,0,1920,1080},true,false};
    DXGI_SWAP_CHAIN_DESC resolved{};
    assert(!IsD3D11Helper(nullptr,resolved));
    for(HWND window:{&game,&tiny,&bad,static_cast<HWND>(nullptr)})
    for(UINT w:{0u,1u,2u,32u,99u,100u,2560u})
    for(UINT h:{0u,1u,2u,32u,99u,100u,1440u}){
        DXGI_SWAP_CHAIN_DESC source{{w,h},window};
        bool full=(w>=100 && h>=100) || (!w && !h && window==&game);
        assert(IsD3D11Helper(&source,resolved)==!full);
        if(!w && !h && full)assert(resolved.BufferDesc.Width==2560 && resolved.BufferDesc.Height==1440);
        assert(source.BufferDesc.Width==w && source.BufferDesc.Height==h);
    }
    {
        ScopedSkipParentWrapping a;
        { ScopedSkipParentWrapping b; }
        assert(State::Instance().skipParentWrapping);
        _skipDx11Create=true;
        std::thread other([]{assert(!State::Instance().skipParentWrapping && !_skipDx11Create);});other.join();
        _skipDx11Create=false;
    }
    assert(!State::Instance().skipParentWrapping);
    puts("PASS 196 descriptor cases, nesting and per-thread device creation");
}
static void windows(){
    Window a{{0,0,2560,1440}},b{{0,0,800,600}};
    std::atomic_uint decisions{0};
    for(int i=0;i<1000000;i++){
        MenuOverlayBase::owner=(i&1)?&a:&b;
        FGHooks::fg=(i&2)?&a:nullptr;
        bool ownerIsA=FGHooks::fg || MenuOverlayBase::owner==&a;
        bool blockedA=OtherMenuWindow(&a,false),blockedB=OtherMenuWindow(&b,false);
        assert(blockedB==ownerIsA && blockedA!=ownerIsA);
        decisions.fetch_add(blockedA+2*blockedB,std::memory_order_relaxed);
    }
    assert(decisions==1750000);
    MenuOverlayBase::owner=&a;
    FGHooks::fg=&b;
    assert(!OtherMenuWindow(&b,false));assert(OtherMenuWindow(&a,false));
    MenuOverlayBase::owner=&b;
    assert(OtherMenuWindow(&a,false));assert(!OtherMenuWindow(&b,false));
    b.visible=false;assert(!OtherMenuWindow(&a,false));
    b.valid=false;assert(!OtherMenuWindow(&a,false));
    FGHooks::fg=nullptr;
    b.valid=true; b.visible=true; a.valid=false;
    assert(OtherMenuWindow(&a,false));assert(OtherMenuWindow(nullptr,false));
    assert(!OtherMenuWindow(nullptr,true));
    MenuOverlayBase::owner=nullptr; assert(!OtherMenuWindow(&b,false));
    puts("PASS 2M alternating menu presents, FG takeover, hidden/destroyed owner and UWP");
}
using UINT64=uint64_t;using ULONGLONG=uint64_t;using DWORD=unsigned;using HANDLE=void*;using HRESULT=int;
constexpr unsigned WAIT_OBJECT_0=0,WAIT_TIMEOUT=258,WAIT_FAILED=UINT32_MAX;
constexpr int S_OK=0,E_FAIL=-1,DXGI_ERROR_DEVICE_REMOVED=-2,DXGI_ERROR_WAS_STILL_DRAWING=-3;
#define FAILED(x) ((x)<0)
static ULONGLONG now;
ULONGLONG GetTickCount64(){return now;}
struct ID3D12Fence{
    UINT64 completed{},goal{};
    UINT64 GetCompletedValue(){return completed;}
    HRESULT SetEventOnCompletion(UINT64 target,HANDLE){goal=target;return S_OK;}
};
static int wakes;
static bool timeout;
DWORD WaitForSingleObject(HANDLE event,DWORD ms){
    auto fence=static_cast<ID3D12Fence*>(event);
    if(++wakes==1){++now;return WAIT_OBJECT_0;}
    if(timeout){now+=ms;return WAIT_TIMEOUT;}
    fence->completed=fence->goal;
    return WAIT_OBJECT_0;
}
"""
if "Fence22::Wait(g_menuFence" in menu:
    pre += read("hooks/Fence22.h").replace("#pragma once","")
pre += r"""
struct Menu{
    ID3D12Fence fence{};
    ID3D12Fence* g_menuFence=&fence;
    HANDLE g_menuFenceEvent=&fence;
    unsigned g_menuSlot=0,releases=0,resets=0;
    UINT64 g_allocatorFenceValues[1]={2};
    void Release(){++releases;}
    void Draw(){
        auto pSwapChain=this;
"""
pre += menu[menu.index("const UINT64 waitValue = g_allocatorFenceValues"):menu.index("auto result = commandAllocator->Reset();")]
pre += r"""
        ++resets;
    }
};
static void fences(){
    for(auto value:{1ull,2ull,~0ull})for(bool lateOnly:{true,false}){
        Menu m;
        now=wakes=0; timeout=lateOnly; m.fence.completed=value;
        m.Draw();
        bool ok=value==2 || (value==1 && !timeout);
        assert(m.resets==unsigned(ok) && m.releases==unsigned(!ok));
        if(ok)assert(m.fence.completed==2);
        assert(wakes==(value==1?2:0));
    }
    puts("PASS DX12 overlay allocator waits for actual completion, rejects lost device");
}
int main(int argc,char**argv){
    switch(argv[1][0]){case 's':startTests();break;case 'd':sizes();break;case 'w':windows();break;case 'f':fences();break;}
}
"""
with tempfile.TemporaryDirectory() as tmp:
    cpp = Path(tmp) / "windows.cpp"
    exe = Path(tmp) / "windows"
    cpp.write_text(pre,encoding="utf-8")
    subprocess.run(["g++","-std=c++20","-O2","-no-pie","-pthread","-Wall","-Wextra","-Wno-unused-parameter",
                    "-fsanitize=address,undefined","-fno-sanitize-recover=all",str(cpp),"-o",str(exe)],check=True)
    results = [subprocess.run([exe,case],timeout=30).returncode for case in ("start","dx11","window","fence")]
    if any(results):
        raise SystemExit(f"start/dx11/window/fence failures: {results}")
assert menu.index("Screenshot::Dxgi(") < menu.index("OtherMenuWindow(hWnd, isUWP)") < menu.index("// try to obtain directx objects")
assert menu.index("Fence22::Wait(g_menuFence") < menu.index("commandAllocator->Reset()")
assert dx11.index("IsD3D11Helper(pSwapChainDesc,") < dx11.index("// For vsync override")
assert "&& *ppDevice != nullptr" not in dx11.replace("ppDevice != nullptr && *ppDevice != nullptr","")
