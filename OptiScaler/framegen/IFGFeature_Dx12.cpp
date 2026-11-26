#include "pch.h"
#include "IFGFeature_Dx12.h"
#include <State.h>
#include <Config.h>

#include <hudfix/Hudfix_Dx12.h>
#include <misc/DeferredRelease.h>
#include <misc/GpuRetirement.h>
#include <misc/GpuCopyRetirement103.h>
#include <framegen/lifecycle/FrameLifecycleDx12.h>
#include <algorithm>

#include <magic_enum.hpp>
#include <limits>
#include <mutex>

bool IFGFeature_Dx12::GetResourceCopy(FG_ResourceType type, D3D12_RESOURCE_STATES bufferState, ID3D12Resource* output)
{
    if (!InitCopyCmdList())
        return false;

    auto resource = GetResource(type);

    if (!resource || (resource->copy == nullptr && resource->validity == FG_ResourceValidity::ValidNow))
    {
        LOG_WARN("No resource copy of type {} to use", magic_enum::enum_name(type));
        return false;
    }

    auto fIndex = GetIndex();

    if (!_uiCommandListResetted[fIndex])
    {
        auto result = _copyCommandAllocator[fIndex]->Reset();
        if (result != S_OK)
            return false;

        result = _copyCommandList[fIndex]->Reset(_copyCommandAllocator[fIndex], nullptr);
        if (result != S_OK)
            return false;
    }

    _copyCommandList[fIndex]->CopyResource(output, resource->GetResource());

    return true;
}

ID3D12CommandQueue* IFGFeature_Dx12::GetCommandQueue() { return _gameCommandQueue; }

bool IFGFeature_Dx12::HasResource(FG_ResourceType type, int index)
{
    if (index < 0)
        index = GetIndex();

    return _frameResources[index].contains(type);
}

bool IFGFeature_Dx12::WaitForUIAllocator(UINT index)
{
    if (index >= BUFFER_COUNT)
        return false;

    const auto fenceValue = _uiAllocatorFenceValues[index];
    if (fenceValue == 0)
        return true;
    // Execute succeeded but Signal failed: no completion value proves this slot
    // safe, even if another slot later signals a larger ordinary value.
    if (fenceValue == (std::numeric_limits<UINT64>::max)())
        return false;

    // A missing synchronization object does not prove pending GPU work completed.
    if (_uiFence == nullptr)
        return false;

    const auto completedValue = _uiFence->GetCompletedValue();
    if (completedValue == (std::numeric_limits<UINT64>::max)())
    {
        LOG_ERROR("UI allocator fence reports device removal. slot {}, fence {}", index, fenceValue);
        return false;
    }
    if (completedValue >= fenceValue)
        return true;
    // UI/composition is optional work on this Present. A busy physical slot
    // remains owned until its real fence completes; never stall the game for
    // five seconds or reset the allocator because an event happened to wake.
    return false;
}

bool IFGFeature_Dx12::SubmitPendingUI()
{
    bool ok = true;
    for (UINT i = 0; i < BUFFER_COUNT; i++)
    {
        if (_uiCommandListResetted[i])
            ok = SubmitUICommandList(i) && ok;
    }
    return ok;
}

