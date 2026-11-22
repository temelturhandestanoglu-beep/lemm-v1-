// R5: native Windows WARP explicit recording lease and last-use GPU fence witness.
// Test-only bounded protocol, NOT production/Daniel integration and NOT untracked-game coverage.
// A is deliberately blocked by its own GPU wait while independent queue B finishes.
// This exercises real D3D12 queue/fence ordering and safely retains resources until A completes.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3d12.h>
#include <dxgi1_4.h>
#include <wrl/client.h>
#include <array>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <mutex>
#include <unordered_set>
#include <utility>
#include <stdexcept>
#include <string>

using Microsoft::WRL::ComPtr;
static void Require(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}
static void Hr(HRESULT hr, const char* where) {
    if (FAILED(hr)) throw std::runtime_error(where + std::string(": HRESULT ") + std::to_string(static_cast<unsigned>(hr)));
}
static bool WaitForValue(ID3D12Fence* fence, UINT64 target, DWORD timeoutMs) {
    if (fence->GetCompletedValue() >= target) return true;
    HANDLE event = CreateEventW(nullptr, FALSE, FALSE, nullptr);
    if (!event) return false;
    const HRESULT hr = fence->SetEventOnCompletion(target, event);
    const DWORD code = SUCCEEDED(hr) ? WaitForSingleObject(event, timeoutMs) : WAIT_FAILED;
    CloseHandle(event);
    return code == WAIT_OBJECT_0 && fence->GetCompletedValue() >= target;
}
static ComPtr<ID3D12Resource> Buffer(ID3D12Device* device, D3D12_HEAP_TYPE heap,
                                     D3D12_RESOURCE_STATES state, UINT64 length) {
    D3D12_HEAP_PROPERTIES hp {};
    hp.Type = heap;
    D3D12_RESOURCE_DESC desc {};
    desc.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
    desc.Width = length;
    desc.Height = 1;
    desc.DepthOrArraySize = 1;
    desc.MipLevels = 1;
    desc.Format = DXGI_FORMAT_UNKNOWN;
    desc.SampleDesc.Count = 1;
    desc.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
    ComPtr<ID3D12Resource> buffer;
    Hr(device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &desc, state,
                                        nullptr, IID_PPV_ARGS(&buffer)), "CreateCommittedResource");
    return buffer;
}

class LeaseGate {
    std::mutex lock_;
    ComPtr<ID3D12Resource> old_;
    ComPtr<ID3D12CommandQueue> owner_;
    ComPtr<ID3D12Device> device_;
    ComPtr<ID3D12Fence> completed_;
    std::unordered_set<UINT64> recordings_;
    UINT64 nextLease_ = 0, lastUse_ = 0;
    bool retiring_ = false, quarantined_ = false;
public:
    LeaseGate(ID3D12Device* d, ID3D12CommandQueue* q, ComPtr<ID3D12Resource> old)
        : old_(std::move(old)), owner_(q), device_(d) {
        Hr(d->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&completed_)), "CreateFence(leases)");
    }
    UINT64 Acquire() {
        std::lock_guard<std::mutex> guard(lock_);
        if (retiring_ || quarantined_ || old_.Get() == nullptr) return 0;
        UINT64 lease = ++nextLease_;
        recordings_.insert(lease);
        return lease;
    }
    ID3D12Resource* Resource(UINT64 lease) {
        std::lock_guard<std::mutex> guard(lock_);
        Require(recordings_.count(lease) == 1 && old_.Get() != nullptr, "invalid lease");
        return old_.Get();
    }
    void Retire() {
        std::lock_guard<std::mutex> guard(lock_);
        retiring_ = true;
    }
    // All tracked submissions must enter here. Atomically order Execute followed by the last-use Signal.
    // D3D12 ExecuteCommandLists has no HRESULT: on failed Signal, quarantine (never release).
    bool Submit(UINT64 lease, ID3D12CommandQueue* q, ID3D12CommandList* const* lists, UINT count) {
        std::lock_guard<std::mutex> guard(lock_);
        if (recordings_.count(lease) != 1 || q != owner_.Get() ||
            quarantined_ || !lists || count == 0) return false;
        UINT64 next = lastUse_ + 1;
        q->ExecuteCommandLists(count, lists);
        if (FAILED(q->Signal(completed_.Get(), next))) {
            quarantined_ = true;
            return false;
        }
        lastUse_ = next;
        recordings_.erase(lease);
        return true;
    }
    bool TryRelease() {
        std::lock_guard<std::mutex> guard(lock_);
        if (!retiring_ || quarantined_ || !recordings_.empty() ||
            device_->GetDeviceRemovedReason() != S_OK ||
            completed_->GetCompletedValue() < lastUse_) return false;
        old_.Reset();
        return true;
    }
    bool Held() {
        std::lock_guard<std::mutex> guard(lock_);
        return old_.Get() != nullptr;
    }
    UINT64 LastUse() {
        std::lock_guard<std::mutex> guard(lock_);
        return lastUse_;
    }
    ID3D12Fence* Fence() const { return completed_.Get(); }
};

