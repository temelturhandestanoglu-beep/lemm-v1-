#pragma once
namespace DlssNr::LegacyModes
{
enum class Mode { NrOnly, MfgOnly, Combined };
struct Live
{
    bool upscaler=false, frontend=false, xefgRoute=false, external=false;
};
struct Plan
{
    bool allowed=false, nr=false, mfg=false, frontend=false, restart=false;
};
inline Plan PlanFor(Mode mode, Live live)
{
    if(live.upscaler || (mode!=Mode::NrOnly && mode!=Mode::MfgOnly && mode!=Mode::Combined)) return {};
    const bool nr=mode!=Mode::MfgOnly, mfg=mode!=Mode::NrOnly;
    return {true,nr,mfg,true,!live.frontend || live.external || (mfg && !live.xefgRoute)};
}
inline int Selected(bool nr, bool mfg, bool configuredXefg)
{
    if(mfg && !configuredXefg) return -1;
    return nr ? (mfg ? 2 : 0) : (mfg ? 1 : -1);
}
} // namespace DlssNr::LegacyModes
