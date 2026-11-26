#pragma once
#include "HostFgSwitch.h"
#include <Config.h>
#include <State.h>
namespace HostFgSwitch
{
// A busy ANR/XeFG transaction may finish after a restart-only menu choice.
// Keep that user choice independently of the transaction's temporary settings.
inline std::mutex RestartChoiceMutex;
inline std::optional<Selection> RestartChoice;
inline Selection Requested()
{
    std::lock_guard lock(RestartChoiceMutex);
    if(RestartChoice && Control.Busy())return *RestartChoice;
    auto* c=Config::Instance();auto& s=State::Instance();
    return {uint32_t(c->FGInput.value_or_default()),uint32_t(c->FGOutput.value_or_default()),
            uint32_t(c->FGNvngxReplacement.value_or_default()),s.fgNvngxCustom};
}
inline Selection Selected()
{
    auto* c=Config::Instance();auto& s=State::Instance();
    return {uint32_t(c->FGInput.value_or_default()),uint32_t(c->FGOutput.value_or_default()),
            uint32_t(c->FGNvngxReplacement.value_or_default()),s.fgNvngxCustom};
}
inline std::optional<Selection> TryRequested()
{
    std::unique_lock lock(RestartChoiceMutex,std::try_to_lock);
    if (!lock) return {};
    return Control.TryRequested(Selected(),RestartChoice);
}
inline Selection Current()
{
    auto& s=State::Instance();
    return {uint32_t(s.activeFgInput),uint32_t(s.activeFgOutput),uint32_t(s.activeFgNvngx),s.activeFgNvngxCustom};
}
inline void SetActive(const Selection& value)
{
    auto& s=State::Instance();s.activeFgInput=FGInput(value.input);s.activeFgOutput=FGOutput(value.output);
    s.activeFgNvngx=FGNvngxReplacement(value.replacement);s.activeFgNvngxCustom=value.custom;
}
inline void RestoreSettings(const Selection& value)
{
    auto* c=Config::Instance();c->FGInput=FGInput(value.input);c->FGOutput=FGOutput(value.output);
    c->FGNvngxReplacement=FGNvngxReplacement(value.replacement);State::Instance().fgNvngxCustom=value.custom;
}
// Capture a user edit before a stale or in-flight host transaction can restore
// its own temporary settings. This stages the next launch without starting FG.
inline void StageRestartSelection(bool wasDaniel=false)
{
    const auto requested=Selected();
    bool staged=false;
    {
        std::lock_guard lock(RestartChoiceMutex);
        if(!LiveProviderTransitionsEnabled() || wasDaniel || requested.replacement==uint32_t(FGNvngxReplacement::Daniel) ||
           Current().replacement==uint32_t(FGNvngxReplacement::Daniel) || RestartChoice)
        {
            RestartChoice=requested;
            staged=true;
        }
    }
    if(staged && !Control.Busy())Control.Queue(Current(),Current());
}
inline bool SaveSettings()
{
    {
        std::lock_guard lock(RestartChoiceMutex);
        if(RestartChoice && Control.Busy())RestoreSettings(*RestartChoice);
    }
    StageRestartSelection();
    return Config::Instance()->SaveIni();
}
inline bool Supported(const Selection& value)
{
    return value.replacement!=uint32_t(FGNvngxReplacement::Daniel)&&
        value.input==uint32_t(FGInput::Upscaler)&&
        (value.output==uint32_t(FGOutput::XeFG)||
         (value.output==uint32_t(FGOutput::DLSSG)&&value.replacement==uint32_t(FGNvngxReplacement::Custom)&&!value.custom.empty()));
}
inline bool CanApply()
{
    const auto current=Current();
    return LiveProviderTransitionsEnabled()&&current.replacement!=uint32_t(FGNvngxReplacement::Daniel)&&
           Control.Available()&&!State::Instance().externalFrameGeneration&&Supported(Selected())&&
           current.input==uint32_t(FGInput::Upscaler)&&
           (Supported(current)||current.output==uint32_t(FGOutput::NoFG));
}
inline bool SaveSelection()
{
    const auto requested=Selected();
    {
        std::lock_guard lock(RestartChoiceMutex);
        if(!LiveProviderTransitionsEnabled()||requested.replacement==uint32_t(FGNvngxReplacement::Daniel)||
           Current().replacement==uint32_t(FGNvngxReplacement::Daniel))RestartChoice=requested;
        else RestartChoice.reset();
    }
    if(CanApply()) {
        const auto before=Current();
        const bool queued=Control.Busy()||Control.Queue(before,Selected());
        // Keep even an unrelated Save Settings click from persisting an untried
        // provider. The request owns its target until the host commits it.
        RestoreSettings(before);
        return queued;
    }
    // A restart-only choice supersedes an unconsumed ANR/XeFG live request.
    // Active provider identity is unchanged until the next process launch.
    if(!Control.Busy())Control.Queue(Current(),Current());
    return Config::Instance()->SaveIni();
}
// Called at every host transaction completion. Preserve the existing meaning
// of its return: true only when an applied transaction saved successfully.
inline bool SaveCommittedSelection(bool applied)
{
    bool restartRequested=false;
    {
        std::lock_guard lock(RestartChoiceMutex);
        restartRequested=RestartChoice.has_value();
        if(RestartChoice)RestoreSettings(*RestartChoice);
    }
    const bool saved=(applied||restartRequested) && Config::Instance()->SaveIni();
    return applied && saved;
}
}
