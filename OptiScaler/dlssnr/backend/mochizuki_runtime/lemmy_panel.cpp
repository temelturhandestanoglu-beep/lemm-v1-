// Lemmylevni Edition's in-game panel: see lemmy_panel.hpp.
#include <cstdint>

#include "lemmy_panel.hpp"
#include "lemmy_settings.hpp"

#include "MinHook.h"
#include "imgui.h"
#include "imgui_impl_dx11.h"
#include "imgui_impl_dx12.h"

#include <windows.h>
#include <d3d11_1.h>
#include <d3d12.h>
#include <dxgi1_4.h>

#include <atomic>
#include <cfloat>
#include <cmath>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <algorithm>
#include <map>
#include <memory>
#include <mutex>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

namespace lemmy::panel
{
namespace
{

template <class T> void Release(T*& p)
{
    if (p)
        p->Release();
    p = nullptr;
}

std::atomic<int> g_network { -1 };
std::atomic<uint32_t> g_passes { 0 };
std::atomic<float> g_ms { 0.f }, g_p95 { 0.f };
std::atomic<bool> g_open { false };
std::atomic<bool> g_withOpti { false }; // opened with OptiScaler's menu (Insert): the mouse, not the arrows
std::string g_folder;

// ---- the keyboard and the cursor as they are, under every hook ----
// OptiScaler's menu, while open, answers GetAsyncKeyState with every key up and GetCursorPos with a cursor held still to
// everyone but itself. The panel opened with it (Insert) still needs both, and Insert itself must be seen to close the
// two together. win32u's calls are what user32's wrap.
template <class F> F Win32u(const char* name)
{
    HMODULE m = GetModuleHandleA("win32u.dll");
    if (!m)
        m = LoadLibraryA("win32u.dll");
    return m ? reinterpret_cast<F>(reinterpret_cast<void*>(GetProcAddress(m, name))) : nullptr;
}
bool KeyDown(int vk)
{
    static const auto fn = Win32u<SHORT(WINAPI*)(int)>("NtUserGetAsyncKeyState");
    return ((fn ? fn(vk) : GetAsyncKeyState(vk)) & 0x8000) != 0;
}
// The cursor in the swap chain's back buffer: false when it is not over the window.
bool CursorIn(HWND window, UINT width, UINT height, ImVec2& at)
{
    static const auto fn = Win32u<BOOL(WINAPI*)(CURSORINFO*)>("NtUserGetCursorInfo");
    CURSORINFO ci {};
    ci.cbSize = sizeof ci;
    POINT p {};
    if (fn ? fn(&ci) : GetCursorInfo(&ci))
        p = ci.ptScreenPos;
    else if (!GetCursorPos(&p))
        return false;
    RECT r {};
    if (!window || !ScreenToClient(window, &p) || !GetClientRect(window, &r) || r.right <= 0 || r.bottom <= 0)
        return false;
    at = { float(p.x) * float(width) / float(r.right), float(p.y) * float(height) / float(r.bottom) };
    return p.x >= 0 && p.y >= 0 && p.x < r.right && p.y < r.bottom;
}
bool CursorShown()
{
    CURSORINFO ci {};
    ci.cbSize = sizeof ci;
    return GetCursorInfo(&ci) && (ci.flags & CURSOR_SHOWING) && ci.hCursor;
}

// ---- keys: polled, edges and a repeat for Left/Right ----
struct Keys
{
    bool down[256] = {};
    DWORD since[256] = {};
    DWORD repeated[256] = {};
    // The key went down now (or, held, repeats every 90 ms after 350 ms when `repeat`).
    bool Pressed(int vk, bool repeat = false)
    {
        const bool now = KeyDown(vk);
        const DWORD t = GetTickCount();
        bool hit = false;
        if (now && !down[vk])
        {
            hit = true;
            since[vk] = repeated[vk] = t;
        }
        else if (now && repeat && t - since[vk] > 350 && t - repeated[vk] > 90)
        {
            hit = true;
            repeated[vk] = t;
        }
        down[vk] = now;
        return hit;
    }
};
Keys g_keys;

// ---- the panel's lines ----
enum Row
{
    kNetwork,
    kFast,
    kStrength,
    kMatch,
    kHalo,
    kGlow,
    kWarm,
    kRows
};
int g_row = 0;

std::string Fmt(const char* f, double v)
{
    char b[32];
    std::snprintf(b, sizeof b, f, v);
    return b;
}

// Left (-1) or Right (+1) on a line: the setting written to dlssnr-amd.ini (lemmy::File::Set).
void Change(int row, int dir)
{
    File& file = TheFile();
    const Settings s = file.Current();
    switch (row)
    {
    case kNetwork: // the new model, EXPERIMENTAL, the old model (when its file is there), around
        file.Set("Model", kModelKey[s.Next(dir)]);
        break;
    case kFast:
        file.Set("Fast Passes", s.fast.on ? "0" : "1");
        break;
    case kStrength:
        file.Set("Fast Strength", Fmt("%.2f", std::clamp(s.fast.passes + 0.25f * dir, 1.f, 4.f)));
        break;
    case kMatch:
        file.Set("Fast Match Passes", s.fast.match ? "0" : "1");
        break;
    case kHalo:
        file.Set("Halo Guard", Fmt("%.1f", std::clamp(std::round((s.fast.halo_guard + 0.1f * dir) * 10.f) / 10.f, 0.f, 1.f)));
        break;
    case kGlow:
        file.Set("Glow Guard", Fmt("%.1f", std::clamp(std::round((s.fast.glow_guard + 0.1f * dir) * 10.f) / 10.f, 0.f, 1.f)));
        break;
    case kWarm:
        file.Set("Reset Warm-up", std::to_string(std::clamp(s.warmup + dir, 0, 8)));
        break;
    }
}

// Ctrl+F12 opens and closes the panel; Insert (OptiScaler's menu key) opens and closes it with OptiScaler's menu.
void PollKeys()
{
    const bool ctrl = KeyDown(VK_CONTROL);
    const bool f12 = g_keys.Pressed(VK_F12), insert = g_keys.Pressed(VK_INSERT);
    if (f12 && ctrl)
    {
        g_open = !g_open;
        g_withOpti = false;
        nr::logf("[lemmy] panel %s (Ctrl+F12)", g_open ? "opened" : "closed");
    }
    else if (insert)
    {
        // open from Ctrl+F12 stays open, now with OptiScaler's menu
        const bool open = !(g_open && g_withOpti);
        g_open = open;
        g_withOpti = open;
        nr::logf("[lemmy] panel %s with OptiScaler's menu (Insert)", open ? "opened" : "closed");
    }
    // With OptiScaler's menu its arrows are its own: the panel takes the mouse then.
    if (!g_open || g_withOpti)
        return;
    if (g_keys.Pressed(VK_UP, true))
        g_row = (g_row + kRows - 1) % kRows;
    if (g_keys.Pressed(VK_DOWN, true))
        g_row = (g_row + 1) % kRows;
    if (g_keys.Pressed(VK_LEFT, true))
        Change(g_row, -1);
    if (g_keys.Pressed(VK_RIGHT, true))
        Change(g_row, +1);
}

const char* NetworkName(int n)
{
    return n == 0   ? "CC_SMALL_FP8"
           : n == 1 ? "CC_SMALL_FP8_EXPERIMENTAL"
           : n == 2 ? "CC_SILVER_AARDWOLD (310.8)"
           : n == 3 ? "CC_SILVER_AARDWOLD_INT4_MIXED"
                    : "-";
}

// The mouse for the panel opened with OptiScaler's menu, before NewFrame: the cursor in the back buffer, the left
// button. Its own cursor only over the panel and only when the game shows none (there OptiScaler's, drawn before the
// panel, is covered). Otherwise no mouse at all.
void FeedMouse(const DXGI_SWAP_CHAIN_DESC& desc)
{
    ImGuiIO& io = ImGui::GetIO();
    ImVec2 at;
    const bool mouse = g_withOpti && CursorIn(desc.OutputWindow, desc.BufferDesc.Width, desc.BufferDesc.Height, at);
    io.AddMousePosEvent(mouse ? at.x : -FLT_MAX, mouse ? at.y : -FLT_MAX);
    io.AddMouseButtonEvent(0, mouse && KeyDown(VK_LBUTTON));
    io.MouseDrawCursor = mouse && io.WantCaptureMouse && !CursorShown();
}

void Build(float height)
{
    const Settings s = TheFile().Current();
    const bool mouse = g_withOpti;
    // With OptiScaler's menu (half the screen wide, in the middle) a little smaller: clear of it on the left quarter.
    const float scale = std::max(1.f, height / 1080.f) * (mouse ? 1.f : 1.25f);
    ImGui::GetIO().FontGlobalScale = scale;
    ImGui::SetNextWindowPos({ (mouse ? 16.f : 24.f) * scale, (mouse ? 16.f : 24.f) * scale }, ImGuiCond_Always);
    ImGui::SetNextWindowBgAlpha(0.88f);
    ImGui::Begin("##lemmy", nullptr,
                 ImGuiWindowFlags_NoDecoration | ImGuiWindowFlags_AlwaysAutoResize |
                     (mouse ? ImGuiWindowFlags_NoMove : ImGuiWindowFlags_NoInputs) | ImGuiWindowFlags_NoSavedSettings |
                     ImGuiWindowFlags_NoFocusOnAppearing | ImGuiWindowFlags_NoNav);
    ImGui::TextColored({ 0.55f, 0.85f, 1.f, 1.f }, "%s", kEdition);
    ImGui::TextDisabled("OpenNR mochizuki runtime");
    ImGui::Separator();
    const auto on = [](bool b) { return b ? "On" : "Off"; };
    const char* names[kRows] = { "Network", "Passes (fast)", "Fast strength", "Match real passes", "Halo guard",
                                 "Glow guard", "Reset warm-up" };
    const std::string values[kRows] = {
        kModelLabel[s.Effective()],
        on(s.fast.on),
        Fmt("%.2f", s.fast.passes) + " passes",
        on(s.fast.match),
        Fmt("%.1f", s.fast.halo_guard),
        Fmt("%.1f", s.fast.glow_guard),
        s.warmup ? std::to_string(s.warmup) + " runs" : std::string("Off"),
    };
    // the columns: names, then < value > with the value's widest
    float nameW = 0.f;
    for (const char* n : names)
        nameW = std::max(nameW, ImGui::CalcTextSize(n).x);
    float valueW = 0.f;
    for (const char* m : kModelLabel)
        valueW = std::max(valueW, ImGui::CalcTextSize(m).x);
    const float gap = ImGui::GetStyle().ItemSpacing.x;
    for (int i = 0; i < kRows; ++i)
    {
        const bool sel = !mouse && i == g_row;
        const bool dim = !s.fast.on && (i == kStrength || i == kMatch);
        const ImVec4 col = sel ? ImVec4(1.f, 0.85f, 0.3f, 1.f) : dim ? ImVec4(0.6f, 0.6f, 0.6f, 1.f)
                                                                     : ImVec4(1.f, 1.f, 1.f, 1.f);
        ImGui::PushID(i);
        const float x0 = ImGui::GetCursorPosX();
        if (mouse)
            ImGui::AlignTextToFramePadding(); // the line as tall as its buttons
        ImGui::TextColored(col, "%s %s", sel ? ">" : " ", names[i]);
        const float at = x0 + ImGui::CalcTextSize("> ").x + nameW + 2.f * gap;
        ImGui::SameLine(at);
        if (mouse)
        {
            if (ImGui::Button("<"))
                Change(i, -1);
            ImGui::SameLine();
            ImGui::TextColored(col, "%s", values[i].c_str());
            const float button = ImGui::CalcTextSize("<").x + 2.f * ImGui::GetStyle().FramePadding.x;
            ImGui::SameLine(at + button + gap + valueW + gap);
            if (ImGui::Button(">"))
                Change(i, +1);
        }
        else
            ImGui::TextColored(col, "< %s >", values[i].c_str());
        ImGui::PopID();
    }
    ImGui::Separator();
    const int net = g_network.load();
    ImGui::Text("Running: %s", NetworkName(net));
    if (s.experimental && net == 0)
        ImGui::TextColored({ 1.f, 0.6f, 0.3f, 1.f }, "EXPERIMENTAL not running: see mochizuki_nr.log");
    if (s.original && net >= 0 && net != 2 && net != 3)
        ImGui::TextColored({ 1.f, 0.6f, 0.3f, 1.f }, "Old model not running yet: see mochizuki_nr.log");
    if (!s.oldAvailable)
        ImGui::TextDisabled("Old model (310.8): needs dlssnr-amd\\dlssnr.bin");
    const int fast = nr::fast_applied();
    ImGui::Text("Passes (fast) in this run: %s", fast == 1 ? "on" : fast == 2 ? "not on this frame (log says why)" : "off");
    const uint32_t passes = g_passes.load();
    if (passes)
        ImGui::Text("Model passes a frame: %u", passes);
    const float ms = g_ms.load(), p95 = g_p95.load();
    if (ms > 0.f)
        ImGui::Text("Network time: %.2f ms (p95 %.2f)", ms, p95);
    ImGui::Separator();
    if (mouse)
        ImGui::TextDisabled("Insert: close   click < > to change");
    else
        ImGui::TextDisabled("Ctrl+F12 close   Up/Down choose   Left/Right change");
    ImGui::End();
}

// A typeless or sRGB back buffer's render-target format: its UNORM twin (the panel's colours are written as they are).
DXGI_FORMAT RtvFormat(DXGI_FORMAT f)
{
    switch (f)
    {
    case DXGI_FORMAT_R8G8B8A8_TYPELESS:
    case DXGI_FORMAT_R8G8B8A8_UNORM_SRGB:
        return DXGI_FORMAT_R8G8B8A8_UNORM;
    case DXGI_FORMAT_B8G8R8A8_TYPELESS:
    case DXGI_FORMAT_B8G8R8A8_UNORM_SRGB:
        return DXGI_FORMAT_B8G8R8A8_UNORM;
    case DXGI_FORMAT_R10G10B10A2_TYPELESS:
        return DXGI_FORMAT_R10G10B10A2_UNORM;
    case DXGI_FORMAT_R16G16B16A16_TYPELESS:
        return DXGI_FORMAT_R16G16B16A16_FLOAT;
    default:
        return f;
    }
}

ImGuiContext* NewContext()
{
    ImGuiContext* c = ImGui::CreateContext();
    ImGui::SetCurrentContext(c);
    ImGuiIO& io = ImGui::GetIO();
    io.IniFilename = nullptr;
    io.LogFilename = nullptr;
    ImGui::StyleColorsDark();
    ImGui::GetStyle().WindowRounding = 6.f;
    return c;
}

// ---- D3D11 ----
// The presenter's pipeline state around our drawing: ImGui's backend saves and restores what it changes except the
// render targets, the viewports we set before it saves, and the hull, domain and compute shaders it clears. No
// ID3DDeviceContextState: once a device has made one it answers QueryInterface for ID3D10Device, and OptiScaler then
// takes the swap chain for a D3D10 game's (its Bridge10: its menu and NR move to a D3D11 device of its own).
struct Saved11
{
    static constexpr UINT kInstances = 256;
    ID3D11RenderTargetView* rtv[D3D11_SIMULTANEOUS_RENDER_TARGET_COUNT] {};
    ID3D11DepthStencilView* dsv {};
    D3D11_VIEWPORT vp[D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE] {};
    UINT vps = D3D11_VIEWPORT_AND_SCISSORRECT_OBJECT_COUNT_PER_PIPELINE;
    ID3D11HullShader* hs {};
    ID3D11DomainShader* ds {};
    ID3D11ComputeShader* cs {};
    ID3D11ClassInstance* hsi[kInstances] {};
    ID3D11ClassInstance* dsi[kInstances] {};
    ID3D11ClassInstance* csi[kInstances] {};
    UINT hsn = kInstances, dsn = kInstances, csn = kInstances;
    ID3D11DeviceContext* c;

