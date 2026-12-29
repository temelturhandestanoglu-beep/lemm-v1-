#pragma once
#include <menu/GameAdviceProfile.h>

namespace GameAdvice
{
struct Live
{
    Conditions conditions {};
    uint64_t key = 0, identity = 0;
    std::string name, gpu, scaler, engine;
};
inline const char* ApiName(unsigned api)
{
    switch (api)
    {
    case API::DX9: return "DX9";
    case API::DX11: return "DX11";
    case API::DX12: return "DX12";
    case API::OpenGL: return "OpenGL";
    case API::Vulkan: return "Vulkan";
    case 101: return "DX9 x86";
    case 102: return "DXGI x86";
    case 103: return "OpenGL x86";
    default: return "?";
    }
}

// Only the menu submits a job. While busy, only the callback touches the payload.
struct Profiles
{
    std::atomic<bool> busy {false};
    uint64_t key = 0, expected = 0;
    Command command {};
    Preference preference {};
    Record result {};
#ifdef _WIN32
    HMODULE owner = nullptr;
    static void CALLBACK Run(PTP_CALLBACK_INSTANCE instance, void* data) noexcept
    {
        auto& job = *static_cast<Profiles*>(data);
        FreeLibraryWhenCallbackReturns(instance, job.owner);
        try
        {
            wchar_t folder[32768];
            const DWORD n = GetEnvironmentVariableW(L"LOCALAPPDATA",folder,32768);
            if (n && n < 32768 && fs::path(folder).is_absolute())
                job.result = Store(fs::path(folder) / L"Lemmylevni" / L"GameAdvice",job.key,job.command,
                                   job.expected,job.preference);
            else job.result = {ResultCode::Error};
        }
        catch (...) { job.result = {ResultCode::Error}; }
        job.busy.store(false,std::memory_order_release);
    }
#endif
    void Submit(uint64_t game, Command cmd, uint64_t version, Preference p)
    {
        if (!game || busy.load(std::memory_order_acquire)) return;
        command = cmd;
        key = game;
        expected = version;
        preference = p;
        busy.store(true,std::memory_order_release);
#ifdef _WIN32
        if (GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS,reinterpret_cast<LPCWSTR>(this),&owner))
        {
            if (TrySubmitThreadpoolCallback(Run,this,nullptr)) return;
            FreeLibrary(owner);
        }
#endif
        result = {ResultCode::Error};
        busy.store(false,std::memory_order_release);
    }
};

#ifdef _WIN32
struct Identity
{
    std::string path;
    unsigned origin = 0;
};
inline Identity Identify(bool host, DWORD windowOwner)
{
    DWORD pid = GetCurrentProcessId();
    unsigned origin = 0;
    if (host)
    {
        if (!windowOwner || windowOwner == pid) return {};
        int count = 0;
        auto args = CommandLineToArgvW(GetCommandLineW(),&count);
        if (!args) return {};
        const auto kind = count == 3 ? BridgeApi(args[1],args[2],windowOwner) : Bridge::Unknown;
        LocalFree(args);
        if (kind == Bridge::Unknown) return {};
        origin = 100 + unsigned(kind);
        pid = windowOwner;
    }
    HANDLE process = host ? OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION,FALSE,pid) : GetCurrentProcess();
    if (!process) return {};
    std::wstring path(32768,L'\0');
    DWORD size = DWORD(path.size());
    const bool ok = QueryFullProcessImageNameW(process,0,path.data(),&size) != 0;
    if (host) CloseHandle(process);
    if (!ok || !size) return {};
    path.resize(size);
    const auto u8 = fs::path(path).u8string();
    std::string text(reinterpret_cast<const char*>(u8.data()),u8.size());
    if (SharedHost(text)) return {};
    return {text,origin};
}

