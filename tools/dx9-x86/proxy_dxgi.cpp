// 32-bit dxgi.dll for the D3D10 and D3D11 games OptiScaler.dll (x64 only) cannot load into. It forwards every export
// to the system dxgi.dll and, at each Present of a swap chain on a D3D10 or D3D11 device, hands the back buffer to the
// same 64-bit host as the D3D9 proxy (host.cpp, through bridge.h), which runs OptiScaler on a D3D11 swap chain on a
// child of the game's window. d3d10.dll, d3d10_1.dll and d3d11.dll (D3D11CreateDeviceAndSwapChain too) make their
// swap chains through the dxgi.dll beside the game, so this one proxy covers all three. Swap chains of other devices
// (a D3D12 queue's) are presented natively.
#include <windows.h>
#include <d3d10_1.h>
#include <d3d11.h>
#include <d3d11_4.h>
#include <dxgi1_2.h>
#include <algorithm>
#include <cmath>
#include <cstring>
#include <atomic>
#include <memory>
#include <mutex>
#include <unordered_map>
#include <unordered_set>
#include <cstdio>
#include <string>

namespace
{
constexpr wchar_t LogName[] = L"dxgi-x86.log", Section[] = L"DxgiX86", SurfaceName[] = L"OptiScalerDxgiX86Surface",
                  PipePrefix[] = L"\\\\.\\pipe\\opti-dxgi-x86-";
}
#include "bridge.h"
#include "../../third_party/minhook/include/MinHook.h"

namespace
{
HMODULE systemDxgi = nullptr;
INIT_ONCE systemOnce = INIT_ONCE_STATIC_INIT;

BOOL CALLBACK LoadSystem(PINIT_ONCE, PVOID, PVOID*)
{
    wchar_t folder[MAX_PATH] {};
    GetSystemDirectoryW(folder, MAX_PATH);
    systemDxgi = LoadLibraryW((std::wstring(folder) + L"\\dxgi.dll").c_str());
    return TRUE;
}
FARPROC SystemProc(const char* name)
{
    InitOnceExecuteOnce(&systemOnce, LoadSystem, nullptr, nullptr);
    return systemDxgi ? GetProcAddress(systemDxgi, name) : nullptr;
}

using CreateSwapChain = HRESULT(STDMETHODCALLTYPE*)(IDXGIFactory*, IUnknown*, DXGI_SWAP_CHAIN_DESC*, IDXGISwapChain**);
using CreateSwapChainForHwnd = HRESULT(STDMETHODCALLTYPE*)(IDXGIFactory2*, IUnknown*, HWND,
                                                           const DXGI_SWAP_CHAIN_DESC1*,
                                                           const DXGI_SWAP_CHAIN_FULLSCREEN_DESC*, IDXGIOutput*,
                                                           IDXGISwapChain1**);
using PresentChain = HRESULT(STDMETHODCALLTYPE*)(IDXGISwapChain*, UINT, UINT);
using Present1Chain = HRESULT(STDMETHODCALLTYPE*)(IDXGISwapChain1*, UINT, UINT, const DXGI_PRESENT_PARAMETERS*);
using SetFullscreen = HRESULT(STDMETHODCALLTYPE*)(IDXGISwapChain*, BOOL, IDXGIOutput*);
using ResizeChain = HRESULT(STDMETHODCALLTYPE*)(IDXGISwapChain*, UINT, UINT, UINT, DXGI_FORMAT, UINT);
using GetFullscreen = HRESULT(STDMETHODCALLTYPE*)(IDXGISwapChain*, BOOL*, IDXGIOutput**);
using ResizeTarget = HRESULT(STDMETHODCALLTYPE*)(IDXGISwapChain*, const DXGI_MODE_DESC*);
CreateSwapChain createSwapChain = nullptr;
CreateSwapChainForHwnd createSwapChainForHwnd = nullptr;
PresentChain present = nullptr;
Present1Chain present1 = nullptr;
SetFullscreen setFullscreen = nullptr;
ResizeChain resizeBuffers = nullptr;
GetFullscreen getFullscreen = nullptr;
ResizeTarget resizeTarget = nullptr;

// Patches a vtable slot once. All objects of a DXGI class share one table; a second table (another class) whose slot
// holds something else than the first one's original is left alone.
void Hook(void** slot, void* replacement, void** original)
{
    if (*original && *slot != *original)
        return;
    Replace(slot, replacement, original);
}

// The UNORM twin of a back buffer format the host's flip swap chain takes; 0 for the formats it does not. A frame
// crosses at four bytes a texel (Build's pitch).
uint32_t Wire(uint32_t format)
{
    switch (format)
    {
    case DXGI_FORMAT_R8G8B8A8_UNORM:
    case DXGI_FORMAT_R8G8B8A8_UNORM_SRGB:
        return DXGI_FORMAT_R8G8B8A8_UNORM;
    case DXGI_FORMAT_B8G8R8A8_UNORM:
    case DXGI_FORMAT_B8G8R8A8_UNORM_SRGB:
        return DXGI_FORMAT_B8G8R8A8_UNORM;
    case DXGI_FORMAT_R10G10B10A2_UNORM:
        return DXGI_FORMAT_R10G10B10A2_UNORM;
    }
    return 0;
}

thread_local bool inPresent = false;
thread_local bool bridgeDeferred = false;

// The game's scene depth, for OptiScaler's guides in the host (optical flow, XeFG). OptiScaler takes the depth buffer
// bound at the host's Present as the game's; this side finds the game's main depth buffer and hands a copy over with
// each frame (Kind::Depth, FrameDepth). The depth buffer at the back buffer's size that took the most draws in a frame
// is followed in the next. Its contents are copied out at Present and before a depth clear that ends a larger run of
// draws into it than any before in the frame, so a depth buffer cleared again for a weapon or the HUD keeps the
// scene's depth; then turned into R32_FLOAT in a texture shared with the host, nearest 1 as OptiScaler's
// [XeFG] DepthInverted (on by default) reads it: a game that clears its depth to 1 draws standard Z, turned around
// here; one that clears to 0 already draws reversed Z. Only the immediate context of the bridged D3D11 device is followed: draws
// on deferred contexts are not counted. [DxgiX86] Depth=0 turns it off.
using OMSetTargets = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, UINT, ID3D11RenderTargetView* const*,
                                              ID3D11DepthStencilView*);
using OMSetTargetsUavs = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, UINT, ID3D11RenderTargetView* const*,
                                                  ID3D11DepthStencilView*, UINT, UINT,
                                                  ID3D11UnorderedAccessView* const*, const UINT*);
using ClearDepth = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, ID3D11DepthStencilView*, UINT, FLOAT, UINT8);
using DrawIndexedCall = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, UINT, UINT, INT);
using DrawCall = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, UINT, UINT);
using DrawIndexedInstancedCall = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, UINT, UINT, UINT, INT, UINT);
using DrawInstancedCall = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, UINT, UINT, UINT, UINT);
using DrawAutoCall = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*);
using DrawIndirectCall = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, ID3D11Buffer*, UINT);
OMSetTargets omSetTargets = nullptr;
OMSetTargetsUavs omSetTargetsUavs = nullptr;
ClearDepth clearDepth = nullptr;
DrawIndexedCall drawIndexed = nullptr;
DrawCall draw = nullptr;
DrawIndexedInstancedCall drawIndexedInstanced = nullptr;
DrawInstancedCall drawInstanced = nullptr;
DrawAutoCall drawAuto = nullptr;
DrawIndirectCall drawIndexedInstancedIndirect = nullptr, drawInstancedIndirect = nullptr;
using ExecuteCall = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, ID3D11CommandList*, BOOL);
using ResolveCall = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, ID3D11Resource*, UINT, ID3D11Resource*, UINT,
                                             DXGI_FORMAT);
ExecuteCall executeList = nullptr;
ResolveCall resolve = nullptr;

// The typeless format a depth buffer is copied into and the format it is read as; false for formats that are not
// depth.
bool DepthFormats(DXGI_FORMAT format, DXGI_FORMAT& typeless, DXGI_FORMAT& read)
{
    switch (format)
    {
    case DXGI_FORMAT_D24_UNORM_S8_UINT:
    case DXGI_FORMAT_R24G8_TYPELESS:
    case DXGI_FORMAT_R24_UNORM_X8_TYPELESS:
        typeless = DXGI_FORMAT_R24G8_TYPELESS;
        read = DXGI_FORMAT_R24_UNORM_X8_TYPELESS;
        return true;
    case DXGI_FORMAT_D32_FLOAT:
    case DXGI_FORMAT_R32_TYPELESS:
    case DXGI_FORMAT_R32_FLOAT:
        typeless = DXGI_FORMAT_R32_TYPELESS;
        read = DXGI_FORMAT_R32_FLOAT;
        return true;
    case DXGI_FORMAT_D32_FLOAT_S8X24_UINT:
    case DXGI_FORMAT_R32G8X24_TYPELESS:
    case DXGI_FORMAT_R32_FLOAT_X8X24_TYPELESS:
        typeless = DXGI_FORMAT_R32G8X24_TYPELESS;
        read = DXGI_FORMAT_R32_FLOAT_X8X24_TYPELESS;
        return true;
    case DXGI_FORMAT_D16_UNORM:
    case DXGI_FORMAT_R16_TYPELESS:
    case DXGI_FORMAT_R16_UNORM:
        typeless = DXGI_FORMAT_R16_TYPELESS;
        read = DXGI_FORMAT_R16_UNORM;
        return true;
    default:
        return false;
    }
}

// The immediate context's state the conversion draw changes, kept when it cannot run on a deferred context (a device
// made single-threaded has none).
struct ContextState
{
    static constexpr UINT Instances = 256;
    UINT viewports = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE;
    D3D11_VIEWPORT viewport[D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE] {};
    ID3D11RasterizerState* rasterizer = nullptr;
    ID3D11BlendState* blend = nullptr;
    FLOAT factor[4] {};
    UINT mask = 0;
    ID3D11DepthStencilState* depthState = nullptr;
    UINT stencilRef = 0;
    ID3D11RenderTargetView* targets[D3D11_SIMULTANEOUS_RENDER_TARGET_COUNT] {};
    ID3D11DepthStencilView* depthTarget = nullptr;
    ID3D11InputLayout* layout = nullptr;
    D3D11_PRIMITIVE_TOPOLOGY topology = D3D11_PRIMITIVE_TOPOLOGY_UNDEFINED;
    ID3D11ShaderResourceView* resource = nullptr;
    ID3D11VertexShader* vs = nullptr;
    ID3D11PixelShader* ps = nullptr;
    ID3D11GeometryShader* gs = nullptr;
    ID3D11HullShader* hs = nullptr;
    ID3D11DomainShader* ds = nullptr;
    ID3D11ClassInstance *vsi[Instances] {}, *psi[Instances] {}, *gsi[Instances] {}, *hsi[Instances] {},
        *dsi[Instances] {};
    UINT vsn = Instances, psn = Instances, gsn = Instances, hsn = Instances, dsn = Instances;

    template <class T> static void Drop(T*& p)
    {
        if (p)
            p->Release();
        p = nullptr;
    }
    static void Drop(ID3D11ClassInstance** list, UINT count)
    {
        for (UINT i = 0; i < count && i < Instances; ++i)
            Drop(list[i]);
    }
    void Save(ID3D11DeviceContext* c)
    {
        c->RSGetViewports(&viewports, viewport);
        c->RSGetState(&rasterizer);
        c->OMGetBlendState(&blend, factor, &mask);
        c->OMGetDepthStencilState(&depthState, &stencilRef);
        c->OMGetRenderTargets(D3D11_SIMULTANEOUS_RENDER_TARGET_COUNT, targets, &depthTarget);
        c->IAGetInputLayout(&layout);
        c->IAGetPrimitiveTopology(&topology);
        c->PSGetShaderResources(0, 1, &resource);
        c->VSGetShader(&vs, vsi, &vsn);
        c->PSGetShader(&ps, psi, &psn);
        c->GSGetShader(&gs, gsi, &gsn);
        c->HSGetShader(&hs, hsi, &hsn);
        c->DSGetShader(&ds, dsi, &dsn);
    }
    void Restore(ID3D11DeviceContext* c)
    {
        c->RSSetViewports(viewports, viewport);
        c->RSSetState(rasterizer);
        c->OMSetBlendState(blend, factor, mask);
        c->OMSetDepthStencilState(depthState, stencilRef);
        c->OMSetRenderTargets(D3D11_SIMULTANEOUS_RENDER_TARGET_COUNT, targets, depthTarget);
        c->IASetInputLayout(layout);
        c->IASetPrimitiveTopology(topology);
        c->PSSetShaderResources(0, 1, &resource);
        c->VSSetShader(vs, vsi, vsn);
        c->PSSetShader(ps, psi, psn);
        c->GSSetShader(gs, gsi, gsn);
        c->HSSetShader(hs, hsi, hsn);
        c->DSSetShader(ds, dsi, dsn);
        Drop(rasterizer);
        Drop(blend);
        Drop(depthState);
        for (auto& target : targets)
            Drop(target);
        Drop(depthTarget);
        Drop(layout);
        Drop(resource);
        Drop(vs);
        Drop(ps);
        Drop(gs);
        Drop(hs);
        Drop(ds);
        Drop(vsi, vsn);
        Drop(psi, psn);
        Drop(gsi, gsn);
        Drop(hsi, hsn);
        Drop(dsi, dsn);
    }
};

