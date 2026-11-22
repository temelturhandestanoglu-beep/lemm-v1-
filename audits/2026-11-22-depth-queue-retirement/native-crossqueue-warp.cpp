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

        // Work on A *must* remain pending until the CPU opens the gate.
        Hr(a->Wait(gate.Get(), 1), "A.Wait(gate=1)");
        ID3D12CommandList* raw[] { list.Get() };
        a->ExecuteCommandLists(1, raw);
        Hr(a->Signal(completedA.Get(), 1), "A.Signal(after resource final use)");
        // No A -> B dependency: B's fence is NOT proof of A completion.
        Hr(b->Signal(completedB.Get(), 1), "B.Signal");
        const bool bCompleted = WaitForValue(completedB.Get(), 1, 10000);
        const bool aIncompleteAtBCompletion = completedA->GetCompletedValue() < 1 &&
                                              gate->GetCompletedValue() < 1;
        // Simulated ownership decisions only: DO NOT release the real resource prematurely.
        const bool unsafeWouldRetire = bCompleted;
        const bool correctWouldRetireBeforeA = completedA->GetCompletedValue() >= 1;

        // Unblock A even on an assertion failure so test jobs do not strand GPU work.
        Hr(gate->Signal(1), "CPU.Signal(gate)");
        const bool aCompleted = WaitForValue(completedA.Get(), 1, 10000);
        bool byteEqual = false;
        if (aCompleted) {
            void* mapped = nullptr;
            D3D12_RANGE range { 0, n };
            Hr(readback->Map(0, &range, &mapped), "Map(readback)");
            byteEqual = std::memcmp(mapped, expected.data(), n) == 0;
            D3D12_RANGE none { 0, 0 };
            readback->Unmap(0, &none);
        }
        const bool correctMayRetireAfterA = completedA->GetCompletedValue() >= 1;
        const bool deviceHealthy = device->GetDeviceRemovedReason() == S_OK;

        std::cout << "{"
                  << "\"fixture\":\"real_d3d12_warp_crossqueue\","
                  << "\"b_fence_complete\":" << (bCompleted ? "true" : "false") << ","
                  << "\"a_blocked_when_b_done\":" << (aIncompleteAtBCompletion ? "true" : "false") << ","
                  << "\"unsafe_b_fence_would_retire\":" << (unsafeWouldRetire ? "true" : "false") << ","
                  << "\"a_fence_not_ready_before_gate\":" << (!correctWouldRetireBeforeA ? "true" : "false") << ","
                  << "\"a_completed_after_gate\":" << (aCompleted ? "true" : "false") << ","
                  << "\"gpu_readback_byte_equal\":" << (byteEqual ? "true" : "false") << ","
                  << "\"old_resource_retirement_after_a\":" << (correctMayRetireAfterA ? "true" : "false") << ","
                  << "\"device_healthy\":" << (deviceHealthy ? "true" : "false") << ","
                  << "\"actual_early_resource_release\":false,"
                  << "\"neuralhub_used\":false"
                  << "}\n";
        Require(bCompleted, "B did not complete independently");
        Require(aIncompleteAtBCompletion, "A was not demonstrably blocked");
        Require(unsafeWouldRetire && !correctWouldRetireBeforeA, "retirement ordering assumption failed");
        Require(aCompleted && byteEqual && correctMayRetireAfterA && deviceHealthy, "A completion/bytes/device failed");
        return 0;
    } catch (const std::exception& e) {
        if (gate) gate->Signal(1);
        std::cerr << "NATIVE_CROSSQUEUE_FAIL: " << e.what() << "\n";
        return 17;
    }
}