    explicit Saved11(ID3D11DeviceContext* context) : c(context)
    {
        c->OMGetRenderTargets(D3D11_SIMULTANEOUS_RENDER_TARGET_COUNT, rtv, &dsv);
        c->RSGetViewports(&vps, vp);
        c->HSGetShader(&hs, hsi, &hsn);
        c->DSGetShader(&ds, dsi, &dsn);
        c->CSGetShader(&cs, csi, &csn);
    }
    ~Saved11()
    {
        c->OMSetRenderTargets(D3D11_SIMULTANEOUS_RENDER_TARGET_COUNT, rtv, dsv);
        c->RSSetViewports(vps, vp);
        c->HSSetShader(hs, hsi, hsn);
        c->DSSetShader(ds, dsi, dsn);
        c->CSSetShader(cs, csi, csn);
        for (auto* v : rtv)
            Release(v);
        Release(dsv);
        Release(hs);
        Release(ds);
        Release(cs);
        for (UINT i = 0; i < hsn; ++i)
            Release(hsi[i]);
        for (UINT i = 0; i < dsn; ++i)
            Release(dsi[i]);
        for (UINT i = 0; i < csn; ++i)
            Release(csi[i]);
    }
};

struct Overlay11
{
    ID3D11Device* device {};
    ID3D11DeviceContext* context {};
    ImGuiContext* imgui {};
    bool backend = false;

