#pragma once
#include "SysUtils.h"
#include <atomic>
#include <memory>
#include <mutex>
#include <optional>
#include <unordered_map>
#include <wrl/client.h>

#include <xess_d3d12.h>
#include <xess_d3d11.h>
#include <xess_vk.h>

typedef struct Scale
{
    float x;
    float y;
} scale;

extern std::unordered_map<xess_context_handle_t, NVSDK_NGX_Parameter*> _nvParams;
extern std::unordered_map<xess_context_handle_t, NVSDK_NGX_Handle*> _contexts;
extern std::unordered_map<xess_context_handle_t, Scale> _motionScales;
extern std::unordered_map<xess_context_handle_t, Scale> _jitterScales;
extern std::unordered_map<xess_context_handle_t, xess_vk_init_params_t> _vkInitParams;
extern std::unordered_map<xess_context_handle_t, xess_d3d11_init_params_t> _d3d11InitParams;

// Common entry points also serve the legacy APIs. Their existing maps have a single
// lock; D3D12 operations use independent context records and never acquire it.
enum class LegacyXeSSApi { Dx11, Vulkan };
extern std::recursive_mutex legacyXeSSMutex;
extern std::unordered_map<xess_context_handle_t, LegacyXeSSApi> legacyXeSSOwners;
xess_context_handle_t NewXeSSHandle();

struct XeSSDx12Context
{
    Microsoft::WRL::ComPtr<IUnknown> deviceIdentity;
    NVSDK_NGX_Parameter* params = nullptr;
    NVSDK_NGX_Handle* feature = nullptr;
    std::optional<xess_d3d12_init_params_t> init;
    Scale motion { 1.0f, 1.0f };
    std::optional<Scale> jitter;
    bool featureLowResMV = false;
    bool unreal = false;
    bool closing = false;
    std::atomic_flag busy = ATOMIC_FLAG_INIT;
};

void RegisterXeSSDx12(xess_context_handle_t handle, std::shared_ptr<XeSSDx12Context> context);
void EraseXeSSDx12(xess_context_handle_t handle);

// Reserve a record while it is still registered. Reentry, including a synchronous
// NGX callback on the same thread, reports busy without waiting on an SDK call.
class XeSSDx12Access
{
    std::shared_ptr<XeSSDx12Context> context;
    bool acquired = false;
public:
    explicit XeSSDx12Access(xess_context_handle_t handle);
    ~XeSSDx12Access();
    XeSSDx12Access(const XeSSDx12Access&) = delete;
    XeSSDx12Access& operator=(const XeSSDx12Access&) = delete;
    bool Owned() const { return context != nullptr; }
    xess_result_t Status(bool forDestroy = false) const;
    XeSSDx12Context* operator->() const { return context.get(); }
    XeSSDx12Context& operator*() const { return *context; }
};