bool IFGFeature_Dx12::SubmitUICommandList(UINT index)
{
    if (index >= BUFFER_COUNT || _uiSlotUnavailable103[index])
        return false;
    // Tickets must follow actual queue submission order, including submissions
    // from different threads. No fence waits happen while this lock is held.
    static std::mutex submissionMutex;
    std::lock_guard submissionLock(submissionMutex);
    if (_uiAllocatorFenceValues[index] == (std::numeric_limits<UINT64>::max)())
        return false;
    if (!_uiCommandListResetted[index])
        return true;

    if (_gameCommandQueue == nullptr || _uiFence == nullptr || _uiCommandList[index] == nullptr)
    {
        LOG_ERROR("Can't submit UI command list. slot {}, queue {:X}, fence {:X}", index, (size_t) _gameCommandQueue,
                  (size_t) _uiFence);
        return false;
    }

    // UINT64_MAX is reserved for an executed submission whose Signal failed.
    if (_uiFenceValue >= (std::numeric_limits<UINT64>::max)() - 1)
    {
        LOG_ERROR("UI allocator fence ticket range exhausted");
        return false;
    }

    auto closeResult = _uiCommandList[index]->Close();
    if (FAILED(closeResult))
    {
        LOG_ERROR("_uiCommandList[{}]->Close() error: {:X}", index, (UINT) closeResult);
        return false;
    }

    _uiAllocatorFenceValues[index] = ++_uiFenceValue;
    LOG_DEBUG("Executing _uiCommandList[{}]: {:X}, fence {}", index, (size_t) _uiCommandList[index],
              _uiAllocatorFenceValues[index]);
    _gameCommandQueue->ExecuteCommandLists(1, (ID3D12CommandList**) &_uiCommandList[index]);
    _uiCommandListResetted[index] = false;

    // ECL has returned through the real submission observer. End only our
    // replayable recording; the allocator remains protected by its own fence.
    _uiEmptyRecording103[index] =
        EndOwnedRecording103(_uiCommandList[index], _uiCommandAllocator[index], _uiRetiredRecordings103[index]);
    if (!_uiEmptyRecording103[index])
        _uiSlotUnavailable103[index] = true;

    auto signalResult = _gameCommandQueue->Signal(_uiFence, _uiAllocatorFenceValues[index]);
    if (FAILED(signalResult))
    {
        LOG_ERROR("UI allocator fence signal failed. slot {}, fence {}, result {:X}", index,
                  _uiAllocatorFenceValues[index], (UINT) signalResult);
        _uiAllocatorFenceValues[index] = (std::numeric_limits<UINT64>::max)();
        return false;
    }

    return true;
}

ID3D12GraphicsCommandList* IFGFeature_Dx12::GetUICommandList(int index)
{
    if (index == -1)
        index = GetIndex();
    if (index < 0 || index >= BUFFER_COUNT)
        return nullptr;
    if (_uiSlotUnavailable103[index])
        return nullptr;

    LOG_DEBUG("index: {}", index);

    if (_uiCommandAllocator[index] == nullptr || _uiCommandList[index] == nullptr)
    {
        if (_device != nullptr)
            CreateObjects(_device);
        else if (State::Instance().currentD3D12Device != nullptr)
            CreateObjects(State::Instance().currentD3D12Device);
        else
            return nullptr;

        if (_uiCommandAllocator[index] == nullptr || _uiCommandList[index] == nullptr)
            return nullptr;
    }

    for (size_t j = 0; j < 2; j++)
    {
        auto i = (index + j) % BUFFER_COUNT;

        if (i != index && _uiCommandListResetted[i])
        {
            if (!SubmitUICommandList((UINT) i))
                return nullptr;
        }
    }

    if (!_uiCommandListResetted[index])
    {
        if (!WaitForUIAllocator((UINT) index) || !OwnedRecordingRoom103(_uiRetiredRecordings103[index]))
            return nullptr;

        auto result = _uiCommandAllocator[index]->Reset();

        if (result == S_OK)
        {
            result = _uiCommandList[index]->Reset(_uiCommandAllocator[index], nullptr);

            if (result == S_OK)
            {
                _uiCommandListResetted[index] = true;
                _uiEmptyRecording103[index] = false;
            }
            else
            {
                LOG_ERROR("_uiCommandList[{}]->Reset() error: {:X}", index, (UINT) result);
                return nullptr;
            }
        }
        else
        {
            LOG_ERROR("_uiCommandAllocator[{}]->Reset() error: {:X}", index, (UINT) result);
            return nullptr;
        }
    }

    return _uiCommandList[index];
}

PresentDrawResources::~PresentDrawResources() { Release(); }

void PresentDrawResources::Keep(IUnknown* object)
{
    if (object)
    {
        objects.push_back(object);
        object->AddRef();
    }
}

void PresentDrawResources::Release(GpuRetirement::Batch* pending)
{
    for (auto*& object : objects)
    {
        if (pending)
            pending->Take(object);
        else
            object->Release();
    }
    objects.clear();
}

IFGFeature_Dx12::SCRecording::~SCRecording()
{
    if (slot == BUFFER_COUNT)
        return;

    // A partially recorded shader may already have updated its CPU-side
    // resource states. Never reuse that slot with those unexecuted barriers.
    owner._scCommandList[slot]->Close();
    owner._scSlotUnavailable[slot] = true;
}

