#pragma once
#include "NrSourceDetailLifetime.h"
#include "../backend/NrFrameReceipt.h"

namespace AmdPreSr::DanielOutput
{
using NrSourceDetail::FrameIdentity;
using DlssNr::Backend::NrFrameReceipt;
// These identities authorize image consumers of this public transport result.
// They never establish neural passes, model activity, or real generated frames.
inline FrameIdentity Identity(const NrFrameReceipt& receipt, std::uintptr_t owner, std::uint64_t epoch,
                              std::uint64_t previousCookie, std::uintptr_t list, std::uintptr_t queue)
{
    if (!owner || !epoch || !receipt.HasPublicOutput() || receipt.cookie <= previousCookie ||
        !receipt.Matches(receipt.cookie,receipt.contextGeneration,list,queue)) return {};
    // FrameIdentity is the image-consumer lease schema. Its modelGeneration
    // slot carries the carrier context generation here; settings are frozen
    // for that host context. Do not feed this identity into Mochizuki proof.
    return {owner,epoch,receipt.contextGeneration,1,receipt.cookie};
}
struct Continuity
{
    FrameIdentity accepted{};
    std::uint64_t at = 0;
    bool CanBlend(const FrameIdentity& next, std::uint64_t now, bool guides, bool reset) const
    {
        return accepted.Valid(accepted.context) && next.Valid(accepted.context) && guides && !reset &&
            now >= at && now-at < 250 && next.contextGeneration == accepted.contextGeneration &&
            next.modelGeneration == accepted.modelGeneration && next.settingsGeneration == accepted.settingsGeneration &&
            next.frame > accepted.frame && next.frame-accepted.frame == 1;
    }
    void Commit(const FrameIdentity& identity, std::uint64_t now, bool submitted)
    {
        *this = {};
        if (submitted && identity.Valid(identity.context)) { accepted=identity;at=now; }
    }
};
// The caller owns this native list. Until forwarding it to Execute, any
// exception can discard its backend recording. Once Execute may have seen it,
// only a covering GPU fence can release it, even if submission throws.
template<class Backend, class List> struct UnsubmittedRecording
{
    Backend* backend = nullptr;
    List* list = nullptr;
    bool escaped = false;
    ~UnsubmittedRecording() { if (backend && list && !escaped) backend->DiscardRecorded(list); }
};
}
