// GPL-3.0. Test only. A 0 x 0 resize of the DX11 to DX12 bridge (OptiScaler/with_dx12/dx11_with_dx12_sc.cpp).
// With the product's own hidden window and a real D3D11 swapchain on the software adapter:
//   1. what the game's chain becomes when 0 x 0 reaches it as it is (2.1.17): the hidden window's size, not the game's
//   2. what it becomes with the size found first (WindowSize217.h)
//   3. the rule alone: one side given, a minimized window, no window
#include <windows.h>
#include <d3d11.h>
#include <dxgi1_2.h>
#include <wrl/client.h>
#include <cstdio>
#include "../OptiScaler/misc/HiddenWindow.h"
#include "../OptiScaler/with_dx12/WindowSize217.h"
#pragma comment(lib, "d3d11.lib")
#pragma comment(lib, "dxgi.lib")
#pragma comment(lib, "user32.lib")
using Microsoft::WRL::ComPtr;

static_assert(WindowSize217::Resolve({ 0, 0 }, { 2560, 1440 }, { 1920, 1080 }).width == 2560);
static_assert(WindowSize217::Resolve({ 0, 0 }, { 2560, 1440 }, { 1920, 1080 }).height == 1440);
static_assert(WindowSize217::Resolve({ 1280, 0 }, { 2560, 1440 }, { 1920, 1080 }).width == 1280);
static_assert(WindowSize217::Resolve({ 1280, 0 }, { 2560, 1440 }, { 1920, 1080 }).height == 1440);
static_assert(WindowSize217::Resolve({ 0, 0 }, { 0, 0 }, { 1920, 1080 }).width == 1920);  // minimized
static_assert(WindowSize217::Resolve({ 0, 0 }, { 1, 1 }, { 1920, 1080 }).height == 1080); // a stand-in window
static_assert(WindowSize217::Resolve({ 1600, 900 }, { 2560, 1440 }, { 1920, 1080 }).width == 1600);

static int failures = 0;
static void Check(HRESULT hr, const char* what)
{
    if (FAILED(hr))
    {
        std::printf("%s: 0x%08lx\n", what, static_cast<unsigned long>(hr));
        std::exit(2);
    }
}
static void Expect(bool ok, const char* what)
{
    std::printf("%s %s\n", ok ? "PASS" : "FAIL", what);
    failures += !ok;
}

int main()
{
    HWND game = CreateWindowExW(0, L"STATIC", L"game", WS_POPUP, 0, 0, 1280, 720, nullptr, nullptr, nullptr, nullptr);
    HWND hidden = CreateHiddenSwapchainWindow();
    ComPtr<ID3D11Device> device;
    Check(D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_WARP, nullptr, 0, nullptr, 0, D3D11_SDK_VERSION, &device, nullptr,
                            nullptr),
          "device");
    ComPtr<IDXGIDevice> dxgi;
    ComPtr<IDXGIAdapter> adapter;
    ComPtr<IDXGIFactory> factory;
    Check(device.As(&dxgi), "IDXGIDevice");
    Check(dxgi->GetAdapter(&adapter), "adapter");
    Check(adapter->GetParent(IID_PPV_ARGS(&factory)), "factory");
    const auto chain = [&](HWND window)
    {
        DXGI_SWAP_CHAIN_DESC d {};
        d.BufferDesc.Width = 1920;
        d.BufferDesc.Height = 1080;
        d.BufferDesc.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
        d.SampleDesc.Count = 1;
        d.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
        d.BufferCount = 2;
        d.OutputWindow = window;
        d.Windowed = TRUE;
        d.SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD;
        ComPtr<IDXGISwapChain> s;
        Check(factory->CreateSwapChain(device.Get(), &d, &s), "swapchain");
        return s;
    };
    const auto size = [](IDXGISwapChain* s)
    {
        DXGI_SWAP_CHAIN_DESC d {};
        Check(s->GetDesc(&d), "GetDesc");
        return WindowSize217::Size { d.BufferDesc.Width, d.BufferDesc.Height };
    };
    auto real = chain(hidden), shown = chain(game);
    Check(real->ResizeBuffers(0, 0, 0, DXGI_FORMAT_UNKNOWN, 0), "resize the game's chain");
    Check(shown->ResizeBuffers(0, 0, 0, DXGI_FORMAT_UNKNOWN, 0), "resize the chain on the window");
    const auto bad = size(real.Get()), window = size(shown.Get());
    std::printf("0 x 0 passed on: the game's chain is %ux%u, the one on its window %ux%u\n", bad.width, bad.height,
                window.width, window.height);
    Expect(bad.width != window.width && bad.height != window.height && bad.width < 16,
           "2.1.17: the game is left with the hidden window's size");

    // The same two chains (a window takes one flip swapchain at a time), the size found first.
    RECT client {};
    GetClientRect(game, &client);
    const auto asked = WindowSize217::Resolve({ 0, 0 }, { UINT(client.right), UINT(client.bottom) }, size(shown.Get()));
    Check(real->ResizeBuffers(0, asked.width, asked.height, DXGI_FORMAT_UNKNOWN, 0), "resize, size found first");
    Check(shown->ResizeBuffers(0, asked.width, asked.height, DXGI_FORMAT_UNKNOWN, 0), "resize, size found first");
    const auto a = size(real.Get()), b = size(shown.Get());
    std::printf("size found first: %ux%u and %ux%u\n", a.width, a.height, b.width, b.height);
    Expect(a.width == 1280 && a.height == 720 && b.width == 1280 && b.height == 720,
           "both chains have the size of the game's window");
    return failures;
}
