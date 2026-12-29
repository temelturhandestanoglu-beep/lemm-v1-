#pragma once
#include <menu/GameAdvice.h>
#include <misc/Benchmark222.h>
#include <optional>

namespace GameAdvice
{
struct Timing
{
    double mean = 0, p99 = 0;
    unsigned count = 0, gaps = 0;
    LemmyBench222::Source source {};
    LemmyBench222::Tick finished = 0;
    bool Fresh(LemmyBench222::Tick now) const
    {
        return count && finished && now >= finished && now-finished < 180000000;
    }
};
inline Timing Cost(const LemmyBench222::Report& r)
{
    using LemmyBench222::Source;
    if (!r.usable || !r.needsModel || !r.CompleteNR() || r.delayed || r.host || !r.count || !r.p99 ||
        r.elapsed <= 0 || (r.kind != Source::Xe && r.kind != Source::Open && r.kind != Source::OpenInput &&
                           r.kind != Source::Base)) return {};
    return { double(r.elapsed) / (1000.0 * r.count), r.p99 / 1000.0, r.count, r.gaps, r.kind };
}

enum class Field : unsigned { None, Pass, Power, Profile, Amount };
inline unsigned Bit(Field field) { return 1u << unsigned(field); }
struct Edit
{
    Field field = Field::None;
    float value = 0;
    bool suggested = false;
};
inline bool Allowed(const Choice& a, unsigned locks, Edit e)
{
    if (e.field < Field::Pass || e.field > Field::Amount || (locks & Bit(e.field))) return false;
    switch (e.field)
    {
    // No dormant variant, extrapolation, multi-pass or shared-strength change can be bundled into B.
    case Field::Pass: return !a.reuse && a.passes == 1 && !a.extrapolate && !a.variant &&
                             ((!a.mode && e.value == 1) || (a.Sade() && e.value == 0));
    case Field::Power: return a.Sade() && InRange(e.value,1,3) && a.power != e.value;
    case Field::Profile: return InRange(e.value,0,2) && e.value == unsigned(e.value) &&
                                a.profile != unsigned(e.value);
    case Field::Amount: return a.profile && InRange(e.value,0,1) && a.amount != e.value;
    default: return false;
    }
}
inline Edit Suggest(Stop stop, const Choice& a, unsigned locks, Timing baseline)
{
    // This proposes a comparison, never a quality ranking. A >50 ms gap is the
    // meter's existing hitch marker. Do not infer additional headroom from it.
    if (stop != Stop::None || !baseline.count || baseline.gaps) return {};
    const Edit e = a.Sade() ? Edit{Field::Power, 2.f} : Edit{Field::Pass, 1.f};
    if (e.field == Field::Pass && a.power != 2.f) return {};
    return Allowed(a, locks, e) ? e : Edit{};
}

template<class C> Choice ReadChoice(const C& c)
{
    return { c.DlssNrEnabled.value_or_default() && c.MochizukiApplyModel.value_or_default(),
             c.MochizukiInt4.value_or_default(), c.MochizukiAco.value_or_default(),
             c.MochizukiTemporal.value_or_default(), c.MochizukiRenoFastUseExtrapolation.value_or_default(),
             c.MochizukiRenoPassesMode.value_or_default(), c.MochizukiRenoPasses.value_or_default(),
             c.MochizukiRenoFastVariant.value_or_default(), c.LemmyLookProfile.value_or_default(),
             c.MochizukiRenoFastStrength.value_or_default(), c.LemmyLookStrength.value_or_default(),
             c.MochizukiRenoResolutionScale.value_or_default(), c.MochizukiRenoIntensity.value_or_default(),
             c.MochizukiRenoMVecScaleX.value_or_default(), c.MochizukiRenoMVecScaleY.value_or_default(),
             c.MochizukiBoilFilter.value_or_default(), c.MochizukiFrameReuse.value_or_default(),
             c.MochizukiGhost503.value_or_default(), c.LemmyGuardHalo.value_or_default(), c.LemmyDualHalo.value_or_default() };
}

// Single field transaction. Copy the CustomOptional itself to retain a missing
// key, an explicit default and the pre-existing session override independently.
template<class C> class Trial
{
    using Number = decltype(C::MochizukiRenoPassesMode);
    using Scalar = decltype(C::MochizukiRenoFastStrength);
    std::optional<Number> oldNumber, appliedNumber;
    std::optional<Scalar> oldScalar, appliedScalar;

    template<class T> static bool Same(T& current, T& saved)
    {
        return current.is_session_override() == saved.is_session_override() &&
               current.value_as_chosen() == saved.value_as_chosen() &&
               current.has_value() == saved.has_value() && current.value_or_default() == saved.value_or_default();
    }
    Number& Integer(C& c) const { return edit.field == Field::Pass ? c.MochizukiRenoPassesMode : c.LemmyLookProfile; }
    Scalar& Real(C& c) const { return edit.field == Field::Power ? c.MochizukiRenoFastStrength : c.LemmyLookStrength; }
  public:
    Scene scene {};
    Choice a {}, b {};
    Edit edit {};
    bool active = false, showingB = false;

    bool Start(C& c, const Scene& current, const Choice& expected, unsigned locks, Edit e, Stop reason, bool approved)
    {
        if (!approved || reason != Stop::None || active || !Allowed(expected, locks, e) || ReadChoice(c) != expected)
            return false;
        if (e.field == Field::Pass && e.value == 1 && c.MochizukiRenoSadeStrength.value_or(expected.power) != expected.power)
            return false;
        scene = current;
        edit = e;
        a = expected;
        oldNumber.reset();
        oldScalar.reset();
        if (e.field == Field::Pass || e.field == Field::Profile)
        {
            oldNumber = Integer(c);
            Integer(c).set_volatile_value(unsigned(e.value));
            appliedNumber = Integer(c);
        }
        else
        {
            oldScalar = Real(c);
            Real(c).set_volatile_value(e.value);
            appliedScalar = Real(c);
        }
        b = ReadChoice(c);
        return active = showingB = true;
    }
    bool Owns(C& c)
    {
        if (!active) return false;
        if (oldNumber) return Same(Integer(c), showingB ? *appliedNumber : *oldNumber);
        return Same(Real(c), showingB ? *appliedScalar : *oldScalar);
    }
    bool Switch(C& c, const Scene& current, Stop reason)
    {
        if (!Owns(c) || current != scene || reason != Stop::None || ReadChoice(c) != (showingB ? b : a))
            return false;
        if (oldNumber) Integer(c) = showingB ? *oldNumber : *appliedNumber;
        else Real(c) = showingB ? *oldScalar : *appliedScalar;
        showingB = !showingB;
        return true;
    }
    bool Undo(C& c)
    {
        const bool ours = Owns(c);
        if (ours && showingB)
        {
            if (oldNumber) Integer(c) = *oldNumber;
            else Real(c) = *oldScalar;
        }
        active = showingB = false;
        return ours;
    }
};
}