bool IFGFeature_Dx12::RecoverSCSignal(UINT slot)
{
    auto*& queue = _scUnsignaledQueues[slot];
    if (!queue)
        return true;

    // The retry is on the exact queue that executed this command list.
    // A new marker on a different queue cannot prove completion.
    if (FAILED(queue->Signal(_scFences[slot], _scAllocatorFenceValues[slot])))
        return false;
    SAFE_RELEASE(queue);
    return true;
}

ID3D12GraphicsCommandList* IFGFeature_Dx12::SCRecording::Get(UINT* recordingSlot)
{
    if (preferred >= BUFFER_COUNT)
        return nullptr;

    if (slot == BUFFER_COUNT)
    {
        // Some providers acquire additional resource locks while recording.
        // A concurrent Present must never wait here while holding one of them.
        if (!lock.owns_lock() && !lock.try_lock())
            return nullptr;
        if (owner._scCommandAllocator[preferred] == nullptr)
        {
            auto* device = owner._device ? owner._device : State::Instance().currentD3D12Device;
            if (device)
                owner.CreateObjects(device);
        }

        for (UINT offset = 0; offset < BUFFER_COUNT; ++offset)
        {
            const UINT candidate = (preferred + offset) % BUFFER_COUNT;
            auto* allocator = owner._scCommandAllocator[candidate];
            auto* list = owner._scCommandList[candidate];
            auto* fence = owner._scFences[candidate];
            if (!allocator || !list || !fence || owner._scSlotUnavailable[candidate] ||
                !owner.RecoverSCSignal(candidate) ||
                !owner.OwnedRecordingRoom103(owner._scRetiredRecordings103[candidate]))
                continue;

            const auto ticket = owner._scAllocatorFenceValues[candidate];
            if (ticket >= UINT64_MAX - 1 ||
                GpuFence::Read(fence, ticket) != GpuFence::State::Complete)
                continue;

            owner._scDrawResources[candidate].Release();
            if (FAILED(allocator->Reset()) || FAILED(list->Reset(allocator, nullptr)))
            {
                owner._scSlotUnavailable[candidate] = true;
                LOG_ERROR("Could not reset swap-chain command slot {}", candidate);
                continue;
            }
            slot = candidate;
            owner._scEmptyRecording103[candidate] = false;
            break;
        }
    }

    if (slot == BUFFER_COUNT)
        return nullptr;
    if (recordingSlot)
        *recordingSlot = slot;
    return owner._scCommandList[slot];
}

void IFGFeature_Dx12::SCRecording::CancelEmpty()
{
    // The compositor rejected its input before recording any resource transitions.
    if (slot != BUFFER_COUNT)
    {
        owner._scSlotUnavailable[slot] = FAILED(owner._scCommandList[slot]->Close());
        owner._scDrawResources[slot].Release();
        slot = BUFFER_COUNT;
    }
}

bool IFGFeature_Dx12::SCRecording::Submit()
{
    if (slot == BUFFER_COUNT)
        return true;

    const UINT current = slot;
    slot = BUFFER_COUNT;
    auto* list = owner._scCommandList[current];
    auto* queue = owner._gameCommandQueue;
    if (FAILED(list->Close()) || !queue)
    {
        owner._scSlotUnavailable[current] = true;
        LOG_ERROR("Could not submit swap-chain command slot {}", current);
        return false;
    }

    ID3D12CommandList* commands[] { list };
    queue->ExecuteCommandLists(1, commands);
    owner._scEmptyRecording103[current] =
        owner.EndOwnedRecording103(list, owner._scCommandAllocator[current], owner._scRetiredRecordings103[current]);
    if (!owner._scEmptyRecording103[current])
        owner._scSlotUnavailable[current] = true;
    auto& ticket = owner._scAllocatorFenceValues[current];
    if (FAILED(queue->Signal(owner._scFences[current], ++ticket)))
    {
        // Hold the executing queue for a retry before recycling or retirement.
        queue->AddRef();
        owner._scUnsignaledQueues[current] = queue;
        LOG_ERROR("Failed to signal swap-chain command slot {}", current);
        return false;
    }
    lock.unlock();
    return true;
}

bool IFGFeature_Dx12::OwnedRecordingRoom103(std::vector<FrameLifecycle::Dx12::RecordingUse103>& retired)
{
    auto& uses = FrameLifecycle::Dx12::Uses();
    uses.Collect();
    std::erase_if(retired, [&](const auto& token) { return uses.NativeReleasesComplete(token); });
    return retired.size() < 16;
}

