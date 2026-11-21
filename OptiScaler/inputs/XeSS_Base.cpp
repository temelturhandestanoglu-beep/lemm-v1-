#include "pch.h"
#include "XeSS_Base.h"

std::unordered_map<xess_context_handle_t, NVSDK_NGX_Parameter*> _nvParams;
std::unordered_map<xess_context_handle_t, NVSDK_NGX_Handle*> _contexts;
std::unordered_map<xess_context_handle_t, Scale> _motionScales;
std::unordered_map<xess_context_handle_t, Scale> _jitterScales;
std::unordered_map<xess_context_handle_t, xess_vk_init_params_t> _vkInitParams;
std::unordered_map<xess_context_handle_t, xess_d3d11_init_params_t> _d3d11InitParams;

std::recursive_mutex legacyXeSSMutex;
std::unordered_map<xess_context_handle_t, LegacyXeSSApi> legacyXeSSOwners;

namespace
{
std::mutex dx12RegistryMutex;
std::unordered_map<xess_context_handle_t, std::shared_ptr<XeSSDx12Context>> dx12Registry;
}

xess_context_handle_t NewXeSSHandle()
{
    static std::atomic<uintptr_t> next { 13370000 };
    return reinterpret_cast<xess_context_handle_t>(next.fetch_add(1, std::memory_order_relaxed) + 1);
}

void RegisterXeSSDx12(xess_context_handle_t handle, std::shared_ptr<XeSSDx12Context> context)
{
    std::lock_guard lock(dx12RegistryMutex);
    dx12Registry.emplace(handle, std::move(context));
}

void EraseXeSSDx12(xess_context_handle_t handle)
{
    std::lock_guard lock(dx12RegistryMutex);
    dx12Registry.erase(handle);
}

XeSSDx12Access::XeSSDx12Access(xess_context_handle_t handle)
{
    std::lock_guard lock(dx12RegistryMutex);
    if (auto it = dx12Registry.find(handle); it != dx12Registry.end())
    {
        context = it->second;
        acquired = !context->busy.test_and_set(std::memory_order_acquire);
    }
}

XeSSDx12Access::~XeSSDx12Access()
{
    if (acquired)
        context->busy.clear(std::memory_order_release);
}

xess_result_t XeSSDx12Access::Status(bool forDestroy) const
{
    if (!context)
        return XESS_RESULT_ERROR_INVALID_CONTEXT;
    if (!acquired)
        return XESS_RESULT_ERROR_OPERATION_IN_PROGRESS;
    if (context->closing && !forDestroy)
        return XESS_RESULT_ERROR_INVALID_CONTEXT;
    return XESS_RESULT_SUCCESS;
}