// What the depth code was doing, for the log when the game faults: a fault in the game's process while it ran points
// at it; none outside it.
std::atomic<const char*> depthStep { nullptr };
void Step(const char* step) { depthStep.store(step, std::memory_order_relaxed); }
LONG CALLBACK DepthFault(EXCEPTION_POINTERS* info)
{
    const DWORD code = info->ExceptionRecord->ExceptionCode;
    if (code != EXCEPTION_ACCESS_VIOLATION && code != EXCEPTION_ILLEGAL_INSTRUCTION &&
        code != EXCEPTION_PRIV_INSTRUCTION && code != EXCEPTION_STACK_OVERFLOW && code != 0xC0000409)
        return EXCEPTION_CONTINUE_SEARCH;
    static std::atomic<unsigned> logged { 0 };
    if (logged.fetch_add(1) >= 4)
        return EXCEPTION_CONTINUE_SEARCH;
    void* at = info->ExceptionRecord->ExceptionAddress;
    HMODULE module = nullptr;
    char name[MAX_PATH] = "?";
    if (GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                           static_cast<LPCSTR>(at), &module) && module)
        GetModuleFileNameA(module, name, MAX_PATH);
    const char* base = strrchr(name, '\\');
    const char* step = depthStep.load(std::memory_order_relaxed);
    Log("fault 0x%08lx at %s+0x%lx (first chance; depth step: %s)", code, base ? base + 1 : name,
        static_cast<unsigned long>(static_cast<char*>(at) - reinterpret_cast<char*>(module)), step ? step : "none");
    return EXCEPTION_CONTINUE_SEARCH;
}

struct SceneDepth
{
    static constexpr unsigned Slots = 16;
    // Fewer draws than this into a depth buffer is not a scene (a menu, a loading screen).
    static constexpr UINT MinDraws = 4;
    // Fresh frames needed to arm the route, and missing frames tolerated before it disarms. The route can stay
    // armed during a gap, but FrameDepth is set only when this frame produced a fresh shared depth texture.
    static constexpr unsigned OnAfter = 30, OffAfter = 120;

    // A depth buffer drawn into this frame. key: its resource as the view's GetResource gives it.
    struct Slot
    {
        ID3D11Resource* key = nullptr;
        ComPtr<ID3D11Texture2D> texture;
        UINT draws = 0, run = 0, binds = 0;
        // What the depth buffer took this frame: its draws, or its binds where the draws cannot be seen (a game
        // calling d3d11's draw methods through addresses taken before the table was hooked, as BO2 does).
        UINT Work() const { return draws ? draws : binds; }
        UINT RunWork() const { return run ? run : binds; }
    };
    std::mutex mutex;
    // The immediate context of the bridged device while its stage holds depth; the hooks count nothing else.
    std::atomic<ID3D11DeviceContext*> tracked { nullptr };
    // Set while the conversion itself calls the immediate context (no deferred context), which the hooks pass by.
    std::atomic_bool own { false };
    Slot slots[Slots];
    unsigned used = 0;
    // The slot of the depth buffer bound now.
    std::atomic<Slot*> current { nullptr };

    ComPtr<ID3D11Device> device;
    ComPtr<ID3D11DeviceContext> immediate, deferred;
    ComPtr<ID3D11VertexShader> vs;
    // [0] standard Z, [1] reversed Z; [2] and [3] the same for a multisampled depth buffer (feature level 10.1).
    ComPtr<ID3D11PixelShader> ps[4];
    ComPtr<ID3D11Texture2D> shared;
    ComPtr<ID3D11RenderTargetView> target;
    HANDLE handle = nullptr;
    UINT width = 0, height = 0;

    // The depth buffer followed this frame, and the copy of its largest run of draws so far.
    ID3D11Resource* selectedKey = nullptr;
    ComPtr<ID3D11Texture2D> selected, backup;
    ComPtr<ID3D11ShaderResourceView> backupView;
    DXGI_FORMAT selectedFormat = DXGI_FORMAT_UNKNOWN;
    UINT selectedSamples = 1;
    bool multisampled = false;
    UINT copied = 0;
    // Moves to another depth buffer of the same kind (a game that alternates two), counted for the log.
    unsigned switches = 0;
    bool reversed = false, reversedLogged = false;

    bool accepted = false, on = false;
    unsigned freshRun = 0, staleRun = 0;
    uint64_t frames = 0, freshFrames = 0;

    // The depth census for the log: every depth view bound on the followed context between two reports (its
    // texture, view, draws and clears), draws without depth, and calls the scene depth cannot see (draws on other
    // contexts, command lists executed, MSAA resolves). Reported after 120 and 600 frames, then every 3600, ten times.
    struct Seen
    {
        ID3D11Resource* key = nullptr;
        UINT width = 0, height = 0, format = 0, samples = 0, view = 0, arraySize = 0, bind = 0;
        uint64_t draws = 0, clears = 0, binds = 0;
    };
    static constexpr unsigned SeenSlots = 24;
    Seen seen[SeenSlots];
    unsigned seenUsed = 0, reports = 0;
    std::atomic<Seen*> seenCurrent { nullptr };
    std::atomic<uint64_t> drawsWithoutDepth { 0 }, drawsElsewhere { 0 }, executes { 0 }, resolves { 0 };
    uint64_t censusFrames = 0;
    unsigned hooksInPlace = 0, patched = 0;
    void** table = nullptr;
    unsigned CountHooks();

    Seen* Note(ID3D11DepthStencilView* view)
    {
        ComPtr<ID3D11Resource> resource;
        view->GetResource(&resource);
        for (unsigned i = 0; i < seenUsed; ++i)
            if (seen[i].key == resource.Get())
                return &seen[i];
        if (seenUsed == SeenSlots)
            return nullptr;
        Seen& s = seen[seenUsed++];
        s = {};
        s.key = resource.Get();
        D3D11_DEPTH_STENCIL_VIEW_DESC vd {};
        view->GetDesc(&vd);
        s.view = vd.ViewDimension;
        ComPtr<ID3D11Texture2D> texture;
        if (SUCCEEDED(resource.As(&texture)))
        {
            D3D11_TEXTURE2D_DESC d {};
            texture->GetDesc(&d);
            s.width = d.Width;
            s.height = d.Height;
            s.format = d.Format;
            s.samples = d.SampleDesc.Count;
            s.arraySize = d.ArraySize;
            s.bind = d.BindFlags;
        }
        return &s;
    }
    void Report()
    {
        hooksInPlace = CountHooks();
        Log("depth census over %llu frames (back buffer %ux%u, %u of 12 table hooks in place, %u of 10 methods "
            "patched): per frame %.1f draws without depth, %.1f draws on other contexts, %.2f command lists executed, "
            "%.2f MSAA resolves",
            censusFrames, width, height, hooksInPlace, patched, double(drawsWithoutDepth) / censusFrames,
            double(drawsElsewhere) / censusFrames, double(executes) / censusFrames, double(resolves) / censusFrames);
        unsigned order[SeenSlots];
        for (unsigned i = 0; i < seenUsed; ++i)
            order[i] = i;
        std::sort(order, order + seenUsed, [&](unsigned a, unsigned b) { return seen[a].draws > seen[b].draws; });
        for (unsigned k = 0; k < seenUsed && k < 10; ++k)
        {
            const Seen& s = seen[order[k]];
            Log("  depth view %ux%u format %u samples %u array %u view-dimension %u bind 0x%x: per frame %.1f draws, "
                "%.2f clears, %.1f binds%s",
                s.width, s.height, s.format, s.samples, s.arraySize, s.view, s.bind, double(s.draws) / censusFrames,
                double(s.clears) / censusFrames, double(s.binds) / censusFrames,
                s.width == width && s.height == height ? (s.samples > 1 ? " (back buffer size, multisampled)"
                                                                         : " (back buffer size)")
                                                       : "");
        }
        if (!seenUsed)
            Log("  no depth view bound on the followed context");
        // The depth view bound now stays bound into the next report's frames.
        Seen* bound = seenCurrent.load();
        Seen keep = bound ? *bound : Seen {};
        keep.draws = keep.clears = keep.binds = 0;
        seenUsed = 0;
        seenCurrent = nullptr;
        if (bound)
        {
            seen[0] = keep;
            seenUsed = 1;
            seenCurrent = &seen[0];
        }
        drawsWithoutDepth = drawsElsewhere = executes = resolves = 0;
        censusFrames = 0;
    }

    void EndLocked()
    {
        tracked = nullptr;
        current = nullptr;
        for (auto& slot : slots)
            slot = {};
        used = 0;
        selectedKey = nullptr;
        selected.Reset();
        backup.Reset();
        backupView.Reset();
        selectedFormat = DXGI_FORMAT_UNKNOWN;
        selectedSamples = 1;
        multisampled = false;
        copied = 0;
        switches = 0;
        reversed = reversedLogged = false;
        target.Reset();
        shared.Reset();
        handle = nullptr;
        for (auto& shader : ps)
            shader.Reset();
        vs.Reset();
        deferred.Reset();
        immediate.Reset();
        device.Reset();
        width = height = 0;
        accepted = on = false;
        freshRun = staleRun = 0;
        frames = freshFrames = 0;
        seenUsed = reports = 0;
        seenCurrent = nullptr;
        drawsWithoutDepth = drawsElsewhere = executes = resolves = 0;
        censusFrames = 0;
        hooksInPlace = 0;
    }
    void End()
    {
        std::lock_guard guard(mutex);
        EndLocked();
    }
    void QuarantineShared()
    {
        std::lock_guard guard(mutex);
        // Stop all producer-side depth hooks without releasing storage that an
        // unresponsive helper may still read. Stage::Release runs after exit.
        tracked = nullptr;
        current = nullptr;
        seenCurrent = nullptr;
        accepted = on = false;
    }

    // The conversion shaders, compiled once with the system's d3dcompiler_47.dll (shader model 4: feature level 10).
    bool Shaders()
    {
        static std::vector<char> code[5];
        static bool tried = false, compiled = false;
        if (!tried)
        {
            tried = true;
            using Compile = HRESULT(WINAPI*)(LPCVOID, SIZE_T, LPCSTR, const D3D_SHADER_MACRO*, ID3DInclude*, LPCSTR,
                                             LPCSTR, UINT, UINT, ID3DBlob**, ID3DBlob**);
            const HMODULE module = LoadLibraryW(L"d3dcompiler_47.dll");
            const auto compile = module ? reinterpret_cast<Compile>(GetProcAddress(module, "D3DCompile")) : nullptr;
            static constexpr char vsText[] = "float4 main(uint id : SV_VertexID) : SV_Position {"
                                             "float2 p = float2((id << 1) & 2, id & 2);"
                                             "return float4(p * float2(2, -2) + float2(-1, 1), 0, 1); }";
            // [0] for standard Z (turned around), [1] for reversed Z (as it is).
            static constexpr char psText[] = "Texture2D<float> z : register(t0);"
                                             "float main(float4 p : SV_Position) : SV_Target {"
                                             "return 1 - z.Load(int3(p.xy, 0)); }";
            static constexpr char psReversedText[] = "Texture2D<float> z : register(t0);"
                                                     "float main(float4 p : SV_Position) : SV_Target {"
                                                     "return z.Load(int3(p.xy, 0)); }";
            // Resolve the nearest covered sample. Sample zero alone can contain
            // background where the resolved game color still shows a thin foreground.
            static constexpr char psMsText[] = "Texture2DMS<float> z : register(t0);"
                                               "float main(float4 p : SV_Position) : SV_Target {"
                                               "uint w,h,n; z.GetDimensions(w,h,n);"
                                               "float nearest=z.Load(int2(p.xy),0);"
                                               "for(uint i=1;i<n;++i) nearest=min(nearest,z.Load(int2(p.xy),i));"
                                               "return 1-nearest; }";
            static constexpr char psMsReversedText[] = "Texture2DMS<float> z : register(t0);"
                                                       "float main(float4 p : SV_Position) : SV_Target {"
                                                       "uint w,h,n; z.GetDimensions(w,h,n);"
                                                       "float nearest=z.Load(int2(p.xy),0);"
                                                       "for(uint i=1;i<n;++i) nearest=max(nearest,z.Load(int2(p.xy),i));"
                                                       "return nearest; }";
            const auto one = [&](const char* text, size_t size, const char* profile, std::vector<char>& out)
            {
                ComPtr<ID3DBlob> blob, errors;
                if (!compile || FAILED(compile(text, size, "OptiScaler depth", nullptr, nullptr, "main", profile, 0, 0,
                                               &blob, &errors)))
                    return false;
                const auto bytes = static_cast<const char*>(blob->GetBufferPointer());
                out.assign(bytes, bytes + blob->GetBufferSize());
                return true;
            };
            compiled = one(vsText, sizeof(vsText) - 1, "vs_4_0", code[0]) &&
                       one(psText, sizeof(psText) - 1, "ps_4_0", code[1]) &&
                       one(psReversedText, sizeof(psReversedText) - 1, "ps_4_0", code[2]) &&
                       one(psMsText, sizeof(psMsText) - 1, "ps_4_1", code[3]) &&
                       one(psMsReversedText, sizeof(psMsReversedText) - 1, "ps_4_1", code[4]);
            if (!compiled)
                Log("depth: d3dcompiler_47.dll %s; the host gets no depth", compile ? "could not compile" : "missing");
        }
        if (!compiled)
            return false;
        if (FAILED(device->CreateVertexShader(code[0].data(), code[0].size(), nullptr, &vs)) ||
            FAILED(device->CreatePixelShader(code[1].data(), code[1].size(), nullptr, &ps[0])) ||
            FAILED(device->CreatePixelShader(code[2].data(), code[2].size(), nullptr, &ps[1])) ||
            (device->GetFeatureLevel() >= D3D_FEATURE_LEVEL_10_1 &&
             (FAILED(device->CreatePixelShader(code[3].data(), code[3].size(), nullptr, &ps[2])) ||
              FAILED(device->CreatePixelShader(code[4].data(), code[4].size(), nullptr, &ps[3])))))
        {
            Log("depth: the conversion shaders could not be made on the game's device; the host gets no depth");
            return false;
        }
        return true;
    }

