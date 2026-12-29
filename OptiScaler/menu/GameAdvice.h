#pragma once
#include <dlssnr/Status222.h>
#include <bit>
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
           m.frames && m.optimized <= 4 && m.smallOptimized <= 4 && m.architecture <= 3 &&
           (f.path == Path::Before || f.path == Path::After || f.path == Path::Present) && !m.failed && !m.building && !(m.optimized && m.smallOptimized) &&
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
            v.model.when >= last.model.when && v.model.architecture == last.model.architecture &&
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
    if (v.model.optimized != 1 || v.model.architecture != 0) return Advice::KeepModel;
    if (!sadeSelected || v.model.pass != 7) return Advice::KeepChoice;
    if (strength > 2.005f) return Advice::CompareTwo;
    if (v.frame.foveated) return Advice::Foveated;
    if (v.frame.path == Path::Present) return Advice::FinalImage;
    if (!v.frame.realDepth || !v.frame.motion || (v.frame.barriers & (DisabledDepth | DirectionUnknown | TemporalOff | NoSilver)))
        return Advice::NoGuides;
    return v.frame.path == Path::After ? Advice::AfterScale : Advice::Guided;
}

// Route evidence is independent of a title or engine name. The colour of the SR
// input, the output transfer and the precision of a texture are different facts.
enum class Colour { Unknown, SDR, HDR, Linear };
inline Colour IdentifyColour(bool reported, bool pqOrHlg, bool linear, bool full709, bool initialSdr)
{
    if (!reported) return initialSdr ? Colour::SDR : Colour::Unknown;
    return pqOrHlg ? Colour::HDR : linear ? Colour::Linear : full709 ? Colour::SDR : Colour::Unknown;
}
struct Conditions
{
    unsigned origin = 0, api = 0, upscaler = 0, renderW = 0, renderH = 0, outputW = 0, outputH = 0;
    unsigned format = 0, transfer = 0, range = 0, device = 0, windowMode = 0;
    uint64_t vram = 0, adapter = 0, window = 0, driver = 0;
    Colour input = Colour::Unknown, output = Colour::Unknown;
    bool focus = false, software = false, runtime = false, jittered = false, refused = false;
    bool dynamic = false, host = false, bridge = false, direct = false, hostDefault = false;
    unsigned modelW = 0, modelH = 0;
    unsigned fgInput = 0, fgOutput = 0, fgProvider = 0;
    bool operator==(const Conditions&) const = default;
};
struct Choice
{
    bool on = false, silver = false, aco = false, temporal = false, extrapolate = false;
    unsigned mode = 0, passes = 0, variant = 0, profile = 0;
    float power = 0, amount = 0;
    float scale = 1, intensity = 1, motionX = 1, motionY = 1, boiling = 0;
    bool reuse = false, ghost = false, bright = false, dual = false;
    bool Sade() const noexcept { return mode == 1 && !extrapolate && !variant; }
    bool operator==(const Choice&) const = default;
};
enum class Motion { Unknown, Refused, Engine, Jittered, Optical, F5 };
enum class Depth { Unavailable, Synthetic, Unverified, Real };
inline Depth DepthOf(const Sample& f)
{
    if (!f.realDepth) return f.path == Path::Present ? Depth::Synthetic : Depth::Unavailable;
    return f.barriers & (DirectionUnknown | DisabledDepth) ? Depth::Unverified : Depth::Real;
}
inline Motion Guide(const Sample& f, const Conditions& c)
{
    if (c.refused) return Motion::Refused;
    if (!f.motion) return Motion::Unknown;
    if (f.path == Path::Present) return f.f5 ? Motion::F5 : Motion::Optical;
    return c.jittered ? Motion::Jittered : Motion::Engine;
}
inline bool InRange(float x, float lo, float hi) noexcept
{
    return (std::bit_cast<uint32_t>(x) & 0x7f800000u) != 0x7f800000u && x >= lo && x <= hi;
}
enum class Stop { None, Waiting, Focus, Route, Dimensions, Hardware, Network, Selection, Guides, Colour };
inline Stop Check(const View& v, const Conditions& c, const Choice& a, uint64_t now, bool stable)
{
    if (!a.on || !stable || !Usable(v, now)) return Stop::Waiting;
    if (!c.focus) return Stop::Focus;
    const auto& f = v.frame;
    const bool present = f.path == Path::Present;
    if (!c.api || !c.origin || (present && c.upscaler) || (!present && !c.upscaler)) return Stop::Route;
    if (!c.renderW || !c.renderH || !c.outputW || !c.outputH ||
        f.width != (f.path == Path::Before ? c.renderW : c.outputW) ||
        f.height != (f.path == Path::Before ? c.renderH : c.outputH)) return Stop::Dimensions;
    if (!c.device || !c.vram || c.software) return Stop::Hardware;
    // The running network reports 1 + layers. The old INI layer key is ignored by 2.1.22.
    if (!c.runtime || !a.silver || !a.aco || v.model.optimized != 1 || v.model.architecture ||
        (f.barriers & NoSilver)) return Stop::Network;
    if (!InRange(a.power, 1, 3) || !InRange(a.amount, 0, 1) || a.profile > 2 ||
        !(a.Sade() ? v.model.pass == 7 : a.mode == 0 && a.passes == 1 && v.model.pass == 1))
        return Stop::Selection;
    const auto mv = Guide(f,c);
    if (!InRange(a.motionX,-2,2) || !InRange(a.motionY,-2,2) || !a.motionX || !a.motionY ||
        !a.temporal || (f.barriers & (TemporalOff | DirectionUnknown)) || f.foveated ||
        DepthOf(f) == Depth::Unverified || (!present && DepthOf(f) != Depth::Real) ||
        (present ? mv != Motion::Optical && mv != Motion::F5 : mv != Motion::Engine)) return Stop::Guides;
    const auto known = [](Colour x) { return x == Colour::SDR || x == Colour::HDR; };
    if (!known(c.output) || !known(c.input)) return Stop::Colour;
    return Stop::None;
}

// Any new context invalidates a draft and its measurements, even if the next
// game's first three observations use the same dimensions and source IDs.
struct Scene
{
    Conditions conditions {};
    uint64_t game = 0, generation = 0, stream = 0;
    Path path {};
    Depth depth {};
    Motion motion {};
    unsigned width = 0, height = 0, architecture = 0, optimized = 0, barriers = 0;
    bool foveated = false;
    bool operator==(const Scene&) const = default;
};
inline Scene Describe(const View& v, const Conditions& c, uint64_t game)
{
    const auto& f = v.frame;
    return { c, game, v.generation, f.stream, f.path, DepthOf(f), Guide(f,c), f.width, f.height,
             v.model.architecture, v.model.optimized, f.barriers, f.foveated };
}
}
