#pragma once
#include "native_guard.hpp"
#include <cstddef>
#include <optional>
#include "../../../external/fsr-sdk-2.4.0-recording/upscalers/include/ffx_upscale.h"

namespace lemmylevni::legacy {
struct SdkApi141 { PfnFfxQuery query=nullptr; PfnFfxDispatch dispatch=nullptr; };
// Borrowed context and its ACTUAL creation parameters, supplied by its owner.
// The owner serializes context use, holds the DLL/device/queue/resources alive,
// records barriers and waits, and drains GPU work before context destruction.
// This layer neither creates a context nor proves GPU lifetime/synchronization.
struct SdkContext141 {
    ffxContext context=nullptr;
    void* device=nullptr;
    void* queue=nullptr;
    Size maxRender{},display{};
    std::uint32_t flags=0;
    // Keep true on newly created/reset/changed contexts. Clear only after the
    // owner has successfully submitted and presented a frame on THIS context.
    bool forceReset=true;
    // Provider selected and checked when the owner created this context.
    std::uint64_t providerId=0;
};
struct SdkResources141 {
    void* commandList=nullptr;
    void* device=nullptr;
    void* queue=nullptr;
    FfxApiResource color{},depth{},motion{},output{};
};
enum class RecordStatus141 {
    Recorded,NotRequested,OwnershipBlocked,MetadataRejected,ContextMismatch,
    ResourceMismatch,ProviderUnsupported,SdkFailure,ProviderQueryFailed
};
struct RecordResult141 {
    RecordStatus141 status=RecordStatus141::MetadataRejected;
    ffxReturnCode_t sdkCode=FFX_API_RETURN_OK;
    // Returned only after SDK command recording succeeds. Commit is the
    // presenter's responsibility, after actual submission and presentation.
    std::optional<Decision> decision;
};
// Internal API, not a renderer detector or a public trust boundary. Frame.ids
// for color/depth/motion/device/queue are the corresponding DX12 pointer values.
// Caller holds the same serialization boundary as guard.observe throughout.
// Recorded means commands recorded, never GPU-completed, presented or FPS gain.
RecordResult141 RecordUpscale141(Controller&,const NativeUpscalerGuard&,const LegacyPermit&,
    const Frame&,const SdkContext141&,const SdkResources141&,const SdkApi141&,bool requested,
    SrInputContract contract=SrInputContract::EngineMetadata);
const char* RecordDiagnostic141(RecordStatus141);
}
