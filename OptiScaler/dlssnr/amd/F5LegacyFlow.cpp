#include "F5LegacyFlow.h"
#include "F5GuideCopy.h"
#include "../../Config.h"
#include <d3dcompiler.h>
#include <cstring>
#include <cmath>
#include <chrono>
#include <atomic>
using Microsoft::WRL::ComPtr;
namespace AmdPresentExperimental {
namespace {
void Barrier(ID3D12GraphicsCommandList* list, ID3D12Resource* resource,
             D3D12_RESOURCE_STATES before, D3D12_RESOURCE_STATES after) {
    D3D12_RESOURCE_BARRIER b{}; b.Type=D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
    b.Transition={resource,D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES,before,after};
    list->ResourceBarrier(1,&b);
}
D3D12_UNORDERED_ACCESS_VIEW_DESC CounterView() {
    D3D12_UNORDERED_ACCESS_VIEW_DESC view{};view.Format=DXGI_FORMAT_R32_TYPELESS;
    view.ViewDimension=D3D12_UAV_DIMENSION_BUFFER;
    view.Buffer.NumElements=sizeof(LegacyGuideSafety::StatisticsBuffer)/sizeof(UINT);
    view.Buffer.Flags=D3D12_BUFFER_UAV_FLAG_RAW;return view;
}
}
bool F5LegacyFlow::InitSafety(ID3D12Device* device) {
    // Optional measurement resources. Their failure must not disable the existing NR motion copy.
    D3D12_RESOURCE_DESC desc{};desc.Dimension=D3D12_RESOURCE_DIMENSION_BUFFER;
    desc.Width=sizeof(LegacyGuideSafety::StatisticsBuffer);desc.Height=1;desc.DepthOrArraySize=desc.MipLevels=1;
    desc.SampleDesc.Count=1;desc.Layout=D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
    D3D12_HEAP_PROPERTIES heap{};heap.Type=D3D12_HEAP_TYPE_READBACK;
    if(FAILED(LmvEvidence::HResult(LmvEvidence::Site::F5CreateResource, [&] { return device->CreateCommittedResource(&heap,D3D12_HEAP_FLAG_NONE,&desc,D3D12_RESOURCE_STATE_COPY_DEST,
                                               nullptr,IID_PPV_ARGS(&statisticsReadback_)); }, LmvEvidence::Role(1))))return false;
    heap.Type=D3D12_HEAP_TYPE_DEFAULT;desc.Flags=D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
    if(FAILED(LmvEvidence::HResult(LmvEvidence::Site::F5CreateResource, [&] { return device->CreateCommittedResource(&heap,D3D12_HEAP_FLAG_NONE,&desc,D3D12_RESOURCE_STATE_UNORDERED_ACCESS,
                                               nullptr,IID_PPV_ARGS(&statistics_)); }, LmvEvidence::Role(2)))){
        statisticsReadback_.Reset();return false;
    }
    D3D12_DESCRIPTOR_HEAP_DESC hd{};hd.Type=D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;hd.NumDescriptors=1;
    if(FAILED(LmvEvidence::HResult(LmvEvidence::Site::F5CreateHeap, [&] { return device->CreateDescriptorHeap(&hd,IID_PPV_ARGS(&statisticsClear_)); }, LmvEvidence::Role(3)))){
        statistics_.Reset();statisticsReadback_.Reset();return false;
    }
    const auto view=CounterView();
    device->CreateUnorderedAccessView(statistics_.Get(),nullptr,&view,statisticsClear_->GetCPUDescriptorHandleForHeapStart());
    return true;
}
bool F5LegacyFlow::Init(ID3D12Device* device) {
    if (ready_ || failed_) return ready_;
    failed_=true; device_=device;
    error_="F5 flow pipeline initialization failed";
    if (!device || !LmvEvidence::Boolean(LmvEvidence::Site::F5FlowInit, [&] { return flow_.Init(device); })) { error_=flow_.Error(); return false; }
    if (!LmvEvidence::Boolean(LmvEvidence::Site::F5TrustInit, [&] { return trust_.Init(device); })) { error_=trust_.Error(); return false; }
    D3D12_DESCRIPTOR_HEAP_DESC hd{};
    hd.Type=D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV; hd.NumDescriptors=8;
    hd.Flags=D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
    if (FAILED(LmvEvidence::HResult(LmvEvidence::Site::F5CreateHeap, [&] { return device->CreateDescriptorHeap(&hd,IID_PPV_ARGS(&heap_)); }, LmvEvidence::Role(4)))) return false;
    D3D12_DESCRIPTOR_RANGE ranges[2]{};
    ranges[0]={D3D12_DESCRIPTOR_RANGE_TYPE_SRV,6,0,0,0};
    ranges[1]={D3D12_DESCRIPTOR_RANGE_TYPE_UAV,2,0,0,6};
    D3D12_ROOT_PARAMETER params[2]{};
    params[0].ParameterType=D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
    params[0].DescriptorTable={2,ranges};
    params[1].ParameterType=D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
    params[1].Constants={0,0,7};
    D3D12_ROOT_SIGNATURE_DESC rd{};rd.NumParameters=2;rd.pParameters=params;
    ComPtr<ID3DBlob> sig, code, messages;
    if (FAILED(LmvEvidence::HResult(LmvEvidence::Site::F5SerializeRoot, [&] { return D3D12SerializeRootSignature(&rd,D3D_ROOT_SIGNATURE_VERSION_1,&sig,&messages); })) ||
        FAILED(LmvEvidence::HResult(LmvEvidence::Site::F5CreateRoot, [&] { return device->CreateRootSignature(0,sig->GetBufferPointer(),sig->GetBufferSize(),IID_PPV_ARGS(&root_)); }))) return false;
    if (FAILED(LmvEvidence::HResult(LmvEvidence::Site::F5CompileShader, [&] { return D3DCompile(F5GuideCopyShader,std::strlen(F5GuideCopyShader),"F5 guide copy",nullptr,nullptr,
                          "main","cs_5_0",D3DCOMPILE_OPTIMIZATION_LEVEL3,0,&code,&messages); }))) {
        if (messages) error_.assign(static_cast<const char*>(messages->GetBufferPointer()),messages->GetBufferSize());
        return false;
    }
    D3D12_COMPUTE_PIPELINE_STATE_DESC pd{};
    pd.pRootSignature=root_.Get();pd.CS={code->GetBufferPointer(),code->GetBufferSize()};
    if (FAILED(LmvEvidence::HResult(LmvEvidence::Site::F5CreatePipeline, [&] { return device->CreateComputePipelineState(&pd,IID_PPV_ARGS(&copy_)); }))) return false;
    D3D12_HEAP_PROPERTIES hp{};hp.Type=D3D12_HEAP_TYPE_READBACK;
    D3D12_RESOURCE_DESC desc{};desc.Dimension=D3D12_RESOURCE_DIMENSION_BUFFER;
    desc.Width=256;desc.Height=1;desc.DepthOrArraySize=desc.MipLevels=1;
    desc.SampleDesc.Count=1;desc.Layout=D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
    if (FAILED(LmvEvidence::HResult(LmvEvidence::Site::F5CreateResource, [&] { return device->CreateCommittedResource(&hp,D3D12_HEAP_FLAG_NONE,&desc,D3D12_RESOURCE_STATE_COPY_DEST,
                                                nullptr,IID_PPV_ARGS(&cutReadback_)); }, LmvEvidence::Role(5)))) return false;
    safetyReady_=LmvEvidence::Boolean(LmvEvidence::Site::F5SafetyInit,[&]{return InitSafety(device);});
    ready_=true;failed_=false;error_.clear();return true;
}
bool F5LegacyFlow::Submitted(ID3D12CommandQueue* queue,ID3D12GraphicsCommandList* producer,ID3D12Fence* fence,std::uint64_t fenceValue) {
    if(!pending_ || !queue || !producer || recordedList_.Get()!=producer ||
       recordedSample_.frame.serial!=currentFrame_.serial)return false;
    if(submitted_)return submittedQueue_.Get()==queue && submittedFence_.Get()==fence && submittedValue_==fenceValue;
    if(!fence || !fenceValue || fenceValue==UINT64_MAX || fenceValue!=recordedSample_.frame.serial){
        safety_.Reset();return false;
    }
    submittedQueue_=queue;submittedFence_=fence;submittedValue_=fenceValue;submitted_=true;return true;
}
bool F5LegacyFlow::PollSafety(const LegacyGuideSafety::Completion* observed) {
    if(!pending_ || !submitted_ || !submittedFence_)return false;
    const auto owner=reinterpret_cast<std::uintptr_t>(submittedFence_.Get());
    if(observed && observed->fence!=owner)return false;
    // Recording/retirement can poll freely. A frame decision supplies its frozen producer observation.
    const auto completed=observed ? observed->value : submittedFence_->GetCompletedValue();
    if(completed==UINT64_MAX){
        safety_.Reset();completedCutFrame_={};completedCutFence_=0;pending_=submitted_=cutUnread_=publishedCut_=false;
        failed_=true;valid_=false;error_="F5 producer device removed";return false;
    }
    if(completed<submittedValue_)return false;
    const auto read=[](ID3D12Resource* resource,void* output,std::size_t size){
        if(!resource)return false;
        void* data=nullptr;const D3D12_RANGE range{0,size};
        if(FAILED(resource->Map(0,&range,&data)) || !data)return false;
        std::memcpy(output,data,size);const D3D12_RANGE written{0,0};resource->Unmap(0,&written);return true;
    };
    UINT cut[2]={};
    const bool cutOk=cutRecorded_ && read(cutReadback_.Get(),&cut,sizeof(cut));
    float divergence=0;std::memcpy(&divergence,&cut[1],sizeof(divergence));
    if(cutOk && TransientGuardAvailable() && cut[0]==0 && std::isfinite(divergence) &&
       divergence>flow_.Tuning().sceneCutThreshold && divergence<=1.0f)
        ++transientSuppressed_;
    LegacyGuideSafety::StatisticsBuffer statistics{};
    const bool statisticsOk=!recordedSample_.flowValid ||
        (statisticsRecorded_ && read(statisticsReadback_.Get(),&statistics,sizeof(statistics)));
    if(statisticsOk && recordedSample_.flowValid){
        recordedSample_.counters=statistics.original;recordedSample_.recovery=statistics.recovery;
        recordedCapture_.originalCounters=statistics.original;recordedCapture_.recovery=statistics.recovery;
        recordedCapture_.gpu=statistics.capture;
        recordedCapture_.fence=reinterpret_cast<std::uintptr_t>(submittedFence_.Get());
        recordedCapture_.submittedValue=submittedValue_;recordedCapture_.completedValue=completed;
        recordedCapture_.capturedTick=std::chrono::duration_cast<std::chrono::milliseconds>(
            std::chrono::steady_clock::now().time_since_epoch()).count();
        recordedCapture_.available=true;
        LegacyGuideSafety::FirstInvalid.Publish(recordedCapture_,recordedCapture_.sessionEpoch);
    }
    completedCutFrame_=cutOk?recordedSample_.frame:LegacyGuideSafety::FrameStamp{};
    completedCutFence_=cutOk?owner:0;
    publishedCut_=cutOk && cut[0]!=0;cutUnread_=cutOk;recordedSample_.sceneCut=publishedCut_;
    if(cutOk && statisticsOk){
        safety_.Publish(recordedSample_,{owner,submittedValue_,reinterpret_cast<std::uintptr_t>(submittedQueue_.Get()),
            reinterpret_cast<std::uintptr_t>(recordedList_.Get())},{owner,completed});
    }else safety_.Reset();
    // A failed optional Map is unknown evidence, not a failure of NR's valid guide texture.
    pending_=submitted_=false;submittedFence_.Reset();recordedList_.Reset();submittedValue_=0;return true;
}
LegacyGuideSafety::Decision F5LegacyFlow::Safety(const LegacyGuideSafety::FrameStamp& current,const LegacyGuideSafety::Completion* observed) {
    PollSafety(observed);
    auto result=safety_.Evaluate(current,valid_ && !failed_);
    if(!LegacyGuideSafety::SameFrame(current,currentFrame_)){
        result.eligible=result.fgUsable=false;result.resetHistory=result.continuityReset=true;result.reason=LegacyGuideSafety::Reason::SourceChanged;
    }else if(!safetyReady_ || !currentMeasurement_ ||
             (observed && (!observed->fence || (result.sampleSubmission.fence &&
                           (result.sampleSubmission.fence!=observed->fence || !observed->Reached(result.sampleSubmission.value))) ||
                           (result.reason==LegacyGuideSafety::Reason::Unknown && !observed->Reached(current.serial))))) {
        result.eligible=result.fgUsable=false;result.resetHistory=result.continuityReset=false;result.reason=LegacyGuideSafety::Reason::Pending;
    }
    return result;
}
bool F5LegacyFlow::ReadSceneCut(bool consume) {
    PollSafety();
    const bool cut=cutUnread_ && publishedCut_;
    if(consume)cutUnread_=false;
    return cut;
}
// The caller has observed completion of the exact cut copy (prefix or full producer).
// This does not consume the statistics, advance confidence, or clear the NR cut event.
bool F5LegacyFlow::ReadCurrentCut(const LegacyGuideSafety::FrameStamp& frame,bool& cut) const {
    if(!cutRecorded_ || !cutReadback_ || !LegacyGuideSafety::Valid(frame) ||
       !LegacyGuideSafety::SameFrame(frame,currentFrame_) ||
       !LegacyGuideSafety::SameFrame(frame,recordedSample_.frame))return false;
    void* data=nullptr;const D3D12_RANGE read{0,sizeof(UINT)};
    if(FAILED(cutReadback_->Map(0,&read,&data)) || !data)return false;
    UINT value=0;std::memcpy(&value,data,sizeof(value));
    const D3D12_RANGE written{0,0};cutReadback_->Unmap(0,&written);
    cut=value!=0;return true;
}
bool F5LegacyFlow::CurrentSceneCut(const LegacyGuideSafety::FrameStamp& frame,const LegacyGuideSafety::Completion* observed) {
    PollSafety(observed);
    return (!observed || (observed->fence==completedCutFence_ && observed->Reached(frame.serial))) &&
        publishedCut_ && LegacyGuideSafety::Valid(frame) &&
        LegacyGuideSafety::SameFrame(frame,completedCutFrame_);
}
void F5LegacyFlow::Reset() {
    PollSafety();
    completedCutFrame_={};completedCutFence_=0;
    flow_.Reset();trust_.Reset();safety_.Reset();recordedSample_={};recordedCapture_={};currentFrame_={};
    pending_=submitted_=valid_=cutRecorded_=statisticsRecorded_=currentMeasurement_=false;
    cutUnread_=publishedCut_=false;submittedFence_.Reset();recordedList_.Reset();submittedQueue_.Reset();submittedValue_=0;
}
bool F5LegacyFlow::Record(ID3D12GraphicsCommandList* list, ID3D12Resource* colour, DXGI_FORMAT format,
                         ID3D12Resource* depth, bool reversed, ID3D12Resource* motion,
                         UINT width, UINT height, const Settings& settings,
                         const LegacyGuideSafety::FrameStamp& frame, ID3D12GraphicsCommandList* cutList) {
    PollSafety();
    if (!ready_ || failed_) return false;
    // The Context waits its previous submission before reusing flow histories/descriptors.
    // If that proof is missing, leave the in-flight readbacks and all guide work alone.
    if(pending_)return false;
    valid_=false;currentFrame_=frame;currentMeasurement_=false;recordedList_=list;
    recordedSample_={};recordedSample_.frame=frame;
    const auto* config=Config::Instance();
    recordedSample_.thresholds=LegacyGuideSafety::ConfidenceThresholds::Bounded(
        config->F5ConfidenceEnterPercent.value_or_default(),config->F5ConfidenceExitPercent.value_or_default());
    recordedCapture_={};recordedCapture_.frame=frame;
    recordedCapture_.sessionEpoch=LegacyGuideSafety::FirstInvalid.Epoch();
    pending_=currentMeasurement_=true;submitted_=cutRecorded_=statisticsRecorded_=false;
    auto& tuning=flow_.Tuning();tuning.cameraPrior=settings.camera;
    tuning.transientCutGuard=settings.transientGuard;
    tuning.lookWeights=settings.edges;tuning.depthMatching=settings.edges;
    tuning.stillFrames=settings.stillHud?8:0;
    auto& mask=trust_.Tuning();mask.nrLocalConfidence=settings.transientGuard;mask.nrExposureGuard=settings.transientGuard&&settings.exposureGuard;mask.guideSurface=settings.edges;mask.uncoverBackground=settings.background;
    if (!flow_.Dispatch(list,colour,format,depth,DXGI_FORMAT_R32_FLOAT,reversed,OpticalFlowDx12::Encoding::Srgb,cutList)) {
        error_=flow_.Error();failed_=true;return false;
    }
    if (auto flag=flow_.SceneCutFlag()) {
        auto* copyList=cutList ? cutList : list;
        Barrier(copyList,flag,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,D3D12_RESOURCE_STATE_COPY_SOURCE);
        D3D12_TEXTURE_COPY_LOCATION src{},dst{};src.pResource=flag;src.Type=D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        dst.pResource=cutReadback_.Get();dst.Type=D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        dst.PlacedFootprint.Footprint={DXGI_FORMAT_R32_UINT,2,1,1,256};
        copyList->CopyTextureRegion(&dst,0,0,0,&src,nullptr);
        Barrier(copyList,flag,D3D12_RESOURCE_STATE_COPY_SOURCE,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
        cutRecorded_=true;
    }
    if (!flow_.FlowValid()) return false;
    TrustMaskDx12::Inputs inputs{};inputs.flow=flow_.Flow();
    inputs.flowWidth=flow_.FlowWidth();inputs.flowHeight=flow_.FlowHeight();
    inputs.lumaNow=flow_.LumaOfLastFrame();inputs.lumaBefore=flow_.LumaOfFrameBefore();
    inputs.sceneCut=flow_.SceneCutFlag();
    if (depth) {
        inputs.depths[0]=depth;inputs.depthCount=1;inputs.depthFormat=DXGI_FORMAT_R32_FLOAT;
        inputs.depthWidth=width;inputs.depthHeight=height;inputs.depthReversed=reversed;
    }
    if (!trust_.Dispatch(list,inputs) || !trust_.BuildGuides(list,inputs,width,height)) {
        error_=trust_.Error();failed_=true;return false;
    }
    const auto view=trust_.GuideInputs();
    const bool inputsVerified=view.motion && view.rawMotion==flow_.Flow() && view.width==width && view.height==height &&
        view.flowWidth==flow_.FlowWidth() && view.flowHeight==flow_.FlowHeight() &&
        (view.modeFlags&LegacyGuideSafety::InputsVerified);
    const UINT modeFlags=inputsVerified ? view.modeFlags : 0u;
    recordedCapture_.producerMotion=reinterpret_cast<std::uintptr_t>(trust_.GuideMotion());
    recordedCapture_.guideInput=reinterpret_cast<std::uintptr_t>(view.motion);
    recordedCapture_.rawMotion=reinterpret_cast<std::uintptr_t>(flow_.Flow());
    recordedCapture_.fullDepth=reinterpret_cast<std::uintptr_t>(view.fullDepth);
    recordedCapture_.proxyDepth=reinterpret_cast<std::uintptr_t>(view.proxyDepth);
    recordedCapture_.trustMask=reinterpret_cast<std::uintptr_t>(trust_.Mask());
    auto cpu=heap_->GetCPUDescriptorHandleForHeapStart();
    const auto stride=device_->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
    D3D12_SHADER_RESOURCE_VIEW_DESC srv{};srv.Format=DXGI_FORMAT_R16G16B16A16_FLOAT;
    srv.ViewDimension=D3D12_SRV_DIMENSION_TEXTURE2D;srv.Shader4ComponentMapping=D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
    srv.Texture2D.MipLevels=1;device_->CreateShaderResourceView(trust_.GuideMotion(),&srv,cpu);
    cpu.ptr+=stride;device_->CreateShaderResourceView(flow_.Flow(),&srv,cpu);
    cpu.ptr+=stride;srv.Format=DXGI_FORMAT_R8_UNORM;device_->CreateShaderResourceView(trust_.Mask(),&srv,cpu);
    cpu.ptr+=stride;srv.Format=DXGI_FORMAT_R16G16B16A16_FLOAT;
    device_->CreateShaderResourceView(view.motion,&srv,cpu);
    cpu.ptr+=stride;srv.Format=DXGI_FORMAT_R32_FLOAT;
    device_->CreateShaderResourceView((modeFlags&LegacyGuideSafety::HasDepth)?view.fullDepth:nullptr,&srv,cpu);
    cpu.ptr+=stride;
    device_->CreateShaderResourceView((modeFlags&LegacyGuideSafety::HasDepth)?view.proxyDepth:nullptr,&srv,cpu);
    cpu.ptr+=stride;
    D3D12_UNORDERED_ACCESS_VIEW_DESC uav{};uav.Format=DXGI_FORMAT_R16G16_FLOAT;uav.ViewDimension=D3D12_UAV_DIMENSION_TEXTURE2D;
    device_->CreateUnorderedAccessView(motion,nullptr,&uav,cpu);
    cpu.ptr+=stride;const auto counterView=CounterView();
    device_->CreateUnorderedAccessView(statistics_.Get(),nullptr,&counterView,cpu);
    ID3D12DescriptorHeap* heaps[]={heap_.Get()};list->SetDescriptorHeaps(1,heaps);
    list->SetComputeRootSignature(root_.Get());list->SetPipelineState(copy_.Get());
    const UINT size[]={width,height,flow_.FlowWidth(),flow_.FlowHeight(),safetyReady_ ? 1u : 0u,
        safetyReady_ && LegacyGuideSafety::FirstInvalid.NeedsCapture(recordedCapture_.sessionEpoch) ? 1u : 0u,modeFlags};
    list->SetComputeRoot32BitConstants(1,7,size,0);
    list->SetComputeRootDescriptorTable(0,heap_->GetGPUDescriptorHandleForHeapStart());
    if(safetyReady_){
        auto gpu=heap_->GetGPUDescriptorHandleForHeapStart();gpu.ptr+=7u*stride;
        const UINT clear[4]={};
        list->ClearUnorderedAccessViewUint(gpu,statisticsClear_->GetCPUDescriptorHandleForHeapStart(),
                                           statistics_.Get(),clear,0,nullptr);
        D3D12_RESOURCE_BARRIER barrier{};barrier.Type=D3D12_RESOURCE_BARRIER_TYPE_UAV;
        barrier.UAV.pResource=statistics_.Get();list->ResourceBarrier(1,&barrier);
    }
    Barrier(list,motion,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
    list->Dispatch((width+7)/8,(height+7)/8,1);
    Barrier(list,motion,D3D12_RESOURCE_STATE_UNORDERED_ACCESS,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
    if(safetyReady_){
        Barrier(list,statistics_.Get(),D3D12_RESOURCE_STATE_UNORDERED_ACCESS,D3D12_RESOURCE_STATE_COPY_SOURCE);
        list->CopyBufferRegion(statisticsReadback_.Get(),0,statistics_.Get(),0,sizeof(LegacyGuideSafety::StatisticsBuffer));
        Barrier(list,statistics_.Get(),D3D12_RESOURCE_STATE_COPY_SOURCE,D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
        statisticsRecorded_=true;
    }
    recordedSample_.flowValid=true;
    valid_=true;return true;
}

// F5 preparation ownership is independent of the Context and its command stream.
namespace {
std::atomic_bool f5InitInFlight{false};
}

struct F5Preparation::Ticket {
    LmvEvidence::Correlation key{};
    ComPtr<ID3D12Device> device;
    std::unique_ptr<F5LegacyFlow> candidate;
    std::string error{"F5 initialization threw an exception"};
    std::atomic<State> state{State::Pending};

    struct Job {
        std::shared_ptr<Ticket> ticket;
        HMODULE module = nullptr;
    };
    static DWORD WINAPI Worker(void* argument) {
        HMODULE module;
        {
            const std::unique_ptr<Job> job(static_cast<Job*>(argument));
            module = job->module;
            auto& ticket = *job->ticket;
            LmvEvidence::Context context(ticket.key);
            LmvEvidence::Scope work(LmvEvidence::Site::F5Worker,LmvEvidence::EvidenceClass::ApplicationWork,ticket.key,
                                    LmvEvidence::Object(ticket.device.Get()));
            LmvEvidence::Milestone(LmvEvidence::Site::F5Worker,LmvEvidence::EventKind::Started);
            State result = State::Failed;
            try {
                auto flow = std::make_unique<F5LegacyFlow>();
                if (LmvEvidence::Boolean(LmvEvidence::Site::F5Init,[&]{return flow->Init(ticket.device.Get());})) {
                    ticket.candidate = std::move(flow);
                    result = State::Ready;
                } else {
                    ticket.error = flow->Error();
                }
            } catch (...) {
                // The fallback message was allocated before launch. Partial objects unwind here.
            }
            work.Returned(LmvEvidence::ResultDomain::Boolean,result==State::Ready,result==State::Ready);
            LmvEvidence::Milestone(LmvEvidence::Site::F5Worker,result==State::Ready?LmvEvidence::EventKind::Prepared:
                LmvEvidence::EventKind::Failure,{},result==State::Ready?LmvEvidence::Outcome::Returned:LmvEvidence::Outcome::Failed);
            ticket.state.store(result, std::memory_order_release);
        }
        // If the owner detached, its candidate and device have now been released.
        f5InitInFlight.store(false, std::memory_order_release);
        FreeLibraryAndExitThread(module, 0);
        return 0;
    }
};

F5Preparation::F5Preparation() = default;
F5Preparation::~F5Preparation() = default;

void F5Preparation::Invalidate() {
    ticket_.reset();
    startError_ = StartError::None;
}

void F5Preparation::RetryFailed() {
    if (startError_ != StartError::None ||
        (ticket_ && ticket_->state.load(std::memory_order_acquire) == State::Failed))
        Invalidate();
}

std::string_view F5Preparation::Error() const noexcept {
    switch (startError_) {
    case StartError::Allocation: return "F5 preparation allocation failed";
    case StartError::Module: return "F5 preparation module acquisition failed";
    case StartError::Thread: return "F5 preparation thread creation failed";
    default: break;
    }
    if (ticket_ && ticket_->state.load(std::memory_order_acquire) == State::Failed)
        return ticket_->error;
    return {};
}

F5Preparation::State F5Preparation::PollOrStart(ID3D12Device* device, std::unique_ptr<F5LegacyFlow>& active, LmvEvidence::Correlation key) {
    if (device_ != device) {
        Invalidate();
        active.reset();
        device_ = device;
    }
    if (!device) return State::Idle;
    if (active) return State::Ready;
    if (startError_ != StartError::None) return State::Failed;
    if (!ticket_) {
        bool expected = false;
        if (!f5InitInFlight.compare_exchange_strong(expected, true, std::memory_order_acq_rel))
            return State::Pending;

        std::unique_ptr<Ticket::Job> job;
        try {
            ticket_ = std::make_shared<Ticket>();
            ticket_->device = device;
            ticket_->key = key;
            job = std::make_unique<Ticket::Job>();
            job->ticket = ticket_;
        } catch (...) {
            LmvEvidence::Observe(LmvEvidence::Site::F5StartError,LmvEvidence::EventKind::Failure,key,LmvEvidence::Value(0),LmvEvidence::Outcome::Failed);
            startError_ = StartError::Allocation;
        }
        if (job) {
            if (GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS,
                                   reinterpret_cast<LPCWSTR>(&Ticket::Worker), &job->module)) {
                // Transfer the argument before the new thread can dispose of it.
                auto* argument = job.release();
                if (auto thread = CreateThread(nullptr, 0, Ticket::Worker, argument, 0, nullptr)) {
                    LmvEvidence::Observe(LmvEvidence::Site::F5Worker,LmvEvidence::EventKind::Queued,key,LmvEvidence::Object(device));
                    CloseHandle(thread);
                } else {
                    const auto error=GetLastError();
                    LmvEvidence::Observe(LmvEvidence::Site::F5StartError,LmvEvidence::EventKind::Failure,key,LmvEvidence::Value(2),
                        LmvEvidence::Outcome::Failed,LmvEvidence::ResultDomain::Win32,error);
                    job.reset(argument);
                    FreeLibrary(job->module);
                    startError_ = StartError::Thread;
                }
            } else {
                const auto error=GetLastError();
                LmvEvidence::Observe(LmvEvidence::Site::F5StartError,LmvEvidence::EventKind::Failure,key,LmvEvidence::Value(1),
                    LmvEvidence::Outcome::Failed,LmvEvidence::ResultDomain::Win32,error);
                startError_ = StartError::Module;
            }
        }
        if (startError_ != StartError::None) {
            job.reset();
            ticket_.reset();
            f5InitInFlight.store(false, std::memory_order_release);
            return State::Failed;
        }
    }
    const auto result = ticket_->state.load(std::memory_order_acquire);
    if (result == State::Ready) {
        LmvEvidence::Observe(LmvEvidence::Site::F5Adopt,LmvEvidence::EventKind::Transition,ticket_->key,LmvEvidence::Object(device));
        active = std::move(ticket_->candidate);
        ticket_.reset();
    }
    return result;
}
}
