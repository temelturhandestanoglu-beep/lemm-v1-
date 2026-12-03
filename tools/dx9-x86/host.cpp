// The 64-bit side of the 32-bit D3D9, DXGI and OpenGL bridges. It loads OptiScaler.dll from
// its own folder before it creates anything, so OptiScaler sees an ordinary D3D11 program: a device
// on the game's adapter and a swap chain on the game's window. Each frame the game side hands over
// is copied into that swap chain and presented, and OptiScaler's final-image NR, frame generation
// and menu run there as they do in a D3D11 game.
//   OptiScalerDx9Host.exe <pipe name> <game pid>
#include <windows.h>
#include <d3d11_4.h>
#include <d3dcompiler.h>
#include <dxgi1_6.h>
#include <psapi.h>
#include <tlhelp32.h>
#include <wrl/client.h>
#include <algorithm>
#include <bit>
#include <cstdarg>
#include <chrono>
#include <cstdio>
#include <filesystem>
#include <optional>
#include <string>
#include "dx9_wire.h"
#include "../../OptiScaler/diagnostics/HostProgress.h"

using Microsoft::WRL::ComPtr;
using namespace dx9wire;
namespace HostProgress = Lemmylevni::Diagnostics::HostProgress;

namespace
{
std::filesystem::path folder;
using Clock = std::chrono::steady_clock;
double ElapsedMs(Clock::time_point start)
{
    return std::chrono::duration<double, std::milli>(Clock::now() - start).count();
}

void Log(const char* format, ...)
{
    char line[1024] {};
    SYSTEMTIME t {};
    GetLocalTime(&t);
    int used = sprintf_s(line, "%02u:%02u:%02u.%03u ", t.wHour, t.wMinute, t.wSecond, t.wMilliseconds);
    va_list args;
    va_start(args, format);
    vsprintf_s(line + used, sizeof(line) - used, format, args);
    va_end(args);
    FILE* file = nullptr;
    if (_wfopen_s(&file, (folder / L"dx9-host.log").c_str(), L"a") == 0 && file)
    {
        fprintf(file, "%s\n", line);
        fclose(file);
    }
}

// OptiScaler starts a thread of its own when it loads (getGpuInfo: it makes a DXGI factory, which
// OptiScaler hooks, and hooks amdxc64). Detours runs one transaction at a time, so a DXGI factory made
// here at the same moment can leave OptiScaler without its factory hooks ("Failed to hook IDXGIFactory:
// 10DD"), and then without NR, frame generation and menu. Waits up to 10 s for the threads that start
// in OptiScaler.dll's own code to finish. A new core explicitly identifies its
// persistent CrashSnap worker; only that thread is excluded from this startup wait.
void WaitForOptiScalerThreads(HMODULE opti)
{
    MODULEINFO module {};
    using Query = LONG(NTAPI*)(HANDLE, ULONG, PVOID, ULONG, PULONG);
    using IsCrashWorkerStart = BOOL (*)(const void*);
    const auto isCrashWorker =
        std::bit_cast<IsCrashWorkerStart>(GetProcAddress(opti, "OptiScalerIsCrashSnapWorkerStart"));
    const auto query =
        reinterpret_cast<Query>(GetProcAddress(GetModuleHandleW(L"ntdll.dll"), "NtQueryInformationThread"));
    const Handle snapshot(CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD, 0));
    if (!query || !snapshot || !GetModuleInformation(GetCurrentProcess(), opti, &module, sizeof(module)))
        return;
    const auto begin = static_cast<BYTE*>(module.lpBaseOfDll), end = begin + module.SizeOfImage;
    const ULONGLONG deadline = GetTickCount64() + 10000;
    THREADENTRY32 entry { sizeof(entry) };
    for (BOOL more = Thread32First(snapshot.value, &entry); more; more = Thread32Next(snapshot.value, &entry))
    {
        if (entry.th32OwnerProcessID != GetCurrentProcessId() || entry.th32ThreadID == GetCurrentThreadId())
            continue;
        const Handle thread(OpenThread(SYNCHRONIZE | THREAD_QUERY_INFORMATION, FALSE, entry.th32ThreadID));
        BYTE* start = nullptr;
        // 9: ThreadQuerySetWin32StartAddress.
        if (!thread || query(thread.value, 9, &start, sizeof(start), nullptr) != 0 || start < begin || start >= end)
            continue;
        if (isCrashWorker && isCrashWorker(start))
        {
            Log("OptiScaler CrashSnap worker %lu excluded from startup wait", entry.th32ThreadID);
            continue;
        }
        const ULONGLONG now = GetTickCount64();
        const DWORD waited = WaitForSingleObject(thread.value, now < deadline ? DWORD(deadline - now) : 0);
        Log("OptiScaler thread %lu %s", entry.th32ThreadID, waited == WAIT_OBJECT_0 ? "finished" : "still running");
    }
}

