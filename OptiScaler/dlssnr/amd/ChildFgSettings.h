#pragma once

#include <Config.h>
#include <Logger.h>
#include <State.h>
#include <proxies/XeFG_Proxy.h>
#include <telemetry/MfgTelemetry.h>
#include <Util.h>

#include <algorithm>
#include <atomic>
#include <climits>
#include <cstring>

// The menu's XeFG choices for the child-window presenters of the Vulkan and OpenGL routes.
namespace AmdPresentExperimental
{
// What the running presenter reports, for the menu. Zero while no presenter runs.
inline std::atomic<int> childFgMaximum = 0;
inline std::atomic<int> childFgInterpolated = 0;
// Whether the presenter's window shows XeFG's frames, for the FPS overlay.
inline std::atomic<bool> childFgShown = false;
inline std::atomic<std::uintptr_t> childFgStatusOwner{0};
// The frames a second XeFG presents, at most the display's refresh rate when they cannot tear, for the FPS overlay.
// Zero when the presenter does not measure it.
inline std::atomic<float> childFgOutputFps = 0;

struct ChildFgSettings
{
    int interpolated = 0;
    int cap = INT_MAX;
    bool debugView = false;
    bool onlyGenerated = false;
    xefg_swapchain_handle_t observedContext = nullptr;
    int accepted = 0;
    int allocation = 0;

    static Lemmylevni::Telemetry::Recorder& Telemetry(const char* api)
    {
        using namespace Lemmylevni::Telemetry;
        return For(api && std::strcmp(api, "Vulkan") == 0 ? Route::VulkanChild : Route::Child);
    }

    // Auto (no value) is one generated frame, 2X (Lemmylevni 1.3; two before). A count XeFG refuses falls back to one for the rest of the
    // presenter's life. Returns false when XeFG accepts not even one.
    bool Apply(xefg_swapchain_handle_t context, int maximum, const char* api)
    {
        const auto key = reinterpret_cast<std::uintptr_t>(context);
        auto& telemetry = Telemetry(api);
        telemetry.SetContext(key);
        if (context != observedContext)
        {
            observedContext = context;
            interpolated = 0;
            cap = INT_MAX;
            accepted = allocation = 0;
            xefg_swapchain_d3d12_init_params_t initialized {};
            const auto query = XeFGProxy::D3D12GetInitializationParameters();
            if (query && query(context, &initialized) == XEFG_SWAPCHAIN_RESULT_SUCCESS &&
                initialized.maxInterpolatedFrames > 0 && initialized.maxInterpolatedFrames <= 5)
                accepted = allocation = static_cast<int>(initialized.maxInterpolatedFrames);
        }
        const int desired = std::clamp(Config::Instance()->FGXeFGInterpolationCount.value_or(1), 1, 5);
        int requested = std::clamp(Config::Instance()->FGXeFGInterpolationCount.value_or(1), 1,
                                   std::max(1, std::min(maximum, cap)));
        if (requested != interpolated && XeFGProxy::SetNumInterpolatedFrames())
        {
            auto result = XeFGProxy::SetNumInterpolatedFrames()(context, requested);
            if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS && requested > 1)
            {
                LOG_WARN("{} XeFG: {} generated frames refused ({}), using one", api, requested, (int) result);
                cap = requested = 1;
                result = XeFGProxy::SetNumInterpolatedFrames()(context, requested);
            }
            if (result != XEFG_SWAPCHAIN_RESULT_SUCCESS)
            {
                accepted = 0;
                telemetry.SetCounts(key, desired + 1, 0, allocation ? allocation + 1 : 0);
                telemetry.SetIssue(key, Lemmylevni::Telemetry::Issue::SdkRejected);
                return false;
            }
            accepted = requested;
            // Only a successful SDK call confirms that this request was sent.
            // A temporarily unavailable setter must leave it pending for the
            // next frame, including when the menu value has not changed.
            interpolated = requested;
            LOG_INFO("{} XeFG: {} generated frames per frame", api, requested);
        }
        if (auto enable = XeFGProxy::EnableDebugFeature())
        {
            const bool view = Config::Instance()->FGXeFGDebugView.value_or_default();
            if (view != debugView && enable(context, XEFG_SWAPCHAIN_DEBUG_FEATURE_TAG_INTERPOLATED_FRAMES, view,
                                            nullptr) == XEFG_SWAPCHAIN_RESULT_SUCCESS)
                debugView = view;
            const bool only = State::Instance().fgOnlyGenerated;
            if (only != onlyGenerated && enable(context, XEFG_SWAPCHAIN_DEBUG_FEATURE_SHOW_ONLY_INTERPOLATION, only,
                                                nullptr) == XEFG_SWAPCHAIN_RESULT_SUCCESS)
                onlyGenerated = only;
        }
        // A requested value is not an accepted value when no setter exists.
        // Preserve provider behavior, but publish only observed SDK evidence.
        childFgMaximum = allocation;
        childFgInterpolated = accepted;
        telemetry.SetCounts(key, desired + 1, accepted ? accepted + 1 : 0, allocation ? allocation + 1 : 0);
        telemetry.SetHealth(key, Lemmylevni::Telemetry::Health::Ready, Lemmylevni::Telemetry::Health::Unknown);
        return true;
    }

