#include <algorithm>
#include <concepts>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <optional>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>
#define __declspec(x)
#include <vulkan/vulkan.h>
#include <ffx_api.h>
#include <ffx_upscale.h>
#include <ffx_framegeneration.h>
#include <vk/ffx_api_vk.h>
#define LOG_DEBUG(...) do {} while (0)
#define LOG_ERROR(...) do {} while (0)
#define LOG_INFO(...) do {} while (0)
#define LOG_WARN(...) do {} while (0)

enum HasDefaultValue
{
    WithDefault,
    NoDefault,
    SoftDefault // Change always gets saved to the config
};
template <class T, HasDefaultValue defaultState = WithDefault> class CustomOptional : public std::optional<T>
{
  private:
    T _defaultValue;
    std::optional<T> _configIni;
    bool _volatile;

  public:
    CustomOptional(T defaultValue)
        requires(defaultState != NoDefault)
        : std::optional<T>(), _defaultValue(std::move(defaultValue)), _configIni(std::nullopt), _volatile(false)
    {
    }

    CustomOptional()
        requires(defaultState == NoDefault)
        : std::optional<T>(), _defaultValue(T {}), _configIni(std::nullopt), _volatile(false)
    {
    }

    // Prevents a change from being saved to ini
    constexpr void set_volatile_value(const T& value)
    {
        if (!_volatile)
        { // make sure the previously set value is saved
            if (this->has_value())
                _configIni = this->value();
            else
                _configIni = std::nullopt;
        }
        _volatile = true;
        std::optional<T>::operator=(value);
    }

    constexpr bool has_volatile_value() const noexcept { return _volatile; }

    // Persist a next-launch preference without changing the running pipeline.
    constexpr void queue_for_restart(const T& value)
        requires(defaultState != NoDefault)
    {
        const T running = value_or_default();
        *this = value;
        set_volatile_value(running);
    }

    // Use this when first setting a CustomOptional
    constexpr void set_from_config(const std::optional<T>& opt)
    {
        if (!this->has_value())
        {
            _configIni = opt;
            std::optional<T>::operator=(opt);
        }
    }

    constexpr CustomOptional& operator=(const T& value)
    {
        _volatile = false;
        std::optional<T>::operator=(value);
        return *this;
    }

    constexpr CustomOptional& operator=(T&& value)
    {
        _volatile = false;
        std::optional<T>::operator=(std::move(value));
        return *this;
    }

    constexpr CustomOptional& operator=(const std::optional<T>& opt)
    {
        _volatile = false;
        std::optional<T>::operator=(opt);
        return *this;
    }

    constexpr CustomOptional& operator=(std::optional<T>&& opt)
    {
        _volatile = false;
        std::optional<T>::operator=(std::move(opt));
        return *this;
    }

    // Needed for string literals for some reason
    constexpr CustomOptional& operator=(const char* value)
        requires std::same_as<T, std::string>
    {
        _volatile = false;
        std::optional<T>::operator=(T(value));
        return *this;
    }

    constexpr T value_or_default() const&
        requires(defaultState != NoDefault)
    {
        return this->has_value() ? this->value() : _defaultValue;
    }

    constexpr T value_or_default() &&
        requires(defaultState != NoDefault)
    {
        return this->has_value() ? std::move(this->value()) : std::move(_defaultValue);
    }

    constexpr std::optional<T> value_for_config()
        requires(defaultState == WithDefault)
    {
        if (_volatile)
        {
            if (_configIni != _defaultValue)
                return _configIni;

            return std::nullopt;
        }

        if (!this->has_value() || *this == _defaultValue)
            return std::nullopt;

        return this->value();
    }

    // For a key a game quirk may change: what the player set is written even when it is the default, so a quirk
    // that acts only on auto does not undo it; a quirk's own value, or none, is written as auto.
    constexpr std::optional<T> value_as_chosen()
    {
        if (_volatile)
            return _configIni;

        return *this;
    }

    constexpr std::optional<T> value_for_config()
        requires(defaultState != WithDefault)
    {
        if (_volatile)
            return _configIni;

        if (this->has_value())
            return this->value();

        return std::nullopt;
    }

    constexpr T value_for_config_or(T other)
    {
        auto option = value_for_config();

        if (option.has_value())
            return option.value();
        else
            return other;
    }

    // Like value_for_config(), but keeps an explicit value that happens to equal
    // the class default - "unset" stays a distinct state.
    constexpr std::optional<T> value_for_config_ignore_default()
        requires(defaultState == WithDefault)
    {
        if (_volatile)
            return _configIni;

        if (this->has_value())
            return this->value();

        return std::nullopt;
    }
};
#define FFX_API_CREATE_CONTEXT_DESC_TYPE_BACKEND_VK_V2 0x01000003u
#define FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE_VERSION_V2 0x0001000Bu
#define FFX_UPSCALER_VERSION_V2 ((4u << 22) | (1u << 12) | 2u)
struct ffxCreateContextDescUpscaleVersionV2
{
    ffxCreateContextDescHeader header;
    uint32_t version;
};

static void require(bool ok, const char* why)
{
    if (!ok)
        throw std::runtime_error(why);
}

struct State
{
    struct FfxVersionList
    {
        std::vector<const char*> names;
        std::vector<uint64_t> ids;
    };
    FfxVersionList ffxUpscalerVersionsVk, ffxUpscalerVersionsDx12;
    std::vector<const char*> ffxFGVersionNames;
    std::vector<uint64_t> ffxFGVersionIds;
    static State& Instance() { static State state; return state; }
};
struct Config
{
    CustomOptional<int> FfxUpscalerIndex { 0 };
    CustomOptional<int> FfxFGIndex { 0 };
    static Config* Instance() { static Config config; return &config; }
};
static int globalSpoofScopes = 0;
struct ScopedSkipSpoofingGlobal
{
    ScopedSkipSpoofingGlobal() { ++globalSpoofScopes; }
    ~ScopedSkipSpoofingGlobal() {}
};
struct NVSDK_NGX_Parameter {};
struct ID3D12Device {};

