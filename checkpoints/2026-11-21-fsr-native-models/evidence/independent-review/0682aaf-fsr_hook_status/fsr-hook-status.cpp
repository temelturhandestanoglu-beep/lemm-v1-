#include <cstdio>
#include <cstdlib>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

using Function = void (*)();
using PVOID = void*;
constexpr int NO_ERROR = 0;

#define LOG_INFO(...) ((void) 0)
#define LOG_DEBUG(...) ((void) 0)
#define LOG_ERROR(...) ((void) 0)

struct State
{
    bool nvngxExists = true;
    std::optional<std::wstring> nvngxReplacement;
    bool libxessExists = false;
    bool fsrHooks = false;

    static State& Instance()
    {
        static State state;
        return state;
    }
};

// The Windows loader returns one fixture export per nonempty module.
struct Module
{
    std::string_view exportName;
    Function address = nullptr;
};
using HMODULE = const Module*;
HMODULE exeModule = nullptr;

struct KernelBaseProxy
{
    static auto GetProcAddress_()
    {
        return [](HMODULE module, const char* name) {
            return module->exportName == name ? module->address : nullptr;
        };
    }
};

struct XeSSProxy
{
    static HMODULE Module() { return nullptr; }
};

// Record target addresses without executing or rewriting Windows code.
std::vector<Function> pendingTargets;
std::vector<Function> installedTargets;
std::vector<Function> pendingDetours;
std::vector<Function> installedDetours;
int startedTransactions = 0;
int commitCalls = 0;
std::size_t lastTargetCount = 0;
bool failCommit = false;
bool detectedAtCommit = false;

void DetourTransactionBegin()
{
    ++startedTransactions;
    pendingTargets.clear();
    pendingDetours.clear();
}
int GetCurrentThread() { return 0; }
void DetourUpdateThread(int) {}
void DetourAttach(PVOID* target, Function detour)
{
    pendingTargets.push_back(*reinterpret_cast<Function*>(target));
    pendingDetours.push_back(detour);
}

int DetourTransactionCommit()
{
    ++commitCalls;
    detectedAtCommit = State::Instance().fsrHooks;
    lastTargetCount = pendingTargets.size();
    if (failCommit)
        return 1;

    installedTargets.insert(installedTargets.end(), pendingTargets.begin(), pendingTargets.end());
    installedDetours.insert(installedDetours.end(), pendingDetours.begin(), pendingDetours.end());
    return NO_ERROR;
}

// Adapt the production signatures to void(). A called detour forwards through
// the exact original-pointer slot maintained by the production probe.
#define TRAMPOLINE(type, original, detour) \
    using type = Function;                \
    Function original = nullptr;          \
    void detour() { original(); }

TRAMPOLINE(PFN_ffxFsr2ContextCreate, o_ffxFsr2ContextCreate_Dx12, ffxFsr2ContextCreate_Dx12)
TRAMPOLINE(PFN_ffxFsr2ContextDispatch, o_ffxFsr2ContextDispatch_Dx12, ffxFsr2ContextDispatch_Dx12)
TRAMPOLINE(PFN_ffxFsr2ContextDestroy, o_ffxFsr2ContextDestroy_Dx12, ffxFsr2ContextDestroy_Dx12)
TRAMPOLINE(PFN_ffxFsr2GetUpscaleRatioFromQualityMode, o_ffxFsr2GetUpscaleRatioFromQualityMode_Dx12,
           ffxFsr2GetUpscaleRatioFromQualityMode_Dx12)
TRAMPOLINE(PFN_ffxFsr2GetRenderResolutionFromQualityMode, o_ffxFsr2GetRenderResolutionFromQualityMode_Dx12,
           ffxFsr2GetRenderResolutionFromQualityMode_Dx12)
TRAMPOLINE(PFN_ffxFsr3UpscalerContextCreate, o_ffxFsr3UpscalerContextCreate_Dx12, ffxFsr3ContextCreate_Dx12)
TRAMPOLINE(PFN_ffxFsr3UpscalerContextDispatch, o_ffxFsr3UpscalerContextDispatch_Dx12, ffxFsr3ContextDispatch_Dx12)
TRAMPOLINE(PFN_ffxFsr3UpscalerContextDestroy, o_ffxFsr3UpscalerContextDestroy_Dx12, ffxFsr3ContextDestroy_Dx12)
TRAMPOLINE(PFN_ffxFsr3UpscalerGetUpscaleRatioFromQualityMode, o_ffxFsr3UpscalerGetUpscaleRatioFromQualityMode_Dx12,
           ffxFsr3GetUpscaleRatioFromQualityMode_Dx12)
