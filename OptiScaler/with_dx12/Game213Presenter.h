// GPL-3.0. Host-only observation of completed XeFG presents.
#pragma once
#include <dlssnr/amd/GameTrial.h>
#include <proxies/XeFG_Proxy.h>
#include <xefg_swapchain.h>
#include <spdlog/spdlog.h>
#include <chrono>
#include <random>

namespace LemmyHud213
{
extern std::atomic<uint64_t> session;
}
namespace Game213
{
inline void Write(const std::string& line)
{
    LOG_INFO("{}", line);
    // This sparse stream contains section boundaries, user events and 15 s checkpoints only.
    spdlog::default_logger()->flush();
}

inline std::string Hardware(ID3D12Device* device)
{
    std::string name = "unknown", version = "unknown";
    Microsoft::WRL::ComPtr<IDXGIFactory4> factory;
    Microsoft::WRL::ComPtr<IDXGIAdapter1> adapter;
    if (device && SUCCEEDED(CreateDXGIFactory1(IID_PPV_ARGS(&factory))) &&
        SUCCEEDED(factory->EnumAdapterByLuid(device->GetAdapterLuid(), IID_PPV_ARGS(&adapter))))
    {
        DXGI_ADAPTER_DESC1 info {};
        if (SUCCEEDED(adapter->GetDesc1(&info)))
        {
            char utf[520] {};
            if (WideCharToMultiByte(CP_UTF8, 0, info.Description, -1, utf, sizeof(utf), nullptr, nullptr))
                name = utf;
            std::replace(name.begin(), name.end(), ' ', '_');
        }
        LARGE_INTEGER v {};
        if (SUCCEEDED(adapter->CheckInterfaceSupport(__uuidof(IDXGIDevice), &v)))
            version = std::format("{}.{}.{}.{}", HIWORD(v.HighPart), LOWORD(v.HighPart), HIWORD(v.LowPart),
                                  LOWORD(v.LowPart));
    }
    return " gpu=" + name + " driver=" + version;
}

inline void Apply()
{
    const auto version = LemmyHud213::session.load();
    if (bool(version & 1) != trial.Hud())
        LemmyHud213::session.store(version + 1);
    const auto epoch = LemmyMotion::session.load();
    const unsigned desired = trial.Edge() && !guard ? LemmyMotion::Camera : 0;
    if (LemmyMotion::Options(epoch) != desired)
    {
        LemmyMotion::session.store(LemmyMotion::NextSession(epoch, desired));
        LemmyMotion::stage.store(LemmyMotion::Stage::Idle);
    }
}

struct PresentTrial
{
    bool enabled = false, ready = false, cut = false;
    unsigned width = 0, height = 0;
    explicit PresentTrial(bool test) : enabled(test && !trial.done)
    {
        if (!enabled)
            return;
        tagged = guided = false;
        sample = {};
        auto cfg = Config::Instance();
        if (cfg->FGXeFGUIComposition.value_or_default())
        {
            cfg->FGXeFGUIComposition.set_volatile_value(false);
            conflict = true;
            Write("LemmyTest UIComposition suppressed_for_session=1");
        }
    }
    void After(IFGFeature_Dx12* fg, ID3D12Device* dev, HWND window, HRESULT result)
    {
        if (!enabled)
            return;
        const auto cfg = Config::Instance();
        const bool isXe = fg && State::Instance().activeFgOutput == FGOutput::XeFG &&
                          State::Instance().activeFgInput == FGInput::Upscaler;
        auto ctx = isXe ? static_cast<xefg_swapchain_handle_t>(fg->SwapchainContext()) : nullptr;
        Frame f;
        f.now = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now().time_since_epoch()).count();
        f.context = reinterpret_cast<uintptr_t>(ctx);
        f.menu = MenuCommon::IsVisible();
        const HWND root = window ? GetAncestor(window, GA_ROOT) : nullptr;
        f.foreground = root && GetForegroundWindow() == root && !IsIconic(root);
        f.reset = cut;
        f.motion = sample;
        f.hud = tagged;
        f.edge = guided;
        f.blocked = guard;
        f.conflict = conflict || (isXe && (fg->IsUsingUIAny() || fg->IsUsingHudlessAny()));
        f.edited = edits.exchange(0);
        f.warn = warnings.exchange(0);
        f.bad = errors.exchange(0);
        static bool down = false;
        const bool pressed = (GetAsyncKeyState(VK_SCROLL) & 0x8000) != 0;
        f.mark = f.foreground && pressed && !down;
        down = pressed;
        if (ctx && ready && cfg->FGEnabled.value_or_default() && cfg->DlssNrEnabled.value_or_default() &&
            fg->IsActive() && !fg->IsPaused() && XeFGProxy::GetLastPresentStatus() && result == S_OK)
        {
            xefg_swapchain_present_status_t status {};
            const auto hr = XeFGProxy::GetLastPresentStatus()(ctx, &status);
            if (hr < 0 || status.frameGenResult < 0)
                ++f.bad;
            if (hr > 0 || status.frameGenResult > 0)
                ++f.warn;
            f.generated = hr == XEFG_SWAPCHAIN_RESULT_SUCCESS &&
                          status.frameGenResult == XEFG_SWAPCHAIN_RESULT_SUCCESS && status.isFrameGenEnabled;
            f.shown = status.framesPresented;
        }
        if (!trial.On())
        {
            // Do not start on a loading spinner or a looping title card. Require three
            // consecutive generated frames with actual camera displacement first.
            static unsigned moving = 0;
            const bool live = f.generated && f.shown >= 2 && f.motion.valid && f.motion.live && !f.menu &&
                              f.foreground && !cut && f.motion.x * f.motion.x + f.motion.y * f.motion.y >= .25f;
            moving = live ? moving + 1 : 0;
            if (moving < 3)
                return;
            uint64_t seed = GetTickCount64() ^ (uint64_t(GetCurrentProcessId()) << 32) ^
                            uint64_t(std::chrono::high_resolution_clock::now().time_since_epoch().count());
            try
            {
                std::random_device rd;
                seed ^= uint64_t(rd()) << 32;
                seed ^= rd();
            }
            catch (...)
            {
            }
            trial.Start(seed,
                        std::format("engine={} multiplier={} size={}x{}",
                                    cfg->LegacyFlowEngine.value_or_default() == 1 ? "F5" : "FidelityFX",
                                    fg->GetInterpolatedFrameCount() + 1, width, height) +
                            Hardware(dev),
                        Write);
            Apply();
        }
        // Requested model controls can change while a previous network is still active.
        // Actual runtime choices are reported separately by the SDR meter.
        static uint64_t lastSettings = UINT64_MAX;
        const unsigned passes = cfg->MochizukiRenoPasses.value_or_default();
        const bool aco = cfg->MochizukiAco.value_or_default();
        const bool int4 = aco && cfg->MochizukiInt4.value_or_default();
        const bool original = int4 || cfg->MochizukiOriginalModel.value_or_default();
        const bool optimized = int4 || (!original && aco && cfg->MochizukiExperimental.value_or_default());
        const uint64_t settings = (uint64_t(passes) << 2) | (unsigned(optimized) << 1) | unsigned(original);
        if (settings != lastSettings)
        {
            if (lastSettings != UINT64_MAX && !f.edited)
                ++f.edited;
            lastSettings = settings;
            Write("LemmyTest model_request" + trial.Fields() +
                  std::format(" t_ms={} model={} passes={} optimized={}", trial.stats.ms,
                              original ? "SilverAardwold" : "SmallFp8", passes, int(optimized)));
        }
        static unsigned lastEngine = cfg->LegacyFlowEngine.value_or_default();
        auto current = cfg->LegacyFlowEngine.value_or_default();
        if (lastEngine != current)
        {
            ++f.edited;
            lastEngine = current;
            Write("LemmyTest engine_change" + trial.Fields() + " value=" + std::to_string(current));
        }
        if (trial.Tick(f, Write))
            Apply();
    }
};
} // namespace Game213