    explicit Overlay11(ID3D11Device* d) : device(d)
    {
        device->AddRef();
        device->GetImmediateContext(&context);
        imgui = NewContext();
        backend = ImGui_ImplDX11_Init(device, context);
        if (!backend)
            throw std::runtime_error("ImGui's D3D11 backend did not start");
    }

    ~Overlay11()
    {
        if (imgui)
        {
            ImGui::SetCurrentContext(imgui);
            if (backend)
                ImGui_ImplDX11_Shutdown();
            ImGui::DestroyContext(imgui);
        }
        Release(context);
        Release(device);
    }

    void Present(IDXGISwapChain* sc)
    {
        DXGI_SWAP_CHAIN_DESC desc {};
        if (FAILED(sc->GetDesc(&desc)) || !desc.BufferDesc.Width || !desc.BufferDesc.Height)
            return;
        ID3D11Texture2D* back = nullptr;
        if (FAILED(sc->GetBuffer(0, IID_PPV_ARGS(&back))))
            return;
        ImGui::SetCurrentContext(imgui);
        ImGuiIO& io = ImGui::GetIO();
        io.DisplaySize = { float(desc.BufferDesc.Width), float(desc.BufferDesc.Height) };
        io.DeltaTime = 1.f / 60.f;
        FeedMouse(desc);
        ID3D11RenderTargetView* rtv = nullptr;
        D3D11_RENDER_TARGET_VIEW_DESC rd {};
        rd.ViewDimension = D3D11_RTV_DIMENSION_TEXTURE2D;
        rd.Format = RtvFormat(desc.BufferDesc.Format);
        if (SUCCEEDED(device->CreateRenderTargetView(back, &rd, &rtv)))
        {
            ImGui_ImplDX11_NewFrame();
            ImGui::NewFrame();
            Build(float(desc.BufferDesc.Height));
            ImGui::Render();
            // Restored when it goes out of scope; the back-buffer view is not left bound (a view kept bound would
            // fail the presenter's ResizeBuffers).
            Saved11 saved(context);
            context->OMSetRenderTargets(1, &rtv, nullptr);
            D3D11_VIEWPORT vp { 0, 0, float(desc.BufferDesc.Width), float(desc.BufferDesc.Height), 0, 1 };
            context->RSSetViewports(1, &vp);
            ImGui_ImplDX11_RenderDrawData(ImGui::GetDrawData());
        }
        Release(rtv);
        Release(back);
    }
};

// ---- D3D12 (frame generation's swap chain, which is the one shown when OptiScaler's XeFG runs; DX12 games) ----
// Nothing here waits on the presenting thread: with XeFG that thread is frame generation's pacing thread, and its queue
// may wait on work that only comes after this Present returns. ImGui's texture uploads (it waits for each one) go to a
// queue of our own; a frame slot whose last list has not finished is skipped (the panel is left out of that frame)
// instead of waited for.
struct Overlay12
{
    static constexpr uint32_t kFrames = 3, kSrvs = 16;
    ID3D12Device* device {};
    ID3D12CommandQueue* queue {};  // the swap chain's: the panel goes in after the frame, before the Present
    ID3D12CommandQueue* uploads {}; // ours, for ImGui's texture uploads
    ID3D12CommandAllocator* allocators[kFrames] {};
    uint64_t doneAt[kFrames] {};
    ID3D12GraphicsCommandList* list {};
    ID3D12Fence* fence {};
    uint64_t fenceValue {};
    uint32_t frame {};
    ID3D12DescriptorHeap* rtvs {};
    ID3D12DescriptorHeap* srvs {};
    UINT srvStep {};
    bool srvUsed[kSrvs] {};
    DXGI_FORMAT format;
    ImGuiContext* imgui {};
    bool backend = false;
    bool unusable = false; // its back buffers cannot be render targets: never drawn on