TRAMPOLINE(PFN_ffxFsr3UpscalerGetRenderResolutionFromQualityMode, o_ffxFsr3UpscalerGetRenderResolutionFromQualityMode_Dx12,
           ffxFsr3GetRenderResolutionFromQualityMode_Dx12)
Function o_ffxFSR3GetInterfaceDX12 = nullptr;
TRAMPOLINE(PFN_ffxFsr2ContextCreate, o_ffxFsr2ContextCreate_Vk, ffxFsr2ContextCreate_Vk)
TRAMPOLINE(PFN_ffxFsr2ContextDispatch, o_ffxFsr2ContextDispatch_Vk, ffxFsr2ContextDispatch_Vk)
TRAMPOLINE(PFN_ffxFsr2ContextDestroy, o_ffxFsr2ContextDestroy_Vk, ffxFsr2ContextDestroy_Vk)
TRAMPOLINE(PFN_ffxFsr2GetUpscaleRatioFromQualityMode, o_ffxFsr2GetUpscaleRatioFromQualityMode_Vk,
           ffxFsr2GetUpscaleRatioFromQualityMode_Vk)
TRAMPOLINE(PFN_ffxFsr2GetRenderResolutionFromQualityMode, o_ffxFsr2GetRenderResolutionFromQualityMode_Vk,
           ffxFsr2GetRenderResolutionFromQualityMode_Vk)
TRAMPOLINE(PFN_ffxFsr2GetJitterPhaseCount, o_ffxFsr2GetJitterPhaseCount_Vk, ffxFsr2GetJitterPhaseCount_Vk)
TRAMPOLINE(PFN_ffxFsr2GetScratchMemorySizeVK, o_ffxFsr2GetScratchMemorySize_Vk, ffxFsr2GetScratchMemorySize_Vk)
TRAMPOLINE(PFN_ffxGetDeviceVK, o_ffxGetDevice_Vk, ffxGetDevice_Vk)
#undef TRAMPOLINE