    void Reset()
    {
        *this = {};
        childFgMaximum = 0;
        childFgInterpolated = 0;
    }
};

// A presenter may fail before XeFG has a usable context. Keep that diagnostic
// on its owner identity, separately from live SDK evidence. Pause/Release must
// not erase the failure that caused cleanup. Begin starts a fresh attempt and
// Created moves to the actual context without carrying the old failure over.
struct ChildFgDiagnostics
{
    Lemmylevni::Telemetry::Issue failure = Lemmylevni::Telemetry::Issue::None;
    Lemmylevni::Telemetry::Motion failedMotion = Lemmylevni::Telemetry::Motion::Unknown;
    Lemmylevni::Telemetry::Health xeLl = Lemmylevni::Telemetry::Health::Unknown;

    static std::uintptr_t Key(const void* owner, xefg_swapchain_handle_t context)
    {
        return reinterpret_cast<std::uintptr_t>(context ? context : owner);
    }

    void Begin(const void* owner, const char* api)
    {
        *this = {};
        auto& telemetry = ChildFgSettings::Telemetry(api);
        const auto key = Key(owner, nullptr);
        telemetry.ResetContext(key);
        telemetry.SetContext(key);
        telemetry.SetCounts(key, std::clamp(Config::Instance()->FGXeFGInterpolationCount.value_or(1), 1, 5) + 1,
                            0, 0);
    }

    void Created(xefg_swapchain_handle_t context, const char* api)
    {
        using namespace Lemmylevni::Telemetry;
        failure = Issue::None;
        failedMotion = Motion::Unknown;
        xeLl = Health::Ready;
        auto& telemetry = ChildFgSettings::Telemetry(api);
        const auto key = Key(nullptr, context);
        telemetry.SetContext(key);
        telemetry.SetHealth(key, xeLl, Health::Unknown);
    }

    bool Fail(const void* owner, xefg_swapchain_handle_t context, const char* api,
              Lemmylevni::Telemetry::Issue reason,
              Lemmylevni::Telemetry::Motion motion = Lemmylevni::Telemetry::Motion::Unknown)
    {
        using namespace Lemmylevni::Telemetry;
        failure = reason;
        failedMotion = motion;
        if (reason == Issue::XeLlInitialization) xeLl = Health::Failed;
        Publish(owner, context, api);
        return false;
    }

    void Publish(const void* owner, xefg_swapchain_handle_t context, const char* api) const
    {
        using namespace Lemmylevni::Telemetry;
        auto& telemetry = ChildFgSettings::Telemetry(api);
        const auto key = Key(owner, context);
        telemetry.SetContext(key);
        if (!context)
            telemetry.SetCounts(key, std::clamp(Config::Instance()->FGXeFGInterpolationCount.value_or(1), 1, 5) + 1,
                                0, 0);
        telemetry.SetHealth(key, xeLl, Health::Unknown);
        telemetry.SetMotion(key, failedMotion, Util::MillisecondsNow());
        telemetry.SetIssue(key, failure);
    }

    void Paused(xefg_swapchain_handle_t context, const char* api) const
    {
        if (context && failure == Lemmylevni::Telemetry::Issue::None)
            ChildFgSettings::Telemetry(api).SetIssue(Key(nullptr, context),
                                                    Lemmylevni::Telemetry::Issue::GenerationDisabled);
    }

    void Released(const void* owner, xefg_swapchain_handle_t context, const char* api)
    {
        using namespace Lemmylevni::Telemetry;
        auto& telemetry = ChildFgSettings::Telemetry(api);
        telemetry.ResetContext(Key(nullptr, context));
        if (failure == Issue::None)
            telemetry.ResetContext(Key(owner, nullptr));
        else
        {
            // There is no running SDK context after release. Preserve the cause,
            // not stale accepted counts, active XeLL or accepted guide evidence.
            if (xeLl != Health::Failed) xeLl = Health::Off;
            if (failedMotion != Motion::Invalid) failedMotion = Motion::Unknown;
            Publish(owner, nullptr, api);
        }
    }

    void WaitingForGuides(const void* owner, xefg_swapchain_handle_t context, const char* api) const
    {
        using namespace Lemmylevni::Telemetry;
        if (failure != Issue::None) return;
        auto& telemetry = ChildFgSettings::Telemetry(api);
        const auto key = Key(owner, context);
        telemetry.SetContext(key);
        if (!context)
            telemetry.SetCounts(key, std::clamp(Config::Instance()->FGXeFGInterpolationCount.value_or(1), 1, 5) + 1,
                                0, 0);
        telemetry.SetMotion(key, Motion::Invalid, Util::MillisecondsNow());
        telemetry.SetIssue(key, Issue::MotionInvalid);
    }
};
} // namespace AmdPresentExperimental
