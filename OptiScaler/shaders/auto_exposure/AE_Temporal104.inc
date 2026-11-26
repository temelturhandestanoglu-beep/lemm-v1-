// The shared checkpoint is initialized once on a private queue. Every recorded
// AE then carries its own checkpoint copies; Execute never splits/expands the
// application's native batch and never allocates replay helper lists.
namespace
{
void AeBarrier104(ID3D12GraphicsCommandList* list, ID3D12Resource* resource,
                  D3D12_RESOURCE_STATES before, D3D12_RESOURCE_STATES after)
{
    auto barrier = CD3DX12_RESOURCE_BARRIER::Transition(resource, before, after);
    list->ResourceBarrier(1, &barrier);
}
}

struct AE_Dx12::TemporalState104 : FrameLifecycle::Dx12::TemporalContext104
{
    ID3D12Resource* history = nullptr;
    ID3D12Resource* zero = nullptr;
    ID3D12CommandAllocator* allocator = nullptr;
    ID3D12GraphicsCommandList* initialization = nullptr;
    ID3D12CommandQueue* initializationQueue = nullptr;
    ID3D12Fence* completionFence = nullptr;
    ~TemporalState104()
    {
        ReleaseShaderOwned(history); ReleaseShaderOwned(zero);
        ReleaseShaderOwned(initialization); ReleaseShaderOwned(allocator);
        ReleaseShaderOwned(initializationQueue); ReleaseShaderOwned(completionFence);
    }
    bool Create(ID3D12Device* device)
    {
        if (!admitted) return false;
        const auto desc = CD3DX12_RESOURCE_DESC::Buffer(2 * sizeof(float));
        const auto heap = CD3DX12_HEAP_PROPERTIES(D3D12_HEAP_TYPE_DEFAULT);
        const auto upload = CD3DX12_HEAP_PROPERTIES(D3D12_HEAP_TYPE_UPLOAD);
        if (FAILED(CreateShaderOwned(&history, [&] { return device->CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE,
                &desc, D3D12_RESOURCE_STATE_COMMON, nullptr, IID_PPV_ARGS(&history)); })) ||
            FAILED(CreateShaderOwned(&zero, [&] { return device->CreateCommittedResource(&upload, D3D12_HEAP_FLAG_NONE,
                &desc, D3D12_RESOURCE_STATE_GENERIC_READ, nullptr, IID_PPV_ARGS(&zero)); }))) return false;
        void* mapped = nullptr; const CD3DX12_RANGE noRead(0, 0);
        if (FAILED(zero->Map(0, &noRead, &mapped)) || !mapped) return false;
        const float empty[2] = {0.0f, 0.0f}; std::memcpy(mapped, empty, sizeof(empty)); zero->Unmap(0, nullptr);
        DlssNr::Submission::SuppressProxyWrap suppress;
        D3D12_COMMAND_QUEUE_DESC queueDesc {};
        queueDesc.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
        if (FAILED(CreateShaderOwned(&initializationQueue, [&] { return device->CreateCommandQueue(&queueDesc, IID_PPV_ARGS(&initializationQueue)); })) ||
            FAILED(CreateShaderOwned(&completionFence, [&] { return device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&completionFence)); })) ||
            FAILED(CreateShaderOwned(&allocator, [&] { return device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&allocator)); })) ||
            FAILED(CreateShaderOwned(&initialization, [&] { return device->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT,
                allocator, nullptr, IID_PPV_ARGS(&initialization)); }))) return false;
        timeline = std::make_shared<FrameLifecycle::Dx12::Timeline>();
        timeline->fence = completionFence; timeline->queue = initializationQueue;
        AeBarrier104(initialization, history, D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_COPY_DEST);
        initialization->CopyBufferRegion(history, 0, zero, 0, sizeof(empty));
        AeBarrier104(initialization, history, D3D12_RESOURCE_STATE_COPY_DEST, D3D12_RESOURCE_STATE_COMMON);
        if (FAILED(initialization->Close())) return false;
        // Reserve native lifetime before submitting initialization. On a failed
        // Signal it stays exposed/unproven and cannot release pending resources.
        auto& uses = FrameLifecycle::Dx12::Uses();
        auto seed = uses.ReserveVendor({history, zero, initialization, allocator, initializationQueue, completionFence});
        if (!seed) return false;
        if (!uses.MarkVendorExposed(seed)) { uses.CancelVendorUnexposed(seed); return false; }
        ID3D12CommandList* native = initialization;
        {
            DlssNr::Submission::PhysicalSubmissionScope104 privateSeed(initializationQueue, 1, &native);
            initializationQueue->ExecuteCommandLists(1, &native);
        }
        preceding = Signal(initializationQueue); precedingQueue = initializationQueue;
        return preceding && uses.CompleteVendor(seed, preceding.Fence(), preceding.value);
    }
};

bool AE_Dx12::PrepareTemporal104(ID3D12GraphicsCommandList* list, FrameDescriptorHeap& heap, ID3D12Resource* color)
{
    auto& uses = FrameLifecycle::Dx12::Uses();
    const auto identity = reinterpret_cast<std::uintptr_t>(list);
    const auto generation = uses.Generation(identity);
    const auto token = uses.CaptureRecording(identity, generation);
    if (!token || FAILED(_device->GetDeviceRemovedReason())) return false;
    const auto type = list->GetType();
    if (type != D3D12_COMMAND_LIST_TYPE_DIRECT && type != D3D12_COMMAND_LIST_TYPE_COMPUTE) return false;
    if (!_temporal104)
    {
        auto state = std::make_shared<TemporalState104>();
        if (!state->Create(_device)) return false;
        _temporal104 = std::move(state);
    }
    if (_temporal104->recovery.load(std::memory_order_acquire)) return false;
    auto previous = FrameLifecycle::Dx12::TemporalTag104(list);
    if (previous && previous->context != _temporal104) return false;
    Microsoft::WRL::ComPtr<FrameLifecycle::Dx12::TemporalRecording104> current;
    if (!previous)
    {
        current.Attach(new FrameLifecycle::Dx12::TemporalRecording104(identity, generation, token, _temporal104));
        if (!current->Registered()) return false;
    }
    auto& slot = _slots104[_slot104]; const auto& state = *_temporal104;
    if (!KeepShaderRecording(list, heap,
            {color, slot.data, slot.exposure, state.history, state.zero, state.initialization,
             state.allocator, state.initializationQueue, state.completionFence}, {slot.data, slot.exposure})) return false;
    return previous || SUCCEEDED(list->SetPrivateDataInterface(FrameLifecycle::Dx12::TemporalRecordingGuid104, current.Get()));
}
