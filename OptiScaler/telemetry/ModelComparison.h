#pragma once
#include "MfgTelemetry.h"
#include <charconv>
#include <limits>
#include <string>
#include <string_view>

namespace Lemmylevni::Telemetry
{
enum class CaptureState { Empty, Recording, Complete, ContextChanged, Disabled, TimedOut };
struct CaptureStatistics { bool known = false; double mean = 0, median = 0, p95 = 0, maximum = 0; };

// One labelled run. Identity is attached to the completed GPU interval by the
// producer, never inferred from the label or requested settings. Only newly observed, completed GPU timestamps
// enter the run. No CPU durations or interpolated measurements are admitted.
class ModelCapture
{
    static constexpr std::size_t Target = 120, Minimum = 30;
    std::array<double, Target> samples {};
    std::size_t count = 0;
    std::uintptr_t context = 0;
    std::uint64_t sourceEpoch = 0;
    double started = -1, seen = -1;
    CaptureState state = CaptureState::Empty;
    std::string label;
    ModelIdentity model;
  public:
    bool Start(std::string_view userLabel, const Snapshot& snapshot, double now)
    {
        if (!snapshot.enabled || !snapshot.context || !snapshot.neuralMs.known ||
            !TimingFinite(now) || now < 0) return false;
        *this = {};
        std::size_t length = std::min<std::size_t>(95, userLabel.size());
        while (length < userLabel.size() && length && (static_cast<unsigned char>(userLabel[length]) & 0xc0) == 0x80)
            --length;
        label.assign(userLabel.substr(0, length));
        context = snapshot.context;
        sourceEpoch = snapshot.sourceEpoch;
        model = snapshot.model;
        started = seen = now;
        state = CaptureState::Recording;
        return true;
    }
    void Observe(const Snapshot& snapshot, double now)
    {
        if (state != CaptureState::Recording) return;
        if (!snapshot.enabled) { state = CaptureState::Disabled; count = 0; return; }
        if (snapshot.context != context || snapshot.sourceEpoch != sourceEpoch ||
            (snapshot.neuralMs.known && !(snapshot.model == model))) {
            state = CaptureState::ContextChanged; count = 0; return;
        }
        if (!TimingFinite(now) || now < started) return;
        if (now - started > 30000) { state = CaptureState::TimedOut; return; }
        if (!snapshot.neuralMs.known || !TimingFinite(snapshot.neuralMs.value) || snapshot.neuralMs.value <= 0 ||
            snapshot.neuralMs.value > 10000 || !TimingFinite(snapshot.neuralSampleAt) ||
            snapshot.neuralSampleAt <= seen || snapshot.neuralSampleAt > now || now - snapshot.neuralSampleAt > 2000)
            return;
        seen = snapshot.neuralSampleAt;
        samples[count++] = snapshot.neuralMs.value;
        if (count == Target) state = CaptureState::Complete;
    }
    void Stop()
    {
        if (state == CaptureState::Recording) state = count >= Minimum ? CaptureState::Complete : CaptureState::TimedOut;
    }
    CaptureState State() const { return state; }
    std::size_t Count() const { return count; }
    const std::string& Label() const { return label; }
    const ModelIdentity& Identity() const { return model; }
    CaptureStatistics Statistics() const
    {
        CaptureStatistics result;
        if ((state != CaptureState::Complete && state != CaptureState::TimedOut) || count < Minimum) return result;
        auto sorted = samples;
        std::sort(sorted.begin(), sorted.begin() + count);
        double sum = 0;
        for (std::size_t i = 0; i < count; ++i) sum += sorted[i];
        result.known = true; result.mean = sum / count;
        result.median = count % 2 ? sorted[count / 2] : (sorted[count / 2 - 1] + sorted[count / 2]) / 2;
        result.p95 = sorted[(count * 95 + 99) / 100 - 1];
        result.maximum = sorted[count - 1];
        return result;
    }
    static std::string Quote(std::string_view text)
    {
        std::string out = "\"";
        for (const unsigned char c : text)
        {
            if (c == '"' || c == '\\') { out += '\\'; out += char(c); }
            else if (c < 32) { const char hex[] = "0123456789abcdef"; out += "\\u00"; out += hex[c >> 4]; out += hex[c & 15]; }
            else out += char(c);
        }
        return out + '"';
    }
    static std::string JsonNumber(double value)
    {
        // std::to_string uses the process C locale and can emit a decimal comma.
        // to_chars is locale-independent and preserves the observed double.
        std::array<char, 64> buffer {};
        const auto result = std::to_chars(buffer.data(), buffer.data() + buffer.size(), value,
                                         std::chars_format::general, std::numeric_limits<double>::max_digits10);
        if (result.ec != std::errc()) return "null";
        return std::string(buffer.data(), result.ptr);
    }
    std::string Json() const
    {
        const auto s = Statistics();
        std::string out = "{\"schema\":\"Lemmylevni.NrGpuCapture.2\",\"user_label\":" + Quote(label) +
            ",\"source_epoch\":" + std::to_string(sourceEpoch) +
            ",\"model_identity_verified\":" + (model.Verified() ? std::string("true") : std::string("false")) +
            ",\"model_kind\":" + std::to_string(model.kind) +
            ",\"model_generation\":" + std::to_string(model.generation) +
            ",\"settings_generation\":" + std::to_string(model.settingsGeneration) +
            ",\"fast_settings_key\":" + (model.fastSettingsKey ? Quote(std::to_string(model.fastSettingsKey)) : "null") +
            ",\"requested_passes\":" + (model.fastRequestedPasses ? std::to_string(model.fastRequestedPasses) : "null") +
            ",\"submitted_real_passes\":" + (model.realPasses ? std::to_string(model.realPasses) : "null") +
            ",\"model_sha256\":" + (model.Verified() ? Quote(model.baseSha.data()) : "null") +
            ",\"model_bytes\":" + std::to_string(model.baseBytes) +
            ",\"auxiliary_sha256\":" + (model.Verified() && model.kind==MOCHIZUKI_NR_MODEL_INT4 ? Quote(model.auxiliarySha.data()) : "null") +
            ",\"frame_width\":" + std::to_string(model.frameWidth) + ",\"frame_height\":" + std::to_string(model.frameHeight) +
            ",\"model_width\":" + std::to_string(model.modelWidth) + ",\"model_height\":" + std::to_string(model.modelHeight) +
            ",\"built_max_passes\":" + std::to_string(model.maxPasses) +
            ",\"metric\":\"completed_d3d12_nr_queue_interval_ms\","
            "\"scope\":\"giriş hazırlığı, odaklı küçültme, sinir ağı çalışma zamanını bekleme, geri açma\","
            "\"selection\":\"menü açıkken gözlenen farklı tamamlanmış örnekler\",\"sample_count\":" +
            std::to_string(count) + ",\"statistics_valid\":" + (s.known ? "true" : "false");
        if (s.known) out += ",\"mean_ms\":" + JsonNumber(s.mean) + ",\"median_ms\":" + JsonNumber(s.median) +
            ",\"p95_ms\":" + JsonNumber(s.p95) + ",\"maximum_ms\":" + JsonNumber(s.maximum);
        out += ",\"samples_ms\":[";
        for (std::size_t i = 0; i < count; ++i) { if (i) out += ','; out += JsonNumber(samples[i]); }
        return out + "]}";
    }
};
} // namespace Lemmylevni::Telemetry
