#pragma once
#include <cstdint>
#include <cstdio>
#include <framegen/lifecycle/FrameBundle.h>
#include <limits>

namespace DlssNr::Backend
{
enum class NrRecordStage {
    Idle, RuntimeReady, WaitPriorSubmission, AcquireCarrier, ValidateResources, ResolveQueue, PrepareContext, PrepareOutput, PrepareStaging,
    CreateConversion, PrepareGuides, PrepareColour, Bind, TransitionInputs, PrepareDispatch,
    Dispatch, Observe, RetainSource, TransitionOutputs, OptionalFilter, RestoreColour, Complete
};
enum class NrDispatchState { NotCalled, Entered, Returned };
enum class NrDeferReason { None, Unsubmitted, PoolFull, SharedFg, GenerationDrain, ListInFlight, ApiBusy, QueueOrder };
inline const char* NrDeferName(NrDeferReason reason) {
    switch(reason){
    case NrDeferReason::Unsubmitted:return "unsubmitted";
    case NrDeferReason::PoolFull:return "pool_full";
    case NrDeferReason::SharedFg:return "daniel_fg_order";
    case NrDeferReason::GenerationDrain:return "generation_drain";
    case NrDeferReason::ListInFlight:return "list_in_flight";
    case NrDeferReason::ApiBusy:return "api_busy";
    case NrDeferReason::QueueOrder:return "queue_order";
    default:return "none";
    }
}
inline const char* NrStageName(NrRecordStage stage)
{
    static constexpr const char* names[] = {
        "Idle", "RuntimeReady", "WaitPriorSubmission", "AcquireCarrier", "ValidateResources", "ResolveQueue", "PrepareContext", "PrepareOutput", "PrepareStaging",
        "CreateConversion", "PrepareGuides", "PrepareColour", "Bind", "TransitionInputs", "PrepareDispatch",
        "Dispatch", "Observe", "RetainSource", "TransitionOutputs", "OptionalFilter", "RestoreColour", "Complete"
    };
    static_assert(sizeof(names) / sizeof(names[0]) == static_cast<unsigned>(NrRecordStage::Complete) + 1);
    return names[static_cast<unsigned>(stage)];
}
// Public transport observations. None of these fields measures neural work,
// model passes, or generated/presented frames.
struct NrFrameReceipt
{
    std::uint64_t cookie = 0, contextGeneration = 0;
    std::uintptr_t listIdentity = 0, queueIdentity = 0;
    static constexpr std::uint32_t NotCalled = std::numeric_limits<std::uint32_t>::max();
    std::uint32_t apiResult = NotCalled;
    bool apiAccepted = false, sourceSubstituted = false, copyRecorded = false;
    bool queueSubmitted = false, fenceCompleted = false, mustDiscard = false;
    std::uint64_t fenceValue = 0, nrEpoch = 0;
    FrameLifecycle::ResourceReceipt output{};
    FrameLifecycle::FrameBundle input{};
    // Input views describe the resources at the owned recording boundary. The
    // caller guarantees incoming state/order. Those views do not assert a
    // game's unknown producer fence.
    void InputView(FrameLifecycle::ResourceRole role, std::uintptr_t resource,
                   std::uint32_t state) {
        if (!resource) return;
        auto& view=input.Get(role);
        view.identity=input.identity;view.resource=resource;
        view.commandList=listIdentity;view.recordingGeneration=cookie;
        view.resourceGeneration=nrEpoch;
        view.trackedState=state;view.expectedState=state;view.stateKnown=true;
    }
    bool RecordedOutput(const FrameLifecycle::FrameIdentity& frame, std::uint64_t epoch,
                        std::uintptr_t image, std::uintptr_t list, std::uintptr_t queue) const {
        return frame.Valid() && epoch && nrEpoch==epoch && input.identity==frame && output.identity==frame &&
            stage==NrRecordStage::Complete && HasPublicOutput() && image && output.resource==image &&
            listIdentity==list && output.commandList==list && queueIdentity==queue && output.producerQueue==queue &&
            output.resourceGeneration==contextGeneration && output.descriptorGeneration==cookie &&
            output.recordingGeneration==cookie;
    }
    bool SubmittedOutput(const FrameLifecycle::FrameIdentity& frame, std::uint64_t epoch,
                         std::uintptr_t image, std::uintptr_t list, std::uintptr_t queue) const {
        return RecordedOutput(frame,epoch,image,list,queue) && queueSubmitted &&
            fenceValue==output.completionValue &&
            FrameLifecycle::Validate(frame,output,{queue,0,contextGeneration,cookie,false})==FrameLifecycle::Rejection::None;
    }