struct Host
{
    Handle pipe, game;
    HWND window = nullptr, surface = nullptr;
    uint32_t (*overlayState)() = nullptr;
    uint32_t (*presentBoundary)(IUnknown*, uint64_t) = nullptr;
    BOOL (WINAPI *beginFrame)(const FrameLifecycle::FrameIdentity*, UINT) = nullptr;
    void (WINAPI *endFrame)() = nullptr;
    void (*addText)(const wchar_t*, uint32_t) = nullptr;
    ComPtr<IDXGIFactory2> factory;
    ComPtr<ID3D11Device> device;
    ComPtr<ID3D11DeviceContext> context;
    ComPtr<IDXGISwapChain1> swap;
    bool tearing = false;
    ComPtr<ID3D11Texture2D> shared;
    ComPtr<ID3D11Query> copied;
    ComPtr<ID3D11Fence> copyFence;
    ComPtr<ID3D11DeviceContext4> fenceContext;
    Handle copyEvent;
    ComPtr<ID3D11Fence> gameFence; Handle gameFenceEvent; uint64_t gameFenceMisses = 0;
    uint64_t copyValue = 0;
    static constexpr DWORD CopyWaitMs = 150;
    struct PendingCopy
    {
        dx9wire::Frame frame;
        HRESULT presentResult = S_OK;
        bool missed = false, rejected = false;
        double presentMs = 0, drainMs = 0;
        bool submitted = false, lateReported = false;
    };
    std::optional<PendingCopy> pendingCopy;
    Handle section;
    const void* view = nullptr;
    dx9wire::Build build {};
    // Keep the last Ready generation across Drop and failed Build requests.
    std::optional<uint64_t> acceptedGeneration;
    bool built = false;
    uint64_t presented = 0;
    uint64_t session = 0, lastFrame = 0;
    bool identifiedReply = false, extendedSession = false;
    std::optional<LifecycleFrame> lifecycle;
    uint64_t lastPresent = 0, lastRender = 0;
    // The game's scene depth (Kind::Depth): the texture the game side writes, and a depth buffer of this device bound
    // on its immediate context at each Present of a frame marked FrameDepth. OptiScaler takes the depth buffer bound
    // at Present as the game's (its final-image guides: optical flow, XeFG), as in a D3D11 game.
    ComPtr<ID3D11Texture2D> depthShared, depthTexture;
    ComPtr<ID3D11DepthStencilView> depthView;
    bool depthBound = false;
    uint64_t depthFrames = 0;
    // Lemmylevni 1.3.1: a packed depth (HostPackedDepth, the D3D9 proxy's) is drawn into the depth buffer with SV_Depth.
    ComPtr<ID3D11ShaderResourceView> depthPacked;
    ComPtr<ID3D11VertexShader> depthVs;
    ComPtr<ID3D11PixelShader> depthPs;
    ComPtr<ID3D11DepthStencilState> depthAlways;

    bool DepthShaders()
    {
        if (depthVs && depthPs && depthAlways)
            return true;
        using Compile = HRESULT(WINAPI*)(LPCVOID, SIZE_T, LPCSTR, const D3D_SHADER_MACRO*, ID3DInclude*, LPCSTR,
                                         LPCSTR, UINT, UINT, ID3DBlob**, ID3DBlob**);
        const HMODULE module = LoadLibraryW(L"d3dcompiler_47.dll");
        const auto compile = module ? reinterpret_cast<Compile>(GetProcAddress(module, "D3DCompile")) : nullptr;
        static constexpr char vsText[] = "float4 main(uint id:SV_VertexID):SV_Position{"
                                         "float2 p=float2((id<<1)&2,id&2);return float4(p*float2(2,-2)+float2(-1,1),0,1);}";
        static constexpr char psText[] = "Texture2D<float4> t:register(t0);"
                                         "float main(float4 p:SV_Position):SV_Depth{"
                                         "float3 c=round(t.Load(int3(p.xy,0)).rgb*255.0);"
                                         "return (c.r*65536.0+c.g*256.0+c.b)/16777215.0;}";
        ComPtr<ID3DBlob> vs, ps, errors;
        D3D11_DEPTH_STENCIL_DESC always {};
        always.DepthEnable = TRUE;
        always.DepthWriteMask = D3D11_DEPTH_WRITE_MASK_ALL;
        always.DepthFunc = D3D11_COMPARISON_ALWAYS;
        if (!compile ||
            FAILED(compile(vsText, sizeof(vsText) - 1, "depth VS", nullptr, nullptr, "main", "vs_5_0", 0, 0, &vs,
                           &errors)) ||
            FAILED(compile(psText, sizeof(psText) - 1, "depth PS", nullptr, nullptr, "main", "ps_5_0", 0, 0, &ps,
                           &errors)) ||
            FAILED(device->CreateVertexShader(vs->GetBufferPointer(), vs->GetBufferSize(), nullptr, &depthVs)) ||
            FAILED(device->CreatePixelShader(ps->GetBufferPointer(), ps->GetBufferSize(), nullptr, &depthPs)) ||
            FAILED(device->CreateDepthStencilState(&always, &depthAlways)))
        {
            Log("packed scene depth: no decoding shaders (d3dcompiler_47.dll %s)", compile ? "failed" : "missing");
            return false;
        }
        return true;
    }
    // This frame's packed depth into the depth buffer OptiScaler reads.
    void DecodeDepth()
    {
        const D3D11_VIEWPORT viewport { 0, 0, float(build.width), float(build.height), 0, 1 };
        ID3D11ShaderResourceView* views[] { depthPacked.Get() };
        ID3D11ShaderResourceView* none[] { nullptr };
        context->OMSetRenderTargets(0, nullptr, depthView.Get());
        context->OMSetDepthStencilState(depthAlways.Get(), 0);
        context->OMSetBlendState(nullptr, nullptr, 0xFFFFFFFF);
        context->RSSetState(nullptr);
        context->RSSetViewports(1, &viewport);
        context->IASetInputLayout(nullptr);
        context->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        context->VSSetShader(depthVs.Get(), nullptr, 0);
        context->PSSetShader(depthPs.Get(), nullptr, 0);
        context->PSSetShaderResources(0, 1, views);
        context->Draw(3, 0);
        context->PSSetShaderResources(0, 1, none);
        context->OMSetDepthStencilState(nullptr, 0);
    }