void HookFSR2Inputs(HMODULE module)
{


    LOG_INFO("Trying to hook FSR2 methods");

    if (module != nullptr)
    {
        DetourTransactionBegin();
        DetourUpdateThread(GetCurrentThread());

        // A later module may supply only the exports missing from an earlier hook transaction.
        const auto previousCreate = o_ffxFsr2ContextCreate_Dx12;
        const auto previousDispatch = o_ffxFsr2ContextDispatch_Dx12;
        const auto previousDestroy = o_ffxFsr2ContextDestroy_Dx12;
        const auto previousUpscaleRatio = o_ffxFsr2GetUpscaleRatioFromQualityMode_Dx12;
        const auto previousRenderResolution = o_ffxFsr2GetRenderResolutionFromQualityMode_Dx12;

        if (o_ffxFsr2ContextCreate_Dx12 == nullptr)
        {
            o_ffxFsr2ContextCreate_Dx12 =
                (PFN_ffxFsr2ContextCreate) KernelBaseProxy::GetProcAddress_()(module, "ffxFsr2ContextCreate");

            if (o_ffxFsr2ContextCreate_Dx12 != nullptr)
                DetourAttach(&(PVOID&) o_ffxFsr2ContextCreate_Dx12, ffxFsr2ContextCreate_Dx12);

            LOG_DEBUG("ffxFsr2ContextCreate_Dx12: {:X}", (size_t) o_ffxFsr2ContextCreate_Dx12);
        }

        if (o_ffxFsr2ContextDispatch_Dx12 == nullptr)
        {
            o_ffxFsr2ContextDispatch_Dx12 =
                (PFN_ffxFsr2ContextDispatch) KernelBaseProxy::GetProcAddress_()(module, "ffxFsr2ContextDispatch");

            if (o_ffxFsr2ContextDispatch_Dx12 != nullptr)
                DetourAttach(&(PVOID&) o_ffxFsr2ContextDispatch_Dx12, ffxFsr2ContextDispatch_Dx12);

            LOG_DEBUG("ffxFsr2ContextDispatch_Dx12: {:X}", (size_t) o_ffxFsr2ContextDispatch_Dx12);
        }

        if (o_ffxFsr2ContextDestroy_Dx12 == nullptr)
        {
            o_ffxFsr2ContextDestroy_Dx12 =
                (PFN_ffxFsr2ContextDestroy) KernelBaseProxy::GetProcAddress_()(module, "ffxFsr2ContextDestroy");

            if (o_ffxFsr2ContextDestroy_Dx12 != nullptr)
                DetourAttach(&(PVOID&) o_ffxFsr2ContextDestroy_Dx12, ffxFsr2ContextDestroy_Dx12);

            LOG_DEBUG("ffxFsr2ContextDestroy_Dx12: {:X}", (size_t) o_ffxFsr2ContextDestroy_Dx12);
        }

        if (o_ffxFsr2GetUpscaleRatioFromQualityMode_Dx12 == nullptr)
        {
            o_ffxFsr2GetUpscaleRatioFromQualityMode_Dx12 =
                (PFN_ffxFsr2GetUpscaleRatioFromQualityMode) KernelBaseProxy::GetProcAddress_()(
                    module, "ffxFsr2GetUpscaleRatioFromQualityMode");

            if (o_ffxFsr2GetUpscaleRatioFromQualityMode_Dx12 != nullptr)
                DetourAttach(&(PVOID&) o_ffxFsr2GetUpscaleRatioFromQualityMode_Dx12,
                             ffxFsr2GetUpscaleRatioFromQualityMode_Dx12);

            LOG_DEBUG("ffxFsr2GetUpscaleRatioFromQualityMode_Dx12: {:X}",
                      (size_t) o_ffxFsr2GetUpscaleRatioFromQualityMode_Dx12);
        }

        if (o_ffxFsr2GetRenderResolutionFromQualityMode_Dx12 == nullptr)
        {
            o_ffxFsr2GetRenderResolutionFromQualityMode_Dx12 =
                (PFN_ffxFsr2GetRenderResolutionFromQualityMode) KernelBaseProxy::GetProcAddress_()(
                    module, "ffxFsr2GetRenderResolutionFromQualityMode");

            if (o_ffxFsr2GetRenderResolutionFromQualityMode_Dx12 != nullptr)
                DetourAttach(&(PVOID&) o_ffxFsr2GetRenderResolutionFromQualityMode_Dx12,
                             ffxFsr2GetRenderResolutionFromQualityMode_Dx12);

            LOG_DEBUG("ffxFsr2GetRenderResolutionFromQualityMode_Dx12: {:X}",
                      (size_t) o_ffxFsr2GetRenderResolutionFromQualityMode_Dx12);
        }

        auto detourResult = DetourTransactionCommit();
        if (detourResult != NO_ERROR)
        {
            LOG_ERROR("Failed to install FSR2 hooks: {:X}", detourResult);
            o_ffxFsr2ContextCreate_Dx12 = previousCreate;
            o_ffxFsr2ContextDispatch_Dx12 = previousDispatch;
            o_ffxFsr2ContextDestroy_Dx12 = previousDestroy;
            o_ffxFsr2GetUpscaleRatioFromQualityMode_Dx12 = previousUpscaleRatio;
            o_ffxFsr2GetRenderResolutionFromQualityMode_Dx12 = previousRenderResolution;
        }
        else if (o_ffxFsr2ContextCreate_Dx12 != nullptr)
        {
            State::Instance().fsrHooks = true;
        }
    }
}