    void Hooks(ID3D11DeviceContext* context);

    // A new stage of a D3D11 device: its depth crosses through a texture of the back buffer's size.
    bool Begin(ID3D11Device* d, ID3D11DeviceContext* c, UINT w, UINT h)
    {
        std::lock_guard guard(mutex);
        EndLocked();
        if (!Setting(L"Depth", true))
            return false;
        if (d->GetFeatureLevel() < D3D_FEATURE_LEVEL_10_0)
        {
            Log("depth: the game's device is below feature level 10; the host gets no depth");
            return false;
        }
        device = d;
        immediate = c;
        D3D11_TEXTURE2D_DESC desc {};
        desc.Width = w;
        desc.Height = h;
        desc.MipLevels = desc.ArraySize = desc.SampleDesc.Count = 1;
        desc.Format = DXGI_FORMAT_R32_FLOAT;
        desc.Usage = D3D11_USAGE_DEFAULT;
        desc.BindFlags = D3D11_BIND_RENDER_TARGET | D3D11_BIND_SHADER_RESOURCE;
        desc.MiscFlags = D3D11_RESOURCE_MISC_SHARED;
        ComPtr<IDXGIResource> resource;
        if (!Shaders())
        {
            EndLocked();
            return false;
        }
        if (FAILED(d->CreateTexture2D(&desc, nullptr, &shared)) || FAILED(shared.As(&resource)) ||
            FAILED(resource->GetSharedHandle(&handle)) || !handle ||
            FAILED(d->CreateRenderTargetView(shared.Get(), nullptr, &target)))
        {
            Log("depth: no shared %ux%u R32_FLOAT texture; the host gets no depth", w, h);
            EndLocked();
            return false;
        }
        if (FAILED(d->CreateDeferredContext(0, &deferred)))
        {
            deferred.Reset();
            Log("depth: no deferred context (a single-threaded device); converted on the immediate context");
        }
        width = w;
        height = h;
        static const bool faults = AddVectoredExceptionHandler(0, DepthFault) != nullptr;
        (void)faults;
        Hooks(c);
        tracked = c;
        Log("depth: following the game's %ux%u depth buffers", w, h);
        return true;
    }

    Slot* FindKey(ID3D11Resource* key, bool add)
    {
        for (unsigned i = 0; i < used; ++i)
            if (slots[i].key == key)
                return &slots[i];
        if (!add || !key || used == Slots)
            return nullptr;
        Slot& slot = slots[used];
        if (FAILED(key->QueryInterface(IID_PPV_ARGS(&slot.texture))))
            return nullptr;
        slot.key = key;
        slot.draws = slot.run = 0;
        ++used;
        return &slot;
    }
    // The slot of a view of a whole 2D depth buffer; none for other views.
    Slot* Find(ID3D11DepthStencilView* view)
    {
        D3D11_DEPTH_STENCIL_VIEW_DESC desc {};
        view->GetDesc(&desc);
        if (!(desc.ViewDimension == D3D11_DSV_DIMENSION_TEXTURE2D && !desc.Texture2D.MipSlice) &&
            desc.ViewDimension != D3D11_DSV_DIMENSION_TEXTURE2DMS)
            return nullptr;
        ComPtr<ID3D11Resource> resource;
        view->GetResource(&resource);
        return FindKey(resource.Get(), true);
    }

    void Bind(ID3D11DepthStencilView* view)
    {
        std::lock_guard guard(mutex);
        current = view && tracked ? Find(view) : nullptr;
        if (Slot* slot = current.load())
            ++slot->binds;
        Seen* s = view && tracked ? Note(view) : nullptr;
        if (s)
            ++s->binds;
        seenCurrent = s;
    }
    void Count()
    {
        if (Slot* slot = current.load(std::memory_order_relaxed))
        {
            ++slot->draws;
            ++slot->run;
        }
        if (Seen* s = seenCurrent.load(std::memory_order_relaxed))
            ++s->draws;
        else
            drawsWithoutDepth.fetch_add(1, std::memory_order_relaxed);
    }
    void Cleared(ID3D11DeviceContext* c, ID3D11DepthStencilView* view, float depth)
    {
        std::lock_guard guard(mutex);
        if (Seen* s = tracked ? Note(view) : nullptr)
            ++s->clears;
        Slot* slot = tracked ? Find(view) : nullptr;
        if (!slot)
            return;
        if (slot->key == selectedKey)
        {
            if (backup && slot->run >= MinDraws && slot->run > copied)
            {
                c->CopyResource(backup.Get(), selected.Get());
                copied = slot->run;
            }
            if (depth == 0.f || depth == 1.f)
                reversed = depth == 0.f;
        }
        slot->run = 0;
    }

    bool Candidate(const Slot& slot) const
    {
        D3D11_TEXTURE2D_DESC desc {};
        slot.texture->GetDesc(&desc);
        DXGI_FORMAT typeless {}, read {};
        return desc.Width == width && desc.Height == height && desc.ArraySize == 1 && desc.MipLevels == 1 &&
               (desc.SampleDesc.Count == 1 || ps[2]) && DepthFormats(desc.Format, typeless, read);
    }
    void Select(const Slot& slot)
    {
        D3D11_TEXTURE2D_DESC desc {};
        slot.texture->GetDesc(&desc);
        DXGI_FORMAT typeless {}, read {};
        DepthFormats(desc.Format, typeless, read);
        Step("select");
        selected.Reset();
        selectedKey = nullptr;
        backup.Reset();
        backupView.Reset();
        D3D11_TEXTURE2D_DESC copy {};
        copy.Width = desc.Width;
        copy.Height = desc.Height;
        copy.MipLevels = copy.ArraySize = 1;
        copy.SampleDesc = desc.SampleDesc;
        copy.Format = typeless;
        copy.Usage = D3D11_USAGE_DEFAULT;
        copy.BindFlags = D3D11_BIND_SHADER_RESOURCE;
        D3D11_SHADER_RESOURCE_VIEW_DESC view {};
        view.Format = read;
        view.ViewDimension = desc.SampleDesc.Count > 1 ? D3D11_SRV_DIMENSION_TEXTURE2DMS : D3D11_SRV_DIMENSION_TEXTURE2D;
        view.Texture2D.MipLevels = 1;
        multisampled = desc.SampleDesc.Count > 1;
        if (FAILED(device->CreateTexture2D(&copy, nullptr, &backup)) ||
            FAILED(device->CreateShaderResourceView(backup.Get(), &view, &backupView)))
        {
            Log("depth: no copy for a %ux%u depth buffer of format %u", desc.Width, desc.Height,
                static_cast<unsigned>(desc.Format));
            backup.Reset();
            backupView.Reset();
            return;
        }
        selected = slot.texture;
        selectedKey = slot.key;
        selectedFormat = desc.Format;
        selectedSamples = desc.SampleDesc.Count;
        reversedLogged = false;
        Log("depth: following a %ux%u depth buffer of format %u, %u samples (%u draws, or binds where draws are not seen, in the last frame)", desc.Width,
            desc.Height, static_cast<unsigned>(desc.Format), desc.SampleDesc.Count, slot.Work());
    }

    // The copy of this frame's depth into the shared texture, nearest 1.
    bool Convert(ID3D11DeviceContext* c)
    {
        ID3D11DeviceContext* to = deferred ? deferred.Get() : c;
        ContextState state;
        if (!deferred)
        {
            own = true;
            state.Save(c);
        }
        const D3D11_VIEWPORT viewport { 0, 0, float(width), float(height), 0, 1 };
        ID3D11RenderTargetView* targets[] { target.Get() };
        ID3D11ShaderResourceView* views[] { backupView.Get() };
        ID3D11ShaderResourceView* none[] { nullptr };
        to->RSSetViewports(1, &viewport);
        to->RSSetState(nullptr);
        to->OMSetRenderTargets(1, targets, nullptr);
        to->OMSetBlendState(nullptr, nullptr, 0xFFFFFFFF);
        to->OMSetDepthStencilState(nullptr, 0);
        to->IASetInputLayout(nullptr);
        to->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        to->VSSetShader(vs.Get(), nullptr, 0);
        to->GSSetShader(nullptr, nullptr, 0);
        to->HSSetShader(nullptr, nullptr, 0);
        to->DSSetShader(nullptr, nullptr, 0);
        to->PSSetShader(ps[(multisampled ? 2 : 0) + (reversed ? 1 : 0)].Get(), nullptr, 0);
        to->PSSetShaderResources(0, 1, views);
        Step("convert draw");
        to->Draw(3, 0);
        to->PSSetShaderResources(0, 1, none);
        if (!deferred)
        {
            state.Restore(c);
            own = false;
            return true;
        }
        ComPtr<ID3D11CommandList> commands;
        if (FAILED(deferred->FinishCommandList(FALSE, &commands)))
            return false;
        // TRUE: the game's own state on the immediate context is as it was.
        Step("convert execute");
        c->ExecuteCommandList(commands.Get(), TRUE);
        return true;
    }

    // At the game's Present, on the immediate context: this frame's depth into the shared texture, and the depth
    // buffer to follow in the next frame. True when the frame is to be marked FrameDepth.
    bool Present(ID3D11DeviceContext* c)
    {
        std::lock_guard guard(mutex);
        if (!tracked)
            return false;
        // The depth buffer of this frame: the one at the back buffer's size that took the most draws. One of the kind
        // already followed takes the place of the old in the same copy, and its draws so far are copied now; a
        // depth buffer of another kind gets a copy of its own.
        const Slot* best = nullptr;
        for (unsigned i = 0; i < used; ++i)
            if (Candidate(slots[i]) && (!best || slots[i].Work() > best->Work()))
                best = &slots[i];
        if (accepted && best && best->Work() >= MinDraws && best->key != selectedKey)
        {
            D3D11_TEXTURE2D_DESC desc {};
            best->texture->GetDesc(&desc);
            if (backup && desc.Format == selectedFormat && desc.SampleDesc.Count == selectedSamples)
            {
                selected = best->texture;
                selectedKey = best->key;
                ++switches;
            }
            else
                Select(*best);
            // What was copied this frame came from the depth buffer left.
            copied = 0;
        }
        bool fresh = false;
        if (accepted && selected && backup)
        {
            const Slot* slot = FindKey(selectedKey, false);
            if (slot && slot->RunWork() >= MinDraws && slot->RunWork() > copied)
            {
                Step("copy");
                c->CopyResource(backup.Get(), selected.Get());
                copied = slot->RunWork();
            }
            Step("convert");
            fresh = copied >= MinDraws && Convert(c);
            Step(nullptr);
            if (fresh && !reversedLogged)
            {
                Log("depth: the game draws %s Z; handed over nearest 1", reversed ? "reversed (cleared to 0)" : "standard");
                reversedLogged = true;
            }
        }
        // A new frame. The depth buffer bound now stays bound into it.
        ComPtr<ID3D11Texture2D> keep;
        ID3D11Resource* keepKey = nullptr;
        if (Slot* now = current.load())
        {
            keep = now->texture;
            keepKey = now->key;
        }
        current = nullptr;
        for (unsigned i = 0; i < used; ++i)
            slots[i] = {};
        used = 0;
        if (keep)
        {
            Slot& slot = slots[used++];
            slot.key = keepKey;
            slot.texture = std::move(keep);
            current = &slot;
        }
        copied = 0;

        ++frames;
        freshFrames += fresh ? 1 : 0;
        if (fresh)
        {
            staleRun = 0;
            if (!on && ++freshRun >= OnAfter)
            {
                on = true;
                Log("depth: frames carry the game's depth");
            }
        }
        else
        {
            freshRun = 0;
            if (on && ++staleRun > OffAfter)
            {
                on = false;
                Log("depth: no scene depth for %u frames; frames carry none", OffAfter);
            }
        }
        ++censusFrames;
        if (reports < 10 && (frames == 120 || frames == 600 || frames % 3600 == 0))
        {
            ++reports;
            Report();
        }
        if (frames % 3600 == 0)
        {
            Log("depth: %llu of the last 3600 frames had fresh depth, %u moves between depth buffers; frames %s "
                "carry it",
                freshFrames, switches, on ? "now" : "do not");
            freshFrames = 0;
            switches = 0;
        }
        return accepted && on && fresh;
    }

    // What the host is sent after each build of the stage.
    bool Offer(dx9wire::Depth& out)
    {
        std::lock_guard guard(mutex);
        if (!tracked || !handle)
            return false;
        out.handle = static_cast<uint32_t>(reinterpret_cast<uintptr_t>(handle));
        out.width = width;
        out.height = height;
        out.format = DXGI_FORMAT_R32_FLOAT;
        return true;
    }
    void Answered(bool taken)
    {
        std::lock_guard guard(mutex);
        if (taken != accepted)
        {
            freshRun = staleRun = 0;
            on = false;
        }
        accepted = taken && tracked;
    }
};
// Never destroyed: the hooks may run while the process exits.
SceneDepth& sceneDepth = *new SceneDepth;

