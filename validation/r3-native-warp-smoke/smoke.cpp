#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d12.h>
#include <d3d12sdklayers.h>
#include <dxgi1_4.h>
#include <wrl/client.h>
#include <array>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

using Microsoft::WRL::ComPtr;
namespace {
constexpr std::size_t kBytes = 4096;
const char* stage = "start";

void Check(HRESULT hr, const char* operation) {
    if (FAILED(hr)) {
        std::ostringstream text;
        text << operation << " failed HRESULT=0x" << std::hex
             << static_cast<std::uint32_t>(hr);
        throw std::runtime_error(text.str());
    }
}

std::string Escape(const std::string& value) {
    std::ostringstream text;
    for (const unsigned char ch : value) {
        if (ch == '"' || ch == '\\') text << '\\' << ch;
        else if (ch < 0x20) text << "\\u" << std::hex << std::setw(4)
                                << std::setfill('0') << static_cast<unsigned int>(ch);
        else text << ch;
    }
    return text.str();
}

std::string Hash(const std::uint8_t* data, std::size_t length) {
    std::uint64_t hash = 14695981039346656037ULL;
    for (std::size_t i = 0; i < length; ++i) {
        hash ^= data[i];
        hash *= 1099511628211ULL;
    }
    std::ostringstream text;
    text << std::hex << std::setw(16) << std::setfill('0') << hash;
    return text.str();
}

struct Event {
    HANDLE handle = CreateEventW(nullptr, FALSE, FALSE, nullptr);
    Event() {
        if (!handle) throw std::runtime_error("CreateEventW failed");
    }
    ~Event() { CloseHandle(handle); }
    Event(const Event&) = delete;
    Event& operator=(const Event&) = delete;
};

ComPtr<ID3D12Resource> Buffer(ID3D12Device* device, D3D12_HEAP_TYPE type,
                            D3D12_RESOURCE_STATES initial) {
    D3D12_HEAP_PROPERTIES heap{};
    heap.Type = type;
    heap.CreationNodeMask = 1;
    heap.VisibleNodeMask = 1;
    D3D12_RESOURCE_DESC desc{};
    desc.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
    desc.Width = kBytes;
    desc.Height = 1;
    desc.DepthOrArraySize = 1;
    desc.MipLevels = 1;
    desc.Format = DXGI_FORMAT_UNKNOWN;
    desc.SampleDesc.Count = 1;
    desc.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
    ComPtr<ID3D12Resource> resource;
    Check(device->CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE, &desc,
          initial, nullptr, IID_PPV_ARGS(&resource)), "CreateCommittedResource");
    return resource;
}