void HookFSR3Inputs(HMODULE module)
{


    LOG_INFO("Trying to hook FSR3 methods");

    if (module != nullptr)
    {
        DetourTransactionBegin();
        DetourUpdateThread(GetCurrentThread());

        // A later module may supply only the exports missing from an earlier hook transaction.
        const auto previousCreate = o_ffxFsr3UpscalerContextCreate_Dx12;
        const auto previousDispatch = o_ffxFsr3UpscalerContextDispatch_Dx12;
        const auto previousDestroy = o_ffxFsr3UpscalerContextDestroy_Dx12;
        const auto previousUpscaleRatio = o_ffxFsr3UpscalerGetUpscaleRatioFromQualityMode_Dx12;
        const auto previousRenderResolution = o_ffxFsr3UpscalerGetRenderResolutionFromQualityMode_Dx12;

        if (o_ffxFSR3GetInterfaceDX12 == nullptr && o_ffxFsr3UpscalerContextCreate_Dx12 == nullptr)
        {
            o_ffxFsr3UpscalerContextCreate_Dx12 = (PFN_ffxFsr3UpscalerContextCreate) KernelBaseProxy::GetProcAddress_()(
                module, "ffxFsr3UpscalerContextCreate");

            if (o_ffxFsr3UpscalerContextCreate_Dx12 != nullptr)
                DetourAttach(&(PVOID&) o_ffxFsr3UpscalerContextCreate_Dx12, ffxFsr3ContextCreate_Dx12);

            LOG_DEBUG("ffxFsr3UpscalerContextCreate_Dx12: {:X}", (size_t) o_ffxFsr3UpscalerContextCreate_Dx12);
        }

        if (o_ffxFsr3UpscalerContextDispatch_Dx12 == nullptr)
        {
            o_ffxFsr3UpscalerContextDispatch_Dx12 =
                (PFN_ffxFsr3UpscalerContextDispatch) KernelBaseProxy::GetProcAddress_()(
                    module, "ffxFsr3UpscalerContextDispatch");

            if (o_ffxFsr3UpscalerContextDispatch_Dx12 != nullptr)
                DetourAttach(&(PVOID&) o_ffxFsr3UpscalerContextDispatch_Dx12, ffxFsr3ContextDispatch_Dx12);

            LOG_DEBUG("ffxFsr3UpscalerContextDispatch_Dx12: {:X}", (size_t) o_ffxFsr3UpscalerContextDispatch_Dx12);
        }

        if (o_ffxFsr3UpscalerContextDestroy_Dx12 == nullptr)
        {
            o_ffxFsr3UpscalerContextDestroy_Dx12 =
                (PFN_ffxFsr3UpscalerContextDestroy) KernelBaseProxy::GetProcAddress_()(module,
                                                                                       "ffxFsr3UpscalerContextDestroy");

            if (o_ffxFsr3UpscalerContextDestroy_Dx12 != nullptr)
                DetourAttach(&(PVOID&) o_ffxFsr3UpscalerContextDestroy_Dx12, ffxFsr3ContextDestroy_Dx12);

            LOG_DEBUG("ffxFsr3UpscalerContextDestroy_Dx12: {:X}", (size_t) o_ffxFsr3UpscalerContextDestroy_Dx12);
        }

        if (o_ffxFsr3UpscalerGetUpscaleRatioFromQualityMode_Dx12 == nullptr)
        {
            o_ffxFsr3UpscalerGetUpscaleRatioFromQualityMode_Dx12 =
                (PFN_ffxFsr3UpscalerGetUpscaleRatioFromQualityMode) KernelBaseProxy::GetProcAddress_()(
                    module, "ffxFsr3UpscalerGetUpscaleRatioFromQualityMode");

            if (o_ffxFsr3UpscalerGetUpscaleRatioFromQualityMode_Dx12 != nullptr)
                DetourAttach(&(PVOID&) o_ffxFsr3UpscalerGetUpscaleRatioFromQualityMode_Dx12,
                             ffxFsr3GetUpscaleRatioFromQualityMode_Dx12);

            LOG_DEBUG("ffxFsr3UpscalerGetUpscaleRatioFromQualityMode_Dx12: {:X}",
                      (size_t) o_ffxFsr3UpscalerGetUpscaleRatioFromQualityMode_Dx12);
        }

        if (o_ffxFsr3UpscalerGetRenderResolutionFromQualityMode_Dx12 == nullptr)
        {
            o_ffxFsr3UpscalerGetRenderResolutionFromQualityMode_Dx12 =
                (PFN_ffxFsr3UpscalerGetRenderResolutionFromQualityMode) KernelBaseProxy::GetProcAddress_()(
                    module, "ffxFsr3UpscalerGetRenderResolutionFromQualityMode");

            if (o_ffxFsr3UpscalerGetRenderResolutionFromQualityMode_Dx12 != nullptr)
                DetourAttach(&(PVOID&) o_ffxFsr3UpscalerGetRenderResolutionFromQualityMode_Dx12,
                             ffxFsr3GetRenderResolutionFromQualityMode_Dx12);

            LOG_DEBUG("ffxFsr3UpscalerGetRenderResolutionFromQualityMode_Dx12: {:X}",
                      (size_t) o_ffxFsr3UpscalerGetRenderResolutionFromQualityMode_Dx12);
        }

        auto detourResult = DetourTransactionCommit();
        if (detourResult != NO_ERROR)
        {
            LOG_ERROR("DetourTransactionCommit failed: {:X}", detourResult);
            o_ffxFsr3UpscalerContextCreate_Dx12 = previousCreate;
            o_ffxFsr3UpscalerContextDispatch_Dx12 = previousDispatch;
            o_ffxFsr3UpscalerContextDestroy_Dx12 = previousDestroy;
            o_ffxFsr3UpscalerGetUpscaleRatioFromQualityMode_Dx12 = previousUpscaleRatio;
            o_ffxFsr3UpscalerGetRenderResolutionFromQualityMode_Dx12 = previousRenderResolution;
        }
        else if (o_ffxFsr3UpscalerContextCreate_Dx12 != nullptr)
        {
            State::Instance().fsrHooks = true;
        }
    }
}