int main() {
    ComPtr<ID3D12Fence> gate;
    try {
        ComPtr<IDXGIFactory4> factory;
        Hr(CreateDXGIFactory2(0, IID_PPV_ARGS(&factory)), "CreateDXGIFactory2");
        ComPtr<IDXGIAdapter> warp;
        Hr(factory->EnumWarpAdapter(IID_PPV_ARGS(&warp)), "EnumWarpAdapter");
        ComPtr<ID3D12Device> device;
        Hr(D3D12CreateDevice(warp.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&device)),
           "D3D12CreateDevice(WARP)");
        D3D12_COMMAND_QUEUE_DESC qd {};
        qd.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
        ComPtr<ID3D12CommandQueue> a, b;
        Hr(device->CreateCommandQueue(&qd, IID_PPV_ARGS(&a)), "CreateQueue(A)");
        Hr(device->CreateCommandQueue(&qd, IID_PPV_ARGS(&b)), "CreateQueue(B)");
        Hr(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&gate)), "CreateFence(gate)");
        ComPtr<ID3D12Fence> completedA, completedB;
        Hr(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&completedA)), "CreateFence(A)");
        Hr(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&completedB)), "CreateFence(B)");

        constexpr size_t n = 256;
        std::array<std::uint8_t, n> expected {};
        for (size_t i = 0; i < n; ++i) expected[i] = static_cast<std::uint8_t>((i * 17 + 31) & 255);
        auto upload = Buffer(device.Get(), D3D12_HEAP_TYPE_UPLOAD, D3D12_RESOURCE_STATE_GENERIC_READ, n);
        auto oldResource = Buffer(device.Get(), D3D12_HEAP_TYPE_DEFAULT, D3D12_RESOURCE_STATE_COPY_DEST, n);
        auto readback = Buffer(device.Get(), D3D12_HEAP_TYPE_READBACK, D3D12_RESOURCE_STATE_COPY_DEST, n);
        LeaseGate tracker(device.Get(), a.Get(), std::move(oldResource));
        Require(oldResource.Get() == nullptr, "resource still held outside lease gate");
        const UINT64 recordingLease = tracker.Acquire();
        Require(recordingLease != 0, "acquire recording lease");

        void* ptr = nullptr;
        Hr(upload->Map(0, nullptr, &ptr), "Map(upload)");
        std::memcpy(ptr, expected.data(), n);
        upload->Unmap(0, nullptr);

        ComPtr<ID3D12CommandAllocator> allocator;
        ComPtr<ID3D12GraphicsCommandList> list;
        Hr(device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&allocator)),
           "CreateCommandAllocator");
        Hr(device->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, allocator.Get(),
                                     nullptr, IID_PPV_ARGS(&list)), "CreateCommandList");
        ID3D12Resource* tracked = tracker.Resource(recordingLease);
        list->CopyBufferRegion(tracked, 0, upload.Get(), 0, n);
        D3D12_RESOURCE_BARRIER transition {};
        transition.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        transition.Transition.pResource = tracked;
        transition.Transition.StateBefore = D3D12_RESOURCE_STATE_COPY_DEST;
        transition.Transition.StateAfter = D3D12_RESOURCE_STATE_COPY_SOURCE;
        transition.Transition.Subresource = D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES;
        list->ResourceBarrier(1, &transition);
        list->CopyBufferRegion(readback.Get(), 0, tracked, 0, n);
        Hr(list->Close(), "Close(list)");


        // A recording exists BEFORE a nominal retirement signal; it can be submitted AFTER that signal.
        Hr(a->Signal(completedA.Get(), 1), "A.Signal(obsolete-retirement)");
        tracker.Retire();
        const bool pendingLeaseBlocksRetirement = !tracker.TryRelease() && tracker.Held();
        const bool newLeaseDenied = tracker.Acquire() == 0;
        ID3D12CommandList* raw[] { list.Get() };
        const bool wrongQueueDenied = !tracker.Submit(recordingLease, b.Get(), raw, 1);
        Hr(a->Wait(gate.Get(), 1), "A.Wait(gate for late submission)");
        Require(tracker.Submit(recordingLease, a.Get(), raw, 1), "lease owner submit");
        const bool duplicateSubmitDenied = !tracker.Submit(recordingLease, a.Get(), raw, 1);
        Hr(b->Signal(completedB.Get(), 1), "B.Signal(independent)");
        const bool oldFenceCompleted = WaitForValue(completedA.Get(), 1, 10000);
        const bool bCompleted = WaitForValue(completedB.Get(), 1, 10000);
        const bool pendingLateGpuWork = tracker.Fence()->GetCompletedValue() < tracker.LastUse() &&
                                        gate->GetCompletedValue() < 1;
        const bool retainedWhileGpuPending = !tracker.TryRelease() && tracker.Held();
        // Never deliberately release a live GPU resource; unblock and compare complete readback.
        Hr(gate->Signal(1), "CPU.Signal(gate)");
        const bool lastUseCompleted = WaitForValue(tracker.Fence(), tracker.LastUse(), 10000);
        bool byteEqual = false;
        if (lastUseCompleted) {
            void* mapped = nullptr;
            D3D12_RANGE range { 0, n };
            Hr(readback->Map(0, &range, &mapped), "Map(readback)");
            byteEqual = std::memcmp(mapped, expected.data(), n) == 0;
            D3D12_RANGE none { 0, 0 };
            readback->Unmap(0, &none);
        }
        const bool deviceHealthy = device->GetDeviceRemovedReason() == S_OK;
        const bool releasedAfterLastUse = tracker.TryRelease() && !tracker.Held();
        std::cout << "{"
                  << "\"fixture\":\"r5_lease_guarded_late_submit_warp\","
                  << "\"recording_lease_blocks_retirement\":" << (pendingLeaseBlocksRetirement ? "true" : "false") << ","
                  << "\"new_lease_after_retire_denied\":" << (newLeaseDenied ? "true" : "false") << ","
                  << "\"wrong_queue_commit_denied\":" << (wrongQueueDenied ? "true" : "false") << ","
                  << "\"duplicate_submission_denied\":" << (duplicateSubmitDenied ? "true" : "false") << ","
                  << "\"obsolete_fence_reached_before_late_work\":" << (oldFenceCompleted ? "true" : "false") << ","
                  << "\"independent_b_completed\":" << (bCompleted ? "true" : "false") << ","
                  << "\"late_work_pending_at_obsolete_fence\":" << (pendingLateGpuWork ? "true" : "false") << ","
                  << "\"last_use_fence_retains_resource\":" << (retainedWhileGpuPending ? "true" : "false") << ","
                  << "\"last_use_fence_completed\":" << (lastUseCompleted ? "true" : "false") << ","
                  << "\"readback_256_bytes_equal\":" << (byteEqual ? "true" : "false") << ","
                  << "\"resource_released_after_last_use\":" << (releasedAfterLastUse ? "true" : "false") << ","
                  << "\"device_healthy\":" << (deviceHealthy ? "true" : "false") << ","
                  << "\"real_game_submissions_instrumented\":false,"
                  << "\"neuralhub_used\":false,"
                  << "\"production_patch_applied\":false"
                  << "}\n";
        Require(pendingLeaseBlocksRetirement && newLeaseDenied && wrongQueueDenied &&
                duplicateSubmitDenied && oldFenceCompleted && bCompleted && pendingLateGpuWork &&
                retainedWhileGpuPending && lastUseCompleted && byteEqual && releasedAfterLastUse &&
                deviceHealthy, "R5 lease test fail");
        return 0;
    } catch (const std::exception& e) {
        if (gate) gate->Signal(1);
        std::cerr << "NATIVE_CROSSQUEUE_FAIL: " << e.what() << "\n";
        return 17;
    }
}
