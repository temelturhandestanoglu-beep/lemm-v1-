#pragma once
#include <dlssnr/Status222.h>
#include <string_view>

// Menu-only. No graphics objects, settings, clock reads, files or callbacks.
namespace GameAdvice
{
using namespace DlssNr::Status222;
inline std::string_view Leaf(std::string_view name) noexcept
{
    const auto cut = name.find_last_of("/\\");
    return cut == name.npos ? name : name.substr(cut + 1);
}
inline bool SharedHost(std::string_view name) noexcept
{
    constexpr std::string_view host = "optiscalerdx9host.exe";
    name = Leaf(name);
    if (name.size() != host.size()) return false;
    for (size_t i = 0; i < host.size(); ++i)
    {
        const char c = name[i];
        if ((c >= 'A' && c <= 'Z' ? c + 32 : c) != host[i]) return false;
    }
    return true;
}
inline bool Usable(const View& v, uint64_t now) noexcept
{
    const auto& f = v.frame;
    const auto& r = f.receipt;
    const auto& m = v.model;
    return v.valid && v.modelKnown && v.generation && m.epoch == v.generation &&
           now >= v.stamp && now - v.stamp < 1000 && now >= m.when && now - m.when < 1000 &&
           m.frames && !m.failed && !m.building && !(m.optimized && m.smallOptimized) &&
           f.width && f.height && f.result && r.submitted && r.output == Output::Current &&
           r.input && r.input == r.source && !(f.barriers & (Cut | ResourceError | ModelOff | Cropped));
}
struct Series
{
    View last {};
    unsigned count = 0;
    uint64_t options = 0;
    bool Observe(const View& v, uint64_t now, uint64_t configuration) noexcept
    {
        if (!Usable(v, now)) { count = 0; return false; }
        const auto& a = last.frame;
        const auto& b = v.frame;
        const bool same = count && options == configuration && v.generation == last.generation &&
            v.stamp >= last.stamp && v.stamp - last.stamp < 1000 &&
            a.stream == b.stream && a.path == b.path && a.width == b.width && a.height == b.height &&
            a.realDepth == b.realDepth && a.motion == b.motion && a.foveated == b.foveated &&
            a.f5 == b.f5 && a.barriers == b.barriers && last.model.optimized == v.model.optimized &&
            last.model.smallOptimized == v.model.smallOptimized && last.model.pass == v.model.pass &&
            v.model.frames >= last.model.frames && b.receipt.input >= a.receipt.input;
        if (!same) count = 0;
        if (same && (v.stamp == last.stamp || b.receipt.input == a.receipt.input)) return count >= 3;
        last = v;
        options = configuration;
        if (count < 3) ++count;
        return count >= 3;
    }
};
enum class Advice { KeepModel, KeepChoice, CompareTwo, FinalImage, Foveated, NoGuides, AfterScale, Guided };
inline Advice Recommend(const View& v, bool sadeSelected, float strength) noexcept
{
    if (!v.model.optimized) return Advice::KeepModel;
    if (!sadeSelected || v.model.pass != 7) return Advice::KeepChoice;
    if (strength > 2.005f) return Advice::CompareTwo;
    if (v.frame.foveated) return Advice::Foveated;
    if (v.frame.path == Path::Present) return Advice::FinalImage;
    if (!v.frame.realDepth || !v.frame.motion || (v.frame.barriers & (DisabledDepth | DirectionUnknown | TemporalOff | NoSilver)))
        return Advice::NoGuides;
    return v.frame.path == Path::After ? Advice::AfterScale : Advice::Guided;
}
}