void HookFSR2VkExeInputs()
{
    LOG_INFO("Trying to hook FSR2 Vk methods");

    DetourTransactionBegin();
    DetourUpdateThread(GetCurrentThread());

    // ffxFsr2ContextCreate
    if (o_ffxFsr2ContextCreate_Vk == nullptr)
    {
        o_ffxFsr2ContextCreate_Vk =
            (PFN_ffxFsr2ContextCreate) KernelBaseProxy::GetProcAddress_()(exeModule, "ffxFsr2ContextCreate");

        if (o_ffxFsr2ContextCreate_Vk != nullptr)
            DetourAttach(&(PVOID&) o_ffxFsr2ContextCreate_Vk, ffxFsr2ContextCreate_Vk);

        LOG_DEBUG("ffxFsr2ContextCreate_Vk: {:X}", (size_t) o_ffxFsr2ContextCreate_Vk);
    }

    // ffxFsr2ContextDispatch 2.X
    if (o_ffxFsr2ContextDispatch_Vk == nullptr)
    {
        o_ffxFsr2ContextDispatch_Vk =
            (PFN_ffxFsr2ContextDispatch) KernelBaseProxy::GetProcAddress_()(exeModule, "ffxFsr2ContextDispatch");

        if (o_ffxFsr2ContextDispatch_Vk != nullptr)
            DetourAttach(&(PVOID&) o_ffxFsr2ContextDispatch_Vk, ffxFsr2ContextDispatch_Vk);

        LOG_DEBUG("ffxFsr2ContextDispatch_Vk: {:X}", (size_t) o_ffxFsr2ContextDispatch_Vk);
    }

    // ffxFsr2ContextDestroy
    if (o_ffxFsr2ContextDestroy_Vk == nullptr)
    {
        o_ffxFsr2ContextDestroy_Vk =
            (PFN_ffxFsr2ContextDestroy) KernelBaseProxy::GetProcAddress_()(exeModule, "ffxFsr2ContextDestroy");

        if (o_ffxFsr2ContextDestroy_Vk != nullptr)
            DetourAttach(&(PVOID&) o_ffxFsr2ContextDestroy_Vk, ffxFsr2ContextDestroy_Vk);

        LOG_DEBUG("ffxFsr2ContextDestroy_Vk: {:X}", (size_t) o_ffxFsr2ContextDestroy_Vk);
    }

    // ffxFsr2GetUpscaleRatioFromQualityMode
    if (o_ffxFsr2GetUpscaleRatioFromQualityMode_Vk == nullptr)
    {
        o_ffxFsr2GetUpscaleRatioFromQualityMode_Vk =
            (PFN_ffxFsr2GetUpscaleRatioFromQualityMode) KernelBaseProxy::GetProcAddress_()(
                exeModule, "ffxFsr2GetUpscaleRatioFromQualityMode");

        if (o_ffxFsr2GetUpscaleRatioFromQualityMode_Vk != nullptr)
            DetourAttach(&(PVOID&) o_ffxFsr2GetUpscaleRatioFromQualityMode_Vk,
                         ffxFsr2GetUpscaleRatioFromQualityMode_Vk);

        LOG_DEBUG("ffxFsr2GetUpscaleRatioFromQualityMode_Vk: {:X}",
                  (size_t) o_ffxFsr2GetUpscaleRatioFromQualityMode_Vk);
    }

    // ffxFsr2GetRenderResolutionFromQualityMode
    if (o_ffxFsr2GetRenderResolutionFromQualityMode_Vk == nullptr)
    {
        o_ffxFsr2GetRenderResolutionFromQualityMode_Vk =
            (PFN_ffxFsr2GetRenderResolutionFromQualityMode) KernelBaseProxy::GetProcAddress_()(
                exeModule, "ffxFsr2GetRenderResolutionFromQualityMode");

        if (o_ffxFsr2GetRenderResolutionFromQualityMode_Vk != nullptr)
            DetourAttach(&(PVOID&) o_ffxFsr2GetRenderResolutionFromQualityMode_Vk,
                         ffxFsr2GetRenderResolutionFromQualityMode_Vk);

        LOG_DEBUG("ffxFsr2GetRenderResolutionFromQualityMode_Vk: {:X}",
                  (size_t) o_ffxFsr2GetRenderResolutionFromQualityMode_Vk);
    }

    // ffxFsr2GetJitterPhaseCount
    if (o_ffxFsr2GetJitterPhaseCount_Vk == nullptr)
    {
        o_ffxFsr2GetJitterPhaseCount_Vk = (PFN_ffxFsr2GetJitterPhaseCount) KernelBaseProxy::GetProcAddress_()(
            exeModule, "ffxFsr2GetJitterPhaseCount");

        if (o_ffxFsr2GetJitterPhaseCount_Vk != nullptr)
            DetourAttach(&(PVOID&) o_ffxFsr2GetJitterPhaseCount_Vk, ffxFsr2GetJitterPhaseCount_Vk);

        LOG_DEBUG("o_ffxFsr2GetJitterPhaseCount_Vk: {:X}", (size_t) o_ffxFsr2GetJitterPhaseCount_Vk);
    }

    // ffxFsr2GetScratchMemorySizeVK
    if (o_ffxFsr2GetScratchMemorySize_Vk == nullptr)
    {
        o_ffxFsr2GetScratchMemorySize_Vk = (PFN_ffxFsr2GetScratchMemorySizeVK) KernelBaseProxy::GetProcAddress_()(
            exeModule, "ffxFsr2GetScratchMemorySizeVK");

        if (o_ffxFsr2GetScratchMemorySize_Vk != nullptr)
            DetourAttach(&(PVOID&) o_ffxFsr2GetScratchMemorySize_Vk, ffxFsr2GetScratchMemorySize_Vk);

        LOG_DEBUG("o_ffxFsr2GetScratchMemorySize_Vk: {:X}", (size_t) o_ffxFsr2GetScratchMemorySize_Vk);
    }

    // ffxGetDeviceVK
    if (o_ffxGetDevice_Vk == nullptr)
    {
        o_ffxGetDevice_Vk = (PFN_ffxGetDeviceVK) KernelBaseProxy::GetProcAddress_()(exeModule, "ffxGetDeviceVK");

        if (o_ffxGetDevice_Vk != nullptr)
            DetourAttach(&(PVOID&) o_ffxGetDevice_Vk, ffxGetDevice_Vk);

        LOG_DEBUG("o_ffxGetDevice_Vk: {:X}", (size_t) o_ffxGetDevice_Vk);
    }

    auto detourResult = DetourTransactionCommit();
    if (detourResult != NO_ERROR)
    {
        LOG_ERROR("Failed to attach FSR2 Vk hooks: {:X}", detourResult);
        o_ffxFsr2ContextCreate_Vk = nullptr;
        o_ffxFsr2ContextDispatch_Vk = nullptr;
        o_ffxFsr2ContextDestroy_Vk = nullptr;
        o_ffxFsr2GetUpscaleRatioFromQualityMode_Vk = nullptr;
        o_ffxFsr2GetRenderResolutionFromQualityMode_Vk = nullptr;
        o_ffxFsr2GetJitterPhaseCount_Vk = nullptr;
        o_ffxFsr2GetScratchMemorySize_Vk = nullptr;
        o_ffxGetDevice_Vk = nullptr;
    }
    else if (o_ffxFsr2ContextCreate_Vk != nullptr)
    {
        State::Instance().fsrHooks = true;
    }
}