bool IFGFeature_Dx12::EndOwnedRecording103(ID3D12GraphicsCommandList* list, ID3D12CommandAllocator* allocator,
                                         std::vector<FrameLifecycle::Dx12::RecordingUse103>& retired)
{
    if (!list || !allocator || !OwnedRecordingRoom103(retired))
        return false;
    auto& uses = FrameLifecycle::Dx12::Uses();
    const auto address = reinterpret_cast<std::uintptr_t>(list);
    auto token = uses.CaptureRecording(address, uses.Generation(address));
    // Native Reset may run while this list's earlier execution is pending.
    // Resetting its allocator here would corrupt that execution, so do not.
    if (FAILED(list->Reset(allocator, nullptr)))
        return false;
    if (token)
        retired.push_back(std::move(token));
    return SUCCEEDED(list->Close());
}

bool IFGFeature_Dx12::PrepareForResize103()
{
    std::unique_lock lock(_scRecordingMutex, std::try_to_lock);
    if (!lock.owns_lock())
        return false;

    // Check every physical slot first. An unrelated later queue marker cannot
    // stand in for a failed Signal or the actual consumer of an older slot.
    for (UINT i = 0; i < BUFFER_COUNT; ++i)
    {
        const auto target = _scAllocatorFenceValues[i];
        if (_scUnsignaledQueues[i] || target == UINT64_MAX ||
            (target && GpuFence::Read(_scFences[i], target) != GpuFence::State::Complete) ||
            !WaitForUIAllocator(i))
            return false;
    }
    for (UINT i = 0; i < BUFFER_COUNT; ++i)
    {
        if (_scCommandList[i] && !_scEmptyRecording103[i])
        {
            if (!_scCommandAllocator[i] || FAILED(_scCommandAllocator[i]->Reset()) ||
                !EndOwnedRecording103(_scCommandList[i], _scCommandAllocator[i], _scRetiredRecordings103[i]))
            {
                _scSlotUnavailable[i] = true;
                return false;
            }
            _scEmptyRecording103[i] = true;
            // Discarding native commands does not repair a helper's CPU state
            // after an earlier abandoned/partial pass. Preserve that quarantine
            // until the normal owner teardown recreates the helper resources.
        }
        _scDrawResources[i].Release();
        if (_uiCommandList[i] && !_uiEmptyRecording103[i])
        {
            if (_uiCommandListResetted[i])
            {
                if (FAILED(_uiCommandList[i]->Close()))
                    return false;
                _uiCommandListResetted[i] = false;
            }
            if (!_uiCommandAllocator[i] || FAILED(_uiCommandAllocator[i]->Reset()) ||
                !EndOwnedRecording103(_uiCommandList[i], _uiCommandAllocator[i], _uiRetiredRecordings103[i]))
                return false;
            _uiEmptyRecording103[i] = true;
        }
    }
    bool released = true;
    for (UINT i = 0; i < BUFFER_COUNT; ++i)
    {
        OwnedRecordingRoom103(_scRetiredRecordings103[i]);
        OwnedRecordingRoom103(_uiRetiredRecordings103[i]);
        released = _scRetiredRecordings103[i].empty() && _uiRetiredRecordings103[i].empty() && released;
    }
    // A prior Reset already produced an empty generation. Retrying resize must
    // not create another empty retirement on every call while its worker runs.
    if (!released)
        return false;
    return true;
}

