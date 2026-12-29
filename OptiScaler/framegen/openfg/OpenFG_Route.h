#pragma once
#include <atomic>
#include <optional>
#include <string_view>

// Include after State.h. This is also used by the INI and menu replays without a device or driver.
namespace OpenFG
{
inline bool OnGameDlssg(FGInput input) { return input == FGInput::DLSSG || input == FGInput::NvngxFG; }

enum class Reason { Allowed, Invalid, Api, Input, Bridge, Runtime, FinalImage, VulkanInput, VulkanFinal, PresentInput, ChildXe, Device };
enum class Path { Ordinary, AwaitApi, Game, Direct, Bridge, VkUpscaler, VkChild, VkNative, VkFsrFallback, ChildXe, Dx9Xe };

struct Profile
{
    FGInput input {};
    FGOutput output {};
    FGNvngxReplacement provider {};
    bool present = false, finalImage = false, vulkan = false, child = false, native = false;
};

struct Route
{
    FGInput input;
    FGOutput output;
    FGNvngxReplacement provider;
    bool open, blocked;
    Reason reason = Reason::Allowed;
    Path path = Path::Ordinary;
};

inline Route Denied(Reason reason)
{
    return { FGInput::NoFG, FGOutput::NoFG, FGNvngxReplacement::None, false, true, reason };
}

inline Route Resolve(Profile p, API api, SwapchainInteropApi interop, bool runtime, bool nativeRefused = false)
{
    auto [input, output, provider, present, finalImage, vulkan, child, native] = p;
    if (input > FGInput::ForceXeLL || output > FGOutput::OpenFG || provider > FGNvngxReplacement::OpenFG)
        return Denied(Reason::Invalid);

    const bool known = api != API::NotSelected;
    const bool dx9 = api == API::DX9 || interop == SwapchainInteropApi::Dx9wDx12;
    const bool vk = api == API::Vulkan, gl = api == API::OpenGL;
    const bool bridge = api == API::DX11 || interop == SwapchainInteropApi::Dx11wDx12;
    const bool openOutput = output == FGOutput::OpenFG;
    const bool guides = output == FGOutput::XeFG || output == FGOutput::DLSSG || openOutput;
    if (present && guides && input == FGInput::NoFG)
        input = FGInput::Upscaler;
    const bool opti = input == FGInput::Upscaler;
    const bool final = opti && present;
    const bool game = OnGameDlssg(input) && (openOutput || (provider == FGNvngxReplacement::OpenFG &&
                      (input == FGInput::NvngxFG || output == FGOutput::DLSSG)));
    // ForceXeLL uses the XeFG wrapper for latency only. The game's own XeFG and DLSSG
    // pass-throughs have no OptiScaler output. None of these requests a Vulkan FG provider.
    if (input == FGInput::ForceXeLL && output == FGOutput::XeFG)
        return { input, output, FGNvngxReplacement::None, false, false };
    if ((input == FGInput::XeFG && output == FGOutput::XeFG) ||
        (input == FGInput::NoFG && output == FGOutput::DLSSG))
        return { input, FGOutput::NoFG, FGNvngxReplacement::None, false, false };
    if (input == FGInput::NvngxFG && !game)
        output = FGOutput::NoFG;

    Path path = Path::Ordinary;
    if (known && (gl || dx9) && output != FGOutput::NoFG && (output != FGOutput::XeFG || !opti))
        return Denied(Reason::Api);
    // A profile saved on DX12 may be opened by another API. Vulkan's CreateFGFeature
    // accepts only DLSSG and OptiFG. A DX11 presentation bridge supplies no DX12 game input.
    if (vk && output != FGOutput::NoFG && !opti &&
        (input != FGInput::DLSSG || output == FGOutput::XeFG))
        return Denied(Reason::Api);
    if (bridge && output != FGOutput::NoFG &&
        (input == FGInput::FSRFG || input == FGInput::FSRFG30 || input == FGInput::XeFG))
        return Denied(Reason::Api);
    // DLSSG alone is the game's own provider. Every swapchain output needs a source
    // accepted by CheckForFGStatus after the optional final-image input is resolved.
    if (input == FGInput::NoFG && output != FGOutput::NoFG && output != FGOutput::DLSSG)
        return Denied(Reason::Input);
    if (final && !guides && output != FGOutput::NoFG)
        return Denied(Reason::PresentInput);
    if (game)
    {
        // The game DLSSG provider receives D3D12 command lists. A DX11 presentation bridge
        // converts the back buffer but never supplies a native DLSSG command list.
        if (vk || gl || dx9 || bridge)
            return Denied(Reason::Api);
        if (openOutput)
        {
            input = FGInput::NvngxFG;
            provider = FGNvngxReplacement::OpenFG;
        }
        path = known ? Path::Game : Path::AwaitApi;
    }
    else if (openOutput)
    {
        // Native Vulkan takes its optical-flow guides on the game's queue. Only the D3D12 paths
        // require the general FinalImage flag. A child window requires both opt-ins.
        if (dx9 || gl || (known && !opti && (vk || bridge)))
            return Denied(Reason::Api);
        if (!known)
        {
            if (final && !finalImage && !native)
                return Denied(Reason::FinalImage);
            path = Path::AwaitApi;
        }
        else if (vk)
        {
            if (final)
            {
                if (native && !nativeRefused) path = Path::VkNative;
                else if (child && finalImage && runtime) path = Path::VkChild;
                else if (nativeRefused) return Denied(Reason::Device);
                else return Denied(child && finalImage ? Reason::Runtime : Reason::VulkanFinal);
            }
            else if (vulkan || (native && !nativeRefused)) path = Path::VkUpscaler;
            else if (nativeRefused) return Denied(Reason::Device);
            else return Denied(Reason::VulkanInput);
        }
        else
        {
            if (final && !finalImage) return Denied(Reason::FinalImage);
            if (final && !runtime) return Denied(Reason::Runtime);
            path = bridge ? Path::Bridge : Path::Direct;
        }
        output = FGOutput::FSRFG;
    }
    else if (opti && output != FGOutput::NoFG)
    {
        if (output == FGOutput::XeFG && (dx9 || gl || vk))
        {
            if (!present) return Denied(Reason::ChildXe);
            if (!runtime) return Denied(Reason::Runtime);
            path = dx9 ? Path::Dx9Xe : Path::ChildXe;
        }
        else if (final && vk) return Denied(Reason::Api);
        else if (final && known && !runtime) return Denied(Reason::Runtime);
    }

    if (output == FGOutput::NoFG && input != FGInput::NvngxFG && input != FGInput::ForceXeLL)
        input = FGInput::NoFG;
    if (input == FGInput::NvngxFG)
        output = FGOutput::NoFG;
    if (input != FGInput::NvngxFG && output != FGOutput::DLSSG)
        provider = FGNvngxReplacement::None;
    if (provider == FGNvngxReplacement::OpenFG && (vk || gl || dx9)) return Denied(Reason::Api);
    return { input, output, provider, openOutput || provider == FGNvngxReplacement::OpenFG, false, Reason::Allowed, path };
}

// Immutable after process initialization. Volatile changes such as a rejected Vulkan device never
// become the next launch's choices. The x86 helper is a D3D12 host, not a D3D9 interop swapchain.
inline Profile launched;
inline bool helperHost = false;
inline std::optional<bool> finalPreference;

// The FFX swapchain can succeed on a device made without OpenFG extensions.
// Publish that decision once per swapchain. Menu reads never dereference the Vulkan owner.
inline std::atomic<bool> vkFsrFallback { false };

template<class C> Profile Capture(C& c, bool host)
{
    helperHost = host;
    finalPreference = c.OpenFGFinalImage.value_as_chosen();
    if (host && !c.OpenFGFinalImage.has_value())
        c.OpenFGFinalImage.set_volatile_value(true);
    launched = { c.FGInput.value_or_default(), c.FGOutput.value_or_default(), c.FGNvngxReplacement.value_or_default(),
                 c.DlssNrPresent.value_or_default(), c.OpenFGFinalImage.value_or_default(),
                 c.OpenFGVulkan.value_or_default(), c.OpenFGVulkanFinalImage.value_or_default(),
                 c.OpenFGVulkanNative.value_or_default() };
    return launched;
}

template<class C> Profile Preview(C& c)
{
    return { c.FGInput.value_as_chosen().value_or(FGInput::NoFG),
             c.FGOutput.value_as_chosen().value_or(FGOutput::NoFG),
             c.FGNvngxReplacement.value_as_chosen().value_or(c.FGNvngxReplacement.value_or_default()),
             c.DlssNrPresent.value_as_chosen().value_or(false), c.OpenFGFinalImage.value_as_chosen().value_or(helperHost),
             c.OpenFGVulkan.value_as_chosen().value_or(false), c.OpenFGVulkanFinalImage.value_as_chosen().value_or(false),
             c.OpenFGVulkanNative.value_as_chosen().value_or(false) };
}

template<class C, class S> Route Pending(C& c, const S& state, bool runtime)
{
    return Resolve(Preview(c), state.swapchainApi, state.swapchainInteropApi, runtime);
}

template<class C, class S> void UpdateWarning(C& c, S& state, bool runtime)
{
    const auto next = Preview(c);
    const auto route = Resolve(next, state.swapchainApi, state.swapchainInteropApi, runtime);
    const auto old = Resolve(launched, state.swapchainApi, state.swapchainInteropApi, runtime);
    // Auto and explicit OptiFG can resolve identically until the next NR edit.
    state.fgSettingsChanged = next.input != launched.input || next.output != launched.output ||
                              route.input != old.input || route.output != old.output ||
                              route.provider != old.provider || route.open != old.open ||
                              route.reason != old.reason || route.path != old.path ||
                              (next.present != launched.present && (next.input == FGInput::Upscaler ||
                               launched.input == FGInput::Upscaler)) ||
                              c.OpenFGFinalImage.value_as_chosen() != finalPreference;
}

template<class C, class S> void EditPresent(C& c, S& state, bool value, bool runtime)
{
    c.DlssNrPresent = value;
    // Do not remove or inject the running OptiFG swapchain's guides when only the pending route changes.
    const auto path = Resolve(launched, state.swapchainApi, state.swapchainInteropApi, runtime).path;
    const bool needsFinalImage = state.activeFgOutput == FGOutput::XeFG &&
                                 (path == Path::ChildXe || path == Path::Dx9Xe);
    if (value != launched.present && state.activeFgInput == FGInput::Upscaler &&
        (state.activeFgOutput == FGOutput::FSRFG || launched.input == FGInput::NoFG || needsFinalImage))
        c.DlssNrPresent.set_volatile_value(launched.present);
    UpdateWarning(c, state, runtime);
}

template<class C, class S> void Block(C& c, S& state)
{
    c.FGInput.set_volatile_value(FGInput::NoFG);
    c.FGOutput.set_volatile_value(FGOutput::NoFG);
    c.FGEnabled.set_volatile_value(false);
    state.activeFgInput = FGInput::NoFG;
    state.activeFgOutput = FGOutput::NoFG;
    state.activeFgNvngx = FGNvngxReplacement::None;
    state.openFgActive = false;
}

template<class C, class S> Route Session(C& c, const S& state, API api, bool runtime)
{
    auto current = launched;
    const bool vk = api == API::Vulkan;
    const bool refused = vk && current.native && !c.OpenFGVulkanNative.value_or_default();
    // A native-only rejection may leave the explicit SR route available. A rejected
    // FFX swapchain removes both paths, without editing the saved Vulkan choices.
    if (vk && current.vulkan && !c.OpenFGVulkan.value_or_default())
    {
        current.vulkan = false;
        if (!current.native && !current.present && current.output == FGOutput::OpenFG)
            return Denied(Reason::Device);
    }
    auto route = Resolve(current, api, state.swapchainInteropApi, runtime, refused);
    if (route.path == Path::VkUpscaler && vkFsrFallback.load())
    {
        route.open = false;
        route.path = Path::VkFsrFallback;
    }
    // A DX11 game may request a bridge for next launch. A plain DX11 presenter has no live OpenFG output.
    if (route.path == Path::Bridge && state.swapchainInteropApi != SwapchainInteropApi::Dx11wDx12)
        return Denied(Reason::Bridge);
    return route;
}

template<class C, class S> Route Confirm(C& c, S& state, API api, bool runtime)
{
    const auto route = Session(c, state, api, runtime);
    // The game swapchain has identified its API. A denial also invalidates a non-OptiFG
    // input restored from another API, but all saved choices must survive a later restart.
    if (route.blocked)
        Block(c, state);
    return route;
}

inline const char* Utf8(const char8_t* text) { return reinterpret_cast<const char*>(text); }
inline const char* Explain(Reason reason, bool tr)
{
    switch (reason)
    {
    case Reason::Input: return tr ? Utf8(u8"FG girişi seçin veya desteklenen çıkış için yükseltmesiz NR’yi açın.") : "Choose an FG input or enable NR without upscaling for a supported output.";
    case Reason::Bridge: return tr ? Utf8(u8"DX11 için gerekli DX12 sunum köprüsü etkin değil.") : "The required DX11 to DX12 bridge is inactive.";
    case Reason::Runtime: return tr ? Utf8(u8"Son görüntü için Mochizuki gerekir.") : "Final-image guides require Mochizuki.";
    case Reason::FinalImage: return tr ? Utf8(u8"OpenFG son görüntü ayarını açın (OpenFGFinalImage).") :
                                         "Turn on OpenFG final image (OpenFGFinalImage).";
    case Reason::VulkanInput: return tr ? Utf8(u8"OpenFGVulkan veya OpenFGVulkanNative ayarını açın.") :
                                           "Enable OpenFGVulkan or OpenFGVulkanNative.";
    case Reason::VulkanFinal: return tr ? Utf8(u8"OpenFGVulkanNative veya hem OpenFGVulkanFinalImage hem OpenFGFinalImage ayarını açın.") :
                                           "Enable OpenFGVulkanNative or both OpenFGVulkanFinalImage and OpenFGFinalImage.";
    case Reason::PresentInput: return tr ? Utf8(u8"Yükseltmesiz NR ayarını kapatın veya uyumlu bir FG çıkışı seçin.") :
                                            "Disable NR without upscaling or choose a compatible FG output.";
    case Reason::ChildXe: return tr ? Utf8(u8"XeFG için yükseltmesiz NR ve Mochizuki gerekir.") : "XeFG requires NR without upscaling and Mochizuki.";
    case Reason::Device: return tr ? Utf8(u8"Vulkan aygıtı bu oturumda OpenFG yolunu reddetti. Uygun yedek yol yok.") :
                                      "The Vulkan device rejected this OpenFG route. No compatible fallback is available.";
    case Reason::Allowed: return "";
    default: return tr ? Utf8(u8"Bu API veya köprü için başka bir FG girişi ya da çıkışı seçin.") :
                          "Choose a different FG input or output for this API or bridge.";
    }
}

template<class C, class S, class Write> void Warn(C& c, const S& state, bool runtime, bool tr, Write write)
{
    const auto next = Pending(c, state, runtime);
    if (next.blocked)
        write(tr ? Utf8(u8"Bu seçimle FG sonraki açılışta kapalı olacak.") : "FG will be off on the next start with this selection.",
              Explain(next.reason, tr));
}
} // namespace OpenFG