std::vector<std::string> MenuUpscalers()
{
    const auto& state = State::Instance();
    const struct
    {
        bool dlssCapable = false;
    } primaryGpu;
    std::vector<std::string> upscalers;

    if (state.fsrHooks)
        upscalers.push_back("FSR");

    if (state.nvngxExists || state.nvngxReplacement.has_value() || primaryGpu.dlssCapable)
        upscalers.push_back("DLSS");

    if (state.libxessExists || XeSSProxy::Module() != nullptr)
        upscalers.push_back("XeSS");
    return upscalers;
}

struct Probe
{
    void (*hook)(HMODULE);
    Module module;
    Function& create;
    Module dispatchModule;
    Function& dispatch;
};

int createCalls = 0;
void Fsr2Create() { ++createCalls; }
void Fsr3Create() { ++createCalls; }
int dispatchCalls = 0;
void Fsr2Dispatch() { ++dispatchCalls; }
void Fsr3Dispatch() { ++dispatchCalls; }

const Probe fsr2 { HookFSR2Inputs, { "ffxFsr2ContextCreate", Fsr2Create }, o_ffxFsr2ContextCreate_Dx12,
                   { "ffxFsr2ContextDispatch", Fsr2Dispatch }, o_ffxFsr2ContextDispatch_Dx12 };