void IFGFeature_Dx12::ReleasePresentCommandLists()
{
    std::lock_guard lock(_scRecordingMutex);
    const auto uiTarget = *std::max_element(std::begin(_uiAllocatorFenceValues), std::end(_uiAllocatorFenceValues));
    auto retire = [](ID3D12Fence* fence, UINT64 target) -> GpuRetirement::Batch*
    {
        if (!target || !fence || GpuFence::Read(fence, target) != GpuFence::State::Pending)
            return nullptr;
        return new GpuRetirement::Batch(fence, target);
    };

    auto* uiBatch = retire(_uiFence, uiTarget);
    for (UINT i = 0; i < BUFFER_COUNT; ++i)
    {
        if (uiBatch)
        {
            uiBatch->Take(_uiCommandList[i]);
            uiBatch->Take(_uiCommandAllocator[i]);
        }
        SAFE_RELEASE(_uiCommandList[i]);
        SAFE_RELEASE(_uiCommandAllocator[i]);
        _uiCommandListResetted[i] = false;
        _uiEmptyRecording103[i] = false;
        _uiSlotUnavailable103[i] = false;
        _scEmptyRecording103[i] = false;
        _uiAllocatorFenceValues[i] = 0;

        // If even the same-queue retry fails, only device removal proves the
        // executed resources may be freed. Other slots retain independent fences.
        const auto target = RecoverSCSignal(i) ? _scAllocatorFenceValues[i] : UINT64_MAX;
        auto* scBatch = retire(_scFences[i], target);
        _scDrawResources[i].Release(scBatch);
        if (scBatch)
        {
            scBatch->Take(_scUnsignaledQueues[i]);
            scBatch->Take(_scCommandList[i]);
            scBatch->Take(_scCommandAllocator[i]);
            scBatch->Schedule();
        }
        SAFE_RELEASE(_scUnsignaledQueues[i]);
        SAFE_RELEASE(_scCommandList[i]);
        SAFE_RELEASE(_scCommandAllocator[i]);
        SAFE_RELEASE(_scFences[i]);
        _scSlotUnavailable[i] = false;
        _scAllocatorFenceValues[i] = 0;
    }

    if (uiBatch)
    {
        // A timed-out SetEventOnCompletion registration may still be live.
        uiBatch->TakeHandle(_uiFenceEvent);
        uiBatch->Schedule();
    }
    if (_uiFenceEvent)
    {
        CloseHandle(_uiFenceEvent);
        _uiFenceEvent = nullptr;
    }
    SAFE_RELEASE(_uiFence);
    _uiFenceValue = 0;
}

LockedDx12Resource IFGFeature_Dx12::GetResource(FG_ResourceType type, int index)
{
    if (index < 0)
        index = GetIndex();

    std::shared_lock lock(_resourceMutex[index]);

    auto& resources = _frameResources[index];

    auto it = resources.find(type);
    if (it != resources.end())
        return { &it->second, std::move(lock) };

    return { nullptr, std::move(lock) };
}

void IFGFeature_Dx12::NewFrame()
{
    if (_waitingNewFrameData)
    {
        LOG_DEBUG("Re-activating FG");
        UpdateTarget();
        Activate();
        _waitingNewFrameData = false;
    }

    auto fIndex = GetIndex();

    // Submit fence value before the slot can be reused
    if (_uiCommandListResetted[fIndex] && !SubmitUICommandList((UINT) fIndex))
        LOG_ERROR("Failed to submit pending UI command list for recycled slot {}", fIndex);

    std::unique_lock<std::shared_mutex> lock(_resourceMutex[fIndex]);

    LOG_DEBUG("_frameCount: {}, fIndex: {}", _frameCount, fIndex);

    _frameResources[fIndex].clear();
    _lastFGFramePresentId = _fgFramePresentId;
}

void IFGFeature_Dx12::ReleaseResourceCopies()
{
    for (size_t i = 0; i < BUFFER_COUNT; i++)
    {
        std::unique_lock<std::shared_mutex> lock(_resourceMutex[i]);

        bool released = false;

        // Entries are kept, callbacks without the lock index the map
        for (auto& [type, copy] : _resourceCopy[i])
        {
            if (copy == nullptr)
                continue;

            // Unknown caller-recording / vendor-consumer use cannot expire on
            // a CPU age. Tracked copies keep a bounded independent strong owner.
            GpuCopyRetirement103::Retire(copy);
            released = true;
        }

        // Frame resources can point at the released copies
        if (released)
            _frameResources[i].clear();
    }

    _mvFlip.reset();
    _depthFlip.reset();

    Hudfix_Dx12::ReleaseBuffers();
}