// A call on the followed immediate context by the game. Cheap for the many calls it is not: one pointer compare.
bool Followed(ID3D11DeviceContext* c)
{
    return c == sceneDepth.tracked.load(std::memory_order_relaxed) && !sceneDepth.own.load(std::memory_order_relaxed);
}
void STDMETHODCALLTYPE HookOMSetTargets(ID3D11DeviceContext* c, UINT count, ID3D11RenderTargetView* const* targets,
                                        ID3D11DepthStencilView* depth)
{
    if (Followed(c))
        sceneDepth.Bind(depth);
    omSetTargets(c, count, targets, depth);
}
void STDMETHODCALLTYPE HookOMSetTargetsUavs(ID3D11DeviceContext* c, UINT count, ID3D11RenderTargetView* const* targets,
                                            ID3D11DepthStencilView* depth, UINT start, UINT uavs,
                                            ID3D11UnorderedAccessView* const* views, const UINT* initial)
{
    if (count != D3D11_KEEP_RENDER_TARGETS_AND_DEPTH_STENCIL && Followed(c))
        sceneDepth.Bind(depth);
    omSetTargetsUavs(c, count, targets, depth, start, uavs, views, initial);
}
void STDMETHODCALLTYPE HookClearDepth(ID3D11DeviceContext* c, ID3D11DepthStencilView* view, UINT flags, FLOAT depth,
                                      UINT8 stencil)
{
    if (view && (flags & D3D11_CLEAR_DEPTH) && Followed(c))
        sceneDepth.Cleared(c, view, depth);
    clearDepth(c, view, flags, depth, stencil);
}
void STDMETHODCALLTYPE HookDrawIndexed(ID3D11DeviceContext* c, UINT count, UINT start, INT base)
{
    if (Followed(c))
        sceneDepth.Count();
    else if (sceneDepth.tracked.load(std::memory_order_relaxed))
        sceneDepth.drawsElsewhere.fetch_add(1, std::memory_order_relaxed);
    drawIndexed(c, count, start, base);
}
void STDMETHODCALLTYPE HookDraw(ID3D11DeviceContext* c, UINT count, UINT start)
{
    if (Followed(c))
        sceneDepth.Count();
    else if (sceneDepth.tracked.load(std::memory_order_relaxed))
        sceneDepth.drawsElsewhere.fetch_add(1, std::memory_order_relaxed);
    draw(c, count, start);
}
void STDMETHODCALLTYPE HookDrawIndexedInstanced(ID3D11DeviceContext* c, UINT count, UINT instances, UINT start,
                                                INT base, UINT first)
{
    if (Followed(c))
        sceneDepth.Count();
    else if (sceneDepth.tracked.load(std::memory_order_relaxed))
        sceneDepth.drawsElsewhere.fetch_add(1, std::memory_order_relaxed);
    drawIndexedInstanced(c, count, instances, start, base, first);
}
void STDMETHODCALLTYPE HookDrawInstanced(ID3D11DeviceContext* c, UINT count, UINT instances, UINT start, UINT first)
{
    if (Followed(c))
        sceneDepth.Count();
    else if (sceneDepth.tracked.load(std::memory_order_relaxed))
        sceneDepth.drawsElsewhere.fetch_add(1, std::memory_order_relaxed);
    drawInstanced(c, count, instances, start, first);
}
void STDMETHODCALLTYPE HookDrawAuto(ID3D11DeviceContext* c)
{
    if (Followed(c))
        sceneDepth.Count();
    else if (sceneDepth.tracked.load(std::memory_order_relaxed))
        sceneDepth.drawsElsewhere.fetch_add(1, std::memory_order_relaxed);
    drawAuto(c);
}
void STDMETHODCALLTYPE HookDrawIndexedInstancedIndirect(ID3D11DeviceContext* c, ID3D11Buffer* args, UINT offset)
{
    if (Followed(c))
        sceneDepth.Count();
    else if (sceneDepth.tracked.load(std::memory_order_relaxed))
        sceneDepth.drawsElsewhere.fetch_add(1, std::memory_order_relaxed);
    drawIndexedInstancedIndirect(c, args, offset);
}
void STDMETHODCALLTYPE HookDrawInstancedIndirect(ID3D11DeviceContext* c, ID3D11Buffer* args, UINT offset)
{
    if (Followed(c))
        sceneDepth.Count();
    else if (sceneDepth.tracked.load(std::memory_order_relaxed))
        sceneDepth.drawsElsewhere.fetch_add(1, std::memory_order_relaxed);
    drawInstancedIndirect(c, args, offset);
}
// ID3D11DeviceContext's table: Draw* 12, 13, 20, 21, 38, 39, 40; OMSetRenderTargets 33, ...AndUnorderedAccessViews
// 34; ClearDepthStencilView 53. Every context of the device shares it; the hooks pass other contexts through.
// The original is stored before the slot points at the hook, as a thread of the game may call through it at once.
void HookSlot(void** slot, void* replacement, void** original)
{
    DWORD old = 0;
    if (*slot == replacement || (*original && *slot != *original) ||
        !VirtualProtect(slot, sizeof(void*), PAGE_EXECUTE_READWRITE, &old))
        return;
    *original = *slot;
    MemoryBarrier();
    InterlockedExchangePointer(reinterpret_cast<PVOID volatile*>(slot), replacement);
    VirtualProtect(slot, sizeof(void*), old, &old);
}
void STDMETHODCALLTYPE HookExecute(ID3D11DeviceContext* c, ID3D11CommandList* list, BOOL restore)
{
    if (Followed(c))
        sceneDepth.executes.fetch_add(1, std::memory_order_relaxed);
    executeList(c, list, restore);
}
void STDMETHODCALLTYPE HookResolve(ID3D11DeviceContext* c, ID3D11Resource* dst, UINT dstSub, ID3D11Resource* src,
                                   UINT srcSub, DXGI_FORMAT format)
{
    if (Followed(c))
        sceneDepth.resolves.fetch_add(1, std::memory_order_relaxed);
    resolve(c, dst, dstSub, src, srcSub, format);
}
// The hot patch of one method (see SceneDepth::Hooks). original holds the method's address and is moved to its
// third byte; true when the method leads to the hook, now or from an earlier call.
bool HotPatch(void** original, void* hook)
{
    auto* p = static_cast<unsigned char*>(*original);
    if (!p)
        return false;
    // Patched before: original already points past the jump.
    if (p[-2] == 0xEB && p[-1] == 0xF9)
        return true;
    if (!(p[0] == 0x8B && p[1] == 0xFF))
    {
        static unsigned logged = 0;
        if (logged++ < 3)
            Log("depth: a method at %p starts %02x %02x %02x %02x %02x, not patchable; its table hook stays", p, p[0],
                p[1], p[2], p[3], p[4]);
        return false;
    }
    for (int i = 1; i <= 5; ++i)
        if (p[-i] != 0x90 && p[-i] != 0xCC)
            return false;
    DWORD old = 0;
    if (!VirtualProtect(p - 5, 7, PAGE_EXECUTE_READWRITE, &old))
        return false;
    p[-5] = 0xE9;
    const int32_t rel = static_cast<int32_t>(reinterpret_cast<intptr_t>(hook) - reinterpret_cast<intptr_t>(p));
    memcpy(p - 4, &rel, 4);
    // The hook goes on past the jump from now on; then the method's first two bytes jump back five.
    *original = p + 2;
    MemoryBarrier();
    __atomic_store_n(reinterpret_cast<uint16_t*>(p), static_cast<uint16_t>(0xF9EB), __ATOMIC_SEQ_CST);
    VirtualProtect(p - 5, 7, old, &old);
    FlushInstructionCache(GetCurrentProcess(), p - 5, 7);
    return true;
}
void SceneDepth::Hooks(ID3D11DeviceContext* context)
{
    auto table = *reinterpret_cast<void***>(context);
    const auto hook = [&](unsigned index, auto replacement, auto& original)
    { HookSlot(&table[index], reinterpret_cast<void*>(replacement), reinterpret_cast<void**>(&original)); };
    hook(12, HookDrawIndexed, drawIndexed);
    hook(13, HookDraw, draw);
    hook(20, HookDrawIndexedInstanced, drawIndexedInstanced);
    hook(21, HookDrawInstanced, drawInstanced);
    hook(33, HookOMSetTargets, omSetTargets);
    hook(34, HookOMSetTargetsUavs, omSetTargetsUavs);
    hook(38, HookDrawAuto, drawAuto);
    hook(39, HookDrawIndexedInstancedIndirect, drawIndexedInstancedIndirect);
    hook(40, HookDrawInstancedIndirect, drawInstancedIndirect);
    hook(53, HookClearDepth, clearDepth);
    hook(57, HookResolve, resolve);
    hook(58, HookExecute, executeList);
    const void* mine[] { reinterpret_cast<void*>(HookDrawIndexed), reinterpret_cast<void*>(HookDraw),
                         reinterpret_cast<void*>(HookDrawIndexedInstanced), reinterpret_cast<void*>(HookDrawInstanced),
                         reinterpret_cast<void*>(HookOMSetTargets), reinterpret_cast<void*>(HookOMSetTargetsUavs),
                         reinterpret_cast<void*>(HookDrawAuto), reinterpret_cast<void*>(HookDrawIndexedInstancedIndirect),
                         reinterpret_cast<void*>(HookDrawInstancedIndirect), reinterpret_cast<void*>(HookClearDepth),
                         reinterpret_cast<void*>(HookResolve), reinterpret_cast<void*>(HookExecute) };
    (void)mine;
    this->table = table;
    // The methods themselves too: a game that took their addresses before the table was hooked (BO2 draws
    // through such) calls them directly. Windows' x86 d3d11.dll is built for hot patching: each method starts
    // with mov edi,edi after five bytes of padding, which take a jump to the hook; the hook goes on at the third
    // byte. Patched once per process; the table hooks then lead to the same place.
    void** originals[] { reinterpret_cast<void**>(&drawIndexed), reinterpret_cast<void**>(&draw),
                         reinterpret_cast<void**>(&drawIndexedInstanced), reinterpret_cast<void**>(&drawInstanced),
                         reinterpret_cast<void**>(&omSetTargets), reinterpret_cast<void**>(&omSetTargetsUavs),
                         reinterpret_cast<void**>(&drawAuto), reinterpret_cast<void**>(&drawIndexedInstancedIndirect),
                         reinterpret_cast<void**>(&drawInstancedIndirect), reinterpret_cast<void**>(&clearDepth) };
    void* hooks[] { reinterpret_cast<void*>(HookDrawIndexed), reinterpret_cast<void*>(HookDraw),
                    reinterpret_cast<void*>(HookDrawIndexedInstanced), reinterpret_cast<void*>(HookDrawInstanced),
                    reinterpret_cast<void*>(HookOMSetTargets), reinterpret_cast<void*>(HookOMSetTargetsUavs),
                    reinterpret_cast<void*>(HookDrawAuto), reinterpret_cast<void*>(HookDrawIndexedInstancedIndirect),
                    reinterpret_cast<void*>(HookDrawInstancedIndirect), reinterpret_cast<void*>(HookClearDepth) };
    patched = 0;
    for (unsigned i = 0; i < 10; ++i)
        patched += Setting(L"DepthPatchMethods", false) && HotPatch(originals[i], hooks[i]) ? 1 : 0;
}
unsigned SceneDepth::CountHooks()
{
    if (!table)
        return 0;
    const void* mine[] { reinterpret_cast<void*>(HookDrawIndexed), reinterpret_cast<void*>(HookDraw),
                         reinterpret_cast<void*>(HookDrawIndexedInstanced), reinterpret_cast<void*>(HookDrawInstanced),
                         reinterpret_cast<void*>(HookOMSetTargets), reinterpret_cast<void*>(HookOMSetTargetsUavs),
                         reinterpret_cast<void*>(HookDrawAuto), reinterpret_cast<void*>(HookDrawIndexedInstancedIndirect),
                         reinterpret_cast<void*>(HookDrawInstancedIndirect), reinterpret_cast<void*>(HookClearDepth),
                         reinterpret_cast<void*>(HookResolve), reinterpret_cast<void*>(HookExecute) };
    const unsigned at[] { 12, 13, 20, 21, 33, 34, 38, 39, 40, 53, 57, 58 };
    unsigned n = 0;
    for (unsigned i = 0; i < 12; ++i)
        n += table[at[i]] == mine[i] ? 1 : 0;
    return n;
}

// The DXGI side of the bridge (bridge.h), for D3D10 and D3D11 devices. The swap chain stands for the device: it names
// the window and the device.
struct Dxgi
{
    using Device = IDXGISwapChain;
    using Back = IDXGISurface;
    static constexpr const char* Name = "DXGI";

    static HWND Window(IDXGISwapChain* swap, HWND& focus)
    {
        DXGI_SWAP_CHAIN_DESC desc {};
        if (FAILED(swap->GetDesc(&desc)))
            return nullptr;
        focus = desc.OutputWindow;
        return desc.OutputWindow;
    }
    static bool Luid(IDXGISwapChain* swap, LUID& luid)
    {
        ComPtr<IDXGIDevice> device;
        ComPtr<IDXGIAdapter> adapter;
        DXGI_ADAPTER_DESC desc {};
        if (FAILED(swap->GetDevice(IID_PPV_ARGS(&device))) || FAILED(device->GetAdapter(&adapter)) ||
            FAILED(adapter->GetDesc(&desc)))
            return false;
        luid = desc.AdapterLuid;
        return true;
    }
    // A removed device presents natively, which gives the game the error it recreates its device on.
    static bool Lost(IDXGISwapChain* swap)
    {
        ComPtr<ID3D11Device> d3d11;
        if (SUCCEEDED(swap->GetDevice(IID_PPV_ARGS(&d3d11))))
            return d3d11->GetDeviceRemovedReason() != S_OK;
        ComPtr<ID3D10Device> d3d10;
        return FAILED(swap->GetDevice(IID_PPV_ARGS(&d3d10))) || d3d10->GetDeviceRemovedReason() != S_OK;
    }
    static bool Describe(IDXGISurface* back, UINT& width, UINT& height, uint32_t& format)
    {
        DXGI_SURFACE_DESC desc {};
        if (FAILED(back->GetDesc(&desc)))
            return false;
        width = desc.Width;
        height = desc.Height;
        format = desc.Format;
        return true;
    }