    void ReleaseDepth()
    {
        if (depthBound && context)
            context->OMSetRenderTargets(0, nullptr, nullptr);
        depthBound = false;
        depthPacked.Reset();
        depthView.Reset();
        depthTexture.Reset();
        depthShared.Reset();
    }
    void Release()
    {
        built = false;
        gameFence.Reset();
        ReleaseDepth();
        shared.Reset();
        if (view)
            UnmapViewOfFile(view);
        view = nullptr;
        section.reset();
    }

    bool Reply(Kind kind, Result result, uint32_t error = 0, uint64_t frame = 0, uint32_t state = 0,
               uint32_t reserved = 0)
    {
        HostProgress::Scope progress(HostProgress::Phase::HostReply);
        auto sendReply = [&](const auto& response)
        {
            const bool sent = Send(pipe.value, game.value, &response, sizeof(response));
            if (!sent) HostProgress::MarkFailure(HostProgress::Phase::HostReply, GetLastError());
            return sent;
        };
        Ack ack;
        ack.header.kind = kind;
        ack.header.bytes = sizeof(Ack) - sizeof(Header);
        ack.result = result;
        ack.error = error;
        ack.generation = (kind == Kind::Session || kind == Kind::LifecycleSession) ? session : build.generation;
        ack.frame = frame;
        ack.state = state;
        ack.reserved = reserved;
        if (kind == Kind::Frame && lifecycle)
        {
            LifecycleAck response {ack, lifecycle->key, GetTickCount64()};
            response.ack.header.kind = Kind::LifecycleFrame;
            response.ack.header.bytes = sizeof(response) - sizeof(Header);
            return sendReply(response);
        }
        if (kind == Kind::Frame && identifiedReply)
        {
            IdentifiedAck response {ack, session, GetTickCount64()};
            response.ack.header.kind = Kind::IdentifiedFrame;
            response.ack.header.bytes = sizeof(response) - sizeof(Header);
            return sendReply(response);
        }
        return sendReply(ack);
    }

    bool Hello(const dx9wire::Hello& hello)
    {
        window = reinterpret_cast<HWND>(static_cast<uintptr_t>(hello.window));
        DWORD owner = 0;
        if (!IsWindow(window) || !GetWindowThreadProcessId(window, &owner) || owner != hello.pid)
        {
            Log("window %08X does not belong to the game (%lu)", hello.window, owner);
            return false;
        }
        // OptiScaler's menu reads the cursor on this thread against the game's window; the same DPI
        // awareness as that window gives it the coordinates the game's back buffer is laid out in.
        SetThreadDpiAwarenessContext(GetWindowDpiAwarenessContext(window));
        if (FAILED(CreateDXGIFactory2(0, IID_PPV_ARGS(&factory))))
            return false;
        ComPtr<IDXGIFactory4> factory4;
        ComPtr<IDXGIAdapter1> adapter;
        const LUID luid { hello.luidLow, hello.luidHigh };
        if (FAILED(factory.As(&factory4)) || FAILED(factory4->EnumAdapterByLuid(luid, IID_PPV_ARGS(&adapter))))
        {
            Log("no adapter with the game's LUID %08X:%08X", hello.luidHigh, hello.luidLow);
            return false;
        }
        const D3D_FEATURE_LEVEL levels[] { D3D_FEATURE_LEVEL_11_1, D3D_FEATURE_LEVEL_11_0 };
        HRESULT hr =
            D3D11CreateDevice(adapter.Get(), D3D_DRIVER_TYPE_UNKNOWN, nullptr, D3D11_CREATE_DEVICE_BGRA_SUPPORT, levels,
                              2, D3D11_SDK_VERSION, &device, nullptr, &context);
        if (FAILED(hr))
        {
            Log("D3D11CreateDevice failed %08lX", hr);
            return false;
        }
        ComPtr<ID3D11Device5> fenceDevice;
        if (SUCCEEDED(device.As(&fenceDevice)) && SUCCEEDED(context.As(&fenceContext)))
        {
            copyEvent.reset(CreateEventW(nullptr, FALSE, FALSE, nullptr));
            gameFenceEvent.reset(CreateEventW(nullptr, FALSE, FALSE, nullptr));
            if (!copyEvent || FAILED(fenceDevice->CreateFence(0, D3D11_FENCE_FLAG_NONE, IID_PPV_ARGS(&copyFence))))
                copyFence.Reset();
        }
        if (!copyFence)
        {
            fenceContext.Reset();
            copyEvent.reset();
            D3D11_QUERY_DESC query { D3D11_QUERY_EVENT, 0 };
            if (FAILED(device->CreateQuery(&query, &copied))) return false;
        }
        Log("shared-input completion uses %s", copyFence ? "fence event" : "query with Sleep(0)");
        Log("device ready for window %08X of pid %lu", hello.window, hello.pid);
        return true;
    }