alignas(16) static unsigned char logicalStorage[64], physicalStorage[64];
alignas(16) static unsigned char logicalStorage2[64], physicalStorage2[64];
static VkDevice expectedDevice = reinterpret_cast<VkDevice>(logicalStorage);
static VkPhysicalDevice expectedPhysical = reinterpret_cast<VkPhysicalDevice>(physicalStorage);
static PFN_vkVoidFunction VKAPI_CALL givenProc(VkDevice, const char*) { return nullptr; }
extern "C" VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL vkGetDeviceProcAddr(VkDevice, const char*) { return nullptr; }
struct VulkanHooks
{
    static PFN_vkVoidFunction GetDeviceProcAddr(VkDevice, const char*) { return nullptr; }
};
static PFN_vkGetDeviceProcAddr expectedProc = &givenProc;

// The provider-side view is independently defined by AMD's official SDK 2.x
// VkDeviceContext contract. Production uses the local legacy backend header.
struct SdkDeviceContext
{
    VkDevice device;
    VkPhysicalDevice physical;
    PFN_vkGetDeviceProcAddr proc;
};
static_assert(offsetof(ffxCreateBackendVKDesc, vkPhysicalDevice) -
              offsetof(ffxCreateBackendVKDesc, vkDevice) == offsetof(SdkDeviceContext, physical));
static_assert(offsetof(ffxCreateBackendVKDesc, vkDeviceProcAddr) -
              offsetof(ffxCreateBackendVKDesc, vkDevice) == offsetof(SdkDeviceContext, proc));

static bool sdkAvailable = true, driverAvailable = false, fgDriverAvailable = false;
static bool countFail = false, fillFail = false, shortFill = false, oversizedFill = false;
static bool dx12Fail = false;
static int sdkCalls = 0, countCalls = 0, fillCalls = 0, missingContext = 0;
static int badContext = 0, createCalls = 0, initSdkCalls = 0, dx12Calls = 0;
static uint64_t createdVersion = 0;
static bool createdDriver = false;
static uint64_t expectedEffect = FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE;
static std::vector<uint64_t> sdkIds { 101, 102 };
static std::vector<const char*> sdkNames { "4.1.2", "3.1.4" };
static ID3D12Device dx12Device;
static constexpr uint64_t driverId = 901, fgDriverId = 902;
static constexpr const char* driverName = "4.1.2 driver";
static constexpr const char* fgDriverName = "4.0.2 driver";

static ffxReturnCode_t sdkQuery(ffxContext* context, ffxQueryDescHeader* header)
{
    ++sdkCalls;
    require(context == nullptr, "version query must use null FFX context");
    require(header && header->type == FFX_API_QUERY_DESC_TYPE_GET_VERSIONS, "wrong SDK query type");
    auto* query = reinterpret_cast<ffxQueryDescGetVersions*>(header);
    require(query->outputCount != nullptr, "missing count output");
    require(query->createDescType == expectedEffect, "wrong effect query");
    if (!query->device)
    {
        ++missingContext;
        *query->outputCount = 0;
        return FFX_API_RETURN_ERROR_PARAMETER;
    }
    auto* device = static_cast<SdkDeviceContext*>(query->device);
    if (device->device != expectedDevice || device->physical != expectedPhysical || device->proc != expectedProc)
    {
        ++badContext;
        *query->outputCount = 0;
        return FFX_API_RETURN_ERROR_PARAMETER;
    }
    if (!query->versionIds && !query->versionNames)
    {
        ++countCalls;
        *query->outputCount = sdkIds.size();
        return countFail ? FFX_API_RETURN_ERROR : FFX_API_RETURN_OK;
    }
    ++fillCalls;
    require(*query->outputCount >= sdkIds.size(), "SDK fill capacity too small");
    require(query->versionIds && query->versionNames, "missing SDK fill arrays");
    const auto count = shortFill ? std::min<size_t>(1, sdkIds.size()) : sdkIds.size();
    for (size_t i = 0; i < count; ++i)
    {
        query->versionIds[i] = sdkIds[i];
        query->versionNames[i] = sdkNames[i];
    }
    *query->outputCount = oversizedFill ? sdkIds.size()+1 : count;
    return fillFail ? FFX_API_RETURN_ERROR : FFX_API_RETURN_OK;
}

