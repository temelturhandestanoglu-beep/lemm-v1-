#include "pch.h"
#include "LemmylevniMeasure.h"
#include "MfgTelemetry.h"
#include "../LogFilePath.h"
#include <Config.h>
#include <Util.h>
#include <dlssnr/amd/AmdBridge.h>
#include <magic_enum.hpp>
#include <resource.h>
#include <algorithm>
#include <chrono>
#include <cmath>
#include <ctime>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <locale>
#include <numeric>
#include <sstream>

namespace Lemmylevni::Measure
{
namespace Detail
{
constexpr std::size_t CounterCount = static_cast<std::size_t>(Counter::Count);
constexpr double DurationMs = 60000;
std::mutex mutex;
std::mutex fgGpuMutex;
double startMs = 0, lastMs = 0;
std::vector<float> intervalsMs;
std::array<std::uint64_t, CounterCount> startTotals {};
bool prevTelemetry = false;
std::string lastSummary;
Telemetry::Snapshot lastTelemetry;

struct SampleMean
{
    double sum = 0;
    std::size_t count = 0;

    void Add(double value)
    {
        sum += value;
        ++count;
    }

    Telemetry::Metric Read() const { return count ? Telemetry::Metric{true, sum / count} : Telemetry::Metric{}; }
};

SampleMean gameFps;
SampleMean fgGpuNeuralMs;

bool KnownMetric(Telemetry::Metric metric)
{
    return metric.known && Telemetry::TimingFinite(metric.value);
}

Telemetry::Snapshot ReadTelemetry(double nowMs)
{
    const auto native = Telemetry::For(Telemetry::Route::Native).Read(nowMs);
    return native.sampleCount > 0 ? native : Telemetry::For(Telemetry::Route::Dx9Host).Read(nowMs);
}

struct Statistics
{
    double averageFps = 0, low1Fps = 0, low01Fps = 0;
    std::uint64_t stalls = 0;
    std::array<float, 5> longest {};
    std::size_t samples = 0;
};

Statistics Analyze(const std::vector<float>& intervals)
{
    Statistics result;
    result.samples = intervals.size();
    if (intervals.empty()) return result;
    std::vector<float> sorted = intervals;
    std::sort(sorted.begin(), sorted.end(), std::greater<float>());
    const double total = std::accumulate(sorted.begin(), sorted.end(), 0.0);
    if (total > 0) result.averageFps = intervals.size() * 1000.0 / total;
    const auto low = [&](double fraction) {
        const auto count = (std::max)(std::size_t(1), static_cast<std::size_t>(std::ceil(sorted.size() * fraction)));
        const double sum = std::accumulate(sorted.begin(), sorted.begin() + count, 0.0);
        return sum > 0 ? 1000.0 * count / sum : 0.0;
    };
    result.low1Fps = low(.01);
    result.low01Fps = low(.001);
    const auto middle = sorted.size() / 2;
    const double median = sorted.size() % 2 ? sorted[middle] : (double(sorted[middle - 1]) + sorted[middle]) * .5;
    for (float interval : sorted)
        if (interval > 3.0 * median && interval > 50.0) ++result.stalls;
    std::copy_n(sorted.begin(), (std::min)(sorted.size(), result.longest.size()), result.longest.begin());
    return result;
}

std::string MetricText(Telemetry::Metric metric)
{
    if (!metric.known || !std::isfinite(metric.value)) return "bilinmiyor";
    std::ostringstream text;
    text.imbue(std::locale::classic());
    text << std::fixed << std::setprecision(1) << metric.value;
    return text.str();
}

std::string Utf8(const std::filesystem::path& path)
{
    const auto value = path.u8string();
    return std::string(reinterpret_cast<const char*>(value.data()), value.size());
}

// Called with mutex held. Recorder reads and all output precede restoration.
void Finish(double nowMs)
{
    if (!Active.load(std::memory_order_relaxed)) return;
    Telemetry::Metric fgGpuMean;
    {
        std::lock_guard lock(fgGpuMutex);
        Active.store(false, std::memory_order_relaxed);
        fgGpuMean = fgGpuNeuralMs.Read();
    }
    auto* config = Config::Instance();
    lastTelemetry = ReadTelemetry(nowMs);
    const bool multiplierKnown = KnownMetric(lastTelemetry.appliedMultiplier);
    const bool neuralKnown = KnownMetric(lastTelemetry.neuralMs);
    const auto stats = Analyze(intervalsMs);
    std::array<std::uint64_t, CounterCount> differences {};
    for (std::size_t i = 0; i < differences.size(); ++i)
        differences[i] = Totals[i].load(std::memory_order_relaxed) - startTotals[i];
    const auto count = [&](Counter counter) { return differences[static_cast<std::size_t>(counter)]; };
    const auto guides = DlssNr::AmdBridge::LegacyGuideStatus();
    const auto nrEngine = config->NrBackend.value_or_default();
    auto fgEngine = std::string(magic_enum::enum_name(config->FGOutput.value_or_default()));
    if (config->FGOutput.value_or_default() == FGOutput::DLSSG)
        fgEngine += "/" + std::string(magic_enum::enum_name(config->FGNvngxReplacement.value_or_default()));
    const auto pacing = config->LemmylevniXeFgPacing.value_or_default();
    const bool usingF5 = guides.context ? guides.usingF5 : config->LegacyFlowEngine.value_or_default() == 1;
    const auto executable = Util::ExePath();
    const auto exeName = Utf8(executable.stem());
    const auto wallTime = std::chrono::system_clock::to_time_t(std::chrono::system_clock::now());
    std::tm local {};
    localtime_s(&local, &wallTime);
    std::ostringstream stamp, date, text;
    stamp.imbue(std::locale::classic());
    date.imbue(std::locale::classic());
    text.imbue(std::locale::classic());
    stamp << std::put_time(&local, "%Y%m%d-%H%M%S");
    date << std::put_time(&local, "%Y-%m-%d %H:%M:%S");
    text << "Lemmylevni " VER_FORK_VERSION " ölçüm — " << exeName << " — " << date.str() << " — 60 sn\n";
    text << std::fixed << std::setprecision(1)
         << "FPS: ort " << stats.averageFps << " | %1 düşük " << stats.low1Fps
         << " | %0,1 düşük " << stats.low01Fps << " | takılma " << stats.stalls << " | en uzun: ";
    for (std::size_t i = 0; i < stats.longest.size(); ++i) {
        if (i) text << ", ";
        if (i < stats.samples) text << stats.longest[i];
        else text << "bilinmiyor";
    }
    text << " ms\nFG: " << fgEngine << ' '
         << (multiplierKnown ? MetricText(lastTelemetry.appliedMultiplier) + "x" : "bilinmiyor")
         << " | oyun FPS ort " << MetricText(gameFps.Read())
         << " | SDK oranı " << MetricText(lastTelemetry.sdkQueuedRatio)
         << " | sorun: " << (lastTelemetry.sampleCount ? Telemetry::IssueText(lastTelemetry.issue) : "bilinmiyor")
         << "\nNR: " << nrEngine << " | NR ms " << MetricText(neuralKnown ? lastTelemetry.neuralMs : fgGpuMean)
         << (!neuralKnown && fgGpuMean.known ? " (FG-GPU)" : "")
         << " | atlanan (kuyruk) " << count(Counter::NrQueueBusy)
         << " | atlanan (süre sınırı) " << count(Counter::NrCapSkip)
         << " | durdurulan " << count(Counter::NrTimedOut)
         << "\nF5: " << (usingF5 ? "F5" : "Legacy")
         << " | kesme hazır " << count(Counter::F5CutReady) << " / geç " << count(Counter::F5CutLate)
         << " | bekleyen " << count(Counter::F5Pending)
         << " | gecikmeli kabul " << count(Counter::F5Delayed)
         << " | kılavuz verilmeyen " << count(Counter::F5Withheld)
         << "\nSTALL: " << count(Counter::Stall)
         << " | XeMFG SetEnabled hatası " << count(Counter::XefgAdmissionFailed)
         << " / kurtarılan " << count(Counter::XefgAdmissionRecovered)
         << " | ANR kılavuz duraklaması " << count(Counter::AnrGuidePause) << '\n';
    text << "Deneysel: F5 eşik %" << config->F5ConfidenceEnterPercent.value_or_default()
         << "/%" << config->F5ConfidenceExitPercent.value_or_default()
         << " | F5->FFX " << (config->F5AutoFfxPercent.value_or_default() ? "%" + std::to_string(config->F5AutoFfxPercent.value_or_default()) : std::string("kapalı"))
         << " (geçiş " << count(Counter::F5AutoFfx) << ")"
         << " | NR sınırı " << config->NrPresentWaitCapMs.value_or_default() << " ms"
         << " | renk sadakati " << std::setprecision(2) << config->NrChromaFidelity.value_or_default() << std::setprecision(1)
         << " | GL bekleme " << config->GlFgInputWaitMs.value_or_default() << " ms (bekledi " << count(Counter::GlInputWait)
         << ", yetişmedi " << count(Counter::GlInputLate) << ")"
         << " | DX11-32 fence " << (config->DxgiX86SharedFence.value_or_default() ? "açık" : "kapalı") << '\n';
    lastSummary = text.str();
    // Preserve the mandated seven-line summary; supplementary engine and unknown
    // SDK metrics remain explicitly labelled in the normal log.
    LOG_INFO("Ölçüm bağlamı: üretilen kare {} | akış ms {} | XeFG pacing {} | F5 kullanım {} | MFG uygun {}",
             MetricText(lastTelemetry.generatedFrames), MetricText(lastTelemetry.flowMs), pacing,
             guides.usingF5 ? "evet" : "hayır", guides.mfgEligible ? "evet" : "hayır");
    std::istringstream lines(lastSummary);
    for (std::string line; std::getline(lines, line);) LOG_INFO("{}", line);
    try {
        const auto logPath = Logging::FilePath(config->LogFileName.value_or_default(), executable);
        const auto name = "Lemmylevni-Olcum-" + exeName + "-" + stamp.str() + ".txt";
        const auto output = logPath.parent_path() / std::filesystem::path(std::u8string(
            reinterpret_cast<const char8_t*>(name.data()), name.size()));
        std::ofstream file(output, std::ios::binary | std::ios::trunc);
        file.write(lastSummary.data(), static_cast<std::streamsize>(lastSummary.size()));
        file.close();
        if (!file) LOG_INFO("Ölçüm dosyası yazılamadı; özet günlükte.");
    } catch (const std::exception&) {
        LOG_INFO("Ölçüm dosyası yazılamadı; özet günlükte.");
    }
    config->MfgTelemetryEnabled = prevTelemetry;
    Telemetry::SetEnabled(prevTelemetry);
}
}

void Start(double nowMs)
{
    std::lock_guard lock(Detail::mutex);
    if (Active.load(std::memory_order_relaxed)) return;
    {
        std::lock_guard lock(Detail::fgGpuMutex);
        Detail::startMs = Detail::lastMs = nowMs;
        Detail::fgGpuNeuralMs = {};
    }
    Detail::gameFps = {};
    Detail::intervalsMs.clear();
    Detail::intervalsMs.reserve(20000);
    for (std::size_t i = 0; i < Detail::startTotals.size(); ++i)
        Detail::startTotals[i] = Totals[i].load(std::memory_order_relaxed);
    auto* config = Config::Instance();
    Detail::prevTelemetry = config->MfgTelemetryEnabled.value_or_default();
    config->MfgTelemetryEnabled = true;
    Telemetry::SetEnabled(true);
    Active.store(true, std::memory_order_release);
    LOG_INFO("Ölçüm başladı (60 sn)");
}

void Present(double nowMs)
{
    if (!Active.load(std::memory_order_relaxed)) return;
    std::lock_guard lock(Detail::mutex);
    if (!Active.load(std::memory_order_relaxed) || !std::isfinite(nowMs) || nowMs < Detail::lastMs) return;
    const double interval = nowMs - Detail::lastMs;
    if (interval > 0 && Detail::intervalsMs.size() < 20000)
        Detail::intervalsMs.push_back(static_cast<float>(interval));
    Detail::lastMs = nowMs;
    const double elapsed = nowMs - Detail::startMs;
    if (elapsed <= Detail::DurationMs) {
        const auto fps = Detail::ReadTelemetry(nowMs).gameFps;
        if (Detail::KnownMetric(fps)) Detail::gameFps.Add(fps.value);
    }
    if (elapsed >= Detail::DurationMs) Detail::Finish(nowMs);
}

void RecordFgGpuNeural(double sampleAtMs, double durationMs)
{
    if (!Active.load(std::memory_order_relaxed) || !Telemetry::TimingFinite(sampleAtMs) ||
        !Telemetry::TimingFinite(durationMs)) return;
    // The frame path only takes this short-lived lock. Finish releases it
    // before reading Recorder/guide status or publishing the summary.
    std::lock_guard lock(Detail::fgGpuMutex);
    if (Active.load(std::memory_order_relaxed) && sampleAtMs >= Detail::startMs &&
        sampleAtMs - Detail::startMs <= Detail::DurationMs)
        Detail::fgGpuNeuralMs.Add(durationMs);
}

std::string LastSummary()
{
    std::lock_guard lock(Detail::mutex);
    return Detail::lastSummary;
}
}