    // The copy of the back buffer the host reads: a texture shared by its handle, or one read back into a section of
    // memory when the device cannot share one. A multisampled back buffer is resolved into it. Made on the game's own
    // device: D3D10, or D3D11 (d3d11 set) through its immediate context.
    struct Stage
    {
        ComPtr<IUnknown> owner;
        ComPtr<ID3D10Device> d3d10;
        ComPtr<ID3D10Texture2D> texture10, readback10;
        ComPtr<ID3D10Query> done10;
        ComPtr<ID3D11Device> d3d11;
        ComPtr<ID3D11DeviceContext> context;
        ComPtr<ID3D11Texture2D> texture11, readback11;
        ComPtr<ID3D11Query> done11;
        HANDLE shared = nullptr;
        ComPtr<ID3D11Fence> gameFence;
        ComPtr<ID3D11DeviceContext4> context4;
        bool gameFenceTaken = false, gameFenceFrame = false;
        uint64_t gameFenceValue = 0;
        Handle section;
        void* view = nullptr;
        UINT width = 0, height = 0;
        uint32_t format = 0, wire = 0;
        // This frame's scene depth is in sceneDepth's shared texture (D3D11 with a shared copy only).
        bool depthFrame = false;

        void ReleaseGameFence() { gameFence.Reset(); context4.Reset(); gameFenceTaken = gameFenceFrame = false; gameFenceValue = 0; }
        bool FenceBuild(dx9wire::GameFence& out, HANDLE process)
        {
            ReleaseGameFence();
            if (!Setting(L"SharedFence", false) || !d3d11 || !shared || !context) return false;
            ComPtr<ID3D11Device5> device5;
            HANDLE local = nullptr, remote = nullptr;
            if (FAILED(d3d11.As(&device5)) || FAILED(context.As(&context4)) ||
                FAILED(device5->CreateFence(0, D3D11_FENCE_FLAG_SHARED, IID_PPV_ARGS(&gameFence))) ||
                FAILED(gameFence->CreateSharedHandle(nullptr, GENERIC_ALL, nullptr, &local)))
            {
                Log("shared fence unavailable on this device; the CPU wait stays");
                ReleaseGameFence();
                return false;
            }
            const BOOL duplicated = DuplicateHandle(GetCurrentProcess(), local, process, &remote, 0, FALSE, DUPLICATE_SAME_ACCESS);
            CloseHandle(local);
            if (!duplicated) { ReleaseGameFence(); return false; }
            out.handle = static_cast<uint64_t>(reinterpret_cast<uintptr_t>(remote));
            return true;
        }
        void FenceReclaim(HANDLE process, uint64_t handle)
        {
            // The host never saw this handle. Take back and close its duplicate (as Build does for a section).
            Handle reclaimed;
            (void)DuplicateHandle(process, reinterpret_cast<HANDLE>(static_cast<uintptr_t>(handle)), GetCurrentProcess(),
                                  &reclaimed.value, 0, FALSE, DUPLICATE_CLOSE_SOURCE | DUPLICATE_SAME_ACCESS);
            ReleaseGameFence();
        }
        void FenceAnswered(bool taken) { if (taken) gameFenceTaken = true; else ReleaseGameFence(); }
        bool FenceFrame() const { return gameFenceFrame; }
        uint64_t FenceValue() const { return gameFenceValue; }

        void Quarantine() { sceneDepth.QuarantineShared(); }

        void Release()
        {
            ReleaseGameFence();
            sceneDepth.End();
            depthFrame = false;
            if (view)
                UnmapViewOfFile(view);
            view = nullptr;
            section.reset();
            done10.Reset();
            readback10.Reset();
            texture10.Reset();
            d3d10.Reset();
            done11.Reset();
            readback11.Reset();
            texture11.Reset();
            context.Reset();
            d3d11.Reset();
            owner.Reset();
            shared = nullptr;
            width = height = 0;
            format = wire = 0;
        }
        bool Made() const { return texture10 || texture11; }

        bool Section(UINT w, UINT h)
        {
            const DWORD bytes = w * h * 4;
            section.reset(CreateFileMappingW(INVALID_HANDLE_VALUE, nullptr, PAGE_READWRITE, 0, bytes, nullptr));
            view = section ? MapViewOfFile(section.value, FILE_MAP_WRITE, 0, 0, bytes) : nullptr;
            return view != nullptr;
        }
        bool Make10(UINT w, UINT h, bool cpu)
        {
            D3D10_TEXTURE2D_DESC desc {};
            desc.Width = w;
            desc.Height = h;
            desc.MipLevels = desc.ArraySize = desc.SampleDesc.Count = 1;
            desc.Format = static_cast<DXGI_FORMAT>(wire);
            desc.Usage = D3D10_USAGE_DEFAULT;
            desc.BindFlags = D3D10_BIND_RENDER_TARGET | D3D10_BIND_SHADER_RESOURCE;
            desc.MiscFlags = D3D10_RESOURCE_MISC_SHARED;
            ComPtr<IDXGIResource> resource;
            if (cpu || FAILED(d3d10->CreateTexture2D(&desc, nullptr, &texture10)) || FAILED(texture10.As(&resource)) ||
                FAILED(resource->GetSharedHandle(&shared)) || !shared)
            {
                texture10.Reset();
                shared = nullptr;
                desc.MiscFlags = 0;
                if (FAILED(d3d10->CreateTexture2D(&desc, nullptr, &texture10)))
                    return false;
                desc.BindFlags = 0;
                desc.Usage = D3D10_USAGE_STAGING;
                desc.CPUAccessFlags = D3D10_CPU_ACCESS_READ;
                if (FAILED(d3d10->CreateTexture2D(&desc, nullptr, &readback10)) || !Section(w, h))
                    return false;
            }
            D3D10_QUERY_DESC query { D3D10_QUERY_EVENT, 0 };
            return SUCCEEDED(d3d10->CreateQuery(&query, &done10));
        }
        bool Make11(UINT w, UINT h, bool cpu)
        {
            d3d11->GetImmediateContext(&context);
            D3D11_TEXTURE2D_DESC desc {};
            desc.Width = w;
            desc.Height = h;
            desc.MipLevels = desc.ArraySize = desc.SampleDesc.Count = 1;
            desc.Format = static_cast<DXGI_FORMAT>(wire);
            desc.Usage = D3D11_USAGE_DEFAULT;
            desc.BindFlags = D3D11_BIND_RENDER_TARGET | D3D11_BIND_SHADER_RESOURCE;
            desc.MiscFlags = D3D11_RESOURCE_MISC_SHARED;
            ComPtr<IDXGIResource> resource;
            if (cpu || FAILED(d3d11->CreateTexture2D(&desc, nullptr, &texture11)) || FAILED(texture11.As(&resource)) ||
                FAILED(resource->GetSharedHandle(&shared)) || !shared)
            {
                texture11.Reset();
                shared = nullptr;
                desc.MiscFlags = 0;
                if (FAILED(d3d11->CreateTexture2D(&desc, nullptr, &texture11)))
                    return false;
                desc.BindFlags = 0;
                desc.Usage = D3D11_USAGE_STAGING;
                desc.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
                if (FAILED(d3d11->CreateTexture2D(&desc, nullptr, &readback11)) || !Section(w, h))
                    return false;
            }
            D3D11_QUERY_DESC query { D3D11_QUERY_EVENT, 0 };
            if (FAILED(d3d11->CreateQuery(&query, &done11)))
                return false;
            // The scene depth crosses only beside a shared copy: a frame read back through memory has no GPU path
            // to the host.
            if (shared)
                sceneDepth.Begin(d3d11.Get(), context.Get(), w, h);
            return true;
        }
        bool Make(IDXGISwapChain* swap, UINT w, UINT h, uint32_t f, bool cpu)
        {
            wire = Wire(f);
            if (!wire)
            {
                Log("back buffer format %u cannot cross to the host", f);
                return false;
            }
            if (FAILED(swap->GetDevice(IID_PPV_ARGS(&owner))))
                return false;
            if (SUCCEEDED(owner.As(&d3d11)))
                return Make11(w, h, cpu);
            return SUCCEEDED(owner.As(&d3d10)) && Make10(w, h, cpu);
        }

        // The copy into the shared texture done on the GPU, before the host reads it.
        template <class Done> static bool Wait(Done done)
        {
            const ULONGLONG deadline = CaptureWaitDeadline();
            HRESULT hr = S_FALSE;
            while ((hr = done()) == S_FALSE && GetTickCount64() < deadline)
                YieldProcessor();
            return hr == S_OK;
        }
        void Store(const void* from, UINT pitch)
        {
            const UINT row = width * 4;
            for (UINT y = 0; y < height; ++y)
                std::memcpy(static_cast<BYTE*>(view) + size_t(y) * row,
                            static_cast<const BYTE*>(from) + size_t(y) * pitch, row);
        }

        // DXGI presents the whole back buffer: there are no rectangles.
        bool Capture(IDXGISwapChain*, IDXGISurface* back, const RECT*, const RECT*, HWND)
        {
            DXGI_SURFACE_DESC desc {};
            back->GetDesc(&desc);
            const auto resolved = static_cast<DXGI_FORMAT>(wire);
            depthFrame = false; gameFenceFrame = false;
            if (d3d11)
            {
                // Before the frame's copy: the query the host waits for covers the depth too.
                depthFrame = sceneDepth.Present(context.Get());
                ComPtr<ID3D11Texture2D> source;
                if (FAILED(back->QueryInterface(IID_PPV_ARGS(&source))))
                    return false;
                if (desc.SampleDesc.Count > 1)
                    context->ResolveSubresource(texture11.Get(), 0, source.Get(), 0, resolved);
                else
                    context->CopyResource(texture11.Get(), source.Get());
                if (shared)
                {
                    if (gameFenceTaken)
                    {
                        const uint64_t value = gameFenceValue + 1;
                        if (SUCCEEDED(context4->Signal(gameFence.Get(), value)))
                        {
                            context->Flush();
                            gameFenceValue = value;
                            gameFenceFrame = true;
                            return true;
                        }
                        Log("shared fence signal failed; this stage returns to the CPU wait");
                        ReleaseGameFence();
                    }
                    context->End(done11.Get());
                    return Wait([&] { return context->GetData(done11.Get(), nullptr, 0, 0); });
                }
                context->CopyResource(readback11.Get(), texture11.Get());
                D3D11_MAPPED_SUBRESOURCE from {};
                if (FAILED(context->Map(readback11.Get(), 0, D3D11_MAP_READ, 0, &from)))
                    return false;
                Store(from.pData, from.RowPitch);
                context->Unmap(readback11.Get(), 0);
                return true;
            }
            ComPtr<ID3D10Texture2D> source;
            if (FAILED(back->QueryInterface(IID_PPV_ARGS(&source))))
                return false;
            if (desc.SampleDesc.Count > 1)
                d3d10->ResolveSubresource(texture10.Get(), 0, source.Get(), 0, resolved);
            else
                d3d10->CopyResource(texture10.Get(), source.Get());
            if (shared)
            {
                done10->End();
                return Wait([&] { return done10->GetData(nullptr, 0, 0); });
            }
            d3d10->CopyResource(readback10.Get(), texture10.Get());
            D3D10_MAPPED_TEXTURE2D from {};
            if (FAILED(readback10->Map(0, D3D10_MAP_READ, 0, &from)))
                return false;
            Store(from.pData, from.RowPitch);
            readback10->Unmap(0);
            return true;
        }

        // The scene depth for the host (bridge.h, DepthStage).
        bool DepthBuild(dx9wire::Depth& out) { return d3d11 && sceneDepth.Offer(out); }
        void DepthAnswered(bool taken) { sceneDepth.Answered(taken); }
        bool DepthFrame() const { return depthFrame; }
    };
};
// Never destroyed, as the D3D9 proxy's: nothing of it is released from DllMain at process exit.
Bridge<Dxgi>& bridge = *new Bridge<Dxgi>;

// Runs the bridge for one Present of a D3D10 or D3D11 swap chain; false means present natively.

// Lemmylevni 1.4.7, stage 1 of the virtual resolution (D3D11 only, off unless [DxgiX86] RenderScale > 1):
// the game keeps asking for and believing in its own W x H, while its backbuffer and every W x H texture it makes
// (render targets, depth, full-screen copies) are created smaller by the scale, and the viewports and scissors it sets
// are scaled while one of those is bound. The host then gets the smaller frame and FSR brings it to the window's
// size. No jitter and no engine motion come from this: the game's camera is untouched.
// The methods are detoured themselves (MinHook), not their table slots: a game that took their addresses early
// (BO2) never goes through the table.
namespace virt
{
using CreateTexture2D = HRESULT(STDMETHODCALLTYPE*)(ID3D11Device*, const D3D11_TEXTURE2D_DESC*,
                                                    const D3D11_SUBRESOURCE_DATA*, ID3D11Texture2D**);
using SetViewports = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, UINT, const D3D11_VIEWPORT*);
using SetScissors = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, UINT, const D3D11_RECT*);
using SetTargets = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, UINT, ID3D11RenderTargetView* const*,
                                            ID3D11DepthStencilView*);
using SetTargetsUavs = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, UINT, ID3D11RenderTargetView* const*,
                                                ID3D11DepthStencilView*, UINT, UINT, ID3D11UnorderedAccessView* const*,
                                                const UINT*);
using SwapDesc = HRESULT(STDMETHODCALLTYPE*)(IDXGISwapChain*, DXGI_SWAP_CHAIN_DESC*);
using GetViewports = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, UINT*, D3D11_VIEWPORT*);
using GetScissors = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, UINT*, D3D11_RECT*);
// [0]: the immediate context's methods; [1]: a deferred context's, where D3D11 gives those their own (else as [0]).
GetViewports getViewports[2] {};
GetScissors getScissors[2] {};
CreateTexture2D createTexture2D = nullptr;
// Diagnostics only: copies and resolves, to see game-size data crossing between a smaller texture and one this
// layer did not make smaller. Each forwards unchanged.
using CopyRegion = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, ID3D11Resource*, UINT, UINT, UINT, UINT,
                                            ID3D11Resource*, UINT, const D3D11_BOX*);