    NrRecordStage stage = NrRecordStage::Idle;
    NrDispatchState dispatchState = NrDispatchState::NotCalled;
    NrDeferReason deferReason = NrDeferReason::None;
    unsigned liveJobs=0;
    std::uintptr_t colourIdentity = 0;
    std::uint64_t allocationWidth = 0;
    std::uint32_t allocationHeight = 0, format = 0, flags = 0, colourState = 0;
    std::uint32_t renderWidth = 0, renderHeight = 0, sampleCount = 0;
    bool failed = false;
    char error[192] {}, exceptionType[64] {};

    void ReturnedDispatch(std::uint32_t result) noexcept
    {
        apiResult = result;
        dispatchState = NrDispatchState::Returned;
        apiAccepted = result == 0; // FFX_API_RETURN_OK on the public carrier ABI.
    }

    bool ApiResultValid() const { return dispatchState == NrDispatchState::Returned; }
    void SetError(const char* detail, const char* type = "") noexcept
    {
        failed = true;
        // Keep vendor messages on a single line, including malformed or very long messages.
        auto copy = [](auto& target, const char* value) {
            std::size_t i = 0;
            for (; value && i + 1 < sizeof(target) && value[i]; ++i) {
                const auto c = static_cast<unsigned char>(value[i]);
                target[i] = c < 32 || c == 127 ? ' ' : value[i];
            }
            target[i] = 0;
        };
        copy(error, detail);
        copy(exceptionType, type);
    }
    void SetCode(const char* operation, const char* domain, std::uint32_t code) noexcept
    {
        failed = true;
        std::snprintf(error, sizeof(error), "%s %s=0x%08X", operation, domain, static_cast<unsigned>(code));
    }
    struct Diagnostic { char text[896] {}; };
    Diagnostic DiagnosticText() const noexcept
    {
        char api[24] = {};
        if (ApiResultValid()) std::snprintf(api, sizeof(api), " API=0x%08X", static_cast<unsigned>(apiResult));
        const char* call = dispatchState == NrDispatchState::NotCalled ? "çağrılmadı" :
                           dispatchState == NrDispatchState::Entered ? "girildi" : "döndü";
        Diagnostic diagnostic;
        std::snprintf(diagnostic.text, sizeof(diagnostic.text),
            "aşama=%s dispatch=%s%s kabul=%u kayıt=%llu bağlam=%llu liste=%p kuyruk=%p renk=%p "
            "doku=%llux%u format=%u flags=0x%X örnek=%u girişDurumu=0x%X render=%ux%u bekleme=%s canlıİş=%u tür=%s ayrıntı=%s",
            NrStageName(stage), call, api, static_cast<unsigned>(apiAccepted),
            static_cast<unsigned long long>(cookie), static_cast<unsigned long long>(contextGeneration),
            reinterpret_cast<void*>(listIdentity), reinterpret_cast<void*>(queueIdentity),
            reinterpret_cast<void*>(colourIdentity), static_cast<unsigned long long>(allocationWidth),
            allocationHeight, format, flags, sampleCount, colourState, renderWidth, renderHeight,
            NrDeferName(deferReason),liveJobs,
            exceptionType[0] ? exceptionType : "-", error[0] ? error : "-");
        return diagnostic;
    }

    bool HasPublicOutput() const
    {
        return cookie && contextGeneration && listIdentity && queueIdentity && ApiResultValid() && apiResult == 0 && apiAccepted &&
               sourceSubstituted && copyRecorded && !failed && !mustDiscard;
    }
    bool Matches(std::uint64_t frame, std::uint64_t context, std::uintptr_t list, std::uintptr_t queue) const
    {
        return cookie && cookie == frame && contextGeneration == context && listIdentity == list && queueIdentity == queue;
    }
    bool CoveredBy(std::uint64_t completed) const
    {
        return queueSubmitted && fenceValue && completed != std::numeric_limits<std::uint64_t>::max() &&
               completed >= fenceValue;
    }
};
} // namespace DlssNr::Backend
