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
#include <diagnostics/TrySnapshot.h>
#include <array>
#include <algorithm>
#include <string_view>
#include <telemetry/LemmylevniMeasure.h>
#include <diagnostics/StallPhase116.h>

namespace Lemmylevni::Stall
{
inline constexpr double kStallMs = 6000.0;
inline std::atomic<double> lastPresentMs { 0.0 };
inline std::atomic<uint64_t> presents { 0 };
struct Snapshot
{
    double atMs=0;
    uint64_t presents=0;
    std::array<char,64> output{},input{},nvngx{};
    std::array<char,128> custom{};
    bool nr=false;
};
// Watch is process-lifetime; its sample must survive CRT static destruction.
inline auto& published = *new Diagnostics::TrySnapshot<Snapshot>;
template<size_t N> inline void CopyLabel(std::array<char,N>& to,std::string_view from)
{
    const auto count=std::min(from.size(),N-1);
    std::copy_n(from.data(),count,to.data());
    to[count]='\0';
}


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
            const auto snapshot = published.Read();
            const HWND fg = GetForegroundWindow();
            DWORD pid = 0;
            GetWindowThreadProcessId(fg, &pid);
            // 1.1.6 G4: the presenting thread's phase and the D3D11 bridge state (atomics only).
            const auto where = Diagnostics::StallPhase::Suffix(Diagnostics::HostProgress::Now());
            if (snapshot)
            {
                Lemmylevni::Measure::Count(Lemmylevni::Measure::Counter::Stall);
                LOG_WARN("STALL: no present for {:.1f} s after {} frames (FG output {}, input {}, nvngx {}{}{}, NR {}, "
                         "state sample age {:.1f} s, game window in front: {}){}",
                         (now-last)/1000.0, snapshot->presents, snapshot->output.data(), snapshot->input.data(),
                         snapshot->nvngx.data(), snapshot->custom[0] ? " " : "", snapshot->custom.data(),
                         snapshot->nr ? "on" : "off", (now-snapshot->atMs)/1000.0,
                         pid==GetCurrentProcessId() ? "yes" : "no (Alt+Tab / minimised?)", where);
            }
            else
            {
                Lemmylevni::Measure::Count(Lemmylevni::Measure::Counter::Stall);
                LOG_WARN("STALL: no present for {:.1f} s after {} frames (state snapshot unavailable){}",
                         (now-last)/1000.0, presents.load(std::memory_order_relaxed), where);
            }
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
    const auto count = presents.fetch_add(1, std::memory_order_relaxed) + 1;
    // 1.1.6 G4: this thread's HostProgress scopes publish the in-process phase the STALL line reports.
    Diagnostics::HostProgress::BindLocalThread();
    // Read mutable UI/configuration values only on the Present thread, then
    // publish one bounded coherent copy. The watcher never visits State/Config.
    Snapshot snapshot;
    snapshot.atMs=now;
    snapshot.presents=count;
    auto& state=State::Instance();
    CopyLabel(snapshot.output,magic_enum::enum_name(state.activeFgOutput));
    CopyLabel(snapshot.input,magic_enum::enum_name(state.activeFgInput));
    CopyLabel(snapshot.nvngx,magic_enum::enum_name(state.activeFgNvngx));
    CopyLabel(snapshot.custom,state.activeFgNvngxCustom);
    snapshot.nr=Config::Instance()->DlssNrEnabled.value_or_default();
    published.Publish(snapshot); // try-lock: the render thread never waits for Watch.
    lastPresentMs.store(now, std::memory_order_relaxed);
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