using CopyWhole = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, ID3D11Resource*, ID3D11Resource*);
using Resolve = void(STDMETHODCALLTYPE*)(ID3D11DeviceContext*, ID3D11Resource*, UINT, ID3D11Resource*, UINT, DXGI_FORMAT);
CopyRegion copyRegion[2] {};
CopyWhole copyWhole[2] {};
Resolve resolve[2] {};
SetViewports setViewports[2] {};
SetScissors setScissors[2] {};
SetTargets setTargets[2] {};
SetTargetsUavs setTargetsUavs[2] {};
SwapDesc swapDesc = nullptr;
void** deferredTable = nullptr; // a deferred context's method table when it differs from the immediate one's
// {6C1F3A52-9B7E-4E0B-8F0D-5A7C2E914B31}: on a texture this layer made smaller than the game asked for.
const GUID Tag = { 0x6c1f3a52, 0x9b7e, 0x4e0b, { 0x8f, 0x0d, 0x5a, 0x7c, 0x2e, 0x91, 0x4b, 0x31 } };
float scale = 0.f; // 0: not read yet; 1: off
UINT gameWidth = 0, gameHeight = 0, realWidth = 0, realHeight = 0;
bool hooked = false, failed = false;
ID3D11DeviceContext* immediate = nullptr; // not owned; compared only
IDXGISwapChain* chain = nullptr;          // not owned; compared only
constexpr UINT Slots = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE;
// Per context (the immediate one and every deferred one, each used by one thread at a time): the game's viewports
// and scissors as it set them, and what was last handed to D3D11 for them.
struct State
{
    D3D11_VIEWPORT viewports[Slots] {}, appliedViewports[Slots] {};
    D3D11_RECT scissors[Slots] {}, appliedScissors[Slots] {};
    UINT viewportCount = 0, scissorCount = 0;
};
std::mutex statesLock;
std::unordered_map<ID3D11DeviceContext*, std::unique_ptr<State>> states;
State& Of(ID3D11DeviceContext* c)
{
    std::lock_guard guard(statesLock);
    auto& entry = states[c];
    if (!entry)
    {
        entry = std::make_unique<State>();
        if (states.size() == 2)
            Log("virtual resolution: a second context draws (deferred contexts are followed too)");
    }
    return *entry;
}
int Class(ID3D11DeviceContext* c) { return deferredTable && *reinterpret_cast<void***>(c) == deferredTable ? 1 : 0; }
std::atomic<unsigned long long> readBacks { 0 }, realSized { 0 }, madeSmaller { 0 }, keptFull { 0 }, crossings { 0 };
std::mutex seenLock;
std::unordered_set<void*> fullTargetsSeen; // game-size targets drawn to that are not smaller (logged once each)

float Scale()
{
    if (scale == 0.f)
    {
        // Match the host's [DlssNr] defaults and boolean parser. A saved RenderScale must not
        // shrink the game when the host's FSR upscaler is disabled. Like RenderScale, read once.
        wchar_t value[32] {};
        const auto ini = hostFolder / L"OptiScaler.ini";
        GetPrivateProfileStringW(L"DlssNr", L"LegacyFsrNative", L"false", value, 32, ini.c_str());
        const bool fsr = !_wcsicmp(value, L"true");
        GetPrivateProfileStringW(L"DlssNr", L"LegacyFsrUpscale", L"true", value, 32, ini.c_str());
        const bool upscale = _wcsicmp(value, L"false") != 0;
        GetPrivateProfileStringW(Section, L"RenderScale", L"", value, 32, ini.c_str());
        const float read = static_cast<float>(_wtof(value));
        scale = fsr && upscale && read >= 1.05f && read <= 4.f ? read : 1.f;
    }
    return scale;
}
bool Active() { return hooked && !failed && scale > 1.f && gameWidth && gameHeight && realWidth && realHeight; }
UINT Scaled(UINT size) { return (std::max)(1u, static_cast<UINT>(size / scale + 0.5f)); }
// DXGI resolves each zero axis independently from the window's client area. Never invent a
// dimension for a missing/minimized window; the original DXGI call must decide that case.
bool WindowSize(HWND window, UINT& width, UINT& height)
{
    if (width && height)
        return true;
    RECT client {};
    if (!window || !GetClientRect(window, &client) || (!width && client.right <= client.left) ||
        (!height && client.bottom <= client.top))
        return false;
    if (!width)
        width = static_cast<UINT>(client.right - client.left);
    if (!height)
        height = static_cast<UINT>(client.bottom - client.top);
    return true;
}
void Sizes(UINT width, UINT height)
{
    gameWidth = width;
    gameHeight = height;
    realWidth = Scaled(width);
    realHeight = Scaled(height);
}
void Mark(ID3D11Resource* resource)
{
    const BYTE one = 1;
    if (resource)
        resource->SetPrivateData(Tag, 1, &one);
}
bool Marked(ID3D11View* view)
{
    if (!view)
        return false;
    ComPtr<ID3D11Resource> resource;
    view->GetResource(&resource);
    BYTE value = 0;
    UINT size = 1;
    return resource && resource->GetPrivateData(Tag, &size, &value) == S_OK && value == 1;
}
bool MarkedResource(ID3D11Resource* resource)
{
    BYTE value = 0;
    UINT size = 1;
    return resource && resource->GetPrivateData(Tag, &size, &value) == S_OK && value == 1;
}
// Diagnostics: a 2D texture's size, 0x0 for anything else.
void SizeOf(ID3D11Resource* resource, UINT& width, UINT& height)
{
    width = height = 0;
    D3D11_RESOURCE_DIMENSION kind {};
    if (!resource)
        return;
    resource->GetType(&kind);
    if (kind != D3D11_RESOURCE_DIMENSION_TEXTURE2D)
        return;
    D3D11_TEXTURE2D_DESC d {};
    static_cast<ID3D11Texture2D*>(resource)->GetDesc(&d);
    width = d.Width;
    height = d.Height;
}
std::string Describe(ID3D11Resource* resource)
{
    if (!resource)
        return "none";
    D3D11_RESOURCE_DIMENSION kind {};
    resource->GetType(&kind);
    if (kind != D3D11_RESOURCE_DIMENSION_TEXTURE2D)
        return "not a 2D texture";
    D3D11_TEXTURE2D_DESC d {};
    static_cast<ID3D11Texture2D*>(resource)->GetDesc(&d);
    char b[160];
    std::snprintf(b, sizeof b, "%ux%u format %u bind 0x%x samples %u mips %u%s", d.Width, d.Height,
                  static_cast<unsigned>(d.Format), d.BindFlags, d.SampleDesc.Count, d.MipLevels,
                  MarkedResource(resource) ? " (made smaller)" : "");
    return b;
}
// Diagnostics: a game-size render target this layer did not make smaller, each one once.
void NoteTarget(ID3D11RenderTargetView* target)
{
    if (!target)
        return;
    ComPtr<ID3D11Resource> resource;
    target->GetResource(&resource);
    if (!resource || MarkedResource(resource.Get()))
        return;
    UINT width = 0, height = 0;
    SizeOf(resource.Get(), width, height);
    if (width != gameWidth || height != gameHeight)
        return;
    {
        std::lock_guard guard(seenLock);
        if (fullTargetsSeen.size() >= 40 || !fullTargetsSeen.insert(resource.Get()).second)
            return;
    }
    Log("virtual resolution diag: drawing into a %s texture that was NOT made smaller (created before the hooks, "
        "or outside the rules); a smaller source read at pixel positions lands in its top-left corner",
        Describe(resource.Get()).c_str());
}
// Diagnostics: a copy between a smaller texture and a game-size one (sizes differ, one side made smaller).
void NoteCrossing(const char* what, ID3D11Resource* destination, ID3D11Resource* source)
{
    if (MarkedResource(destination) == MarkedResource(source))
        return;
    UINT dw = 0, dh = 0, sw = 0, sh = 0;
    SizeOf(destination, dw, dh);
    SizeOf(source, sw, sh);
    if ((dw == sw && dh == sh) || ++crossings > 40)
        return;
    Log("virtual resolution diag: %s from %s into %s", what, Describe(source).c_str(), Describe(destination).c_str());
}
// Applied scaled while a smaller target is bound. what: 1 viewports, 2 scissors, 3 both.
void Apply(ID3D11DeviceContext* c, State& s, int what)
{
    const int k = Class(c);
    ID3D11RenderTargetView* target = nullptr;
    ID3D11DepthStencilView* depth = nullptr;
    c->OMGetRenderTargets(1, &target, &depth);
    const bool smaller = Marked(target) || (!target && Marked(depth));
    if (!smaller && (what & 1))
        NoteTarget(target);
    if (target)
        target->Release();
    if (depth)
        depth->Release();
    const float sx = smaller ? static_cast<float>(realWidth) / gameWidth : 1.f;
    const float sy = smaller ? static_cast<float>(realHeight) / gameHeight : 1.f;
    if ((what & 1) && s.viewportCount)
    {
        D3D11_VIEWPORT v[Slots];
        for (UINT i = 0; i < s.viewportCount; ++i)
        {
            v[i] = s.viewports[i];
            // Already the smaller size: the game took it from a texture's own description, not from its mode.
            if (smaller && v[i].TopLeftX == 0.f && v[i].TopLeftY == 0.f && v[i].Width == float(realWidth) &&
                v[i].Height == float(realHeight))
            {
                if (++realSized == 1)
                    Log("virtual resolution: a viewport already %ux%u is left as it is", realWidth, realHeight);
                continue;
            }
            v[i].TopLeftX *= sx;
            v[i].TopLeftY *= sy;
            v[i].Width *= sx;
            v[i].Height *= sy;
        }
        std::memcpy(s.appliedViewports, v, sizeof(D3D11_VIEWPORT) * s.viewportCount);
        setViewports[k](c, s.viewportCount, v);
    }
    if ((what & 2) && s.scissorCount)
    {
        D3D11_RECT r[Slots];
        for (UINT i = 0; i < s.scissorCount; ++i)
        {
            const D3D11_RECT& g = s.scissors[i];
            if (smaller && g.left == 0 && g.top == 0 && g.right == static_cast<LONG>(realWidth) &&
                g.bottom == static_cast<LONG>(realHeight))
            {
                r[i] = g;
                continue;
            }
            r[i].left = static_cast<LONG>(std::floor(g.left * sx));
            r[i].top = static_cast<LONG>(std::floor(g.top * sy));
            r[i].right = static_cast<LONG>(std::ceil(g.right * sx));
            r[i].bottom = static_cast<LONG>(std::ceil(g.bottom * sy));
        }
        std::memcpy(s.appliedScissors, r, sizeof(D3D11_RECT) * s.scissorCount);
        setScissors[k](c, s.scissorCount, r);
    }
}
// A viewport read back is the one that was set, not the scaled one: whoever saves and restores it (the game, an
// overlay, this proxy's own depth copy) would otherwise have it scaled a second time on the way back in.
void STDMETHODCALLTYPE HookGetViewports(ID3D11DeviceContext* c, UINT* count, D3D11_VIEWPORT* v)
{
    getViewports[Class(c)](c, count, v);
    if (!Active() || !count || !v)
        return;
    State& s = Of(c);
    if (!s.viewportCount || *count < s.viewportCount ||
        std::memcmp(v, s.appliedViewports, sizeof(D3D11_VIEWPORT) * s.viewportCount) != 0)
        return; // changed behind this layer (ClearState, a command list): D3D11's answer stands
    std::memcpy(v, s.viewports, sizeof(D3D11_VIEWPORT) * s.viewportCount);
    if (++readBacks == 1)
        Log("virtual resolution: a viewport read back is answered at the game's size");
}
void STDMETHODCALLTYPE HookGetScissors(ID3D11DeviceContext* c, UINT* count, D3D11_RECT* r)
{
    getScissors[Class(c)](c, count, r);
    if (!Active() || !count || !r)
        return;
    State& s = Of(c);
    if (!s.scissorCount || *count < s.scissorCount ||
        std::memcmp(r, s.appliedScissors, sizeof(D3D11_RECT) * s.scissorCount) != 0)
        return;
    std::memcpy(r, s.scissors, sizeof(D3D11_RECT) * s.scissorCount);
}
HRESULT STDMETHODCALLTYPE HookCreateTexture2D(ID3D11Device* device, const D3D11_TEXTURE2D_DESC* desc,
                                              const D3D11_SUBRESOURCE_DATA* data, ID3D11Texture2D** out)
{
    // Only what the game sizes after its backbuffer and fills on the GPU: targets, depth, full-screen copies.
    if (!Active() || !desc || data || !out || desc->Width != gameWidth || desc->Height != gameHeight ||
        desc->Usage != D3D11_USAGE_DEFAULT || desc->CPUAccessFlags != 0 || desc->ArraySize != 1)
    {
        if (Active() && desc && desc->Width == gameWidth && desc->Height == gameHeight && ++keptFull <= 40)
            Log("virtual resolution diag: a %ux%u texture (format %u, bind 0x%x) kept at full size: %s", desc->Width,
                desc->Height, static_cast<unsigned>(desc->Format), desc->BindFlags,
                data ? "it comes with initial data" : desc->Usage != D3D11_USAGE_DEFAULT ? "its usage is not DEFAULT" :
                desc->CPUAccessFlags ? "the CPU reads or writes it" : desc->ArraySize != 1 ? "it is an array" :
                "no output pointer");
        return createTexture2D(device, desc, data, out);
    }
    D3D11_TEXTURE2D_DESC smaller = *desc;
    smaller.Width = realWidth;
    smaller.Height = realHeight;
    const HRESULT result = createTexture2D(device, &smaller, nullptr, out);
    if (SUCCEEDED(result) && *out)
    {
        Mark(*out);
        if (++madeSmaller <= 40)
            Log("virtual resolution: a %ux%u texture (format %u, bind 0x%x, samples %u) made %ux%u", desc->Width,
                desc->Height, static_cast<unsigned>(desc->Format), desc->BindFlags, desc->SampleDesc.Count, realWidth,
                realHeight);
    }
    return result;
}
void STDMETHODCALLTYPE HookSetViewports(ID3D11DeviceContext* c, UINT count, const D3D11_VIEWPORT* v)
{
    if (!Active() || (count && !v) || count > Slots)
        return setViewports[Class(c)](c, count, v);
    State& s = Of(c);
    s.viewportCount = count;
    for (UINT i = 0; i < count; ++i)
        s.viewports[i] = v[i];
    if (!count)
        return setViewports[Class(c)](c, count, v);
    Apply(c, s, 1);
}
void STDMETHODCALLTYPE HookSetScissors(ID3D11DeviceContext* c, UINT count, const D3D11_RECT* r)
{
    if (!Active() || (count && !r) || count > Slots)
        return setScissors[Class(c)](c, count, r);
    State& s = Of(c);
    s.scissorCount = count;
    for (UINT i = 0; i < count; ++i)
        s.scissors[i] = r[i];
    if (!count)
        return setScissors[Class(c)](c, count, r);
    Apply(c, s, 2);
}
void STDMETHODCALLTYPE HookSetTargets(ID3D11DeviceContext* c, UINT count, ID3D11RenderTargetView* const* targets,
                                      ID3D11DepthStencilView* depth)
{
    setTargets[Class(c)](c, count, targets, depth);
    if (Active())
        Apply(c, Of(c), 3);
}
void STDMETHODCALLTYPE HookSetTargetsUavs(ID3D11DeviceContext* c, UINT count, ID3D11RenderTargetView* const* targets,
                                          ID3D11DepthStencilView* depth, UINT start, UINT uavs,
                                          ID3D11UnorderedAccessView* const* views, const UINT* initial)
{
    setTargetsUavs[Class(c)](c, count, targets, depth, start, uavs, views, initial);
    if (Active())
        Apply(c, Of(c), 3);
}
void STDMETHODCALLTYPE HookCopyRegion(ID3D11DeviceContext* c, ID3D11Resource* destination, UINT dsub, UINT x, UINT y,
                                      UINT z, ID3D11Resource* source, UINT ssub, const D3D11_BOX* box)
{
    if (Active())
        NoteCrossing(box ? "CopySubresourceRegion (with a box)" : "CopySubresourceRegion (whole)", destination, source);
    copyRegion[Class(c)](c, destination, dsub, x, y, z, source, ssub, box);
}
void STDMETHODCALLTYPE HookCopyWhole(ID3D11DeviceContext* c, ID3D11Resource* destination, ID3D11Resource* source)
{
    if (Active())
        NoteCrossing("CopyResource", destination, source);
    copyWhole[Class(c)](c, destination, source);
}
void STDMETHODCALLTYPE HookResolve(ID3D11DeviceContext* c, ID3D11Resource* destination, UINT dsub,
                                   ID3D11Resource* source, UINT ssub, DXGI_FORMAT format)
{
    if (Active())
        NoteCrossing("ResolveSubresource", destination, source);
    resolve[Class(c)](c, destination, dsub, source, ssub, format);
}
// The game is told the size it asked for.
HRESULT STDMETHODCALLTYPE HookSwapDesc(IDXGISwapChain* swap, DXGI_SWAP_CHAIN_DESC* desc)
{
    const HRESULT result = swapDesc(swap, desc);
    if (SUCCEEDED(result) && desc && Active() && swap == chain && !inPresent && desc->BufferDesc.Width == realWidth &&
        desc->BufferDesc.Height == realHeight)
    {
        desc->BufferDesc.Width = gameWidth;
        desc->BufferDesc.Height = gameHeight;
    }
    return result;
}
// A slot may already hold one of this proxy's own table hooks; the method behind it is what gets detoured.
void* Method(void** table, unsigned index, void* known)
{
    void* address = table[index];
    HMODULE owner = nullptr, mine = nullptr;
    GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                       static_cast<LPCWSTR>(address), &owner);
    GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                       reinterpret_cast<LPCWSTR>(&Method), &mine);
    return owner == mine && known ? known : address;
}
template <class F> bool Detour(void* method, F hook, F& original)
{
    return method && MH_CreateHook(method, reinterpret_cast<void*>(hook), reinterpret_cast<void**>(&original)) == MH_OK &&
           MH_EnableHook(method) == MH_OK;
}
// Once, for the first D3D11 swap chain made while RenderScale asks for it.
bool Install(IUnknown* deviceUnknown, void* knownTargets, void* knownTargetsUavs)
{
    if (failed)
        return false;
    ComPtr<ID3D11Device> device;
    ComPtr<ID3D11DeviceContext> context;
    if (FAILED(deviceUnknown->QueryInterface(IID_PPV_ARGS(&device))))
        return false; // D3D10: not covered yet
    device->GetImmediateContext(&context);
    if (hooked)
    {
        // Another device of the game: the same methods, its own immediate context.
        immediate = context.Get();
        std::lock_guard guard(statesLock);
        states.clear();
        return true;
    }
    const MH_STATUS started = MH_Initialize();
    auto deviceTable = *reinterpret_cast<void***>(device.Get());
    auto contextTable = *reinterpret_cast<void***>(context.Get());
    bool ok = (started == MH_OK || started == MH_ERROR_ALREADY_INITIALIZED) &&
              Detour(Method(deviceTable, 5, nullptr), HookCreateTexture2D, createTexture2D) &&
              Detour(Method(contextTable, 44, nullptr), HookSetViewports, setViewports[0]) &&
              Detour(Method(contextTable, 45, nullptr), HookSetScissors, setScissors[0]) &&
              Detour(Method(contextTable, 95, nullptr), HookGetViewports, getViewports[0]) &&
              Detour(Method(contextTable, 96, nullptr), HookGetScissors, getScissors[0]) &&
              Detour(Method(contextTable, 33, knownTargets), HookSetTargets, setTargets[0]) &&
              Detour(Method(contextTable, 34, knownTargetsUavs), HookSetTargetsUavs, setTargetsUavs[0]) &&
              Detour(Method(contextTable, 46, nullptr), HookCopyRegion, copyRegion[0]) &&
              Detour(Method(contextTable, 47, nullptr), HookCopyWhole, copyWhole[0]) &&
              Detour(Method(contextTable, 57, nullptr), HookResolve, resolve[0]);
    setViewports[1] = setViewports[0];
    setScissors[1] = setScissors[0];
    getViewports[1] = getViewports[0];
    getScissors[1] = getScissors[0];
    setTargets[1] = setTargets[0];
    setTargetsUavs[1] = setTargetsUavs[0];
    copyRegion[1] = copyRegion[0];
    copyWhole[1] = copyWhole[0];
    resolve[1] = resolve[0];
    // Games that record their frame on deferred contexts (command lists): the same methods there.
    ComPtr<ID3D11DeviceContext> probe;
    unsigned own = 0;
    if (ok && SUCCEEDED(device->CreateDeferredContext(0, &probe)) && probe)
    {
        auto table = *reinterpret_cast<void***>(probe.Get());
        if (table != contextTable)
        {
            // A method the two kinds share is already detoured; one of its own gets its own detour.
            const auto other = [&](unsigned index, auto hook, auto& original, void* first) {
                void* method = table[index];
                if (method == first)
                    return true;
                const MH_STATUS made = MH_CreateHook(method, reinterpret_cast<void*>(hook),
                                                     reinterpret_cast<void**>(&original));
                if (made == MH_ERROR_ALREADY_CREATED)
                    return true;
                ++own;
                return made == MH_OK && MH_EnableHook(method) == MH_OK;
            };
            ok = other(44, HookSetViewports, setViewports[1], Method(contextTable, 44, nullptr)) &&
                 other(45, HookSetScissors, setScissors[1], Method(contextTable, 45, nullptr)) &&
                 other(95, HookGetViewports, getViewports[1], Method(contextTable, 95, nullptr)) &&
                 other(96, HookGetScissors, getScissors[1], Method(contextTable, 96, nullptr)) &&
                 other(33, HookSetTargets, setTargets[1], Method(contextTable, 33, knownTargets)) &&
                 other(34, HookSetTargetsUavs, setTargetsUavs[1], Method(contextTable, 34, knownTargetsUavs)) &&
                 other(46, HookCopyRegion, copyRegion[1], Method(contextTable, 46, nullptr)) &&
                 other(47, HookCopyWhole, copyWhole[1], Method(contextTable, 47, nullptr)) &&
                 other(57, HookResolve, resolve[1], Method(contextTable, 57, nullptr));
            deferredTable = table;
        }
    }
    if (!ok)
    {
        // Half a set of detours would draw wrong: everything stays as the game asked.
        MH_DisableHook(MH_ALL_HOOKS);
        failed = true;
        Log("virtual resolution: the D3D11 methods could not be detoured; the game renders at its own size");
        return false;
    }
    Log("virtual resolution: methods detoured; deferred contexts %s (%u methods of their own)",
        !probe ? "not available" : deferredTable ? "have their own table" : "share the immediate context's table", own);
    immediate = context.Get();
    hooked = true;
    return true;
}
} // namespace virt