const Probe fsr3 { HookFSR3Inputs, { "ffxFsr3UpscalerContextCreate", Fsr3Create }, o_ffxFsr3UpscalerContextCreate_Dx12,
                   { "ffxFsr3UpscalerContextDispatch", Fsr3Dispatch }, o_ffxFsr3UpscalerContextDispatch_Dx12 };
const Module emptyModule {};
void VkCreate() {}
void VkDispatch() {}
const Module vkCreateModule { "ffxFsr2ContextCreate", VkCreate };
const Module vkDispatchModule { "ffxFsr2ContextDispatch", VkDispatch };

void Require(bool condition, const char* failure)
{
    if (!condition)
    {
        std::fprintf(stderr, "%s\n", failure);
        std::exit(1);
    }
}

void RequireDetection(bool expected, const char* stage)
{
    const auto choices = MenuUpscalers();
    const auto expectedChoices = expected ? std::vector<std::string> { "FSR", "DLSS" }
                                          : std::vector<std::string> { "DLSS" };
    const bool detected = State::Instance().fsrHooks;
    if (detected != expected || choices != expectedChoices)
    {
        std::fprintf(stderr, "%s: expected fsrHooks=%d, got %d; menu choices:", stage, expected, detected);
        for (const auto& choice : choices)
            std::fprintf(stderr, " %s", choice.c_str());
        std::fprintf(stderr, "\n");
        std::exit(1);
    }
}

#ifndef FSR_HOOK_FIXTURE_ONLY
void ProbeWithoutDiscovery(const Probe& probe)
{
    RequireDetection(false, "before any discovery");
    probe.hook(nullptr);
    Require(startedTransactions == 0, "null module opened a hook transaction");
    RequireDetection(false, "after null module");

    probe.hook(&emptyModule);
    Require(commitCalls == 1 && lastTargetCount == 0 && installedTargets.empty(),
            "empty module did not complete an empty transaction");
    RequireDetection(false, "after empty successful probe");

    failCommit = true;
    probe.hook(&probe.module);
    Require(commitCalls == 2 && lastTargetCount == 1 && installedTargets.empty() && probe.create == nullptr,
            "failed discovery did not roll back its prospective target");
    RequireDetection(false, "after failed first discovery");
}

void PreserveDiscovery(const Probe& first, const Probe& later)
{
    first.hook(&first.module);
    const std::vector<Function> expectedTargets { first.module.address };
    Require(installedTargets == expectedTargets && first.create == first.module.address,
            "initial discovery did not install its create target");
    RequireDetection(true, "after initial discovery");

    later.hook(nullptr);
    Require(startedTransactions == 1, "later null module opened a hook transaction");
    RequireDetection(true, "after later null module");

    failCommit = true;
    later.hook(&later.module);
    Require(commitCalls == 2 && lastTargetCount == 1 && later.create == nullptr &&
                installedTargets == expectedTargets && first.create == first.module.address,
            "failed later probe disturbed the existing target or retained its prospective target");
    RequireDetection(true, "after later failed probe");

    failCommit = false;
    later.hook(&emptyModule);
    Require(commitCalls == 3 && lastTargetCount == 0 && later.create == nullptr &&
                installedTargets == expectedTargets && first.create == first.module.address,
            "empty successful probe disturbed the installed create target");
    RequireDetection(true, "after later empty successful probe with the earlier create target still installed");
}

void RequireCreateStillForwards(const Probe& probe)
{
    Require(installedTargets == std::vector<Function> { probe.module.address } && installedDetours.size() == 1,
            "original create detour was lost or installed twice");
    Require(probe.create == probe.module.address, "installed create detour lost its original trampoline");
    installedDetours.front()();
    Require(createCalls == 1, "installed create detour did not forward to the original");
    RequireDetection(true, "after probing the same provider again");
}

void Fsr3RepeatEmpty()
{
    fsr3.hook(&fsr3.module);
    fsr3.hook(&emptyModule);
    Require(commitCalls == 2 && lastTargetCount == 0, "empty FSR3 reprobe queued a target");
    RequireCreateStillForwards(fsr3);
    fsr3.hook(&fsr3.module);
    Require(commitCalls == 3 && lastTargetCount == 0 && installedDetours.size() == 1,
            "reloading the same FSR3 module queued a duplicate detour");
}