    Result Build(const dx9wire::Build& request)
    {
        Release();
        build = request;
        const uint64_t generation = request.generation;
        const auto format = static_cast<DXGI_FORMAT>(request.format);
        // One swap chain per host, on the child window it was made for: a game that moves to a new
        // window gets a new host.
        const HWND target = reinterpret_cast<HWND>(static_cast<uintptr_t>(request.window));
        if (swap && target != surface)
        {
            Log("stage %llu is for window %08X, the swap chain is on %p", request.generation, request.window, surface);
            return Result::Failed;
        }
        if (request.transport == Transport::SharedTexture)
        {
            // A D3D9 shared handle is not a kernel handle: the same value opens it in any process,
            // sign-extended from the 32-bit side.
            const HANDLE handle = reinterpret_cast<HANDLE>(static_cast<intptr_t>(static_cast<int32_t>(request.handle)));
            if (FAILED(device->OpenSharedResource(handle, IID_PPV_ARGS(&shared))))
            {
                Log("OpenSharedResource failed for %08llX", request.handle);
                return Result::Failed;
            }
            D3D11_TEXTURE2D_DESC desc {};
            shared->GetDesc(&desc);
            if (desc.Width != request.width || desc.Height != request.height ||
                desc.Format != format)
            {
                Log("shared texture is %ux%u format %u, expected %ux%u format %u", desc.Width, desc.Height, desc.Format,
                    request.width, request.height, request.format);
                return Result::Failed;
            }
        }
        else
        {
            section.reset(reinterpret_cast<HANDLE>(static_cast<uintptr_t>(request.handle)));
            view = MapViewOfFile(section.value, FILE_MAP_READ, 0, 0, SIZE_T(request.pitch) * request.height);
            if (!view)
                return Result::Failed;
        }
        if (!swap)
        {
            DXGI_SWAP_CHAIN_DESC1 desc {};
            desc.Width = request.width;
            desc.Height = request.height;
            desc.Format = format;
            desc.SampleDesc.Count = 1;
            desc.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
            desc.BufferCount = 2;
            desc.Scaling = DXGI_SCALING_STRETCH;
            desc.SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD;
            // Without tearing a windowed flip swap chain waits for the display even at interval 0, which
            // would cap a game that asked for no vsync at the refresh rate.
            ComPtr<IDXGIFactory5> factory5;
            BOOL allowed = FALSE;
            tearing = SUCCEEDED(factory.As(&factory5)) &&
                      SUCCEEDED(factory5->CheckFeatureSupport(DXGI_FEATURE_PRESENT_ALLOW_TEARING, &allowed,
                                                              sizeof(allowed))) &&
                      allowed;
            desc.Flags = tearing ? DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING : 0;
            // The game side's child window, made for this host alone.
            if (!IsWindow(target) || GetAncestor(target, GA_ROOT) != GetAncestor(window, GA_ROOT))
            {
                Log("window %08X is not a child of the game's window", request.window);
                return Result::Failed;
            }
            const HRESULT hr = factory->CreateSwapChainForHwnd(device.Get(), target, &desc, nullptr, nullptr, &swap);
            if (FAILED(hr))
            {
                Log("CreateSwapChainForHwnd failed %08lX", hr);
                return Result::Failed;
            }
            surface = target;
            factory->MakeWindowAssociation(surface, DXGI_MWA_NO_WINDOW_CHANGES | DXGI_MWA_NO_ALT_ENTER);
            if (overlayState && !(overlayState() & StateHooked))
            {
                Log("OptiScaler did not wrap the swap chain (no DXGI hooks): no NR, frame generation or menu");
                return Result::Unhooked;
            }
        }
        else
        {
            DXGI_SWAP_CHAIN_DESC1 desc {};
            const HRESULT descResult = swap->GetDesc1(&desc);
            if (FAILED(descResult))
            {
                Log("GetDesc1 failed %08lX", descResult);
                return Result::Failed;
            }
            // The D3D11 bridge invalidates the producer's history on successful ResizeBuffers,
            // including when its visible swap chain can keep the same buffers.
            if (desc.Width != request.width || desc.Height != request.height || desc.Format != format ||
                acceptedGeneration != generation)
            {
                HRESULT hr = swap->ResizeBuffers(0, request.width, request.height, format, desc.Flags);
                // 1.1.7.3: OptiScaler's bridge answers DXGI_ERROR_WAS_STILL_DRAWING while its own GPU copies
                // drain (4K with frame generation). A busy GPU is not a lost stage: retry for up to 2 s.
                for (int attempt = 0; hr == DXGI_ERROR_WAS_STILL_DRAWING && attempt < 100; ++attempt)
                {
                    Sleep(20);
                    hr = swap->ResizeBuffers(0, request.width, request.height, format, desc.Flags);
                }
                if (FAILED(hr))
                {
                    Log("ResizeBuffers failed %08lX", hr);
                    return Result::Failed;
                }
            }
        }
        acceptedGeneration = generation;
        built = true;
        Log("stage %llu: %ux%u format %u through %s", request.generation, request.width, request.height, request.format,
            request.transport == Transport::SharedTexture ? "a shared texture" : "shared memory");
        return Result::Ready;
    }