    Overlay12(ID3D12CommandQueue* q, DXGI_FORMAT f) : queue(q), format(f)
    {
        queue->AddRef();
        if (FAILED(queue->GetDevice(IID_PPV_ARGS(&device))))
            throw std::runtime_error("the queue's device");
        for (auto& a : allocators)
            if (FAILED(device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&a))))
                throw std::runtime_error("a command allocator");
        if (FAILED(device->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, allocators[0], nullptr,
                                             IID_PPV_ARGS(&list))))
            throw std::runtime_error("the command list");
        list->Close();
        if (FAILED(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence))))
            throw std::runtime_error("the fence");
        D3D12_COMMAND_QUEUE_DESC qd {};
        qd.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
        if (FAILED(device->CreateCommandQueue(&qd, IID_PPV_ARGS(&uploads))))
            throw std::runtime_error("the upload queue");
        D3D12_DESCRIPTOR_HEAP_DESC hd {};
        hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_RTV;
        hd.NumDescriptors = 1;
        if (FAILED(device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&rtvs))))
            throw std::runtime_error("the render-target heap");
        hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
        hd.NumDescriptors = kSrvs;
        hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
        if (FAILED(device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&srvs))))
            throw std::runtime_error("the shader-resource heap");
        srvStep = device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
        imgui = NewContext();
        ImGui_ImplDX12_InitInfo init;
        init.Device = device;
        init.CommandQueue = uploads;
        init.NumFramesInFlight = int(kFrames);
        init.RTVFormat = format;
        init.DSVFormat = DXGI_FORMAT_UNKNOWN;
        init.UserData = this;
        init.SrvDescriptorHeap = srvs;
        init.SrvDescriptorAllocFn = [](ImGui_ImplDX12_InitInfo* info, D3D12_CPU_DESCRIPTOR_HANDLE* cpu,
                                       D3D12_GPU_DESCRIPTOR_HANDLE* gpu)
        {
            auto* o = static_cast<Overlay12*>(info->UserData);
            uint32_t i = 0;
            while (i + 1 < kSrvs && o->srvUsed[i])
                ++i;
            o->srvUsed[i] = true;
            cpu->ptr = o->srvs->GetCPUDescriptorHandleForHeapStart().ptr + SIZE_T(i) * o->srvStep;
            gpu->ptr = o->srvs->GetGPUDescriptorHandleForHeapStart().ptr + UINT64(i) * o->srvStep;
        };
        init.SrvDescriptorFreeFn = [](ImGui_ImplDX12_InitInfo* info, D3D12_CPU_DESCRIPTOR_HANDLE cpu,
                                      D3D12_GPU_DESCRIPTOR_HANDLE)
        {
            auto* o = static_cast<Overlay12*>(info->UserData);
            const SIZE_T i = (cpu.ptr - o->srvs->GetCPUDescriptorHandleForHeapStart().ptr) / o->srvStep;
            if (i < kSrvs)
                o->srvUsed[i] = false;
        };
        backend = ImGui_ImplDX12_Init(&init);
        if (!backend)
            throw std::runtime_error("ImGui's D3D12 backend did not start");
    }

    bool Finished(uint64_t value) const { return !value || fence->GetCompletedValue() >= value; }

    static void Transition(ID3D12GraphicsCommandList* l, ID3D12Resource* r, D3D12_RESOURCE_STATES from,
                           D3D12_RESOURCE_STATES to)
    {
        D3D12_RESOURCE_BARRIER b {};
        b.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        b.Transition.pResource = r;
        b.Transition.Subresource = D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES;
        b.Transition.StateBefore = from;
        b.Transition.StateAfter = to;
        l->ResourceBarrier(1, &b);
    }

    void Present(IDXGISwapChain* sc)
    {
        DXGI_SWAP_CHAIN_DESC desc {};
        if (FAILED(sc->GetDesc(&desc)) || !desc.BufferDesc.Width || !desc.BufferDesc.Height)
            return;
        IDXGISwapChain3* sc3 = nullptr;
        if (FAILED(sc->QueryInterface(IID_PPV_ARGS(&sc3))))
            return;
        const UINT index = sc3->GetCurrentBackBufferIndex();
        sc3->Release();
        if (!Finished(doneAt[frame]))
            return; // this slot's list from three Presents ago still runs: no panel on this frame
        ID3D12Resource* back = nullptr;
        if (FAILED(sc->GetBuffer(index, IID_PPV_ARGS(&back))) || !back)
            return;
        const D3D12_RESOURCE_DESC bd = back->GetDesc();
        if (!(bd.Flags & D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET) || bd.SampleDesc.Count != 1)
        {
            // A back buffer that cannot be a render target (one frame generation writes with compute only): a
            // render-target view on it is invalid, the device would be lost.
            back->Release();
            unusable = true;
            return;
        }
        ImGui::SetCurrentContext(imgui);
        ImGuiIO& io = ImGui::GetIO();
        io.DisplaySize = { float(desc.BufferDesc.Width), float(desc.BufferDesc.Height) };
        io.DeltaTime = 1.f / 60.f;
        FeedMouse(desc);
        ImGui_ImplDX12_NewFrame();
        ImGui::NewFrame();
        Build(float(desc.BufferDesc.Height));
        ImGui::Render();
        if (FAILED(allocators[frame]->Reset()) || FAILED(list->Reset(allocators[frame], nullptr)))
        {
            back->Release();
            return;
        }
        D3D12_RENDER_TARGET_VIEW_DESC rd {};
        rd.Format = format;
        rd.ViewDimension = D3D12_RTV_DIMENSION_TEXTURE2D;
        const D3D12_CPU_DESCRIPTOR_HANDLE rtv = rtvs->GetCPUDescriptorHandleForHeapStart();
        // The heap's one view is rewritten each frame: a render-target descriptor is read when the list is recorded.
        device->CreateRenderTargetView(back, &rd, rtv);
        // At a Present the back buffer is in PRESENT (COMMON).
        Transition(list, back, D3D12_RESOURCE_STATE_PRESENT, D3D12_RESOURCE_STATE_RENDER_TARGET);
        list->OMSetRenderTargets(1, &rtv, FALSE, nullptr);
        list->SetDescriptorHeaps(1, &srvs);
        ImGui_ImplDX12_RenderDrawData(ImGui::GetDrawData(), list);
        Transition(list, back, D3D12_RESOURCE_STATE_RENDER_TARGET, D3D12_RESOURCE_STATE_PRESENT);
        if (SUCCEEDED(list->Close()))
        {
            ID3D12CommandList* lists[] = { list };
            queue->ExecuteCommandLists(1, lists);
            if (SUCCEEDED(queue->Signal(fence, ++fenceValue)))
                doneAt[frame] = fenceValue;
            frame = (frame + 1) % kFrames;
        }
        back->Release();
    }
};