bool IFGFeature_Dx12::FlipResource(Dx12Resource* resource)
{
    if (!resource || !resource->resource || !_device)
        return false;
    auto type = resource->type;

    if (type != FG_ResourceType::Depth && type != FG_ResourceType::Velocity)
        return false;

    const auto fIndex = resource->frameIndex < 0 ? GetIndex() : resource->frameIndex;
    if (fIndex < 0 || fIndex >= BUFFER_COUNT)
        return false;
    ID3D12Resource* flipOutput = nullptr;
    std::unique_ptr<RF_Dx12>* flip = nullptr;

    flipOutput = _resourceCopy[fIndex][type];

    if (!CreateBufferResource(_device, resource->resource, D3D12_RESOURCE_STATE_UNORDERED_ACCESS, &flipOutput, true,
                              resource->type == FG_ResourceType::Depth))
    {
        LOG_ERROR("{}, CreateBufferResource for flip is failed!", magic_enum::enum_name(type));
        return false;
    }

    _resourceCopy[fIndex][type] = flipOutput;

    if (type == FG_ResourceType::Depth)
    {
        if (_depthFlip.get() == nullptr)
        {
            _depthFlip = std::make_unique<RF_Dx12>("DepthFlip", _device);
            return false;
        }

        flip = &_depthFlip;
    }
    else
    {
        if (_mvFlip.get() == nullptr)
        {
            _mvFlip = std::make_unique<RF_Dx12>("VelocityFlip", _device);
            return false;
        }

        flip = &_mvFlip;
    }

    if (flip->get()->IsInit())
    {
        auto cmdList = (resource->cmdList != nullptr) ? resource->cmdList : GetUICommandList(fIndex);
        if (cmdList == nullptr)
        {
            LOG_ERROR("Can't flip {}: GetUICommandList({}) failed", magic_enum::enum_name(type), fIndex);
            return false;
        }

        auto result = flip->get()->Dispatch((ID3D12GraphicsCommandList*) cmdList, resource->resource, flipOutput,
                                            resource->width, resource->height, true);

        if (result)
        {
            LOG_TRACE("Setting {} from flip, index: {}", magic_enum::enum_name(type), fIndex);
            resource->validity = FG_ResourceValidity::UntilPresent;
            resource->copy = flipOutput;
            resource->state = D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
            resource->cmdList = cmdList;
            resource->RecordCopyReceipt(cmdList, FrameLifecycle::Dx12::Uses().Generation(
                reinterpret_cast<std::uintptr_t>(cmdList)));
            GpuCopyRetirement103::ObserveRecording(flipOutput);
            return true;
        }
    }
    return false;
}

bool IFGFeature_Dx12::CreateBufferResourceWithSize(ID3D12Device* device, ID3D12Resource* source,
                                                   D3D12_RESOURCE_STATES state, ID3D12Resource** target, UINT width,
                                                   UINT height, bool UAV, bool depth)
{
    if (device == nullptr || source == nullptr || target == nullptr)
        return false;

    auto inDesc = source->GetDesc();

    if (UAV)
        inDesc.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;

    if (depth)
        inDesc.Format = DXGI_FORMAT_R32_FLOAT;

    if (*target != nullptr)
    {
        auto bufDesc = (*target)->GetDesc();

        if (bufDesc.Width == width && bufDesc.Height == height && bufDesc.Format == inDesc.Format &&
            bufDesc.Flags == inDesc.Flags && GpuCopyRetirement103::CanReuse(*target))
            return true;
    }

    D3D12_HEAP_PROPERTIES heapProperties;
    D3D12_HEAP_FLAGS heapFlags;
    HRESULT hr = source->GetHeapProperties(&heapProperties, &heapFlags);

    if (hr != S_OK)
    {
        LOG_ERROR("GetHeapProperties result: {:X}", (UINT64) hr);
        return false;
    }

    inDesc.Width = width;
    inDesc.Height = height;
    GpuCopyRetirement103::Replacement ownership(*target,device,inDesc);
    if(!ownership)return false;

    ID3D12Resource* replacement=nullptr;
    hr = device->CreateCommittedResource(&heapProperties, D3D12_HEAP_FLAG_NONE, &inDesc, state, nullptr,
                                         IID_PPV_ARGS(&replacement));

    if (hr != S_OK)
    {
        LOG_ERROR("CreateCommittedResource result: {:X}", (UINT64) hr);
        return false;
    }

    if(!ownership.Publish(*target,replacement))
    {
        // No command list has seen replacement. Preserve the previous admitted
        // copy if allocation ownership cannot be established.
        replacement->Release();return false;
    }

    LOG_DEBUG("Created new one: {}x{}", inDesc.Width, inDesc.Height);

    return true;
}

