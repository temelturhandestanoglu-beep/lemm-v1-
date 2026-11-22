// Native Windows WARP evidence fixture; NOT a production patch or Daniel/ANR implementation.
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
        list->CopyBufferRegion(oldResource.Get(), 0, upload.Get(), 0, n);
        D3D12_RESOURCE_BARRIER transition {};
        transition.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        transition.Transition.pResource = oldResource.Get();
        transition.Transition.StateBefore = D3D12_RESOURCE_STATE_COPY_DEST;
        transition.Transition.StateAfter = D3D12_RESOURCE_STATE_COPY_SOURCE;
        transition.Transition.Subresource = D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES;
        list->ResourceBarrier(1, &transition);
        list->CopyBufferRegion(readback.Get(), 0, oldResource.Get(), 0, n);
        Hr(list->Close(), "Close(list)");

        // R3 proposal's retirement lane signals its OWN queue, but that signal proves only
        // commands submitted BEFORE it. A game may submit a previously recorded list later.
        // Deliberately submit the retirement signal BEFORE a gated, later A command list.
        Hr(a->Signal(completedA.Get(), 1), "A.Signal(putative-retirement)");
        Hr(a->Wait(gate.Get(), 1), "A.Wait(gate for later submission)");
        ID3D12CommandList* raw[] { list.Get() };
        a->ExecuteCommandLists(1, raw);
        Hr(a->Signal(completedA.Get(), 2), "A.Signal(after actual final use)");
        Hr(b->Signal(completedB.Get(), 1), "B.Signal(independent)");
        const bool retireReached = WaitForValue(completedA.Get(), 1, 10000);
        const bool bCompleted = WaitForValue(completedB.Get(), 1, 10000);
        const bool lateStillPending = completedA->GetCompletedValue() < 2 &&
                                      gate->GetCompletedValue() < 1;
        const bool prematureIfReleased = retireReached && lateStillPending;
        const bool heldOldResource = oldResource.Get() != nullptr;

        // Never release the resource early. Unblock the GPU and require verified bytes.
        Hr(gate->Signal(1), "CPU.Signal(gate)");
        const bool aCompleted = WaitForValue(completedA.Get(), 2, 10000);
        bool byteEqual = false;
        if (aCompleted) {
            void* mapped = nullptr;
            D3D12_RANGE range { 0, n };
            Hr(readback->Map(0, &range, &mapped), "Map(readback)");
            byteEqual = std::memcmp(mapped, expected.data(), n) == 0;
            D3D12_RANGE none { 0, 0 };
            readback->Unmap(0, &none);
        }
        const bool safeLastUseRetirement = completedA->GetCompletedValue() >= 2;
        const bool deviceHealthy = device->GetDeviceRemovedReason() == S_OK;
        std::cout << "{"
                  << "\"fixture\":\"real_d3d12_warp_late_submission\","
                  << "\"retirement_fence_reached_before_late_work\":"
                  << (retireReached ? "true" : "false") << ","
                  << "\"late_gpu_work_still_pending\":"
                  << (lateStillPending ? "true" : "false") << ","
                  << "\"retirement_fence_alone_is_insufficient\":"
                  << (prematureIfReleased ? "true" : "false") << ","
                  << "\"independent_queue_b_completed\":"
                  << (bCompleted ? "true" : "false") << ","
                  << "\"old_resource_retained\":"
                  << (heldOldResource ? "true" : "false") << ","
                  << "\"last_use_fence_reached_after_gate\":"
                  << (aCompleted ? "true" : "false") << ","
                  << "\"readback_bytes_equal\":"
                  << (byteEqual ? "true" : "false") << ","
                  << "\"safe_release_only_after_last_use\":"
                  << (safeLastUseRetirement ? "true" : "false") << ","
                  << "\"device_healthy\":"
                  << (deviceHealthy ? "true" : "false") << ","
                  << "\"actual_early_resource_release\":false,"
                  << "\"neuralhub_used\":false,"
                  << "\"actual_game_submission_order_observed\":false"
                  << "}\n";
        Require(retireReached && lateStillPending && prematureIfReleased,
                "retirement fence/late use ordering did not hold");
        Require(bCompleted && heldOldResource, "B proof or resource retention failed");
        Require(aCompleted && byteEqual && safeLastUseRetirement && deviceHealthy,
                "last-use completion/readback/device failed");
        return 0;
    } catch (const std::exception& e) {
        if (gate) gate->Signal(1);
        std::cerr << "NATIVE_CROSSQUEUE_FAIL: " << e.what() << "\n";
        return 17;
    }
}
