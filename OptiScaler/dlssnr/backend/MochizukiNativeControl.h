#pragma once
#include "MochizukiNativeApi.h"

namespace DlssNr::Backend::MochiRoute
{
// Only the coordinator worker invokes lifecycle mutations. Host invalidation
// closes admission through the host predicate; it never races this call with
// Resume. The stop epoch is the module's active epoch, not the NEXT request.
inline bool StopActiveNative(const MochizukiNativeApi& api)
{
    MochizukiNativeSnapshot snapshot{};
    snapshot.size=sizeof snapshot;snapshot.version=MOCHI_NATIVE_ABI_VERSION;
    const int result=api.GetSnapshot(&snapshot);
    if(result!=MOCHI_NATIVE_OK && result!=MOCHI_NATIVE_PENDING)return false;
    if(snapshot.state==MOCHI_NATIVE_ACTIVE)return api.StopAdmission(snapshot.epoch)==MOCHI_NATIVE_OK;
    return snapshot.state==MOCHI_NATIVE_IDLE || snapshot.state==MOCHI_NATIVE_DRAINING ||
           snapshot.state==MOCHI_NATIVE_DRAINED;
}
}
