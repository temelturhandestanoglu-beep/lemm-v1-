#pragma once
// Lemmylevni 1.5.1: stall watchdog (RedDuke 1.4.0's STALL idea, written for OptiScaler). When no frame reaches
// Present for kStallMs, one log line says how long and what was running (FG output / engine, NR, overlay); when
// frames come back, one line says after how long. Log only: it changes nothing in the game. Alt+Tab, a minimised
// window and loading screens are stalls too; the line names the state so a report can tell them apart.
#include "pch.h"
#include <Config.h>
#include <State.h>
#include <Util.h>
#include <atomic>
#include <thread>
#include <magic_enum.hpp>

namespace Lemmylevni::Stall
{
inline constexpr double kStallMs = 6000.0;
inline std::atomic<double> lastPresentMs { 0.0 };
inline std::atomic<uint64_t> presents { 0 };

inline void Watch()
{
    bool stalled = false;
    double since = 0.0;
    for (;;)
    {
        Sleep(1000);
        const double last = lastPresentMs.load(std::memory_order_relaxed);
        if (last <= 0.0)
            continue;
        const double now = Util::MillisecondsNow();
        if (!stalled && now - last >= kStallMs)
        {
            stalled = true;
            since = last;
            auto& state = State::Instance();
            auto* config = Config::Instance();
            const HWND fg = GetForegroundWindow();
            DWORD pid = 0;
            GetWindowThreadProcessId(fg, &pid);
            LOG_WARN("STALL: no present for {:.1f} s after {} frames (FG output {}, input {}, nvngx {}{}{}, NR {}, "
                     "game window in front: {})",
                     (now - last) / 1000.0, presents.load(), magic_enum::enum_name(state.activeFgOutput),
                     magic_enum::enum_name(state.activeFgInput), magic_enum::enum_name(state.activeFgNvngx),
                     state.activeFgNvngxCustom.empty() ? "" : " ", state.activeFgNvngxCustom,
                     config->DlssNrEnabled.value_or_default() ? "on" : "off",
                     pid == GetCurrentProcessId() ? "yes" : "no (Alt+Tab / minimised?)");
        }
        else if (stalled && last > since)
        {
            stalled = false;
            LOG_WARN("STALL ended: frames again after {:.1f} s", (last - since) / 1000.0);
        }
    }
}

// From every Present (MenuCommon::Present)
inline void Present(double now)
{
    lastPresentMs.store(now, std::memory_order_relaxed);
    presents.fetch_add(1, std::memory_order_relaxed);
    static std::once_flag started;
    std::call_once(started,
                   []
                   {
                       // The thread lives as long as the process: keep this module mapped under it.
                       HMODULE self = nullptr;
                       if (GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN,
                                              reinterpret_cast<LPCWSTR>(&Watch), &self))
                           std::thread(Watch).detach();
                   });
}
} // namespace Lemmylevni::Stall