bool IFGFeature_Dx12::InitCopyCmdList()
{
    if (_copyCommandList[0] != nullptr && _copyCommandAllocator[0] != nullptr)
        return true;

    if (_device == nullptr)
        return false;

    if (_copyCommandList[0] == nullptr || _copyCommandAllocator[0] == nullptr)
        DestroyCopyCmdList();

    for (size_t i = 0; i < BUFFER_COUNT; i++)
    {
        auto result =
            _device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&_copyCommandAllocator[i]));
        if (result != S_OK)
        {
            LOG_ERROR("_copyCommandAllocator: {:X}", (unsigned long) result);
            return false;
        }

        _copyCommandAllocator[i]->SetName(L"_copyCommandAllocator");
        ReplaceWithRealObject(__FUNCTION__, _copyCommandAllocator[i]);

        result = _device->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, _copyCommandAllocator[i], NULL,
                                            IID_PPV_ARGS(&_copyCommandList[i]));
        if (result != S_OK)
        {
            LOG_ERROR("_copyCommandAllocator: {:X}", (unsigned long) result);
            return false;
        }
        _copyCommandList[i]->SetName(L"_copyCommandList");
        ReplaceWithRealObject(__FUNCTION__, _copyCommandList[i]);

        result = _copyCommandList[i]->Close();
        if (result != S_OK)
        {
            LOG_ERROR("_copyCommandList->Close: {:X}", (unsigned long) result);
            return false;
        }
    }

    return true;
}

void IFGFeature_Dx12::DestroyCopyCmdList()
{
    for (size_t i = 0; i < BUFFER_COUNT; i++)
    {
        SAFE_RELEASE(_copyCommandAllocator[i]);
        SAFE_RELEASE(_copyCommandList[i]);
    }
}

bool IFGFeature_Dx12::CreateBufferResource(ID3D12Device* device, ID3D12Resource* source,
                                           D3D12_RESOURCE_STATES initialState, ID3D12Resource** target, bool UAV,
                                           bool depth)
{
    if (device == nullptr || source == nullptr || target == nullptr)
        return false;

    auto inDesc = source->GetDesc();

    if (UAV)
        inDesc.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;

    if (depth)
        inDesc.Format = DXGI_FORMAT_R32_FLOAT;

    if (*target != nullptr)
    {
        auto bufDesc = (*target)->GetDesc();

        if (bufDesc.Width == inDesc.Width && bufDesc.Height == inDesc.Height && bufDesc.Format == inDesc.Format &&
            bufDesc.Flags == inDesc.Flags && GpuCopyRetirement103::CanReuse(*target))
            return true;
    }

    D3D12_HEAP_PROPERTIES heapProperties {};
    D3D12_HEAP_FLAGS heapFlags;
    auto hr = source->GetHeapProperties(&heapProperties, &heapFlags);

    if (hr != S_OK)
        return false;

    // A failed resize must leave the last usable copy alive for already admitted frames.
    GpuCopyRetirement103::Replacement ownership(*target,device,inDesc);
    if(!ownership)return false;
    ID3D12Resource* replacement = nullptr;
    hr = device->CreateCommittedResource(&heapProperties, D3D12_HEAP_FLAG_NONE, &inDesc, initialState, nullptr,
                                         IID_PPV_ARGS(&replacement));

    if (hr != S_OK)
    {
        LOG_ERROR("CreateCommittedResource result: {:X}", (UINT64) hr);
        return false;
    }

    if(!ownership.Publish(*target,replacement))
    {replacement->Release();return false;}
    LOG_DEBUG("Created new one: {}x{}", inDesc.Width, inDesc.Height);

    return true;
}

void IFGFeature_Dx12::ResourceBarrier(ID3D12GraphicsCommandList* cmdList, ID3D12Resource* resource,
                                      D3D12_RESOURCE_STATES beforeState, D3D12_RESOURCE_STATES afterState)
{
    if (beforeState == afterState)
        return;

    D3D12_RESOURCE_BARRIER barrier = {};
    barrier.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
    barrier.Transition.pResource = resource;
    barrier.Transition.StateBefore = beforeState;
    barrier.Transition.StateAfter = afterState;
    barrier.Transition.Subresource = D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES;
    cmdList->ResourceBarrier(1, &barrier);
}