static ffxReturnCode_t createCommon(ffxContext* context, const ffxCreateContextDescHeader* header,
                                   const ffxAllocationCallbacks*, bool driver)
{
    ++createCalls;
    require(context && header && header->pNext, "missing create-context descriptor");
    auto* backend = reinterpret_cast<const ffxCreateBackendVKDesc*>(header->pNext);
    require(backend->vkDevice == expectedDevice && backend->vkPhysicalDevice == expectedPhysical &&
            backend->vkDeviceProcAddr == expectedProc, "create context got wrong device tuple");
    createdDriver = driver;
    if (driver)
    {
        require(backend->header.type == FFX_API_CREATE_CONTEXT_DESC_TYPE_BACKEND_VK_V2,
                "driver backend type changed");
        require(backend->header.pNext &&
                backend->header.pNext->type == FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE_VERSION_V2,
                "driver upscale-version descriptor missing");
        createdVersion = driverId;
    }
    else
    {
        require(backend->header.type == FFX_API_CREATE_CONTEXT_DESC_TYPE_BACKEND_VK,
                "SDK backend type changed");
        require(backend->header.pNext && backend->header.pNext->type == FFX_API_DESC_TYPE_OVERRIDE_VERSION,
                "SDK version override missing");
        createdVersion = reinterpret_cast<const ffxOverrideVersion*>(backend->header.pNext)->versionId;
    }
    *context = reinterpret_cast<ffxContext>(1);
    return FFX_API_RETURN_OK;
}
static ffxReturnCode_t sdkCreate(ffxContext* ctx, ffxCreateContextDescHeader* desc,
                                const ffxAllocationCallbacks* alloc)
{
    return createCommon(ctx, desc, alloc, false);
}
static ffxReturnCode_t driverCreate(ffxContext* ctx, ffxCreateContextDescHeader* desc,
                                   const ffxAllocationCallbacks* alloc)
{
    return createCommon(ctx, desc, alloc, true);
}
struct FfxModule { PfnFfxCreateContext CreateContext = nullptr; };
static FfxModule sdkModule { &sdkCreate }, driverModule { &driverCreate };
struct FSR4DriverProviderVk
{
    static bool Init() { return driverAvailable; }
    static bool IsAvailable() { return driverAvailable; }
    static uint64_t VersionId() { return driverId; }
    static const char* VersionName() { return driverName; }
    static bool IsSupported(VkDevice device, VkPhysicalDevice physical, PFN_vkGetDeviceProcAddr proc)
    {
        require(device == expectedDevice && physical == expectedPhysical && proc == expectedProc,
                "driver support check got wrong tuple");
        return true;
    }
    static FfxModule* Module() { return &driverModule; }
    static bool InitFg() { return fgDriverAvailable; }
    static uint64_t FgVersionId() { return fgDriverId; }
    static const char* FgVersionName() { return fgDriverName; }
};
struct FSR4DriverProviderDx12 { enum class Listing { Always }; };
struct FfxApiProxy
{
    static PfnFfxQuery VULKAN_Query() { return sdkAvailable ? &sdkQuery : nullptr; }
    static bool InitFfxVk() { ++initSdkCalls; return sdkAvailable; }
    static FfxModule* VkFfxModule() { return &sdkModule; }
    static const char* ReturnCodeToString(ffxReturnCode_t) { return "controlled SDK result"; }
    static ffxReturnCode_t D3D12_QueryUpscalerVersions(ffxQueryDescGetVersions* desc,
                                                     FSR4DriverProviderDx12::Listing listing)
    {
        ++dx12Calls;
        require(desc->device == &dx12Device, "D3D12 device identity changed");
        require(listing == FSR4DriverProviderDx12::Listing::Always, "D3D12 driver listing changed");
        if (dx12Fail)
            return FFX_API_RETURN_ERROR;
        if (!desc->versionIds)
        {
            *desc->outputCount = 1;
            return FFX_API_RETURN_OK;
        }
        require(*desc->outputCount == 1 && desc->versionNames, "D3D12 fill capacity changed");
        desc->versionIds[0] = 1201;
        desc->versionNames[0] = "4.1.2 DX12";
        return FFX_API_RETURN_OK;
    }
};
class FFXFeature
{
public:
    ffxContext _context = nullptr;
    ffxCreateContextDescUpscale _contextDesc {};
    FfxModule* _ffx = nullptr;
    std::string _name;
    bool initialized = false, loaded = true;
    static bool QueryVersionsDx12(ID3D12Device* device);
    static bool QueryVersionsVulkan(ffxCreateBackendVKDesc* backendDesc);
    static void EnsureVersionsVulkan();
    bool ModuleLoaded() const { return loaded; }
    bool IsInited() const { return initialized; }
    void SetInit(bool value) { initialized = value; }
    void InitFlags() { _contextDesc.header.type = FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE; }
    static void parse_version(const char* version) { require(version != nullptr, "null version name reached init"); }
};
class FFXFeatureVk : public FFXFeature
{
public:
    VkDevice Device = expectedDevice;
    VkPhysicalDevice PhysicalDevice = expectedPhysical;
    PFN_vkGetDeviceProcAddr GDPA = expectedProc;
    bool InitFFX(const NVSDK_NGX_Parameter* params);
};
class FSRFG_Vk
{
public:
    VkDevice _device = expectedDevice;
    VkPhysicalDevice _physicalDevice = expectedPhysical;
    void QueryVersions();
};

bool FFXFeature::QueryVersionsDx12(ID3D12Device* device)
{
    auto& versions = State::Instance().ffxUpscalerVersionsDx12;

    // Get number of versions for allocation
    ffxQueryDescGetVersions versionQuery {};
    versionQuery.header.type = FFX_API_QUERY_DESC_TYPE_GET_VERSIONS;
    versionQuery.createDescType = FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE;
    versionQuery.device = device;
    uint64_t versionCount = 0;
    versionQuery.outputCount = &versionCount;

    // The driver upscaler is always offered in the menu, even when the FFX SDK has a newer one
    constexpr auto driverListing = FSR4DriverProviderDx12::Listing::Always;

    if (FfxApiProxy::D3D12_QueryUpscalerVersions(&versionQuery, driverListing) != FFX_API_RETURN_OK)
        return false;

    // Fill version ids and names arrays
    versions.ids.resize(versionCount);
    versions.names.resize(versionCount);
    versionQuery.versionIds = versions.ids.data();
    versionQuery.versionNames = versions.names.data();

    return FfxApiProxy::D3D12_QueryUpscalerVersions(&versionQuery, driverListing) == FFX_API_RETURN_OK;
}