    // The game side's scene depth for the stage just built.
    Result TakeDepth(const dx9wire::Depth& request)
    {
        ReleaseDepth();
        const bool packed = request.format == DXGI_FORMAT_B8G8R8A8_UNORM;
        if (!built || request.generation != build.generation || request.width != build.width ||
            request.height != build.height || (request.format != DXGI_FORMAT_R32_FLOAT && !packed))
        {
            Log("scene depth for stage %llu (%ux%u format %u) does not fit stage %llu", request.generation,
                request.width, request.height, request.format, build.generation);
            return Result::Failed;
        }
        // A D3D10/11 shared handle opens in any process, sign-extended from the 32-bit side.
        const HANDLE handle = reinterpret_cast<HANDLE>(static_cast<intptr_t>(static_cast<int32_t>(request.handle)));
        D3D11_TEXTURE2D_DESC desc {};
        if (FAILED(device->OpenSharedResource(handle, IID_PPV_ARGS(&depthShared))) ||
            (depthShared->GetDesc(&desc), desc.Width != request.width || desc.Height != request.height ||
                                              desc.Format != static_cast<DXGI_FORMAT>(request.format)) ||
            (packed && (FAILED(device->CreateShaderResourceView(depthShared.Get(), nullptr, &depthPacked)) ||
                        !DepthShaders())))
        {
            Log("scene depth %08llX could not be opened as %ux%u %s", request.handle, request.width, request.height,
                packed ? "packed B8G8R8A8_UNORM" : "R32_FLOAT");
            ReleaseDepth();
            return Result::Failed;
        }
        D3D11_TEXTURE2D_DESC own {};
        own.Width = request.width;
        own.Height = request.height;
        own.MipLevels = own.ArraySize = own.SampleDesc.Count = 1;
        own.Format = DXGI_FORMAT_R32_TYPELESS;
        own.Usage = D3D11_USAGE_DEFAULT;
        own.BindFlags = D3D11_BIND_DEPTH_STENCIL | D3D11_BIND_SHADER_RESOURCE;
        D3D11_DEPTH_STENCIL_VIEW_DESC view {};
        view.Format = DXGI_FORMAT_D32_FLOAT;
        view.ViewDimension = D3D11_DSV_DIMENSION_TEXTURE2D;
        if (FAILED(device->CreateTexture2D(&own, nullptr, &depthTexture)) ||
            FAILED(device->CreateDepthStencilView(depthTexture.Get(), &view, &depthView)))
        {
            Log("no %ux%u depth buffer for the scene depth", request.width, request.height);
            ReleaseDepth();
            return Result::Failed;
        }
        Log("stage %llu: scene depth %ux%u from the game side%s", request.generation, request.width, request.height,
            packed ? " (packed)" : "");
        return Result::Ready;
    }

    Result TakeGameFence(const dx9wire::GameFence& request)
    {
        Handle handle(reinterpret_cast<HANDLE>(static_cast<uintptr_t>(request.handle))); // closed on return
        gameFence.Reset();
        ComPtr<ID3D11Device5> device5;
        if (!built || request.generation != build.generation || !handle || !gameFenceEvent ||
            FAILED(device.As(&device5)) || FAILED(device5->OpenSharedFence(handle.value, IID_PPV_ARGS(&gameFence))))
        {
            gameFence.Reset();
            Log("stage %llu: game-side shared fence refused", request.generation);
            return Result::Failed;
        }
        Log("stage %llu: game-side shared fence taken", request.generation);
        return Result::Ready;
    }

    // Bounded CPU wait on this host thread; never a GPU-side Wait on a peer fence.
    bool WaitGameFence(uint64_t value)
    {
        const uint64_t softDeadline = lifecycle->softDeadline; // packed field: copy, never bind a reference
        const uint64_t limit = (std::min)(softDeadline, GetTickCount64() + CopyWaitMs);
        for (;;)
        {
            const uint64_t completed = gameFence->GetCompletedValue();
            if (completed == UINT64_MAX) return false;
            if (completed >= value) return true;
            const DWORD left = Remaining(limit);
            if (!left) return false;
            if (!ResetEvent(gameFenceEvent.value) || FAILED(gameFence->SetEventOnCompletion(value, gameFenceEvent.value)))
                return false;
            const HANDLE handles[] { gameFenceEvent.value, game.value };
            const DWORD waited = WaitForMultipleObjects(2, handles, FALSE, left);
            if (waited != WAIT_OBJECT_0 && waited != WAIT_TIMEOUT) return false;
        }
    }