std::mutex g_draw;
// By device. Never destroyed: at process exit the D3D runtime and the driver may be gone before a static destructor
// would release these (DLSSNR-AMD's NR Control crashed in amdxc64.dll that way); the OS frees them.
std::map<void*, std::unique_ptr<Overlay11>>& g_overlays = *new std::map<void*, std::unique_ptr<Overlay11>>;
std::map<std::pair<void*, int>, std::unique_ptr<Overlay12>>& g_overlays12 =
    *new std::map<std::pair<void*, int>, std::unique_ptr<Overlay12>>; // by queue and format; never destroyed either
std::mutex g_keysLock;
thread_local bool t_inside = false;

void DrawOn(IDXGISwapChain* sc, UINT flags)
{
    if (t_inside || (flags & DXGI_PRESENT_TEST))
        return;
    t_inside = true;
    try
    {
        {
            std::lock_guard lock(g_keysLock);
            PollKeys();
        }
        if (g_open)
        {
            ID3D12CommandQueue* q12 = nullptr;
            ID3D11Device* d11 = nullptr;
            if (SUCCEEDED(sc->GetDevice(IID_PPV_ARGS(&d11))) && d11)
            {
                std::lock_guard lock(g_draw);
                auto& o = g_overlays[d11];
                if (!o)
                {
                    try
                    {
                        o = std::make_unique<Overlay11>(d11);
                        nr::logf("[lemmy] panel drawn over a D3D11 swap chain");
                    }
                    catch (const std::exception& e)
                    {
                        nr::logf("[lemmy] the panel cannot be drawn here: %s", e.what());
                    }
                }
                if (o)
                    o->Present(sc);
                d11->Release();
            }
            else if (SUCCEEDED(sc->GetDevice(IID_PPV_ARGS(&q12))) && q12)
            {
                DXGI_SWAP_CHAIN_DESC desc {};
                sc->GetDesc(&desc);
                const DXGI_FORMAT f = RtvFormat(desc.BufferDesc.Format);
                std::lock_guard lock(g_draw);
                auto& o = g_overlays12[{ q12, int(f) }];
                if (!o)
                {
                    try
                    {
                        o = std::make_unique<Overlay12>(q12, f);
                        nr::logf("[lemmy] panel drawn over a D3D12 swap chain (DXGI format %d)", int(desc.BufferDesc.Format));
                    }
                    catch (const std::exception& e)
                    {
                        nr::logf("[lemmy] the panel cannot be drawn on this D3D12 swap chain: %s", e.what());
                    }
                }
                if (o && !o->unusable)
                {
                    o->Present(sc);
                    if (o->unusable)
                        nr::logf("[lemmy] this D3D12 swap chain's back buffers cannot be render targets: the panel is "
                                 "not drawn on it (the hotkeys still work)");
                }
                q12->Release();
            }
        }
    }
    catch (...)
    {
    }
    t_inside = false;
}