bool IFGFeature_Dx12::CopyResource(ID3D12GraphicsCommandList* cmdList, ID3D12Resource* source, ID3D12Resource** target,
                                   D3D12_RESOURCE_STATES sourceState)
{
    if (!cmdList || !source || !target)
        return false;
    auto& uses = FrameLifecycle::Dx12::Uses();
    const auto list = reinterpret_cast<std::uintptr_t>(cmdList);
    const auto generation = uses.Generation(list);
    // A raw list without observed Reset/Release/Execute has no provable reuse
    // boundary. Decline before transitions or writes, leaving its image intact.
    if (!generation || !CreateBufferResource(_device, source, D3D12_RESOURCE_STATE_COPY_DEST, target) ||
        !uses.KeepBatch(list, generation, { source, *target }, {}, { *target }))
        return false;
    GpuCopyRetirement103::ObserveRecording(*target);

    ResourceBarrier(cmdList, source, sourceState, D3D12_RESOURCE_STATE_COPY_SOURCE);
    cmdList->CopyResource(*target, source);
    ResourceBarrier(cmdList, source, D3D12_RESOURCE_STATE_COPY_SOURCE, sourceState);
    return true;
}

bool IFGFeature_Dx12::CreateSwapchain(IDXGIFactory* factory, ID3D12CommandQueue* cmdQueue, DXGI_SWAP_CHAIN_DESC* desc,
                                      IDXGISwapChain** swapChain, bool readyToRelease)
{
    if (!CanEnterSwapchainFactory(State::Instance().currentFGSwapchain != nullptr)) return false;

    if (State::Instance().currentFGSwapchain != nullptr && _hwnd == desc->OutputWindow)
    {
        if (Config::Instance()->FGPreserveSwapChain.value_or_default())
        {
            LOG_WARN("FG swapchain already created for the same output window!");
            auto result = State::Instance().currentFGSwapchain->ResizeBuffers(
                              desc->BufferCount, desc->BufferDesc.Width, desc->BufferDesc.Height,
                              desc->BufferDesc.Format, desc->Flags) == S_OK;

            if (!result)
                return false;
            streamlineInputGeneration.Renew();
            *swapChain = State::Instance().currentFGSwapchain;
            (*swapChain)->AddRef(); // the returned interface belongs to this caller
            return true;
        }
        // Game is creating new swapchain without releasing old one,
        // we need to release it to avoid errors
        else if (readyToRelease)
        {
            LOG_INFO("Releasing old swapchain");
            if (!ReleaseSwapchain(_hwnd))
                return false;
        }
        else
        {
            LOG_WARN("FG swapchain already exists for the same output window and is not ready to release!");
            return false;
        }
    }

    const bool created = CreateSwapchainInternal(factory, cmdQueue, desc, swapChain);
    if (created)
        streamlineInputGeneration.Renew();
    return created;
}

bool IFGFeature_Dx12::CreateSwapchain1(IDXGIFactory* factory, ID3D12CommandQueue* cmdQueue, HWND hwnd,
                                       DXGI_SWAP_CHAIN_DESC1* desc, DXGI_SWAP_CHAIN_FULLSCREEN_DESC* pFullscreenDesc,
                                       IDXGISwapChain1** swapChain, bool readyToRelease)
{
    if (!CanEnterSwapchainFactory(State::Instance().currentFGSwapchain != nullptr)) return false;

    if (State::Instance().currentFGSwapchain != nullptr && _hwnd == hwnd)
    {
        if (Config::Instance()->FGPreserveSwapChain.value_or_default())
        {
            LOG_WARN("FG swapchain already created for the same output window!");
            auto result = State::Instance().currentFGSwapchain->ResizeBuffers(
                              desc->BufferCount, desc->Width, desc->Height, desc->Format, desc->Flags) == S_OK;

            if (!result)
                return false;
            streamlineInputGeneration.Renew();
            *swapChain = (IDXGISwapChain1*) State::Instance().currentFGSwapchain;
            (*swapChain)->AddRef(); // the returned interface belongs to this caller
            return true;
        }
        // Game is creating new swapchain without releasing old one,
        // we need to release it to avoid errors
        else if (readyToRelease)
        {
            LOG_INFO("Releasing old swapchain");
            if (!ReleaseSwapchain(_hwnd))
                return false;
        }
        else
        {
            LOG_WARN("FG swapchain already exists for the same output window and is not ready to release!");
            return false;
        }
    }

    const bool created = CreateSwapchain1Internal(factory, cmdQueue, hwnd, desc, pFullscreenDesc, swapChain);
    if (created)
        streamlineInputGeneration.Renew();
    return created;
}