    // Shared inputs retain their original ACK until the next admission proves
    // their GPU reads complete. No copy-completion polling belongs in Frame.
    bool Frame(const dx9wire::Frame& frame)
    {
        if (pendingCopy) return false;
        if (!built || frame.generation != build.generation)
            return Reply(Kind::Frame, Result::Failed, 0, frame.id);
        if (frame.syncInterval & FrameGameFence)
        {
            uint64_t value = 0;
            if (!lifecycle || !gameFence || frame.textCount > 12)
                return Reply(Kind::Frame, Result::Failed, 0, frame.id);
            std::memcpy(&value, &frame.text[12], sizeof(value));
            if (!value || !WaitGameFence(value))
            {
                if (++gameFenceMisses == 1 || gameFenceMisses % 60 == 0)
                    Log("frame %llu: game-side copy not complete within the admission slice (%llu misses); native fallback",
                        frame.id, gameFenceMisses);
                // No GPU read of the shared colour or depth was issued for this frame.
                return CompleteFrame(PendingCopy{frame, DXGI_ERROR_WAS_STILL_DRAWING, true, false});
            }
        }
        if (addText && frame.textCount)
        {
            const uint32_t textCount = frame.textCount; // packed field: copy, never bind a reference
            addText(frame.text, (std::min)(textCount, static_cast<uint32_t>(ARRAYSIZE(frame.text))));
        }
        const UINT interval = frame.syncInterval & FrameIntervalMask;
        const bool depth = (frame.syncInterval & FrameDepth) && depthView;
        {
            HostProgress::Scope progress(HostProgress::Phase::HostInputCopy);
            ComPtr<ID3D11Texture2D> back;
            if (FAILED(swap->GetBuffer(0, IID_PPV_ARGS(&back))))
                return Reply(Kind::Frame, Result::Failed, 0, frame.id);
            if (shared)
                context->CopyResource(back.Get(), shared.Get());
            else
                context->UpdateSubresource(back.Get(), 0, nullptr, view, build.pitch, 0);
            // The ownership marker covers every read of the game's color/depth.
            if (depth && depthPacked)
                DecodeDepth();
            else if (depth)
                context->CopyResource(depthTexture.Get(), depthShared.Get());
            if (shared || depth)
            {
                if (copyFence)
                {
                    const HRESULT signalled = fenceContext->Signal(copyFence.Get(), ++copyValue);
                    if (FAILED(signalled))
                    {
                        Reply(Kind::Frame, Result::Failed, static_cast<uint32_t>(signalled), frame.id);
                        return false;
                    }
                }
                else context->End(copied.Get());
            }
        }
        // OptiScaler's Present runs before the swap chain's own and reads the depth buffer bound now. A frame without
        // depth leaves none bound, so OptiScaler makes its own as before.
        if (depth || depthBound)
        {
            ID3D11DepthStencilView* bound = depth ? depthView.Get() : nullptr;
            context->OMSetRenderTargets(0, nullptr, bound);
            depthBound = depth;
        }
        depthFrames += depth ? 1 : 0;
        const bool missed = lifecycle && !Remaining(lifecycle->softDeadline);
        bool rejected = false;
        HRESULT hr = DXGI_ERROR_WAS_STILL_DRAWING;
        double presentMs = 0;
        if (!missed)
        {
            const auto identity = lifecycle ? lifecycle->key.Identity() : FrameLifecycle::FrameIdentity{};
            static_assert(sizeof(identity) == 40);
            struct CoreScope
            {
                void (WINAPI *leave)() = nullptr;
                ~CoreScope()
                {
                    if (leave) HostProgress::Call(HostProgress::Phase::HostEndFrame, [&] { leave(); });
                }
            } scope;
            if (lifecycle)
            {
                // Both the pointer and callee live in this x64 helper. The pipe carried values.
                rejected = !beginFrame || !endFrame ||
                    !HostProgress::Call(HostProgress::Phase::HostBeginFrame,
                                        [&] { return beginFrame(&identity, sizeof(identity)); });
                if (!rejected) scope.leave = endFrame;
                else Log("identity-handoff-missing session=%llu generation=%llu frame=%llu presentId=%llu",
                         session, build.generation, frame.id, identity.presentId);
            }
            if (!rejected)
            {
                const auto presentStart = Clock::now();
                hr = HostProgress::Call(HostProgress::Phase::HostPresent, [&] {
                    return swap->Present(interval, tearing && !interval ? DXGI_PRESENT_ALLOW_TEARING : 0);
                });
                presentMs = ElapsedMs(presentStart);
            }
        }
        if (hr == DXGI_ERROR_DEVICE_REMOVED || hr == DXGI_ERROR_DEVICE_RESET || hr == DXGI_ERROR_DEVICE_HUNG)
        {
            const HRESULT reason = device->GetDeviceRemovedReason();
            Log("frame %llu: device lost, Present %08lX, reason %08lX", frame.id, hr, reason);
            Reply(Kind::Frame, Result::DeviceLost, static_cast<uint32_t>(reason), frame.id);
            return false;
        }
        PendingCopy completion {frame, hr, missed, rejected, presentMs};
        if (shared || depth)
        {
            pendingCopy = completion;
            return true;
        }
        // UpdateSubresource has already snapped the shared CPU memory before it
        // returns. With no shared depth, there is no GPU input ownership to wait on.
        return CompleteFrame(completion);
    }

    bool CompleteFrame(const PendingCopy& completion)
    {
        const auto& frame = completion.frame;
        const auto hr = completion.presentResult;
        const auto missed = completion.missed, rejected = completion.rejected;
        const auto presentMs = completion.presentMs, drainMs = completion.drainMs;
        const UINT interval = frame.syncInterval & FrameIntervalMask;
        if (lifecycle && (frame.id == 1 || frame.id % 600 == 0 || missed || drainMs + presentMs >= GameplaySoftMs))
        {
            Log("session=%llu generation=%llu frame=%llu presentId=%llu viewport=%u queueDrainMs=%.3f",
                session, build.generation, frame.id, lifecycle->key.present, lifecycle->key.viewport, drainMs);
            if (!missed && !rejected) Log("session=%llu generation=%llu frame=%llu presentId=%llu presentMs=%.3f",
                            session, build.generation, frame.id, lifecycle->key.present, presentMs);
        }
        // No outstanding shared-frame copy or Present remains here. The optional core
        // export rebinds only its presenter; host/game/pipe/stage identities stay intact.
        if (missed || rejected)
            return Reply(Kind::Frame, Result::NativeFallback, 0, frame.id);
        if (presentBoundary)
            HostProgress::Call(HostProgress::Phase::HostBoundary,
                               [&] { return presentBoundary(swap.Get(), build.generation); });
        const uint32_t state = overlayState ?
            HostProgress::Call(HostProgress::Phase::HostOverlay, [&] { return overlayState(); }) : 0;
        // Only upgraded producers request this result. Old peers retain their
        // defined Failed response; no unknown enum/layout reaches an old proxy.
        if (hr == DXGI_ERROR_WAS_STILL_DRAWING && (frame.syncInterval & FrameDeferredAck))
            return Reply(Kind::Frame, Result::Deferred, static_cast<uint32_t>(hr), frame.id, state);
        if (SUCCEEDED(hr) && (++presented == 1 || presented % 600 == 0))
            Log("frame %llu presented (%llu so far) at interval %u, Present %08lX, menu %u, frame generation %u, "
                "scene depth %llu",
                frame.id, presented, interval, hr, state & StateMenu, (state & StateFrameGen) >> 1, depthFrames);
        return Reply(Kind::Frame, FAILED(hr) ? Result::Failed : Result::Presented, static_cast<uint32_t>(hr), frame.id,
                     state);
    }

