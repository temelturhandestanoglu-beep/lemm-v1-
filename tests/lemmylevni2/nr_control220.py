"""Execute the NR overlay's DXGI decisions and one-second FG badge clock with CPU test doubles."""
from pathlib import Path
import re
import subprocess
import tempfile

opti = Path(__file__).resolve().parents[2] / "OptiScaler"
state = (opti / "State.h").read_text()
wrap = (opti / "wrapped/wrapped_swapchain.cpp").read_text()
dx = (opti / "menu/menu_overlay_dx.cpp").read_text()
menu = (opti / "menu/menu_common.cpp").read_text()
present = (opti / "dlssnr/amd/PresentExperimental.h").read_text()
bridge = (opti / "dlssnr/amd/AmdBridge.cpp").read_text()


def cut(text, start, end="\n}"):
    first = text.index(start)
    return text[first:text.index(end, first) + (2 if end == "\n}" else 0)] + "\n"


# The queue is the wrapper's factory argument. Failed resizes must not commit a new one.
assert "_real(real), _device(pDevice)" in wrap
assert wrap.count("_device, _handle, _uwp, _singlePresentQueue)") == 2
assert "MenuOverlayDx::Present(" in wrap and "singlePresentQueue);" in wrap
resize = cut(wrap, "HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::ResizeBuffers1(")
assert resize.index("WaitForGPUIdle(_device)") < resize.index("_real3->ResizeBuffers1") < resize.index("_device =")
assert wrap.count("PresentOutput::Remember(this, {});") == 2
assert wrap.count("UpdateOutputColorSpace(this, hdrCS);") == 2
setter = cut(wrap, "HRESULT STDMETHODCALLTYPE WrappedIDXGISwapChain4::SetColorSpace1(")
assert setter.index("if (SUCCEEDED(result))") < setter.index("UpdateOutputColorSpace(this, ColorSpace)")
overlay = cut(dx, "void MenuOverlayDx::Present(")
assert overlay.index("AmdPresentExperimental::Render(") < overlay.index("Screenshot::Dxgi(") < overlay.index("!singlePresentQueue")
assert overlay.index("!singlePresentQueue") < overlay.index("else if (!lock.try_lock())") < overlay.index("!MenuQueueMatches(")
assert overlay.index("!MenuQueueMatches(") < overlay.index("currentSCCommandQueue = native") < overlay.index("RenderImGui_DX12(")
assert "PresentOutput output(pSwapChain);" in overlay and "PresentOutput output(sc);" in present
assert "currentSCCommandQueue = *new Microsoft::WRL::ComPtr<ID3D12CommandQueue>" in dx
assert "g_pd3dDeviceParam = *new Microsoft::WRL::ComPtr<ID3D12Device>" in dx
assert "currentSCCommandQueue->ExecuteCommandLists" in dx and "currentSCCommandQueue = nullptr;" in dx
assert "10-bit in an HDR colour space" not in present
assert "match10 = rgb10 && PresentOutput::current.space.valid && SdrBackBuffer(format) && !legacy;" in present
assert wrap.count("PresentOutput::InitialRgb10(") == 1
assert "ReadPointer(_real, &table) && InSystemDxgi(table)" in wrap
assert wrap.count("PresentOutput::ForgetInitial(_real);") == 4
assert "config->DlssNrEnabled.value_or_default() ? DlssNr::AmdBridge::NeuralMsLast()" in menu
update = cut(wrap, "static IDXGISwapChain* colorSpaceOwner")
spaces = sorted(set(re.findall(r"case (DXGI_COLOR_SPACE_\w+):", update)))
src = r"""
#include <atomic>
#include <cassert>
#include <cstdint>
#include <cstring>
#include <thread>
#include <type_traits>
#define SUCCEEDED(x) ((x) >= 0)
#define FAILED(x) ((x) < 0)
#define LOG_INFO(...) ((void)0)
#define IID_PPV_ARGS(x) x
using UINT = unsigned;
constexpr int DXGI_ERROR_NOT_FOUND = -2;
constexpr int S_OK = 0, D3D12_COMMAND_LIST_TYPE_DIRECT = 0;
struct GUID { unsigned a,b,c; unsigned char d[8]; };
enum DXGI_FORMAT { DXGI_FORMAT_UNKNOWN, DXGI_FORMAT_R10G10B10A2_UNORM, DXGI_FORMAT_R16G16B16A16_FLOAT,
                   DXGI_FORMAT_R8G8B8A8_UNORM, DXGI_FORMAT_B8G8R8A8_UNORM };
enum DXGI_COLOR_SPACE_TYPE {
""" + ", ".join(spaces) + r""", UNKNOWN_SPACE };
struct DXGI_SWAP_CHAIN_DESC { struct { DXGI_FORMAT Format; } BufferDesc; UINT BufferCount; };
struct IUnknown {
    IUnknown* identity = this;
    int refs = 1;
    bool supports = true;
    virtual ~IUnknown() = default;
    void Release() { assert(--refs >= 1); }
    template<class T> int QueryInterface(T** out) {
        if (!supports) return -1;
        *out = dynamic_cast<T*>(std::is_same_v<T, IUnknown> ? identity : this);
        if (*out) ++(*out)->refs;
        return *out ? S_OK : -1;
    }
};
namespace MenuOverlayDx { bool SameMenuObject(IUnknown*, IUnknown*); }
struct ID3D12Device : IUnknown {
    int reason = 0;
    int GetDeviceRemovedReason() { return reason; }
};
struct ID3D12CommandQueue : IUnknown {
    int Type = 0;
    auto& GetDesc() { return *this; }
};
namespace Microsoft::WRL {
template<class T> struct ComPtr {
    T* p = nullptr;
    ComPtr() = default;
    ComPtr(const ComPtr& o):p(o.p) { if (p) ++p->refs; }
    ~ComPtr() { if (p) p->Release(); }
    T** operator&() { return &p; }
    T* Get() const { return p; }
    explicit operator bool() const { return p != nullptr; }
};
}
struct IDXGISwapChain {
    DXGI_FORMAT format = DXGI_FORMAT_R10G10B10A2_UNORM;
    unsigned char bytes[128] {};
    UINT count = 0;
    bool descOK = true, writeOK = true;
    ID3D12CommandQueue* queue = nullptr;
    ID3D12Device* device = nullptr;
    int GetDesc(DXGI_SWAP_CHAIN_DESC* d) {
        d->BufferDesc.Format = format;
        return descOK ? S_OK : -1;
    }
    int SetPrivateData(GUID, UINT n, const void* in) {
        if (n && !writeOK) return -1;
        assert(n <= sizeof(bytes));
        if (n) std::memcpy(bytes,in,n);
        count = n;
        return S_OK;
    }
    int GetPrivateData(GUID, UINT* n, void* out) {
        if (!count) return DXGI_ERROR_NOT_FOUND;
        if (count > *n) return -1;
        std::memcpy(out,bytes,count);
        *n = count;
        return S_OK;
    }
    template<class T> int GetDevice(T** out) {
        if constexpr (std::is_same_v<T, ID3D12CommandQueue>) *out = queue;
        else *out = device;
        if (*out) ++(*out)->refs;
        return *out ? S_OK : -1;
    }
};
""" + cut(state, "enum class ColorTransfer", "typedef struct CapturedHudlessInfo") + r"""
#include <upscalers/FeatureSnapshot.h>
struct Feature { bool IsHdr() const { return false; } };
struct State {
    static State& Instance() { static State s; return s; }
    PublishedFeature<Feature> currentFeature;
    ID3D12CommandQueue* currentCommandQueue = nullptr;
    bool menuTargetSrgb = false;
    OutputColorSpace outputColorSpace;
};
struct Flag { bool value = true; bool value_or_default() const { return value; } };
struct Config {
    static Config* Instance() { static Config cfg; return &cfg; }
    Flag OverlayMenu, DlssNrBadge, DlssNrEnabled;
};
""" + update + cut(menu, "enum class UiTargetMode", "#define MARK_ALL") + cut(menu, "static UiTargetMode getUiTargetMode(") + \
    cut(present, "inline bool SdrBackBuffer(") + cut(dx, "bool MenuOverlayDx::SameMenuObject(", "static int GetCorrectDXGIFormat(") + r"""
struct Wrapper {
    IUnknown* _device;
    bool _singlePresentQueue = true;
    void resize(int result, UINT BufferCount, IUnknown* const* ppPresentQueue) {
        DXGI_SWAP_CHAIN_DESC desc {{DXGI_FORMAT_UNKNOWN},2};
""" + cut(resize, "    if (result == S_OK && ppPresentQueue", "    // Game recreates") + r"""
    }
};
uint64_t tick = 10000;
uint64_t GetTickCount64() { return tick; }
namespace DlssNr::AmdBridge {
std::atomic<float> neuralMsLast {0};
std::atomic<uint64_t> neuralAt {0};
""" + cut(bridge, "float NeuralMsLast()", "void ReportNeuralMs(") + "}\n" + cut(menu, "static bool NrBadgeShown()") + r"""
int main() {
    constexpr auto ten = DXGI_FORMAT_R10G10B10A2_UNORM;
    constexpr auto eight = DXGI_FORMAT_R8G8B8A8_UNORM;
    constexpr auto sdr = DXGI_COLOR_SPACE_RGB_FULL_G22_NONE_P709;
    constexpr auto pq = DXGI_COLOR_SPACE_RGB_FULL_G2084_NONE_P2020;
    IDXGISwapChain a,b,c;
    auto check = [](IDXGISwapChain& sc, bool admitted, UiTargetMode mode) {
        PresentOutput scope(&sc);
        assert(SdrBackBuffer(DXGI_FORMAT_R10G10B10A2_UNORM) == admitted);
        assert(SdrBackBuffer(DXGI_FORMAT_R8G8B8A8_UNORM) && SdrBackBuffer(DXGI_FORMAT_B8G8R8A8_UNORM));
        assert(getUiTargetMode() == mode);
    };
    check(c,false,UiTargetMode::SDR);
    for(bool native:{false,true}) for(bool screen:{false,true}) for(bool forced:{false,true}) {
        IDXGISwapChain fresh;
        PresentOutput::InitialRgb10(&fresh,native,screen,forced);
        check(fresh,native && screen && !forced,UiTargetMode::SDR);
        { PresentOutput scope(&fresh); assert(!PresentOutput::current.space.valid); }
        PresentOutput::ForgetInitial(&fresh);
        check(fresh,false,UiTargetMode::SDR);
    }
    IDXGISwapChain tenBit;
    tenBit.writeOK=false;
    PresentOutput::InitialRgb10(&tenBit,true,true,false);
    check(tenBit,false,UiTargetMode::SDR);
    tenBit.writeOK=true;
    PresentOutput::InitialRgb10(&tenBit,true,true,false);
    UpdateOutputColorSpace(&b,pq);
    check(tenBit,true,UiTargetMode::SDR);
    tenBit.descOK=false;check(tenBit,false,UiTargetMode::SDR);tenBit.descOK=true;
    UpdateOutputColorSpace(&tenBit,pq);
    PresentOutput::InitialRgb10(&tenBit,true,true,false);
    check(tenBit,false,UiTargetMode::PQ);
    UpdateOutputColorSpace(&tenBit,sdr);
    PresentOutput::ForgetInitial(&tenBit);
    check(tenBit,true,UiTargetMode::SDR);
    UpdateOutputColorSpace(&tenBit,UNKNOWN_SPACE);
    check(tenBit,false,UiTargetMode::SDR);
    UpdateOutputColorSpace(&a,sdr);
    UpdateOutputColorSpace(&b,pq);
    {
        PresentOutput outer(&a);
        check(b,false,UiTargetMode::PQ);
        check(c,false,UiTargetMode::SDR);
        assert(SdrBackBuffer(ten) && getUiTargetMode() == UiTargetMode::SDR);
    }
    assert(!SdrBackBuffer(ten));
    auto run = [&](IDXGISwapChain* sc, bool s, UiTargetMode mode) {
        for (int i=0;i<10000;++i) check(*sc,s,mode);
    };
    std::thread left(run,&a,true,UiTargetMode::SDR), right(run,&b,false,UiTargetMode::PQ);
    left.join(); right.join();
    c.format = DXGI_FORMAT_R16G16B16A16_FLOAT;
    UpdateOutputColorSpace(&c,DXGI_COLOR_SPACE_RGB_FULL_G10_NONE_P709);
    check(c,false,UiTargetMode::ScRGB);
    c.format = ten;
    check(c,false,UiTargetMode::SDR);
    UpdateOutputColorSpace(&c,DXGI_COLOR_SPACE_RGB_FULL_G10_NONE_P709);
    check(c,false,UiTargetMode::SDR);
    for (auto space : {DXGI_COLOR_SPACE_RGB_STUDIO_G22_NONE_P709, UNKNOWN_SPACE, DXGI_COLOR_SPACE_YCBCR_STUDIO_G2084_LEFT_P2020}) {
        UpdateOutputColorSpace(&c,space);
        check(c,false,UiTargetMode::SDR);
    }
    c.format = eight;
    UpdateOutputColorSpace(&c,pq);
    check(c,false,UiTargetMode::SDR);
    a.descOK = false; check(a,false,UiTargetMode::SDR); a.descOK = true;
    a.writeOK = false; UpdateOutputColorSpace(&a,pq); check(a,false,UiTargetMode::SDR);
    a.writeOK = true; UpdateOutputColorSpace(&a,sdr); --a.count; check(a,false,UiTargetMode::SDR);
    ID3D12CommandQueue q,r,proxy;
    ID3D12Device d,e;
    c.queue = &q; c.device = &d;
    assert(MenuQueueMatches(&c,&q,&q,&d));
    assert(!MenuQueueMatches(&c,&r,&r,&d)); // same device, different direct queue
    proxy.identity = &q;
    assert(MenuQueueMatches(&c,&proxy,&proxy,&d));
    c.queue = &proxy;
    assert(MenuQueueMatches(&c,&proxy,&q,&d));
    c.queue = nullptr;
    assert(MenuQueueMatches(&c,&q,&q,&d));
    assert(!MenuQueueMatches(&c,&q,&q,&e));
    d.reason = -1; assert(!MenuQueueMatches(&c,&q,&q,&d)); d.reason = 0;
    for (int kind : {1,2,3}) {
        q.Type = kind;
        assert(!MenuQueueMatches(&c,&q,&q,&d));
    }
    q.Type = 0; c.device = nullptr;
    assert(!MenuQueueMatches(&c,&q,&q,&d));
    c.queue = &q; q.supports = false;
    assert(!MenuQueueMatches(&c,&q,&q,&d));
    assert(q.refs == 1 && r.refs == 1 && proxy.refs == 1 && d.refs == 1 && e.refs == 1);
    Wrapper w {&q}; IUnknown* mixed[] = {&q,&r}, *same[] = {&r,&r};
    w.resize(0,2,nullptr); w.resize(-1,2,same);
    assert(w._device == &q && w._singlePresentQueue);
    w.resize(0,2,mixed); assert(!w._singlePresentQueue);
    w.resize(0,2,same); assert(w._singlePresentQueue && w._device == &r);

    q.supports = true;
    IUnknown* aliases[] = {&q,&proxy,&q,&proxy};
    assert(MenuOverlayDx::SameMenuObject(&q,&proxy));
    w.resize(0,4,aliases);
    assert(w._singlePresentQueue);
    IUnknown* distinct[] = {&q,&proxy,&r,&proxy};
    w.resize(0,4,distinct);
    assert(!w._singlePresentQueue);
    IUnknown* missing[] = {&q,nullptr};
    w.resize(0,2,missing);
    assert(!w._singlePresentQueue);
    proxy.supports=false;
    w.resize(0,4,aliases);
    assert(!w._singlePresentQueue);
    proxy.supports=true;
    w.resize(-1,4,aliases);
    assert(!w._singlePresentQueue);
    for(unsigned i=0; i<50000;++i){
      w.resize(0,4,aliases);
      assert(w._singlePresentQueue);
      w.resize(0,4,distinct);
      assert(!w._singlePresentQueue);
    }
    assert(q.refs == 1 && r.refs == 1 && proxy.refs == 1 && d.refs == 1 && e.refs == 1);
    assert(!NrBadgeShown());
    DlssNr::AmdBridge::neuralMsLast = 9.25f;
    DlssNr::AmdBridge::neuralAt = tick;
    for (int i=0;i<1000;++i,++tick) {
        assert(NrBadgeShown());
        Config::Instance()->DlssNrEnabled.value = false; assert(!NrBadgeShown());
        Config::Instance()->DlssNrEnabled.value = true;
    }
    assert(!NrBadgeShown());
}
"""
with tempfile.TemporaryDirectory() as work:
    exe = Path(work) / "nr_control"
    subprocess.run(["g++", "-std=c++20", "-I", str(opti), "-Wall", "-Wextra", "-Werror", "-pthread", "-O1", "-g",
                    "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie", "-x", "c++",
                    "-", "-o", exe], input=src, text=True, check=True)
    subprocess.run([exe], check=True)
print("PASS NR Control CPU: 20,000 concurrent DXGI reports, colour gates, native RGB10, direct queue ownership, 100,000 resize decisions, FG badge")