bool FFXFeature::QueryVersionsVulkan(ffxCreateBackendVKDesc* backendDesc)
{
    auto& versions = State::Instance().ffxUpscalerVersionsVk;
    versions.ids.clear();
    versions.names.clear();

    bool result = false;

    if (backendDesc != nullptr && backendDesc->vkDevice != VK_NULL_HANDLE &&
        backendDesc->vkPhysicalDevice != VK_NULL_HANDLE && backendDesc->vkDeviceProcAddr != nullptr &&
        FfxApiProxy::VULKAN_Query() != nullptr)
    {
        // Get number of versions for allocation
        ffxQueryDescGetVersions versionQuery {};
        versionQuery.header.type = FFX_API_QUERY_DESC_TYPE_GET_VERSIONS;
        versionQuery.createDescType = FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE;
        // The legacy descriptor's fields after its header have the SDK 2.x VkDeviceContext layout.
        versionQuery.device = &backendDesc->vkDevice;
        uint64_t versionCount = 0;
        versionQuery.outputCount = &versionCount;

        if (FfxApiProxy::VULKAN_Query()(nullptr, &versionQuery.header) == FFX_API_RETURN_OK && versionCount > 0)
        {
            // Fill version ids and names arrays
            versions.ids.resize(versionCount);
            versions.names.resize(versionCount);
            versionQuery.versionIds = versions.ids.data();
            versionQuery.versionNames = versions.names.data();

            result = FfxApiProxy::VULKAN_Query()(nullptr, &versionQuery.header) == FFX_API_RETURN_OK &&
                     versionCount > 0 && versionCount <= versions.ids.size();

            if (result)
            {
                versions.ids.resize(versionCount);
                versions.names.resize(versionCount);
            }
            else
            {
                versions.ids.clear();
                versions.names.clear();
            }
        }
    }

    // FSR 4 provided by the Vulkan driver
    if (FSR4DriverProviderVk::Init())
    {
        versions.ids.push_back(FSR4DriverProviderVk::VersionId());
        versions.names.push_back(FSR4DriverProviderVk::VersionName());
        result = true;
    }

    return result;
}

void FFXFeature::EnsureVersionsVulkan()
{
    static bool driverMetadataTried = false;

    if (driverMetadataTried || !State::Instance().ffxUpscalerVersionsVk.names.empty())
        return;

    // The menu does not own a Vulkan device. A real feature refreshes the complete SDK list at InitFFX.
    // Driver metadata does not require the FFX SDK or a retained device pointer.
    // The provider already caches negative discovery; do not repeat its global spoof scope on every draw.
    driverMetadataTried = true;
    ScopedSkipSpoofingGlobal skipSpoofingGlobal {};
    QueryVersionsVulkan(nullptr);
}

bool FFXFeatureVk::InitFFX(const NVSDK_NGX_Parameter* InParameters)
{
    LOG_DEBUG("FFXFeatureVk::InitFFX");

    if (!ModuleLoaded())
        return false;

    if (IsInited())
        return true;

    if (Device == nullptr || PhysicalDevice == nullptr)
    {
        LOG_ERROR("Vulkan device or physical device is null!");
        return false;
    }

    {
        ScopedSkipSpoofingGlobal skipSpoofingGlobal {};

        auto& versions = State::Instance().ffxUpscalerVersionsVk;
        auto& selectedIndex = Config::Instance()->FfxUpscalerIndex;
        const auto previousIndex = selectedIndex.value_or_default();
        const bool selectedWasVolatile = selectedIndex.has_volatile_value();
        std::optional<uint64_t> selectedVersion;
        // A driver-only menu catalog is not a user choice when the index is still auto/default.
        if (selectedIndex.value_as_chosen().has_value() && previousIndex >= 0 && previousIndex < versions.ids.size())
            selectedVersion = versions.ids[previousIndex];

        ffxCreateBackendVKDesc backendDesc = { 0 };
        backendDesc.header.type = FFX_API_CREATE_CONTEXT_DESC_TYPE_BACKEND_VK;
        backendDesc.vkDevice = Device;
        backendDesc.vkPhysicalDevice = PhysicalDevice;

        if (GDPA == nullptr)
            backendDesc.vkDeviceProcAddr = vkGetDeviceProcAddr;
        else
            backendDesc.vkDeviceProcAddr = GDPA;

        // Keep the last complete metadata for a later retry, never for creating a context after a failed query.
        auto previousVersions = versions;
        // Always refresh with this live caller, even when the menu already cached driver-only metadata.
        if (!QueryVersionsVulkan(&backendDesc) || versions.ids.empty())
        {
            versions = std::move(previousVersions);
            LOG_ERROR("No FFX upscalers reported!");
            return false;
        }

        InitFlags();
        _contextDesc.header.pNext = &backendDesc.header;

        if (selectedVersion.has_value())
        {
            auto selected = std::find(versions.ids.begin(), versions.ids.end(), *selectedVersion);
            if (selected != versions.ids.end())
            {
                const auto mappedIndex = static_cast<int>(std::distance(versions.ids.begin(), selected));
                if (selectedWasVolatile)
                    selectedIndex.set_volatile_value(mappedIndex);
                else
                    selectedIndex = mappedIndex;
            }
            else
                selectedIndex.set_volatile_value(0);
        }

        if (Config::Instance()->FfxUpscalerIndex.value_or_default() < 0 ||
            Config::Instance()->FfxUpscalerIndex.value_or_default() >=
                State::Instance().ffxUpscalerVersionsVk.ids.size())
            Config::Instance()->FfxUpscalerIndex.set_volatile_value(0);

        ffxOverrideVersion ov = { 0 };
        ov.header.type = FFX_API_DESC_TYPE_OVERRIDE_VERSION;
        ov.versionId =
            State::Instance().ffxUpscalerVersionsVk.ids[Config::Instance()->FfxUpscalerIndex.value_or_default()];

        ffxCreateContextDescUpscaleVersionV2 upscaleVersion {};
        upscaleVersion.header.type = FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE_VERSION_V2;
        upscaleVersion.version = FFX_UPSCALER_VERSION_V2;

        if (FSR4DriverProviderVk::IsAvailable() && ov.versionId == FSR4DriverProviderVk::VersionId())
        {
            if (!FSR4DriverProviderVk::IsSupported(Device, PhysicalDevice, backendDesc.vkDeviceProcAddr))
            {
                LOG_ERROR("Driver provided FSR is not supported on this device!");
                return false;
            }

            LOG_INFO("Using driver provided FSR {}", FSR4DriverProviderVk::VersionName());

            // Driver only recognizes the SDK 2.x backend type, version override is not needed
            backendDesc.header.type = FFX_API_CREATE_CONTEXT_DESC_TYPE_BACKEND_VK_V2;
            backendDesc.header.pNext = &upscaleVersion.header;
            _ffx = FSR4DriverProviderVk::Module();
        }
        else
        {
            backendDesc.header.pNext = &ov.header;
            _ffx = FfxApiProxy::VkFfxModule();
        }

        if (_ffx->CreateContext == nullptr)
        {
            LOG_ERROR("amd_fidelityfx_vk.dll is not loaded!");
            return false;
        }

        LOG_DEBUG("_createContext!");
        auto ret = _ffx->CreateContext(&_context, &_contextDesc.header, NULL);

        if (ret != FFX_API_RETURN_OK)
        {
            LOG_ERROR("_createContext error: {0}", FfxApiProxy::ReturnCodeToString(ret));
            return false;
        }
    }

    auto version =
        State::Instance().ffxUpscalerVersionsVk.names[Config::Instance()->FfxUpscalerIndex.value_or_default()];
    _name = "FSR";
    parse_version(version);

    SetInit(true);

    return true;
}