    // Serviced only before accepting the next request. A 150 ms slice is Late,
    // never proof that the game may overwrite its stage. The bridge owns final
    // request retirement; until then this host keeps the same marker and ACK.
    bool ResumeFrame()
    {
        if (!pendingCopy) return true;
        auto& pending = *pendingCopy;
        const auto deadline = GetTickCount64() + CopyWaitMs;
        const auto drainStart = Clock::now();
        HRESULT done = S_FALSE;
        {
            HostProgress::Scope progress(HostProgress::Phase::HostCopyDrain);
            if (copyFence)
            {
                const auto completed = copyFence->GetCompletedValue();
                if (completed == UINT64_MAX) done = E_FAIL;
                else if (completed >= copyValue) done = S_OK;
                else
                {
                    if (!pending.submitted)
                    {
                        if (!ResetEvent(copyEvent.value)) done = E_FAIL;
                        else done = copyFence->SetEventOnCompletion(copyValue, copyEvent.value);
                        if (SUCCEEDED(done))
                        {
                            context->Flush();
                            pending.submitted = true;
                            done = S_FALSE;
                        }
                    }
                    if (!FAILED(done))
                    {
                        const HANDLE handles[] {copyEvent.value, game.value};
                        const DWORD waited = WaitForMultipleObjects(2, handles, FALSE, Remaining(deadline));
                        if (waited == WAIT_OBJECT_0)
                        {
                            const auto value = copyFence->GetCompletedValue();
                            done = value != UINT64_MAX && value >= copyValue ? S_OK : E_FAIL;
                        }
                        else if (waited != WAIT_TIMEOUT) done = E_FAIL;
                    }
                }
            }
            else
            {
                while ((done = context->GetData(copied.Get(), nullptr, 0, D3D11_ASYNC_GETDATA_DONOTFLUSH)) == S_FALSE)
                {
                    if (!pending.submitted)
                    {
                        context->Flush();
                        pending.submitted = true;
                    }
                    if (WaitForSingleObject(game.value, 0) != WAIT_TIMEOUT) { done = E_FAIL; break; }
                    if (!Remaining(deadline)) break;
                    Sleep(0);
                }
            }
        }
        pending.drainMs += ElapsedMs(drainStart);
        if (done == S_FALSE)
        {
            if (!pending.lateReported)
            {
                Log("frame %llu: shared-input copy late after %lu ms admission slice; retaining original ACK",
                    pending.frame.id, CopyWaitMs);
                pending.lateReported = true;
            }
            return true;
        }
        if (done != S_OK)
        {
            Log("frame %llu: shared-input completion failed %08lX", pending.frame.id, done);
            Reply(Kind::Frame, Result::Failed, static_cast<uint32_t>(done), pending.frame.id);
            return false;
        }
        const auto completed = pending;
        pendingCopy.reset();
        return CompleteFrame(completed);
    }

    int Run()
    {
        for (;;)
        {
            if (pendingCopy)
            {
                if (!ResumeFrame())
                {
                    if (lifecycle) HostProgress::FinishFrame(0);
                    return 2;
                }
                if (pendingCopy) continue;
                if (lifecycle)
                {
                    HostProgress::FinishFrame(1);
                    lifecycle.reset();
                }
                identifiedReply = false;
            }
            Header header;
            if (!Receive(pipe.value, game.value, &header, sizeof(header), INFINITE) || !ValidHeader(header))
            {
                Log("pipe closed or malformed request; leaving");
                return 1;
            }
            union
            {
                dx9wire::Hello hello;
                dx9wire::Build build;
                dx9wire::Frame frame;
                dx9wire::Depth depth;
                dx9wire::GameFence gameFence;
                dx9wire::Session session;
                dx9wire::IdentifiedFrame identified;
                dx9wire::LifecycleFrame lifecycle;
            } body {};
            if (header.bytes && !Receive(pipe.value, game.value, &body, header.bytes))
                return 1;
            bool ok = true;
            switch (header.kind)
            {
            case Kind::Hello:
            {
                // HostDepth: this host takes the game side's scene depth (dx9_wire.h).
                const bool helloOk = Hello(body.hello);
                ok = Reply(Kind::Hello, helloOk ? Result::Ready : Result::Failed, 0, 0, 0, HostDepth | HostPackedDepth | HostDeferred | HostIdentity | (beginFrame && endFrame ? HostLifecycleFrame : 0) | (copyFence && gameFenceEvent ? HostGameFence : 0));
                break;
            }
            case Kind::LifecycleSession:
            case Kind::Session:
                // One nonce per authenticated pipe/process. Never rebind a live
                // stage to another session or accept a zero identity.
                if (session || built || !body.session.id ||
                    (header.kind == Kind::LifecycleSession && (!beginFrame || !endFrame))) return 1;
                session = body.session.id;
                extendedSession = header.kind == Kind::LifecycleSession;
                ok = Reply(header.kind, Result::Ready);
                break;
            case Kind::Depth:
                ok = Reply(Kind::Depth, TakeDepth(body.depth));
                break;
            case Kind::GameFence:
                ok = Reply(Kind::GameFence, TakeGameFence(body.gameFence));
                break;
            case Kind::Build:
                ok = Reply(Kind::Build, Build(body.build));
                break;
            case Kind::Frame:
                if (session) return 1; // negotiated clients cannot bypass identity
                if (!Frame(body.frame))
                    return 2;
                break;
            case Kind::LifecycleFrame:
            {
                const auto& request = body.lifecycle;
                const auto& key = request.key;
                const auto identity = key.Identity();
                if (!extendedSession || !identity.Valid() || !built || !session || key.session != session || key.generation != build.generation ||
                    request.frame.generation != key.generation || !request.frame.id || request.frame.id <= lastFrame ||
                    key.render <= lastRender || !key.present || key.present <= lastPresent || key.viewport != 1 || !request.softDeadline)
                {
                    Log("HF2 lifecycle rejected session=%llu expectedSession=%llu generation=%llu expectedGeneration=%llu "
                        "frame=%llu lastFrame=%llu render=%llu lastRender=%llu present=%llu lastPresent=%llu viewport=%u soft=%llu",
                        key.session, session, key.generation, build.generation, request.frame.id, lastFrame,
                        key.render, lastRender, key.present, lastPresent, key.viewport, request.softDeadline);
                    return 1;
                }
                lastFrame = request.frame.id;
                lastPresent = key.present;
                lastRender = key.render;
                lifecycle = request;
                HostProgress::BeginFrame(session, key.generation, request.frame.id, key.render, key.present,
                                         key.viewport, request.softDeadline);
                const bool frameReturned = Frame(request.frame);
                if (!pendingCopy) HostProgress::FinishFrame(frameReturned ? 1u : 0u);
                if (!frameReturned) return 2;
                if (!pendingCopy) lifecycle.reset();
                break;
            }
            case Kind::IdentifiedFrame:
                if (extendedSession || !session || body.identified.session != session || !body.identified.frame.id ||
                    body.identified.frame.id <= lastFrame || !built ||
                    body.identified.frame.generation != build.generation)
                    return 1;
                lastFrame = body.identified.frame.id;
                identifiedReply = true;
                if (!Frame(body.identified.frame)) return 2;
                if (!pendingCopy) identifiedReply = false;
                break;
            case Kind::Drop:
                Release();
                ok = Reply(Kind::Drop, Result::Ready);
                break;
            case Kind::Quit:
                Reply(Kind::Quit, Result::Ready);
                return 0;
            }
            if (!ok)
                return 1;
        }
    }
};
} // namespace

