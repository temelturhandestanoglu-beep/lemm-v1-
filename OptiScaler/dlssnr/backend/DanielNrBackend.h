#pragma once
#include "Host.h"
#include "NrFrameReceipt.h"
#include "NrLiveSwitch.h"
#include <memory>

namespace DlssNr::Backend
{
// Record only on a product-owned, open DIRECT command list. The public FFX
// host records inline, so this backend has no Mochizuki producer/network split.
// A null output preserves the original input. MustDiscard takes precedence:
// a list whose vendor call may have partially recorded must never be submitted.
class DanielNrBackend final : public Host
{
    struct Impl;
    std::unique_ptr<Impl> impl;
public:
    DanielNrBackend(ID3D12Device*, ID3D12CommandQueue*, const std::filesystem::path&);
    ~DanielNrBackend() override;
    DanielNrBackend(const DanielNrBackend&) = delete;
    DanielNrBackend& operator=(const DanielNrBackend&) = delete;

    ID3D12Resource* Record(ID3D12GraphicsCommandList*, const AmdPreSr::Frame&,
                          const AmdPreSr::Settings&) override;
    ID3D12Resource* RecordOwned(ID3D12GraphicsCommandList*, const AmdPreSr::Frame&, const AmdPreSr::Settings&);
    // Carrier/context/resource readiness only. Does not dispatch, submit or
    // acknowledge a neural output; those proofs belong to the actual frame.
    Live::Preparation Prepare(const AmdPreSr::Frame&);
    Live::Preparation PrepareAsync(const AmdPreSr::Frame&, std::uint64_t epoch);
    bool RetireGeneration();
    bool Quiescent();
    bool Rebind(ID3D12CommandQueue*);
    void SetActive(bool);
    // Returned images are same-size RGBA16F in NON_PIXEL_SHADER_RESOURCE state.
    // Their owning slot is retained until Submitted's covering fence completes.
    NrFrameReceipt LastReceipt() const;
    bool MustDiscard(ID3D12CommandList*) const;
    void SubmissionDeclined(ID3D12CommandList*);
    void DiscardRecorded(ID3D12CommandList*);
    int PendingListIndex(UINT, ID3D12CommandList* const*) const override;
    void Submitting(ID3D12CommandQueue*, UINT, ID3D12CommandList* const*) override;
    void Submitted(ID3D12CommandQueue*, UINT, ID3D12CommandList* const*) override;
    void TraceBoundary(const std::string&) override;
    bool Shutdown() override;
    void OnProcessExit() override;
    void InvalidateHistory() override;
    std::string Status() const override;
    std::string RuntimeStatus() const override;
    bool GraphicsRestartNeeded(UINT) const override;
};
} // namespace DlssNr::Backend