void FSRFG_Vk::QueryVersions()
{
    auto& state = State::Instance();
    state.ffxFGVersionIds.clear();
    state.ffxFGVersionNames.clear();

    ffxCreateBackendVKDesc backendDesc {};
    backendDesc.vkDevice = _device;
    backendDesc.vkPhysicalDevice = _physicalDevice;
    backendDesc.vkDeviceProcAddr = &VulkanHooks::GetDeviceProcAddr;

    if (_device != VK_NULL_HANDLE && _physicalDevice != VK_NULL_HANDLE && FfxApiProxy::VULKAN_Query() != nullptr)
    {
        ffxQueryDescGetVersions versionQuery {};
        versionQuery.header.type = FFX_API_QUERY_DESC_TYPE_GET_VERSIONS;
        versionQuery.createDescType = FFX_API_CREATE_CONTEXT_DESC_TYPE_FRAMEGENERATION;
        // The legacy backend fields after the header form the SDK 2.x VkDeviceContext.
        versionQuery.device = &backendDesc.vkDevice;
        uint64_t versionCount = 0;
        versionQuery.outputCount = &versionCount;
        if (FfxApiProxy::VULKAN_Query()(nullptr, &versionQuery.header) == FFX_API_RETURN_OK && versionCount > 0)
        {
            state.ffxFGVersionIds.resize(versionCount);
            state.ffxFGVersionNames.resize(versionCount);
            versionQuery.versionIds = state.ffxFGVersionIds.data();
            versionQuery.versionNames = state.ffxFGVersionNames.data();

            if (FfxApiProxy::VULKAN_Query()(nullptr, &versionQuery.header) == FFX_API_RETURN_OK &&
                versionCount > 0 && versionCount <= state.ffxFGVersionIds.size())
            {
                state.ffxFGVersionIds.resize(versionCount);
                state.ffxFGVersionNames.resize(versionCount);
            }
            else
            {
                state.ffxFGVersionIds.clear();
                state.ffxFGVersionNames.clear();
            }
        }
    }

    if (FSR4DriverProviderVk::InitFg())
    {
        state.ffxFGVersionIds.push_back(FSR4DriverProviderVk::FgVersionId());
        state.ffxFGVersionNames.push_back(FSR4DriverProviderVk::FgVersionName());
    }

    auto config = Config::Instance();

    if (config->FfxFGIndex.value_or_default() < 0 ||
        config->FfxFGIndex.value_or_default() >= state.ffxFGVersionIds.size())
    {
        config->FfxFGIndex.set_volatile_value(0);
    }
}

