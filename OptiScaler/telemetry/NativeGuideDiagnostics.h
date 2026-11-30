#pragma once
#include <dlssnr/amd/LegacyGuideSafety.h>
#include <array>
#include <cstdint>
#include <optional>
#include <string_view>

namespace Lemmylevni::Telemetry
{
// Reports existing CPU observations only. This class cannot admit guides, reset
// history, read a GPU resource or turn an unknown sample into a quality verdict.
class NativeGuideDiagnostics
{
    using Safety = AmdPresentExperimental::LegacyGuideSafety::Snapshot;
    using Frame = AmdPresentExperimental::LegacyGuideSafety::FrameStamp;
    using Reason = AmdPresentExperimental::LegacyGuideSafety::Reason;
    static constexpr auto ReasonCount = static_cast<unsigned>(Reason::Pending) + 1;

public:
    struct Report
    {
        std::uint64_t inputs=0,ready=0,unavailable=0;
        std::array<std::uint64_t,ReasonCount> reasons{};
        bool matched=false,usingF5=false;
        AmdPresentExperimental::LegacyGuideSafety::Decision safety{};
        std::uint64_t observedAgeMs=0;
        std::uint64_t Count(Reason reason) const { return reasons[static_cast<unsigned>(reason)]; }
    };

private:
    std::uintptr_t provider_=0,context_=0;
    std::string_view providerName_{};
    Frame scope_{};
    Report window_{};
    std::uint64_t lastReport_=0;
    bool reported_=false;

public:
    std::optional<Report> Observe(std::uint64_t now,std::uintptr_t provider,std::string_view providerName,
                                  const Frame& frame,DlssNr::LegacyFrame::SourceStamp attemptedSource,
                                  std::uintptr_t context,bool enabled,bool ready,const Safety& sample)
    {
        namespace LG = AmdPresentExperimental::LegacyGuideSafety;
        if(!enabled){*this={};return std::nullopt;}
        auto scope=frame;
        if(!scope.source.identity)scope.source=attemptedSource;
        if(provider!=provider_ || providerName!=providerName_){
            *this={};provider_=provider;providerName_=providerName;
        }
        if(context!=context_ || !LG::SameSource(scope,scope_)){
            context_=context;scope_=scope;window_={};
            // A changing/missing guide stamp must not bypass the report budget.
        }
        ++window_.inputs;
        if(ready)++window_.ready;else ++window_.unavailable;
        // Snapshot.frame identifies the evaluation, while Decision.sampleSerial
        // and currentFrame identify the completed evidence that evaluation saw.
        // Matching the observation must not imply that delayed evidence is current.
        const bool matched=context && context==sample.context && LG::Valid(frame) && LG::Valid(sample.frame) &&
            LG::SameSource(frame,sample.frame) && frame.serial==sample.frame.serial &&
            sample.observedTick && sample.observedTick<=now;
        window_.matched=matched;
        window_.usingF5=matched && sample.usingF5;
        window_.safety=matched ? sample.safety : LG::Decision{};
        window_.observedAgeMs=matched ? now-sample.observedTick : 0;
        const auto reason=static_cast<unsigned>(window_.safety.reason);
        ++window_.reasons[reason<ReasonCount ? reason : static_cast<unsigned>(Reason::Unknown)];
        if(ready || (reported_ && now>=lastReport_ && now-lastReport_<2000))return std::nullopt;
        auto report=window_;
        window_={};lastReport_=now;reported_=true;
        return report;
    }
};
}