bool Bridged(IDXGISwapChain* swap, UINT interval, UINT flags)
{
    if (inPresent || (flags & DXGI_PRESENT_TEST))
        return false;
    std::lock_guard guard(lock);
    ComPtr<IUnknown> device;
    DXGI_SWAP_CHAIN_DESC desc {};
    // A frame latency object is signalled by the swap chain's own Present, which the game would then wait for forever.
    if (FAILED(swap->GetDevice(IID_PPV_ARGS(&device))) || FAILED(swap->GetDesc(&desc)) ||
        (desc.Flags & DXGI_SWAP_CHAIN_FLAG_FRAME_LATENCY_WAITABLE_OBJECT))
        return false;
    // A new swap chain at the address of one the game released: the copy belongs to the old device.
    const bool changedOwner = bridge.stage.owner && bridge.stage.owner.Get() != device.Get();
    ComPtr<IDXGISurface> back;
    if (FAILED(swap->GetBuffer(0, IID_PPV_ARGS(&back))))
        return false;
    bridge.SetInterval(swap, interval);
    inPresent = true;
    const bool done = bridge.Present(swap, back.Get(), nullptr, nullptr, changedOwner);
    inPresent = false;
    bridgeDeferred = bridge.deferred;
    if (!done && !bridgeDeferred)
        ++status.native;
    return done;
}

HRESULT STDMETHODCALLTYPE HookPresent(IDXGISwapChain* swap, UINT interval, UINT flags)
{
    nativePresentKey = {};
    bridgeDeferred = false;
    if (Bridged(swap, interval, flags))
        return S_OK;
    if (bridgeDeferred) return DXGI_ERROR_WAS_STILL_DRAWING;
    const bool outer = !inPresent;
    inPresent = true;
    const HRESULT result = TimedNativePresent([&] { return present(swap, interval, flags); });
    inPresent = !outer;
    return result;
}
HRESULT STDMETHODCALLTYPE HookPresent1(IDXGISwapChain1* swap, UINT interval, UINT flags,
                                       const DXGI_PRESENT_PARAMETERS* parameters)
{
    nativePresentKey = {};
    bridgeDeferred = false;
    if (Bridged(swap, interval, flags))
        return S_OK;
    if (bridgeDeferred) return DXGI_ERROR_WAS_STILL_DRAWING;
    const bool outer = !inPresent;
    inPresent = true;
    const HRESULT result = TimedNativePresent([&] { return present1(swap, interval, flags, parameters); });
    inPresent = !outer;
    return result;
}
HWND WindowOf(IDXGISwapChain* swap)
{
    HWND focus = nullptr;
    return Dxgi::Window(swap, focus);
}
// A fullscreen swap chain owns the display, and the host's swap chain on its window would never be seen: the swap
// chain stays windowed and its window becomes a borderless one over the monitor (bridge.h, Restyle), which the game
// is told is fullscreen. [DxgiX86] ForceWindowed=0 opts out.
HRESULT STDMETHODCALLTYPE HookSetFullscreen(IDXGISwapChain* swap, BOOL fullscreen, IDXGIOutput* output)
{
    if (!Setting(L"ForceWindowed", true))
        return setFullscreen(swap, fullscreen, output);
    std::lock_guard guard(lock);
    Restyle(WindowOf(swap), nullptr, fullscreen != FALSE);
    return S_OK;
}
HRESULT STDMETHODCALLTYPE HookGetFullscreen(IDXGISwapChain* swap, BOOL* fullscreen, IDXGIOutput** target)
{
    const HRESULT result = getFullscreen(swap, fullscreen, target);
    std::lock_guard guard(lock);
    if (SUCCEEDED(result) && borderlessFor && borderlessFor == WindowOf(swap))
    {
        if (fullscreen)
            *fullscreen = TRUE;
        if (target && !*target)
            swap->GetContainingOutput(target);
    }
    return result;
}
// A mode change of a fullscreen game would size the borderless window down.
HRESULT STDMETHODCALLTYPE HookResizeTarget(IDXGISwapChain* swap, const DXGI_MODE_DESC* mode)
{
    {
        std::lock_guard guard(lock);
        if (borderlessFor && borderlessFor == WindowOf(swap))
            return S_OK;
    }
    return resizeTarget(swap, mode);
}
// The copy follows the back buffer's size on its own; one the host has is dropped before the buffers go.
HRESULT STDMETHODCALLTYPE HookResize(IDXGISwapChain* swap, UINT count, UINT width, UINT height, DXGI_FORMAT format,
                                     UINT flags)
{
    {
        std::lock_guard guard(lock);
        if (swap == bridge.device)
            bridge.Drop();
    }
    // Keep following this chain even if a previous unresolved resize invalidated its mapping.
    if (virt::hooked && !virt::failed && virt::scale > 1.f && swap == virt::chain)
    {
        UINT gameWidth = width, gameHeight = height;
        if (!virt::WindowSize(width && height ? nullptr : WindowOf(swap), gameWidth, gameHeight))
        {
            const HRESULT result = resizeBuffers(swap, count, width, height, format, flags);
            if (SUCCEEDED(result))
            {
                // DXGI accepted dimensions we could not resolve: stale sizes must not scale new resources.
                virt::gameWidth = virt::gameHeight = virt::realWidth = virt::realHeight = 0;
                Log("virtual resolution: unresolved window size; mapping disabled until a valid resize");
            }
            return result;
        }
        const HRESULT result = resizeBuffers(swap, count, virt::Scaled(gameWidth), virt::Scaled(gameHeight), format, flags);
        if (SUCCEEDED(result))
        {
            // Publish only after DXGI has replaced the buffers. A failure leaves the old mapping intact.
            virt::Sizes(gameWidth, gameHeight);
            Log("virtual resolution: the game resizes to %ux%u; the buffers become %ux%u", gameWidth, gameHeight,
                virt::realWidth, virt::realHeight);
            ComPtr<ID3D11Texture2D> back;
            if (SUCCEEDED(swap->GetBuffer(0, IID_PPV_ARGS(&back))))
                virt::Mark(back.Get());
        }
        return result;
    }
    return resizeBuffers(swap, count, width, height, format, flags);
}

