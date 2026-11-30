#pragma once
#include "../../legacy_motion/motion/OpticalFlow_Dx12.h"
#include "../../legacy_motion/motion/TrustMask_Dx12.h"
#include "LegacyGuideSafety.h"
#include "F5GuideCapture.h"
#include "../../diagnostics/FaultEvidenceOperations.h"
#include <wrl/client.h>
#include <memory>
#include <string>
#include <string_view>

namespace AmdPresentExperimental {
// Owned by PresentExperimental::Context. Its caller waits the Context fence
// before recording, resetting or destroying this object. RG16 guides remain Context-owned.
// The optional rejection view is only for this Context's ordered producer/consumer recording;
// neither it nor an unfenced readback may outlive the next Record/Reset.
class F5LegacyFlow {
    OpticalFlowDx12 flow_;
    TrustMaskDx12 trust_;
    Microsoft::WRL::ComPtr<ID3D12Device> device_;
    Microsoft::WRL::ComPtr<ID3D12DescriptorHeap> heap_;
    Microsoft::WRL::ComPtr<ID3D12RootSignature> root_;
    Microsoft::WRL::ComPtr<ID3D12PipelineState> copy_;
    Microsoft::WRL::ComPtr<ID3D12Resource> cutReadback_;
    Microsoft::WRL::ComPtr<ID3D12Resource> statistics_,statisticsReadback_;
    Microsoft::WRL::ComPtr<ID3D12DescriptorHeap> statisticsClear_;
    Microsoft::WRL::ComPtr<ID3D12Fence> submittedFence_;
    Microsoft::WRL::ComPtr<ID3D12CommandQueue> submittedQueue_;
    Microsoft::WRL::ComPtr<ID3D12GraphicsCommandList> recordedList_;
    std::uint64_t submittedValue_=0;
    std::uintptr_t completedCutFence_=0;
    LegacyGuideSafety::Gate safety_;
    LegacyGuideSafety::Sample recordedSample_{};
    LegacyGuideSafety::FirstInvalidCapture recordedCapture_{};
    LegacyGuideSafety::FrameStamp currentFrame_{},completedCutFrame_{};
    bool ready_=false,failed_=false,pending_=false,submitted_=false,valid_=false;
    bool safetyReady_=false,cutRecorded_=false,statisticsRecorded_=false,currentMeasurement_=false;
    bool cutUnread_=false,publishedCut_=false;
    std::uint64_t transientSuppressed_=0;
    std::string error_;
    bool InitSafety(ID3D12Device* device);
    bool PollSafety(const LegacyGuideSafety::Completion* observed=nullptr);
public:
    struct Settings { bool camera = true, edges = true, stillHud = true, background = true, transientGuard = false, exposureGuard = false; };
    struct RejectionView {
        ID3D12Resource* resource=nullptr;
        UINT width=0,height=0;
        LegacyGuideSafety::FrameStamp frame{};
        D3D12_RESOURCE_STATES state=D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE |
                                    D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;
    };
    bool Init(ID3D12Device* device);
    bool Record(ID3D12GraphicsCommandList* list, ID3D12Resource* colour, DXGI_FORMAT format,
                ID3D12Resource* depth, bool reversed, ID3D12Resource* motion,
                UINT width, UINT height, const Settings& settings,
                const LegacyGuideSafety::FrameStamp& frame = {}, ID3D12GraphicsCommandList* cutList = nullptr);
    // Call only after successfully signaling this Context's real submission fence.
    // FrameStamp::serial must equal fenceValue. No waiting or publication happens here.
    bool Submitted(ID3D12CommandQueue* queue,ID3D12GraphicsCommandList* producer,ID3D12Fence* fence,std::uint64_t fenceValue);
    // Nonblocking: only this fence's completed, live-device samples are mapped.
    LegacyGuideSafety::Decision Safety(const LegacyGuideSafety::FrameStamp& current,const LegacyGuideSafety::Completion* observed=nullptr);
    // A peek keeps the completed cut for next NR; incomplete/unsubmitted data is never mapped.
    bool ReadSceneCut(bool consume = true);
    bool ReadCurrentCut(const LegacyGuideSafety::FrameStamp& frame,bool& cut) const;
    bool CurrentSceneCut(const LegacyGuideSafety::FrameStamp& frame,const LegacyGuideSafety::Completion* observed=nullptr);
    bool LocalConfidenceAvailable() const { return trust_.NrLocalConfidenceAvailable(); }
    bool TransientGuardAvailable() const { return flow_.TransientCutGuardAvailable(); }
    std::uint64_t TransientSuppressed() const { return transientSuppressed_; }
    // Recording advances texture state bookkeeping even if its list never executes.
    // Only a proven submission can make those retained states reusable.
    bool HasUnsubmittedRecording() const { return pending_ && !submitted_; }
    void Reset();
    // Commands for this mask were recorded for frame, not necessarily completed on the GPU.
    // Consumers must match the stamp, remain on the ordered Context lists, and preserve state.
    RejectionView RejectionMask() const {
        if(!valid_ || !LegacyGuideSafety::Valid(currentFrame_))return {};
        return {trust_.Mask(),flow_.FlowWidth(),flow_.FlowHeight(),currentFrame_};
    }
    ID3D12Resource* ConfidenceTexture() const {return valid_ ? flow_.Flow() : nullptr;}
    ID3D12Resource* CutTexture() const {return cutRecorded_ ? flow_.SceneCutFlag() : nullptr;}
    bool Valid() const { return valid_; }
    bool Failed() const { return failed_; }
    const std::string& Error() const { return error_; }
};

class F5Preparation {
public:
    enum class State { Idle, Pending, Ready, Failed };
    F5Preparation();
    ~F5Preparation();
    F5Preparation(const F5Preparation&) = delete;
    F5Preparation& operator=(const F5Preparation&) = delete;
    State PollOrStart(ID3D12Device*, std::unique_ptr<F5LegacyFlow>& active, LmvEvidence::Correlation key = {});
    void Invalidate();
    void RetryFailed();
    std::string_view Error() const noexcept;
private:
    struct Ticket;
    enum class StartError { None, Allocation, Module, Thread };
    std::shared_ptr<Ticket> ticket_;
    ID3D12Device* device_ = nullptr; // Identity only. The ticket or active flow owns its device.
    StartError startError_ = StartError::None;
};
}