using PresentFn = HRESULT(STDMETHODCALLTYPE*)(IDXGISwapChain*, UINT, UINT);
using Present1Fn = HRESULT(STDMETHODCALLTYPE*)(IDXGISwapChain1*, UINT, UINT, const DXGI_PRESENT_PARAMETERS*);
PresentFn g_present[2] {};
Present1Fn g_present1[2] {};

template <int N> HRESULT STDMETHODCALLTYPE PresentHook(IDXGISwapChain* sc, UINT interval, UINT flags)
{
    DrawOn(sc, flags);
    return g_present[N](sc, interval, flags);
}
template <int N>
HRESULT STDMETHODCALLTYPE Present1Hook(IDXGISwapChain1* sc, UINT interval, UINT flags, const DXGI_PRESENT_PARAMETERS* p)
{
    DrawOn(sc, flags);
    return g_present1[N](sc, interval, flags, p);
}

// The methods as nr_present_probe.exe found them in a process of its own (DLSSNR-AMD's NR Control does the same: a
// swap chain made in this process would be seen, and kept, by OptiScaler's hooks), hooked in the same modules here.
void InstallNow()
{
    std::wstring probe, out;
    {
        wchar_t w[MAX_PATH * 2] = {};
        MultiByteToWideChar(CP_UTF8, 0, (g_folder + "\\dlssnr-amd\\nr_present_probe.exe").c_str(), -1, w, MAX_PATH * 2);
        probe = w;
        wchar_t tmp[MAX_PATH] = {};
        GetTempPathW(MAX_PATH, tmp);
        out = std::wstring(tmp) + L"lemmy-present-" + std::to_wstring(GetCurrentProcessId()) + L".txt";
    }
    std::wstring command = L"\"" + probe + L"\" \"" + out + L"\"";
    STARTUPINFOW si { sizeof si };
    PROCESS_INFORMATION pi {};
    if (!CreateProcessW(probe.c_str(), command.data(), nullptr, nullptr, FALSE, CREATE_NO_WINDOW, nullptr, nullptr, &si,
                        &pi))
    {
        nr::logf("[lemmy] dlssnr-amd\\nr_present_probe.exe could not be started (error %lu): no panel (the hotkeys "
                 "still work)",
                 GetLastError());
        return;
    }
    const DWORD waited = WaitForSingleObject(pi.hProcess, 20000);
    if (waited != WAIT_OBJECT_0)
        TerminateProcess(pi.hProcess, 1);
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    std::vector<std::string> lines;
    {
        std::ifstream in { std::filesystem::path(out) };
        for (std::string l; std::getline(in, l);)
            if (!l.empty())
                lines.push_back(l);
    }
    DeleteFileW(out.c_str());
    if (lines.empty())
    {
        nr::logf("[lemmy] the swap-chain probe found nothing: no panel (the hotkeys still work)");
        return;
    }
    const MH_STATUS init = MH_Initialize();
    if (init != MH_OK && init != MH_ERROR_ALREADY_INITIALIZED)
    {
        nr::logf("[lemmy] MinHook did not start: no panel");
        return;
    }
    int used[2] = {};
    std::vector<void*> hooked;
    for (const std::string& l : lines)
    {
        std::istringstream ls(l);
        std::string name, api, offset, bytes, path;
        ls >> name >> api >> offset >> bytes;
        std::getline(ls >> std::ws, path);
        const int which = name == "Present" ? 0 : name == "Present1" ? 1 : -1;
        if (which < 0 || used[which] == 2)
            continue;
        wchar_t wpath[MAX_PATH * 2] = {};
        MultiByteToWideChar(CP_UTF8, 0, path.c_str(), -1, wpath, MAX_PATH * 2);
        HMODULE module = GetModuleHandleW(wpath);
        if (!module)
            continue;
        auto* base = reinterpret_cast<uint8_t*>(module);
        const auto* dos = reinterpret_cast<const IMAGE_DOS_HEADER*>(base);
        const auto* nt = reinterpret_cast<const IMAGE_NT_HEADERS*>(base + dos->e_lfanew);
        const unsigned long long at = std::strtoull(offset.c_str(), nullptr, 16);
        if (at >= nt->OptionalHeader.SizeOfImage)
            continue;
        void* fn = base + at;
        if (std::find(hooked.begin(), hooked.end(), fn) != hooked.end())
            continue;
        void* detour = which == 0 ? (used[0] == 0 ? reinterpret_cast<void*>(&PresentHook<0>)
                                                  : reinterpret_cast<void*>(&PresentHook<1>))
                                  : (used[1] == 0 ? reinterpret_cast<void*>(&Present1Hook<0>)
                                                  : reinterpret_cast<void*>(&Present1Hook<1>));
        void** real = which == 0 ? reinterpret_cast<void**>(&g_present[used[0]])
                                 : reinterpret_cast<void**>(&g_present1[used[1]]);
        if (MH_CreateHook(fn, detour, real) != MH_OK || MH_EnableHook(fn) != MH_OK)
        {
            nr::logf("[lemmy] %s could not be hooked", name.c_str());
            continue;
        }
        ++used[which];
        hooked.push_back(fn);
    }
    if (!used[0])
    {
        nr::logf("[lemmy] Present was not hooked: no panel (the hotkeys still work)");
        return;
    }
    nr::logf("[lemmy] Ctrl+F12 opens the panel, Insert with OptiScaler's menu (DXGI's Present hooked)");
}

} // namespace

void Install(const std::string& folder)
{
    static std::once_flag once;
    std::call_once(once,
                   [folder]
                   {
                       g_folder = folder;
                       std::thread(
                           []
                           {
                               try
                               {
                                   InstallNow();
                               }
                               catch (const std::exception& e)
                               {
                                   nr::logf("[lemmy] no panel: %s", e.what());
                               }
                           })
                           .detach();
                   });
}

void SetStatus(int network, uint32_t passes, float networkMs, float networkMsP95)
{
    g_network = network;
    g_passes = passes;
    g_ms = networkMs;
    g_p95 = networkMsP95;
}

} // namespace lemmy::panel
