#pragma once
#include "BenchmarkText222.h"
#include <windows.h>
#include <cstring>

namespace LemmyBench222
{
inline const char* const ButtonLabel = Tr(u8"Ölçüm");
inline const char* const BeforeLabel = Tr(u8"Önce • Oyun");
inline const char* const AfterLabel = Tr(u8"Sonra • NR");

// Menu rendering itself can run inside Present. Hand sorting and Win32 clipboard calls
// to a module-pinned pool callback. No ImGui context or game objects cross threads.
struct Worker
{
    Samples samples;
    Report report {};
    HMODULE owner = nullptr;
    HWND window = nullptr;
    std::atomic<bool> busy { false };
    bool copy = false, success = false;
    std::string summary;

    bool SetClipboardText() const noexcept
    {
        const int count = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, summary.c_str(), -1, nullptr, 0);
        if (count <= 0 || !window || !IsWindow(window))
            return false;
        HGLOBAL block = GlobalAlloc(GMEM_MOVEABLE, SIZE_T(count) * sizeof(wchar_t));
        if (!block)
            return false;
        auto* data = static_cast<wchar_t*>(GlobalLock(block));
        const bool ready = data && MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, summary.c_str(),
                                                       -1, data, count) == count;
        if (data)
            GlobalUnlock(block);
        bool ok = false;
        if (ready && OpenClipboard(window))
        {
            ok = EmptyClipboard() && SetClipboardData(CF_UNICODETEXT, block);
            CloseClipboard();
        }
        if (!ok)
            GlobalFree(block);
        return ok;
    }

    static void CALLBACK Run(PTP_CALLBACK_INSTANCE instance, void* data) noexcept
    {
        auto& worker = *static_cast<Worker*>(data);
        FreeLibraryWhenCallbackReturns(instance, worker.owner);
        try
        {
            if (worker.copy)
                worker.success = worker.SetClipboardText();
            else
            {
                worker.report = worker.samples.Summarize();
                worker.summary = Text(worker.report);
                worker.success = true;
            }
        }
        catch (...)
        {
            worker.success = false;
        }
        worker.busy.store(false, std::memory_order_release);
    }

    void Submit(bool copyText, HWND handle = nullptr)
    {
        copy = copyText;
        window = handle;
        success = false;
        busy.store(true, std::memory_order_release);
        if (GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS, reinterpret_cast<LPCWSTR>(this), &owner))
        {
            if (TrySubmitThreadpoolCallback(Run, this, nullptr))
                return;
            FreeLibrary(owner);
        }
        busy.store(false, std::memory_order_release);
    }
};

struct Setup
{
    Source source;
    unsigned width, height, api, upscaler, passes, variant, profile;
    float strength, profileStrength, target;
    int limit;
    bool dynamic, neural, present, original, experiment, extrapolate, divider;
    bool ghost = false, apply = false, temporal = false, int4 = false, aco = false;
    bool jitter = false, depth = false, reuse = false, enabled = false;
    float boiling = 0, history = 0, stabilizer = 0;
    int grid = 0;
    unsigned precision = 0, passCount = 0;
    bool operator==(const Setup&) const = default;
};

enum class Phase { Idle, Armed, Running, Cancelling, Done, Unsupported, Failed };
struct Panel
{
    Phase phase = Phase::Idle;
    Setup initial {};
    Worker worker;
    Tick launched = 0, finished = 0;
    uint64_t request = 0;
    void Arm()
    {
        ++request;
        phase = Phase::Armed;
    }
    bool changed = false;

    bool Ticking() const noexcept
    {
        return phase == Phase::Running || phase == Phase::Armed || phase == Phase::Cancelling;
    }

    void Update(const Setup& setup, bool visible, Tick now)
    {
        if (phase == Phase::Armed)
        {
            if (visible)
                return;
            if (setup.source == Source::Unavailable)
            {
                phase = Phase::Unsupported;
                return;
            }
            const bool host = GetModuleHandleW(L"OptiScalerDx9Host.exe") == GetModuleHandleW(nullptr);
            changed = false;
            launched = now;
            initial = setup;
            phase = meter.Begin(setup.source, now, setup.dynamic, host, setup.neural) ? Phase::Running : Phase::Failed;
        }
        else if (phase == Phase::Cancelling)
        {
            if (meter.Finish(nullptr))
                phase = Phase::Idle;
        }
        else if (phase == Phase::Running)
        {
            const auto start = meter.Start();
            changed |= visible || setup != initial;
            if (now < (start ? start : launched) + Duration)
            {
                if (setup.source == initial.source)
                    return;
            }
            if (!meter.Finish(&worker.samples))
                return;
            finished = now;
            worker.samples.run.changed |= changed;
            worker.Submit(false);
            phase = Phase::Done;
        }
    }

    bool Render(HWND window)
    {
        if (ImGui::SmallButton(ButtonLabel))
            ImGui::OpenPopup("##Benchmark222");
        if (!ImGui::BeginPopup("##Benchmark222"))
            return false;

        bool launch = false;
        ImGui::TextUnformatted(Tr(u8"Sahne ölçümü"));
        ImGui::Separator();
        if (worker.busy.load(std::memory_order_acquire))
            ImGui::TextDisabled("%s", Tr(u8"İşleniyor…"));
        else if (Ticking())
        {
            const Tick start = meter.Start();
            if (!start)
                ImGui::TextUnformatted(Tr(u8"İlk NR çıktısı bekleniyor."));
            else if (Now() < start)
                ImGui::TextUnformatted(Tr(u8"Sahne hazırlanıyor."));
            else
                ImGui::Text(Tr(u8"Kalan süre %.1f sn"), std::max(0.0, (start + Duration - Now()) * 1e-6));
            if (ImGui::Button(Tr(u8"Ölçümü iptal et")))
                phase = Phase::Cancelling;
        }
        else
        {
            if (phase == Phase::Unsupported)
                ImGui::TextUnformatted(Tr(u8"Bu sağlayıcının gerçek kare sayısı doğrulanamıyor."));
            if (phase == Phase::Failed || (phase == Phase::Done && !worker.copy && !worker.success))
                ImGui::TextUnformatted(Tr(u8"Ölçüm başlatılamadı veya sonuç hazırlanamadı."));
            if (phase == Phase::Done && (worker.copy || worker.success))
            {
                ImGui::TextUnformatted(worker.summary.c_str(), worker.summary.c_str() + worker.summary.size());
                if (worker.copy)
                    ImGui::TextUnformatted(worker.success ? Tr(u8"Panoya kopyalandı.") : Tr(u8"Pano açılamadı."));
                if (ImGui::Button(Tr(u8"Sonucu kopyala")))
                    worker.Submit(true, window);
                ImGui::Separator();
            }
            ImGui::TextUnformatted(Tr(u8"Menü kapanır. NR açıksa ilk çıktı beklenir. 3 saniye sonra ölçüm başlar.\n"
                                       u8"90 saniye boyunca aynı sahnede kalın. Sonuç için bu menüyü açın."));
            if (ImGui::Button(phase == Phase::Idle ? Tr(u8"Ölçümü başlat") : Tr(u8"Tekrar başlat")) &&
                !worker.busy.load(std::memory_order_acquire))
            {
                Arm();
                ImGui::CloseCurrentPopup();
                launch = true;
            }
        }
        ImGui::EndPopup();
        return launch;
    }
};
inline Panel panel;
} // namespace LemmyBench222