void HookSwapChain(IDXGISwapChain* swap)
{
    std::lock_guard guard(lock);
    auto table = *reinterpret_cast<void***>(swap);
    Hook(&table[8], reinterpret_cast<void*>(HookPresent), reinterpret_cast<void**>(&present));
    Hook(&table[10], reinterpret_cast<void*>(HookSetFullscreen), reinterpret_cast<void**>(&setFullscreen));
    Hook(&table[11], reinterpret_cast<void*>(HookGetFullscreen), reinterpret_cast<void**>(&getFullscreen));
    Hook(&table[13], reinterpret_cast<void*>(HookResize), reinterpret_cast<void**>(&resizeBuffers));
    if (virt::Scale() > 1.f)
        Hook(&table[12], reinterpret_cast<void*>(virt::HookSwapDesc), reinterpret_cast<void**>(&virt::swapDesc));
    Hook(&table[14], reinterpret_cast<void*>(HookResizeTarget), reinterpret_cast<void**>(&resizeTarget));
    ComPtr<IDXGISwapChain1> swap1;
    if (SUCCEEDED(swap->QueryInterface(IID_PPV_ARGS(&swap1))))
        Hook(&(*reinterpret_cast<void***>(swap1.Get()))[22], reinterpret_cast<void*>(HookPresent1),
             reinterpret_cast<void**>(&present1));
}
// Only swap chains of D3D10 and D3D11 devices; a D3D12 queue's is left as it is.
bool Bridgeable(IUnknown* device)
{
    ComPtr<ID3D10Device> d3d10;
    ComPtr<ID3D11Device> d3d11;
    return device && (SUCCEEDED(device->QueryInterface(IID_PPV_ARGS(&d3d11))) ||
                      SUCCEEDED(device->QueryInterface(IID_PPV_ARGS(&d3d10))));
}
HRESULT STDMETHODCALLTYPE HookCreateSwapChain(IDXGIFactory* factory, IUnknown* device, DXGI_SWAP_CHAIN_DESC* desc,
                                              IDXGISwapChain** out)
{
    if (!Bridgeable(device) || !desc)
        return createSwapChain(factory, device, desc, out);
    DXGI_SWAP_CHAIN_DESC local = *desc;
    const bool borderless = !local.Windowed && Setting(L"ForceWindowed", true);
    if (borderless)
    {
        local.Windowed = TRUE;
        local.BufferDesc.RefreshRate = {};
        Log("fullscreen %ux%u swap chain requested; windowed and borderless so the host's swap chain is visible",
            local.BufferDesc.Width, local.BufferDesc.Height);
    }
    // Virtual resolution: on a D3D11 device. Not tied to a fullscreen request: BO2 makes its swap chain windowed and
    // goes fullscreen afterwards; either way the window keeps the size the game asked for and the host fills it.
    bool smaller = false;
    UINT gameWidth = local.BufferDesc.Width, gameHeight = local.BufferDesc.Height;
    Log("virtual resolution (test 12): [DxgiX86] RenderScale read as %.2f (1.00 = off), swap chain asked at %ux%u", virt::Scale(),
        local.BufferDesc.Width, local.BufferDesc.Height);
    if (virt::Scale() > 1.f && virt::WindowSize(local.OutputWindow, gameWidth, gameHeight) &&
        virt::Install(device, reinterpret_cast<void*>(omSetTargets), reinterpret_cast<void*>(omSetTargetsUavs)))
    {
        local.BufferDesc.Width = virt::Scaled(gameWidth);
        local.BufferDesc.Height = virt::Scaled(gameHeight);
        smaller = true;
    }
    const HRESULT result = createSwapChain(factory, device, &local, out);
    if (smaller)
    {
        if (SUCCEEDED(result) && out && *out)
        {
            virt::Sizes(gameWidth, gameHeight);
            virt::chain = *out;
            Log("virtual resolution: the game asked for %ux%u; scale %.2f, it renders at %ux%u", gameWidth,
                gameHeight, virt::scale, virt::realWidth, virt::realHeight);
            ComPtr<ID3D11Texture2D> back;
            if (SUCCEEDED((*out)->GetBuffer(0, IID_PPV_ARGS(&back))))
                virt::Mark(back.Get());
        }
        else
        {
            Log("virtual resolution: the smaller swap chain was not made (%08lX)", result);
        }
    }
    if (SUCCEEDED(result) && out && *out)
    {
        HookSwapChain(*out);
        if (borderless)
        {
            std::lock_guard guard(lock);
            Restyle(local.OutputWindow, nullptr, true);
        }
    }
    return result;
}
HRESULT STDMETHODCALLTYPE HookCreateSwapChainForHwnd(IDXGIFactory2* factory, IUnknown* device, HWND window,
                                                     const DXGI_SWAP_CHAIN_DESC1* desc,
                                                     const DXGI_SWAP_CHAIN_FULLSCREEN_DESC* fullscreen,
                                                     IDXGIOutput* output, IDXGISwapChain1** out)
{
    if (!Bridgeable(device))
        return createSwapChainForHwnd(factory, device, window, desc, fullscreen, output, out);
    DXGI_SWAP_CHAIN_FULLSCREEN_DESC local {};
    const bool borderless = fullscreen && !fullscreen->Windowed && Setting(L"ForceWindowed", true);
    if (borderless)
    {
        local = *fullscreen;
        local.Windowed = TRUE;
        fullscreen = &local;
        Log("fullscreen swap chain requested; windowed and borderless so the host's swap chain is visible");
    }
    DXGI_SWAP_CHAIN_DESC1 smallerDesc {};
    bool smaller = false;
    UINT gameWidth = 0, gameHeight = 0;
    if (desc)
    {
        smallerDesc = *desc;
        gameWidth = desc->Width;
        gameHeight = desc->Height;
        Log("virtual resolution (test 12): [DxgiX86] RenderScale read as %.2f (1.00 = off), swap chain (for a window) asked at %ux%u",
            virt::Scale(), smallerDesc.Width, smallerDesc.Height);
        if (virt::Scale() > 1.f && virt::WindowSize(window, gameWidth, gameHeight) &&
            virt::Install(device, reinterpret_cast<void*>(omSetTargets), reinterpret_cast<void*>(omSetTargetsUavs)))
        {
            smallerDesc.Width = virt::Scaled(gameWidth);
            smallerDesc.Height = virt::Scaled(gameHeight);
            desc = &smallerDesc;
            smaller = true;
        }
    }
    const HRESULT result = createSwapChainForHwnd(factory, device, window, desc, fullscreen, output, out);
    if (smaller)
    {
        if (SUCCEEDED(result) && out && *out)
        {
            virt::Sizes(gameWidth, gameHeight);
            virt::chain = *out;
            Log("virtual resolution: the game asked for %ux%u; scale %.2f, it renders at %ux%u", gameWidth,
                gameHeight, virt::scale, virt::realWidth, virt::realHeight);
            ComPtr<ID3D11Texture2D> back;
            if (SUCCEEDED((*out)->GetBuffer(0, IID_PPV_ARGS(&back))))
                virt::Mark(back.Get());
        }
        else
        {
            Log("virtual resolution: the smaller swap chain was not made (%08lX)", result);
        }
    }
    if (SUCCEEDED(result) && out && *out)
    {
        HookSwapChain(*out);
        if (borderless)
        {
            std::lock_guard guard(lock);
            Restyle(window, nullptr, true);
        }
    }
    return result;
}
void HookFactory(void* object)
{
    std::lock_guard guard(lock);
    if (!Setting(L"Enabled", true))
        return;
    auto factory = static_cast<IUnknown*>(object);
    auto table = *reinterpret_cast<void***>(factory);
    Hook(&table[10], reinterpret_cast<void*>(HookCreateSwapChain), reinterpret_cast<void**>(&createSwapChain));
    ComPtr<IDXGIFactory2> factory2;
    if (SUCCEEDED(factory->QueryInterface(IID_PPV_ARGS(&factory2))))
        Hook(&(*reinterpret_cast<void***>(factory2.Get()))[15], reinterpret_cast<void*>(HookCreateSwapChainForHwnd),
             reinterpret_cast<void**>(&createSwapChainForHwnd));
}
} // namespace

extern "C" HRESULT WINAPI _CreateDXGIFactory(REFIID riid, void** out)
{
    auto fn = reinterpret_cast<decltype(&CreateDXGIFactory)>(SystemProc("CreateDXGIFactory"));
    const HRESULT result = fn ? fn(riid, out) : E_FAIL;
    if (SUCCEEDED(result) && out && *out)
        HookFactory(*out);
    return result;
}
extern "C" HRESULT WINAPI _CreateDXGIFactory1(REFIID riid, void** out)
{
    auto fn = reinterpret_cast<decltype(&CreateDXGIFactory1)>(SystemProc("CreateDXGIFactory1"));
    const HRESULT result = fn ? fn(riid, out) : E_FAIL;
    if (SUCCEEDED(result) && out && *out)
        HookFactory(*out);
    return result;
}
extern "C" HRESULT WINAPI _CreateDXGIFactory2(UINT flags, REFIID riid, void** out)
{
    using Create2 = HRESULT(WINAPI*)(UINT, REFIID, void**);
    auto fn = reinterpret_cast<Create2>(SystemProc("CreateDXGIFactory2"));
    const HRESULT result = fn ? fn(flags, riid, out) : E_FAIL;
    if (SUCCEEDED(result) && out && *out)
        HookFactory(*out);
    return result;
}

// Every other export goes to the system dxgi.dll as it is: a thunk that finds the function on its first call and
// jumps to it with the caller's stack untouched.
namespace
{
const char* const forwarded[] = {
    "ApplyCompatResolutionQuirking",
    "CompatString",
    "CompatValue",
    "DXGID3D10CreateDevice",
    "DXGID3D10CreateLayeredDevice",
    "DXGID3D10GetLayeredDeviceSize",
    "DXGID3D10RegisterLayers",
    "DXGIDeclareAdapterRemovalSupport",
    "DXGIDisableVBlankVirtualization",
    "DXGIDumpJournal",
    "DXGIGetDebugInterface1",
    "DXGIReportAdapterConfiguration",
    "PIXBeginCapture",
    "PIXEndCapture",
    "PIXGetCaptureState",
    "SetAppCompatStringPointer",
    "UpdateHMDEmulationStatus",
};
FARPROC targets[std::size(forwarded)] {};
} // namespace
extern "C" FARPROC __stdcall ForwardTarget(unsigned index)
{
    if (!targets[index])
        targets[index] = SystemProc(forwarded[index]);
    return targets[index];
}
#if defined(_MSC_VER)
#define FORWARD(index, name)                                                                                           \
    extern "C" __declspec(naked) void Forward_##name() { __asm push index __asm call ForwardTarget __asm jmp eax }
#else
// GCC (i686 MinGW): the same thunk as top-level assembly. ForwardTarget is __stdcall and pops its argument.
#define FORWARD(index, name)                                                                                           \
    extern "C" void Forward_##name();                                                                                  \
    asm(".text\n.globl _Forward_" #name "\n_Forward_" #name ":\n\tpushl $" #index                                  \
        "\n\tcall _ForwardTarget@4\n\tjmp *%eax\n");
#endif
FORWARD(0, ApplyCompatResolutionQuirking)
FORWARD(1, CompatString)
FORWARD(2, CompatValue)
FORWARD(3, DXGID3D10CreateDevice)
FORWARD(4, DXGID3D10CreateLayeredDevice)
FORWARD(5, DXGID3D10GetLayeredDeviceSize)
FORWARD(6, DXGID3D10RegisterLayers)
FORWARD(7, DXGIDeclareAdapterRemovalSupport)
FORWARD(8, DXGIDisableVBlankVirtualization)
FORWARD(9, DXGIDumpJournal)
FORWARD(10, DXGIGetDebugInterface1)
FORWARD(11, DXGIReportAdapterConfiguration)
FORWARD(12, PIXBeginCapture)
FORWARD(13, PIXEndCapture)
FORWARD(14, PIXGetCaptureState)
FORWARD(15, SetAppCompatStringPointer)
FORWARD(16, UpdateHMDEmulationStatus)