static bool queryDirect(ffxCreateBackendVKDesc& backend)
{
    return FFXFeature::QueryVersionsVulkan(&backend);
}
static void populateDriverCache()
{
    FFXFeature::EnsureVersionsVulkan();
    require(State::Instance().ffxUpscalerVersionsVk.ids == std::vector<uint64_t>{901},
            "real menu discovery did not populate driver-only catalog");
}
static void requireValidSdkCalls()
{
    require(missingContext == 0 && badContext == 0, "SDK received missing or wrong live device context");
    require(countCalls == 1 && fillCalls == 1, "SDK count/fill not both executed with live context");
}
static void checkInit(uint64_t want, bool driver = false)
{
    FFXFeatureVk feature;
    require(feature.InitFFX(nullptr), "real InitFFX failed");
    require(createdVersion == want && createdDriver == driver, "selected provider identity changed");
    require(feature.initialized && createCalls == 1, "real InitFFX did not finish");
}
static void run(const std::string& test)
{
    auto& state = State::Instance();
    auto& option = Config::Instance()->FfxUpscalerIndex;
    if (test == "dx12-forwarding" || test == "dx12-count-failure")
    {
        dx12Fail = test == "dx12-count-failure";
        require(FFXFeature::QueryVersionsDx12(&dx12Device) == !dx12Fail, "D3D12 query result changed");
        require(dx12Calls == (dx12Fail ? 1 : 2), "D3D12 query count changed");
        if (!dx12Fail)
            require(state.ffxUpscalerVersionsDx12.ids == std::vector<uint64_t>{1201}, "D3D12 catalog changed");
        return;
    }
    if (test == "menu-no-sdk-query" || test == "menu-driver-only-no-sdk")
    {
        driverAvailable = test == "menu-driver-only-no-sdk";
        FFXFeature::EnsureVersionsVulkan();
        const auto firstDiscoveryScopes = globalSpoofScopes;
        require(firstDiscoveryScopes > 0, "first driver discovery lost global spoof protection");
        FFXFeature::EnsureVersionsVulkan();
        require(globalSpoofScopes == firstDiscoveryScopes, "cached menu discovery repeated global spoof scope");
        require(sdkCalls == 0 && initSdkCalls == 0, "menu attempted SDK discovery without an owned device");
        require(state.ffxUpscalerVersionsVk.ids == (driverAvailable ? std::vector<uint64_t>{901} :
                                                                    std::vector<uint64_t>{}),
                "menu driver-only metadata changed");
        return;
    }
    if (test == "menu-negative-retry-live")
    {
        FFXFeature::EnsureVersionsVulkan();
        const auto firstDiscoveryScopes = globalSpoofScopes;
        FFXFeature::EnsureVersionsVulkan();
        require(globalSpoofScopes == firstDiscoveryScopes, "negative menu cache repeated global spoof scope");
        require(sdkCalls == 0 && initSdkCalls == 0 && state.ffxUpscalerVersionsVk.ids.empty(),
                "no-device menu attempted SDK discovery");
        checkInit(101);
        requireValidSdkCalls();
        require(state.ffxUpscalerVersionsVk.ids == std::vector<uint64_t>{101,102},
                "negative menu cache blocked later live SDK discovery");
        return;
    }
    if (test == "already-active")
    {
        FFXFeatureVk feature;
        feature.initialized = true;
        require(feature.InitFFX(nullptr), "already active feature changed");
        require(sdkCalls == 0 && createCalls == 0, "already active feature queried or rebuilt");
        return;
    }
    if (test == "init-missing-device" || test == "init-missing-physical")
    {
        FFXFeatureVk feature;
        driverAvailable = true;
        if (test == "init-missing-device") feature.Device = VK_NULL_HANDLE;
        else feature.PhysicalDevice = VK_NULL_HANDLE;
        require(!feature.InitFFX(nullptr), "missing device tuple accepted");
        require(sdkCalls == 0 && createCalls == 0, "missing device tuple reached SDK or create");
        return;
    }
    if (test == "query-missing-proc")
    {
        ffxCreateBackendVKDesc backend {};
        backend.vkDevice = expectedDevice;
        backend.vkPhysicalDevice = expectedPhysical;
        require(!queryDirect(backend), "missing proc callback produced usable SDK catalog");
        require(sdkCalls == 0, "incomplete descriptor reached SDK");
        return;
    }
    if (test.rfind("fg-", 0) == 0)
    {
        expectedEffect = FFX_API_CREATE_CONTEXT_DESC_TYPE_FRAMEGENERATION;
        expectedProc = &VulkanHooks::GetDeviceProcAddr;
        sdkIds = {201,202}; sdkNames = {"4.0.2","3.1.4"};
        FSRFG_Vk feature;
        Config::Instance()->FfxFGIndex = 8;
        countFail = test == "fg-count-failure";
        fillFail = test == "fg-fill-failure";
        shortFill = test == "fg-short-fill";
        sdkAvailable = test != "fg-driver-only";
        fgDriverAvailable = test == "fg-driver-only";
        if (test == "fg-missing-device") feature._device = VK_NULL_HANDLE;
        if (test == "fg-missing-physical") feature._physicalDevice = VK_NULL_HANDLE;
        feature.QueryVersions();
        require(Config::Instance()->FfxFGIndex.value_or_default() == 0, "FG invalid index not clamped");
        if (test == "fg-live-context")
        {
            requireValidSdkCalls();
            require(state.ffxFGVersionIds == std::vector<uint64_t>{201,202}, "FG SDK catalog missing");
        }
        else if (countFail || fillFail)
        {
            require(missingContext == 0 && badContext == 0, "FG failure case got no device context");
            require(state.ffxFGVersionIds.empty() && state.ffxFGVersionNames.empty(),
                    "failed FG query left phantom versions");
            require(countCalls == 1 && fillCalls == (countFail ? 0 : 1), "failed FG query continued incorrectly");
        }
        else if (shortFill)
            require(state.ffxFGVersionIds == std::vector<uint64_t>{201} &&
                    state.ffxFGVersionNames.size() == 1, "FG short fill left phantom trailing version");
        else if (fgDriverAvailable)
            require(state.ffxFGVersionIds == std::vector<uint64_t>{902} && sdkCalls == 0,
                    "driver-only FG catalog unavailable");
        else
            require(sdkCalls == 0 && state.ffxFGVersionIds.empty(), "FG incomplete device tuple reached SDK");
        return;
    }
    if (test.rfind("driver-cache-", 0) == 0)
    {
        driverAvailable = true;
        populateDriverCache();
        if (test == "driver-cache-explicit-zero") option = 0;
        if (test == "driver-cache-config-zero") option.set_from_config(std::optional<int>{0});
        if (test == "driver-cache-volatile-only") option.set_volatile_value(0);
        const bool explicitChoice = test == "driver-cache-explicit-zero" || test == "driver-cache-config-zero";
        require(option.value_as_chosen().has_value() == explicitChoice, "real CustomOptional fixture is wrong");
        checkInit(explicitChoice ? 901 : 101, explicitChoice);
        requireValidSdkCalls();
        require(state.ffxUpscalerVersionsVk.ids == std::vector<uint64_t>{101,102,901},
                "earlier driver cache blocked SDK discovery");
        require(option.value_or_default() == (explicitChoice ? 2 : 0), "provider index remap/default changed");
        require(option.value_as_chosen() == (explicitChoice ? std::optional<int>{2} : std::nullopt),
                "remap did not preserve explicit versus default choice");
        require(option.value_for_config() == (explicitChoice ? std::optional<int>{2} : std::nullopt),
                "saved index does not match explicit provider remap");
        return;
    }
    if (test == "driver-remap-save-reload")
    {
        driverAvailable = true;
        populateDriverCache();
        option = 0;
        checkInit(901, true);
        requireValidSdkCalls();
        require(state.ffxUpscalerVersionsVk.ids == std::vector<uint64_t>{101,102,901},
                "live SDK catalog did not expand driver-only menu");
        const auto saved = option.value_for_config();
        require(saved == std::optional<int>{2}, "save wrote old driver-only index instead of remapped index");

        // Simulate a new process through the real INI value accessors, with the same SDK catalog.
        option = CustomOptional<int>{0};
        option.set_from_config(saved);
        state.ffxUpscalerVersionsVk = {};
        sdkCalls = countCalls = fillCalls = createCalls = 0;
        checkInit(901, true);
        requireValidSdkCalls();
        require(option.value_or_default() == 2 && option.value_for_config() == saved,
                "numeric INI round-trip did not preserve remapped selection");
        return;
    }
    if (test == "failed-refresh-retry-selection" || test == "failed-refresh-new-selection")
    {
        option = 1;
        checkInit(102);
        const auto previousIds = state.ffxUpscalerVersionsVk.ids;
        const auto previousNames = state.ffxUpscalerVersionsVk.names;
        const auto previousCreates = createCalls;

        // The failing fill writes different partial metadata before reporting its failure.
        fillFail = true;
        sdkIds = {103,104}; sdkNames = {"partial-a","partial-b"};
        FFXFeatureVk retried;
        require(!retried.InitFFX(nullptr), "failed refresh unexpectedly initialized feature");
        require(createCalls == previousCreates && !retried.initialized,
                "failed refresh created a context from cached metadata");
        require(state.ffxUpscalerVersionsVk.ids == previousIds &&
                state.ffxUpscalerVersionsVk.names == previousNames,
                "failed refresh lost last complete catalog or published partial metadata");

        const bool newChoice = test == "failed-refresh-new-selection";
        if (newChoice) option = 0;
        fillFail = false;
        sdkIds = {102,101}; sdkNames = {"3.1.4","4.1.2"};
        require(retried.InitFFX(nullptr), "live retry did not recover");
        require(createCalls == previousCreates + 1 && !createdDriver &&
                createdVersion == (newChoice ? 101u : 102u),
                "reordered retry lost selected provider identity");
        require(option.value_or_default() == (newChoice ? 1 : 0), "retry mapped provider to wrong index");
        require(missingContext == 0 && badContext == 0 && countCalls == 3 && fillCalls == 3,
                "retry did not use fresh live device context for every query");
        return;
    }
    if (test == "explicit-sdk-id-remap" || test == "missing-id-fallback")
    {
        const bool missing = test == "missing-id-fallback";
        state.ffxUpscalerVersionsVk.ids = missing ? std::vector<uint64_t>{888,777} :
                                                  std::vector<uint64_t>{102};
        state.ffxUpscalerVersionsVk.names = missing ? std::vector<const char*>{"old-a","old-b"} :
                                                    std::vector<const char*>{"previous"};
        option = missing ? 1 : 0;
        checkInit(test == "missing-id-fallback" ? 101 : 102);
        requireValidSdkCalls();
        require(option.value_or_default() == (test == "missing-id-fallback" ? 0 : 1),
                "provider-ID remap/fallback chose wrong index");
        require(option.value_as_chosen() == std::optional<int>{1} &&
                option.value_for_config() == std::optional<int>{1},
                "found-ID remap was not saved or missing-ID fallback erased user choice");
        return;
    }
    if (test == "fresh-config-index" || test == "fresh-invalid-index")
    {
        option.set_from_config(std::optional<int>{test == "fresh-config-index" ? 1 : 8});
        checkInit(test == "fresh-config-index" ? 102 : 101);
        requireValidSdkCalls();
        require(option.value_for_config() == std::optional<int>{test == "fresh-config-index" ? 1 : 8},
                "initial index clamp overwrote saved preference");
        return;
    }
    if (test == "missing-id-repeat-preserves-config" || test == "invalid-index-repeat-preserves-config")
    {
        const bool missing = test == "missing-id-repeat-preserves-config";
        const int chosen = missing ? 1 : 8;
        option.set_from_config(std::optional<int>{chosen});
        if (missing)
        {
            state.ffxUpscalerVersionsVk.ids = {888,777};
            state.ffxUpscalerVersionsVk.names = {"old-a","old-b"};
        }
        checkInit(101);
        require(option.value_or_default() == 0 && option.value_as_chosen() == std::optional<int>{chosen} &&
                option.value_for_config() == std::optional<int>{chosen},
                "first temporary fallback did not preserve saved preference");
        sdkCalls = countCalls = fillCalls = createCalls = 0;
        checkInit(101);
        requireValidSdkCalls();
        require(option.value_or_default() == 0 && option.value_as_chosen() == std::optional<int>{chosen} &&
                option.value_for_config() == std::optional<int>{chosen},
                "second live init promoted temporary fallback to saved preference");
        return;
    }
    if (test == "same-zero-fallback-reorder" || test == "explicit-choice-after-fallback")
    {
        state.ffxUpscalerVersionsVk.ids = {777};
        state.ffxUpscalerVersionsVk.names = {"old"};
        option = 0;
        checkInit(101);
        require(option.value_or_default() == 0 && option.value_as_chosen() == std::optional<int>{0} &&
                !option.value_for_config().has_value(), "same-zero fallback fixture lost chosen 0");

        const bool newChoice = test == "explicit-choice-after-fallback";
        if (newChoice) option = 0; // Real user assignment clears volatility, even when the number is unchanged.
        sdkIds = {102,101}; sdkNames = {"3.1.4","4.1.2"};
        sdkCalls = countCalls = fillCalls = createCalls = 0;
        checkInit(101);
        requireValidSdkCalls();
        require(option.value_or_default() == 1, "reordered catalog lost effective fallback provider");
        require(option.value_as_chosen() == std::optional<int>{newChoice ? 1 : 0},
                "equal numeric values hid temporary versus explicit selection");
        require(option.value_for_config() == (newChoice ? std::optional<int>{1} : std::nullopt),
                "reordered fallback save did not preserve selection provenance");
        return;
    }
    if (test == "sdk-missing-driver" || test == "sdk-missing-no-driver")
    {
        sdkAvailable = false;
        driverAvailable = test == "sdk-missing-driver";
        FFXFeatureVk feature;
        require(feature.InitFFX(nullptr) == driverAvailable, "SDK missing changed driver-only admission");
        require(sdkCalls == 0, "absent SDK was called");
        require(createCalls == (driverAvailable ? 1 : 0), "SDK missing used wrong create path");
        if (driverAvailable)
            require(createdDriver && createdVersion == 901, "driver-only init failed");
        return;
    }
    if (test == "sdk-count-failure" || test == "sdk-fill-failure" ||
        test == "sdk-fill-failure-driver" || test == "sdk-oversized-fill")
    {
        countFail = test == "sdk-count-failure";
        fillFail = test == "sdk-fill-failure" || test == "sdk-fill-failure-driver";
        oversizedFill = test == "sdk-oversized-fill";
        driverAvailable = test == "sdk-fill-failure-driver";
        FFXFeatureVk feature;
        require(feature.InitFFX(nullptr) == driverAvailable, "failed SDK catalog admission changed");
        require(missingContext == 0 && badContext == 0, "SDK failure case received no live context");
        require(countCalls == 1 && fillCalls == (countFail ? 0 : 1), "SDK failure continued incorrectly");
        require(state.ffxUpscalerVersionsVk.ids == (driverAvailable ? std::vector<uint64_t>{901} :
                                                                 std::vector<uint64_t>{}),
                "failed SDK catalog retained phantom IDs");
        require(state.ffxUpscalerVersionsVk.names.size() == state.ffxUpscalerVersionsVk.ids.size(),
                "failed catalog ID/name mismatch");
        if (driverAvailable) require(createdDriver && createdVersion == 901, "SDK failure lost driver fallback");
        return;
    }
    if (test == "sdk-zero-driver")
    {
        sdkIds.clear(); sdkNames.clear(); driverAvailable = true;
        checkInit(901, true);
        require(missingContext == 0 && countCalls == 1 && fillCalls == 0, "empty SDK catalog wrongly filled");
        return;
    }
    if (test == "sdk-short-fill")
    {
        shortFill = true;
        checkInit(101);
        require(state.ffxUpscalerVersionsVk.ids == std::vector<uint64_t>{101} &&
                state.ffxUpscalerVersionsVk.names.size() == 1, "short fill retained phantom trailing version");
        return;
    }
    if (test == "init-default-gdpa")
    {
        expectedProc = &vkGetDeviceProcAddr;
        FFXFeatureVk feature;
        feature.GDPA = nullptr;
        require(feature.InitFFX(nullptr), "default GDPA init failed");
        requireValidSdkCalls();
        return;
    }
    if (test == "second-live-device")
    {
        checkInit(101);
        requireValidSdkCalls();
        expectedDevice = reinterpret_cast<VkDevice>(logicalStorage2);
        expectedPhysical = reinterpret_cast<VkPhysicalDevice>(physicalStorage2);
        sdkCalls = countCalls = fillCalls = createCalls = 0;
        sdkIds = {303}; sdkNames = {"4.2.0"};
        checkInit(303);
        requireValidSdkCalls();
        require(state.ffxUpscalerVersionsVk.ids == std::vector<uint64_t>{303},
                "second feature reused first device catalog");
        return;
    }
    require(test == "init-live-context", "unknown fixture case");
    checkInit(101);
    requireValidSdkCalls();
}
int main(int argc, char** argv)
{
    try
    {
        require(argc == 2, "expected case name");
        run(argv[1]);
        std::cout << "PASS " << argv[1] << '\n';
        return 0;
    }
    catch (const std::exception& error)
    {
        std::cerr << "ASSERTION: " << error.what() << '\n';
        return 1;
    }
}