void LateDispatchFailure(const Probe& probe)
{
    probe.hook(&probe.module);
    RequireDetection(true, "after initial create hook");
    failCommit = true;
    probe.hook(&probe.dispatchModule);
    Require(commitCalls == 2 && lastTargetCount == 1 && probe.dispatch == nullptr,
            "failed late dispatch transaction retained the new trampoline");
    RequireCreateStillForwards(probe);

    failCommit = false;
    probe.hook(&probe.dispatchModule);
    Require(installedTargets == std::vector<Function> { probe.module.address, probe.dispatchModule.address } &&
                probe.dispatch == probe.dispatchModule.address,
            "retry did not install the missing dispatch target alongside create");
    installedDetours.back()();
    Require(dispatchCalls == 1, "retried dispatch detour did not forward to its original");
}

void VulkanFirstCommitFails()
{
    exeModule = &vkCreateModule;
    failCommit = true;
    HookFSR2VkExeInputs();
    Require(commitCalls == 1 && lastTargetCount == 1 && installedTargets.empty() && o_ffxFsr2ContextCreate_Vk == nullptr,
            "failed Vulkan transaction retained the prospective create target");
    RequireDetection(false, "after the first Vulkan commit failed");
    Require(!detectedAtCommit, "Vulkan published detection before the failing commit");
    failCommit = false;
    fsr2.hook(&emptyModule);
    RequireDetection(false, "after a failed Vulkan probe followed by an empty DX12 probe");
}

void VulkanSuccessAfterCommit()
{
    exeModule = &vkCreateModule;
    HookFSR2VkExeInputs();
    Require(commitCalls == 1 && installedTargets == std::vector<Function> { VkCreate } &&
                o_ffxFsr2ContextCreate_Vk == VkCreate,
            "successful Vulkan transaction did not install the create target");
    Require(!detectedAtCommit, "Vulkan published detection before the successful commit");
    RequireDetection(true, "after the first Vulkan commit succeeded");
    fsr2.hook(&emptyModule);
    RequireDetection(true, "after a successful Vulkan probe followed by an empty DX12 probe");
}

void VulkanPreservesDx12Discovery()
{
    fsr3.hook(&fsr3.module);
    RequireDetection(true, "after initial DX12 discovery");
    exeModule = &emptyModule;
    HookFSR2VkExeInputs();
    Require(commitCalls == 2 && lastTargetCount == 0, "empty Vulkan probe did not commit an empty transaction");
    RequireDetection(true, "after a later empty Vulkan probe");

    exeModule = &vkCreateModule;
    failCommit = true;
    HookFSR2VkExeInputs();
    Require(commitCalls == 3 && lastTargetCount == 1 && installedTargets == std::vector<Function> { Fsr3Create } &&
                o_ffxFsr2ContextCreate_Vk == nullptr,
            "failed Vulkan transaction disturbed the existing DX12 target or retained the Vulkan create target");
    RequireDetection(true, "after Vulkan commit failed with DX12 already installed");
}

void VulkanDispatchOnly()
{
    exeModule = &vkDispatchModule;
    HookFSR2VkExeInputs();
    Require(commitCalls == 1 && installedTargets == std::vector<Function> { VkDispatch } &&
                o_ffxFsr2ContextCreate_Vk == nullptr,
            "Vulkan probe did not install the sole dispatch export");
    RequireDetection(false, "after a successful Vulkan commit without a create export");
}

int main(int argc, char** argv)
{
    Require(argc == 2, "expected one scenario");
    const std::string_view scenario(argv[1]);
    if (scenario == "fsr2-without-discovery")
        ProbeWithoutDiscovery(fsr2);
    else if (scenario == "fsr3-without-discovery")
        ProbeWithoutDiscovery(fsr3);
    else if (scenario == "fsr2-before-empty-fsr3")
        PreserveDiscovery(fsr2, fsr3);
    else if (scenario == "fsr3-before-empty-fsr2")
        PreserveDiscovery(fsr3, fsr2);
    else if (scenario == "fsr3-repeat-empty")
        Fsr3RepeatEmpty();
    else if (scenario == "fsr2-late-dispatch-failure")
        LateDispatchFailure(fsr2);
    else if (scenario == "fsr3-late-dispatch-failure")
        LateDispatchFailure(fsr3);
    else if (scenario == "vulkan-first-commit-fails")
        VulkanFirstCommitFails();
    else if (scenario == "vulkan-success-after-commit")
        VulkanSuccessAfterCommit();
    else if (scenario == "vulkan-preserves-dx12-discovery")
        VulkanPreservesDx12Discovery();
    else if (scenario == "vulkan-dispatch-only")
        VulkanDispatchOnly();
    else
        Require(false, "unknown scenario");
}
#endif