int Run() {
    stage = "required-debug-layer";
    ComPtr<ID3D12Debug> debug;
    Check(D3D12GetDebugInterface(IID_PPV_ARGS(&debug)), "D3D12GetDebugInterface");
    debug->EnableDebugLayer();

    stage = "warp-device";
    ComPtr<IDXGIFactory4> factory;
    Check(CreateDXGIFactory2(0, IID_PPV_ARGS(&factory)), "CreateDXGIFactory2");
    ComPtr<IDXGIAdapter1> adapter;
    Check(factory->EnumWarpAdapter(IID_PPV_ARGS(&adapter)), "EnumWarpAdapter");
    DXGI_ADAPTER_DESC1 adapterDesc{};
    Check(adapter->GetDesc1(&adapterDesc), "GetDesc1");
    if ((adapterDesc.Flags & DXGI_ADAPTER_FLAG_SOFTWARE) == 0)
        throw std::runtime_error("Selected adapter is not software WARP");
    ComPtr<ID3D12Device> device;
    Check(D3D12CreateDevice(adapter.Get(), D3D_FEATURE_LEVEL_11_0,
                           IID_PPV_ARGS(&device)), "D3D12CreateDevice");
    ComPtr<ID3D12InfoQueue> info;
    Check(device.As(&info), "ID3D12InfoQueue");
    info->ClearStoredMessages();

    stage = "native-resources";
    D3D12_COMMAND_QUEUE_DESC queueDesc{};
    queueDesc.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
    ComPtr<ID3D12CommandQueue> queue;
    Check(device->CreateCommandQueue(&queueDesc, IID_PPV_ARGS(&queue)),
          "CreateCommandQueue");
    ComPtr<ID3D12CommandAllocator> allocator;
    Check(device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT,
          IID_PPV_ARGS(&allocator)), "CreateCommandAllocator");
    ComPtr<ID3D12GraphicsCommandList> list;
    Check(device->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT,
          allocator.Get(), nullptr, IID_PPV_ARGS(&list)), "CreateCommandList");
    auto upload = Buffer(device.Get(), D3D12_HEAP_TYPE_UPLOAD,
                         D3D12_RESOURCE_STATE_GENERIC_READ);
    auto resident = Buffer(device.Get(), D3D12_HEAP_TYPE_DEFAULT,
                           D3D12_RESOURCE_STATE_COPY_DEST);
    auto readback = Buffer(device.Get(), D3D12_HEAP_TYPE_READBACK,
                           D3D12_RESOURCE_STATE_COPY_DEST);
    std::array<std::uint8_t, kBytes> expected{};
    for (std::size_t i = 0; i < expected.size(); ++i)
        expected[i] = static_cast<std::uint8_t>(((i * 73U + 19U) ^ (i >> 3U)) & 255U);
    void* mapped = nullptr;
    D3D12_RANGE noRead{0, 0};
    Check(upload->Map(0, &noRead, &mapped), "Map upload");
    CopyMemory(mapped, expected.data(), expected.size());
    D3D12_RANGE written{0, kBytes};
    upload->Unmap(0, &written);

    stage = "copy-transition-and-submit";
    list->CopyBufferRegion(resident.Get(), 0, upload.Get(), 0, kBytes);
    D3D12_RESOURCE_BARRIER barrier{};
    barrier.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
    barrier.Transition.pResource = resident.Get();
    barrier.Transition.Subresource = D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES;
    barrier.Transition.StateBefore = D3D12_RESOURCE_STATE_COPY_DEST;
    barrier.Transition.StateAfter = D3D12_RESOURCE_STATE_COPY_SOURCE;
    list->ResourceBarrier(1, &barrier);
    list->CopyBufferRegion(readback.Get(), 0, resident.Get(), 0, kBytes);
    Check(list->Close(), "Close command list");
    ComPtr<ID3D12Fence> fence;
    Check(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence)),
          "CreateFence");
    Event event;
    ID3D12CommandList* submitted[] = {list.Get()};
    queue->ExecuteCommandLists(1, submitted);
    constexpr UINT64 fenceValue = 1;
    Check(queue->Signal(fence.Get(), fenceValue), "Signal");

    stage = "fence-completion";
    Check(fence->SetEventOnCompletion(fenceValue, event.handle), "SetEventOnCompletion");
    const DWORD wait = WaitForSingleObject(event.handle, 15000);
    if (wait != WAIT_OBJECT_0)
        throw std::runtime_error("Fence completion event did not signal within 15000ms");
    const UINT64 completed = fence->GetCompletedValue();
    if (completed == UINT64_MAX || completed < fenceValue)
        throw std::runtime_error("Fence did not prove completed work");
    Check(device->GetDeviceRemovedReason(), "GetDeviceRemovedReason");

    stage = "exact-byte-readback";
    D3D12_RANGE readRange{0, kBytes};
    Check(readback->Map(0, &readRange, &mapped), "Map readback");
    const auto* actual = static_cast<const std::uint8_t*>(mapped);
    std::size_t mismatches = 0;
    for (std::size_t i = 0; i < expected.size(); ++i)
        if (actual[i] != expected[i]) ++mismatches;
    const std::string actualHash = Hash(actual, kBytes);
    const std::string expectedHash = Hash(expected.data(), expected.size());
    readback->Unmap(0, &noRead);
    if (mismatches != 0 || actualHash != expectedHash)
        throw std::runtime_error("Readback differs from known input bytes");

    stage = "debug-message-check";
    const UINT64 messageCount = info->GetNumStoredMessagesAllowedByRetrievalFilter();
    UINT64 errors = 0, corruptions = 0, warnings = 0;
    for (UINT64 i = 0; i < messageCount; ++i) {
        SIZE_T length = 0;
        Check(info->GetMessage(i, nullptr, &length), "GetMessage length");
        std::vector<std::uint8_t> storage(length);
        auto* message = reinterpret_cast<D3D12_MESSAGE*>(storage.data());
        Check(info->GetMessage(i, message, &length), "GetMessage");
        if (message->Severity == D3D12_MESSAGE_SEVERITY_ERROR) ++errors;
        if (message->Severity == D3D12_MESSAGE_SEVERITY_CORRUPTION) ++corruptions;
        if (message->Severity == D3D12_MESSAGE_SEVERITY_WARNING) ++warnings;
        if (message->Severity <= D3D12_MESSAGE_SEVERITY_WARNING)
            std::cerr << "D3D12_DEBUG id=" << message->ID << " severity="
                      << message->Severity << " " << message->pDescription << '\n';
    }
    if (errors || corruptions)
        throw std::runtime_error("D3D12 debug layer reported errors or corruption");
    std::cout << "LEMMY_NATIVE_SMOKE {\"schema\":1,\"passed\":true,"
              << "\"runtime\":\"Windows D3D12 WARP\",\"debug_layer\":true,"
              << "\"physical_gpu\":false,\"neural_inference\":false,\"r3_product_executed\":false,"
              << "\"adapter_software\":true,\"verified_bytes\":" << kBytes
              << ",\"mismatches\":" << mismatches << ",\"fence_completed\":" << completed
              << ",\"fnv1a64\":\"" << actualHash << "\",\"debug_errors\":" << errors
              << ",\"debug_corruptions\":" << corruptions << ",\"debug_warnings\":" << warnings
              << "}\n";
    return 0;
}
}

int main() {
    try { return Run(); }
    catch (const std::exception& error) {
        std::cout << "LEMMY_NATIVE_SMOKE {\"schema\":1,\"passed\":false,\"stage\":\""
                  << stage << "\",\"error\":\"" << Escape(error.what())
                  << "\",\"physical_gpu\":false,\"neural_inference\":false,"
                  << "\"r3_product_executed\":false}\n";
        return 1;
    }
}
