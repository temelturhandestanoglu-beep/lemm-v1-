#pragma once
#include <cstdint>
#include "sdk/api/include/ffx_api.h"

// Our own diagnostic ABI. These fields describe only this copy provider's public
// calls. Source substitution is not an NR pass counter or proof of inference.
struct LemmyFfxCopyObservation
{
    std::uint32_t size = sizeof(LemmyFfxCopyObservation), abi = 2;
    std::uint32_t moduleId = 0, lastResult = FFX_API_RETURN_ERROR;
    std::uint64_t contextId = 0, frameCookie = 0, dispatches = 0, copiesRecorded = 0;
    std::uint32_t sourceSubstituted = 0, copyRecorded = 0;
    std::uint32_t width = 0, height = 0;
    std::uintptr_t dispatchCaller = 0; // Direct public caller, classified against the verified host image.
};
using LemmyFfxCopyBindFn = std::uint32_t (*)(ffxContext*, std::uint64_t, void*, void*, void*);
using LemmyFfxCopyObserveFn = std::uint32_t (*)(ffxContext*, LemmyFfxCopyObservation*);
// On success, the caller owns one concrete ID3D12Resource reference and keeps it
// until its recorded GPU work retires. Each successful call adds one reference;
// the output is null on failure. This separate export leaves observation ABI 2 intact.
using LemmyFfxCopyRetainSourceFn = std::uint32_t (*)(ffxContext*, std::uint64_t, std::uint64_t, void*, void**);
using LemmyFfxCopyIdentityFn = const char* (*) ();