int wmain(int argc, wchar_t** argv)
{
    wchar_t path[MAX_PATH] {};
    GetModuleFileNameW(nullptr, path, MAX_PATH);
    folder = std::filesystem::path(path).parent_path();
    if (argc < 3)
        return 64;
    const DWORD gamePid = static_cast<DWORD>(_wtoi(argv[2]));
    Host host;
    host.game.reset(OpenProcess(SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION, FALSE, gamePid));
    // The last session's OptiScaler.log is kept beside the new one, so a host that failed can be read
    // after the next has started.
    MoveFileExW((folder / L"OptiScaler.log").c_str(), (folder / L"OptiScaler.previous.log").c_str(),
                MOVEFILE_REPLACE_EXISTING);
    // OptiScaler hooks the dxgi.dll and d3d11.dll this program already imports, as it does in a game.
    const HMODULE opti = LoadLibraryW((folder / L"OptiScaler.dll").c_str());
    Log("host %lu for game %lu, OptiScaler.dll %s", GetCurrentProcessId(), gamePid, opti ? "loaded" : "missing");
    if (!opti)
        return 66;
    host.beginFrame = std::bit_cast<decltype(host.beginFrame)>(GetProcAddress(opti, "LemmylevniBeginFrame103"));
    host.endFrame = std::bit_cast<decltype(host.endFrame)>(GetProcAddress(opti, "LemmylevniEndFrame103"));
    if (!host.beginFrame || !host.endFrame)
        Log("identity-handoff-missing: core lacks the complete Lemmylevni frame scope");
    host.overlayState = reinterpret_cast<uint32_t (*)()>(GetProcAddress(opti, "OptiScalerOverlayState"));
    host.addText = reinterpret_cast<void (*)(const wchar_t*, uint32_t)>(GetProcAddress(opti, "OptiScalerAddText"));
    host.presentBoundary = reinterpret_cast<uint32_t (*)(IUnknown*, uint64_t)>(
        GetProcAddress(opti, "OptiScalerHostPresentBoundary"));
    WaitForOptiScalerThreads(opti);
    host.pipe.reset(
        CreateFileW(argv[1], GENERIC_READ | GENERIC_WRITE, 0, nullptr, OPEN_EXISTING, FILE_FLAG_OVERLAPPED, nullptr));
    ULONG server = 0;
    if (!host.game || !host.pipe || !GetNamedPipeServerProcessId(host.pipe.value, &server) || server != gamePid)
    {
        Log("cannot reach the game's pipe");
        return 65;
    }
    // Optional diagnostics are opened only after the existing pipe/PID authentication.
    // Old proxies omit the argument; old cores omit the export. Neither is a failure.
    bool hostProgress = false, coreProgress = false;
    if (argc >= 4 && HostProgress::Attach(argv[3], gamePid))
    {
        hostProgress = true;
        using AttachProgress = BOOL (WINAPI*)(const wchar_t*, UINT);
        const auto attach = std::bit_cast<AttachProgress>(GetProcAddress(opti, "LemmylevniAttachHostProgress"));
        coreProgress = attach && attach(argv[3], gamePid);
    }
    Log("HF2 progress journal host=%u core=%u; wire=%u softMs=%lu hardMs=%lu",
        unsigned(hostProgress), unsigned(coreProgress), Version,
        static_cast<unsigned long>(GameplaySoftMs), static_cast<unsigned long>(GameplayAnswerTimeoutMs));
    const int code = host.Run();
    host.Release();
    if (host.swap)
    {
        const auto releaseStart = Clock::now();
        host.swap.Reset();
        Log("session=%llu generation=%llu frame=%llu swapchainReleaseMs=%.3f",
            host.session, host.build.generation, host.lastFrame, ElapsedMs(releaseStart));
    }
    Log("host leaving with %d after %llu frames", code, host.presented);
    return code;
}
