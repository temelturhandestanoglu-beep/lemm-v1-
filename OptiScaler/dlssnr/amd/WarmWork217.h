#pragma once
// A single outstanding preparation per module, including work the system pool hasn't started yet.
// No persistent pool, queue of our own, frame fence, join or shutdown callback.
#include <windows.h>
#include <atomic>
#include <memory>
#include <utility>

namespace AmdPreSr::Warm217
{
inline std::atomic<bool> busy { false };

inline bool Enabled() noexcept
{
    // Missing means automatic. An empty, invalid or unreadable override is a safe opt-out.
    // Keep a stale ERROR_ENVVAR_NOT_FOUND from enabling an explicitly empty setting.
    const DWORD previous = GetLastError();
    SetLastError(ERROR_SUCCESS);
    wchar_t value[2] {};
    const DWORD length = GetEnvironmentVariableW(L"LEMMY_GUARD_WARMUP", value, 2);
    const bool enabled = length == 0 ? GetLastError() == ERROR_ENVVAR_NOT_FOUND : length == 1 && value[0] == L'1';
    SetLastError(previous);
    return enabled;
}

template <typename Work> struct Task
{
    Work work;
    HMODULE owner;

    static void CALLBACK Run(PTP_CALLBACK_INSTANCE instance, void* data) noexcept
    {
        std::unique_ptr<Task> task(static_cast<Task*>(data));
        FreeLibraryWhenCallbackReturns(instance, task->owner);
        try
        {
            task->work();
        }
        catch (...)
        {
            // A failed step is never published. Only a foreground retry can disable a guard.
        }
        task.reset();
        busy.store(false, std::memory_order_release);
    }
};

template <typename Work> bool Submit(Work work) noexcept
{
    if (busy.exchange(true, std::memory_order_acquire))
        return false;
    try
    {
        auto task = std::make_unique<Task<Work>>(std::move(work), nullptr);
        if (GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS, reinterpret_cast<LPCWSTR>(&busy), &task->owner))
        {
            TP_CALLBACK_ENVIRON env {};
            InitializeThreadpoolEnvironment(&env);
            SetThreadpoolCallbackPriority(&env, TP_CALLBACK_PRIORITY_LOW);
            auto* raw = task.release(); // The callback may finish even before TrySubmit returns.
            const BOOL queued = TrySubmitThreadpoolCallback(Task<Work>::Run, raw, &env);
            DestroyThreadpoolEnvironment(&env);
            if (queued)
                return true;
            task.reset(raw);
            FreeLibrary(task->owner);
        }
    }
    catch (...)
    {
    }
    busy.store(false, std::memory_order_release);
    return false;
}
} // namespace AmdPreSr::Warm217