// All feature and adapter values come from the existing render-menu snapshot.
// Never borrow a game feature or start another device probe from the menu.
struct Probe
{
    const MenuFeature* feature = nullptr;
    const GpuInformation* gpu = nullptr;
    HWND window = nullptr;
    Live operator()(const State& state, const View& v) const
    {
        Live out {};
        auto& c = out.conditions;
        const auto root = GetAncestor(window,GA_ROOT);
        DWORD owner = 0;
        GetWindowThreadProcessId(root,&owner);
        c.window = reinterpret_cast<uintptr_t>(root);
        c.windowMode = unsigned(GetWindowLongPtrW(root,GWL_STYLE)) & (WS_POPUP | WS_CAPTION | WS_MAXIMIZE);
        c.focus = root && root == GetForegroundWindow() && !IsIconic(root);
        c.api = unsigned(state.swapchainApi);
        c.host = SharedHost(state.gameExe);
        static DWORD lastOwner = 0;
        static Identity id;
        static uint64_t retry = 0;
        if (owner && (lastOwner != owner || (id.path.empty() && GetTickCount64() >= retry)))
        {
            id = Identify(c.host,owner);
            lastOwner = owner;
            retry = GetTickCount64() + 5000;
        }
        c.origin = c.host ? (owner ? id.origin : 0u) : unsigned(state.api);
        c.bridge = c.host || state.swapchainInteropApi != SwapchainInteropApi::None;
        if (!c.host && state.swapchainInteropApi == SwapchainInteropApi::Dx9wDx12) c.origin = API::DX9;
        if (!c.host && state.swapchainInteropApi == SwapchainInteropApi::Dx11wDx12) c.origin = API::DX11;
        const auto& f = v.frame;
        c.format = f.format;
        c.modelW = v.model.modelWidth;
        c.modelH = v.model.modelHeight;
        c.fgInput = unsigned(state.activeFgInput);
        c.fgOutput = unsigned(state.activeFgOutput);
        c.fgProvider = unsigned(state.activeFgNvngx);
        c.refused = v.model.motionRefused != 0;
        c.runtime = v.model.modelWidth && v.model.modelHeight;
        c.jittered = f.jittered;
        c.input = !f.inputKnown ? Colour::Unknown : f.hdrInput ? Colour::HDR : Colour::SDR;
        if (f.path == Path::Present)
        {
            // A native Present-only game need never create an NGX feature.
            if (!c.bridge) { c.origin = c.api; c.direct = true; }
            c.renderW = c.outputW = f.width;
            c.renderH = c.outputH = f.height;
            if (feature && feature->IsInited() && !feature->IsFrozen()) c.upscaler = 1;
        }
        else if (feature && feature->IsInited() && !feature->IsFrozen() && feature->FrameCount() > 0)
        {
            c.renderW = feature->RenderWidth();
            c.renderH = feature->RenderHeight();
            c.outputW = feature->DisplayWidth();
            c.outputH = feature->DisplayHeight();
            c.upscaler = unsigned(feature->GetUpscalerType()) + 1;
            out.scaler = feature->Name();
            c.dynamic = feature->DynamicResolution();
            c.jittered |= feature->JitteredMV();
            c.bridge |= feature->IsWithDx12();
            if (!c.host) c.origin = unsigned(feature->Api());
            if (f.inputKnown && f.hdrInput != feature->IsHdr()) c.input = Colour::Unknown;
        }
        const auto& report = PresentOutput::current;
        const auto& space = PresentOutput::active ? report.space : state.outputColorSpace;
        c.transfer = unsigned(space.transfer);
        c.range = unsigned(space.range);
        c.output = IdentifyColour(space.valid,space.transfer == ColorTransfer::PQ || space.transfer == ColorTransfer::HLG,
            space.transfer == ColorTransfer::Linear,space.transfer == ColorTransfer::SRGB &&
            space.range == ColorRange::Full && space.model == ColorModel::RGB && space.primaries == ColorPrimaries::Rec709,
            PresentOutput::active && report.initialSdr && report.format == DXGI_FORMAT_R10G10B10A2_UNORM);
        // The verified x86 host creates an 8-bit flip chain with the DXGI default
        // transfer. This describes the host buffer only, never the display or an RGB10 surface.
        if (c.host && c.origin && f.path == Path::Present && !space.valid && !state.hdrOutputActive &&
            (f.format == DXGI_FORMAT_B8G8R8A8_UNORM || f.format == DXGI_FORMAT_R8G8B8A8_UNORM))
        {
            c.hostDefault = true;
            c.output = Colour::SDR;
        }
        if (f.path == Path::Present && c.output != Colour::SDR) c.input = Colour::Unknown;
        if (gpu)
        {
            out.gpu = gpu->name;
            c.device = gpu->deviceId;
            c.vram = gpu->dedicatedVramInBytes;
            c.software = gpu->softwareAdapter;
            c.adapter = (uint64_t(uint32_t(gpu->luid.HighPart)) << 32) | gpu->luid.LowPart;
            c.driver = fs::hash_value(gpu->driverStore);
        }
        if (owner && !id.path.empty())
        {
            out.name = std::string(Leaf(id.path));
            out.identity = Index(id.path);
            const auto version = c.host ? std::string_view{} : std::string_view(state.gameVersion);
            out.key = GameKey(id.path,version,c.origin,c.api);
        }
        if (!c.host) out.engine = std::string(magic_enum::enum_name(state.gameEngine));
        return out;
    }
};
#else
// Headless ImGui tests inject the same value snapshot without creating a device.
struct Probe
{
    Live snapshot {};
    Live operator()(const State&, const View&) const { return snapshot; }
};
#endif
}
