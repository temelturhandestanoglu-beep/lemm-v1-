#include "shim/pch.h"
#include "shim/State.h"
#include "fixture_identity.h"
#include "DanielSwapchainInterop.h"
#include "DanielRuntime.h"
#include "DanielHostContract.h"
#include <d3d12.h>
#include <d3d12sdklayers.h>
#include <dxgi1_6.h>
#include <dxgidebug.h>
#include <wrl/client.h>
#include <array>
#include <bit>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cwchar>
#include <iomanip>
#include <iostream>
#include <memory>
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

#ifndef _WIN32
#error This test must execute on native Windows.
#endif
static_assert(sizeof(void*) == 8 && sizeof(wchar_t) == 2);
using Microsoft::WRL::ComPtr;
namespace Contract = DanielRuntime::Contract;

namespace
{
bool warpObserved = false, commandCopyExecuted = false, debugEnabled = false;
bool dxgiFactoryDebugRequested = false, dxgiFactoryDebugAccepted = false;
bool d3d12InfoQueueAvailable = false, dxgiInfoQueueAvailable = false;
bool firstNativePresentCalled = false, bindingSurvivedFirstPresent = false;
bool controlledAtomicGateUsed = false;
HRESULT firstNativePresentResult = E_PENDING;
std::string Quote(const std::string& value)
{
    std::ostringstream out; out << '"';
    for (unsigned char c : value)
    {
        if (c == '"' || c == '\\') out << '\\' << static_cast<char>(c);
        else if (c < 32) out << "\\u" << std::hex << std::setw(4) << std::setfill('0') << unsigned(c);
        else out << static_cast<char>(c);
    }
    return out.str() + '"';
}
std::string Utf8(const wchar_t* value)
{
    const int length = WideCharToMultiByte(CP_UTF8, 0, value, -1, nullptr, 0, nullptr, nullptr);
    if (length <= 0) return {};
    std::string result(static_cast<std::size_t>(length), '\0');
    WideCharToMultiByte(CP_UTF8, 0, value, -1, result.data(), length, nullptr, nullptr);
    result.pop_back(); return result;
}
void Event(const char* event, const std::string& fields = {})
{ std::cout << "{\"event\":" << Quote(event) << fields << "}\n" << std::flush; }
void Require(bool condition, const std::string& why)
{ if (!condition) throw std::runtime_error(why); }
std::string Hex(HRESULT value)
{
    std::ostringstream out; out << "0x" << std::hex << std::setw(8) << std::setfill('0') << static_cast<unsigned long>(value);
    return out.str();
}
void Hr(const char* operation, HRESULT result)
{
    Event("api", ",\"operation\":" + Quote(operation) + ",\"hresult\":" + Quote(Hex(result)));
    Require(SUCCEEDED(result), std::string(operation) + " failed: " + Hex(result));
}
template<class T> T Export(HMODULE module, const char* name)
{
    const auto address = GetProcAddress(module, name);
    Require(address != nullptr, std::string("Missing fixture export: ") + name);
    static_assert(sizeof(T) == sizeof(address));
    return std::bit_cast<T>(address);
}

struct Fixture
{
    HMODULE module = nullptr;
    std::size_t bytes = 0;
    using GetDeviceFn = HRESULT(WINAPI*)(IDXGIDeviceSubObject*, const GUID*, void**);
    GetDeviceFn getDevice = nullptr;
    using ModeFn = void(*)(unsigned);
    using CountFn = unsigned(*)();
    using RetainedFn = const Contract::HostArgs*(*)();
    ModeFn mode = nullptr;
    CountFn startCalls = nullptr;
    RetainedFn retained = nullptr;
    Contract::Exports api;
    explicit Fixture(const wchar_t* path)
    {
        module = LoadLibraryExW(path, nullptr, LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
        Require(module != nullptr, "LoadLibraryExW fixture failed: " + std::to_string(GetLastError()));
        const auto* base = reinterpret_cast<const unsigned char*>(module);
        const auto* dos = reinterpret_cast<const IMAGE_DOS_HEADER*>(base);
        Require(dos->e_magic == IMAGE_DOS_SIGNATURE && dos->e_lfanew > 0, "Fixture DOS header invalid");
        const auto* nt = reinterpret_cast<const IMAGE_NT_HEADERS64*>(base + dos->e_lfanew);
        Require(nt->Signature == IMAGE_NT_SIGNATURE, "Fixture NT header invalid");
        bytes = nt->OptionalHeader.SizeOfImage;
        getDevice = Export<GetDeviceFn>(module, "FixtureGetDevice");
        mode = Export<ModeFn>(module, "FixtureMode");
        startCalls = Export<CountFn>(module, "FixtureStartCalls");
        retained = Export<RetainedFn>(module, "FixtureRetainedArgs");
        api = { Export<Contract::AbiFn>(module, "FixtureAbi"), Export<Contract::VersionFn>(module, "FixtureVersion"),
                Export<Contract::StartFn>(module, "FixtureStart") };
        Publish();
        Require(DanielRuntime::IsHostCaller(reinterpret_cast<const void*>(getDevice)), "Actual fixture export outside published module");
        Require(!DanielRuntime::IsHostCaller(reinterpret_cast<const void*>(&Event)), "Executable address incorrectly accepted as fixture caller");
        Require(!DanielRuntime::IsHostCaller(reinterpret_cast<const void*>(reinterpret_cast<std::uintptr_t>(module) + bytes)), "Exclusive image end accepted");
        Event("caller_fixture", ",\"path\":" + Quote(Utf8(path)) + ",\"pe_image_bytes\":" + std::to_string(bytes) +
              ",\"real_vendor_host\":false,\"native_dll_loaded\":true,\"production_host_identity_body\":true,\"publication_controlled_by_test\":true");
    }
    void Publish() const { DanielRuntime::PublishFixtureModule(module, bytes); }
    // Retain to process exit: installed native vtable thunks and caller range stay valid.
};

struct NativeContext
{
    ComPtr<IDXGIFactory4> factory;
    ComPtr<IDXGIAdapter1> adapter;
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12InfoQueue> info;
    ComPtr<IDXGIInfoQueue> dxgiInfo;
    NativeContext()
    {
        ComPtr<ID3D12Debug> debug;
        const HRESULT debugResult = D3D12GetDebugInterface(IID_PPV_ARGS(debug.GetAddressOf()));
        if (SUCCEEDED(debugResult)) { debug->EnableDebugLayer(); debugEnabled = true; }
        Event("debug_layer", ",\"source\":\"D3D12\",\"enabled\":" + std::string(debugEnabled ? "true" : "false") + ",\"hresult\":" + Quote(Hex(debugResult)));
        const HRESULT dxgiDebugResult = DXGIGetDebugInterface1(0, IID_PPV_ARGS(dxgiInfo.GetAddressOf()));
        dxgiInfoQueueAvailable = SUCCEEDED(dxgiDebugResult) && dxgiInfo != nullptr;
        Event("debug_queue", ",\"source\":\"DXGI\",\"available\":" + std::string(dxgiInfoQueueAvailable ? "true" : "false") +
              ",\"hresult\":" + Quote(Hex(dxgiDebugResult)));
        dxgiFactoryDebugRequested = dxgiInfoQueueAvailable;
        const UINT factoryFlags = dxgiFactoryDebugRequested ? DXGI_CREATE_FACTORY_DEBUG : 0;
        const HRESULT factoryResult = CreateDXGIFactory2(factoryFlags, IID_PPV_ARGS(factory.GetAddressOf()));
        dxgiFactoryDebugAccepted = dxgiFactoryDebugRequested && SUCCEEDED(factoryResult);
        Event("dxgi_factory_debug", ",\"requested\":" + std::string(dxgiFactoryDebugRequested ? "true" : "false") +
              ",\"accepted\":" + (dxgiFactoryDebugAccepted ? "true" : "false") + ",\"hresult\":" + Quote(Hex(factoryResult)));
        Hr("CreateDXGIFactory2", factoryResult);
        Hr("EnumWarpAdapter", factory->EnumWarpAdapter(IID_PPV_ARGS(adapter.GetAddressOf())));
        DXGI_ADAPTER_DESC1 desc {};
        Hr("WARP GetDesc1", adapter->GetDesc1(&desc));
        Require((desc.Flags & DXGI_ADAPTER_FLAG_SOFTWARE) != 0, "EnumWarpAdapter did not return software adapter");
        warpObserved = true;
        Event("adapter", ",\"description\":" + Quote(Utf8(desc.Description)) + ",\"vendor_id\":" + std::to_string(desc.VendorId) +
              ",\"device_id\":" + std::to_string(desc.DeviceId) + ",\"software\":true,\"physical_gpu_tested\":false");
        Hr("D3D12CreateDevice(WARP)", D3D12CreateDevice(adapter.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(device.GetAddressOf())));
        const HRESULT infoResult = device.As(&info);
        d3d12InfoQueueAvailable = SUCCEEDED(infoResult) && info != nullptr;
        Event("debug_queue", ",\"source\":\"D3D12\",\"available\":" + std::string(d3d12InfoQueueAvailable ? "true" : "false") +
              ",\"hresult\":" + Quote(Hex(infoResult)));
        if (info) info->ClearStoredMessages();
        if (dxgiInfo) dxgiInfo->ClearStoredMessages(DXGI_DEBUG_ALL);
    }
    ComPtr<ID3D12CommandQueue> Queue(D3D12_COMMAND_LIST_TYPE type = D3D12_COMMAND_LIST_TYPE_DIRECT)
    {
        D3D12_COMMAND_QUEUE_DESC desc {}; desc.Type = type;
        ComPtr<ID3D12CommandQueue> result;
        Hr("CreateCommandQueue", device->CreateCommandQueue(&desc, IID_PPV_ARGS(result.GetAddressOf())));
        return result;
    }
    void CheckDebug(const char* stage, bool expectedError = false)
    {
        bool error = false;
        if (info)
        {
            const auto count = info->GetNumStoredMessagesAllowedByRetrievalFilter();
            for (UINT64 i = 0; i < count; ++i)
            {
                SIZE_T size = 0; Hr("D3D12InfoQueue size", info->GetMessage(i, nullptr, &size));
                std::vector<unsigned char> storage(size); auto* msg = reinterpret_cast<D3D12_MESSAGE*>(storage.data());
                Hr("D3D12InfoQueue message", info->GetMessage(i, msg, &size));
                const bool severe = msg->Severity == D3D12_MESSAGE_SEVERITY_ERROR || msg->Severity == D3D12_MESSAGE_SEVERITY_CORRUPTION;
                error = error || severe;
                Event("debug_message", ",\"source\":\"D3D12\",\"stage\":" + Quote(stage) + ",\"severity\":" + std::to_string(msg->Severity) +
                      ",\"expected_negative_call\":" + (expectedError ? "true" : "false") + ",\"message\":" + Quote(msg->pDescription ? msg->pDescription : ""));
            }
            info->ClearStoredMessages();
        }
        if (dxgiInfo)
        {
            const auto count = dxgiInfo->GetNumStoredMessagesAllowedByRetrievalFilters(DXGI_DEBUG_ALL);
            for (UINT64 i = 0; i < count; ++i)
            {
                SIZE_T size = 0; Hr("DXGIInfoQueue size", dxgiInfo->GetMessage(DXGI_DEBUG_ALL, i, nullptr, &size));
                std::vector<unsigned char> storage(size); auto* msg = reinterpret_cast<DXGI_INFO_QUEUE_MESSAGE*>(storage.data());
                Hr("DXGIInfoQueue message", dxgiInfo->GetMessage(DXGI_DEBUG_ALL, i, msg, &size));
                const bool severe = msg->Severity == DXGI_INFO_QUEUE_MESSAGE_SEVERITY_ERROR || msg->Severity == DXGI_INFO_QUEUE_MESSAGE_SEVERITY_CORRUPTION;
                error = error || severe;
                Event("debug_message", ",\"source\":\"DXGI\",\"stage\":" + Quote(stage) + ",\"severity\":" + std::to_string(msg->Severity) +
                      ",\"expected_negative_call\":" + (expectedError ? "true" : "false") + ",\"message\":" + Quote(msg->pDescription ? msg->pDescription : ""));
            }
            dxgiInfo->ClearStoredMessages(DXGI_DEBUG_ALL);
        }
        Require(!error || expectedError, std::string("Unexpected native debug-layer error in ") + stage);
    }
};

struct NativeChain
{
    HWND window = nullptr;
    ComPtr<IDXGISwapChain3> chain;
    NativeChain(NativeContext& context, ID3D12CommandQueue* queue)
    {
        WNDCLASSW wc {}; wc.lpfnWndProc = DefWindowProcW; wc.hInstance = GetModuleHandleW(nullptr); wc.lpszClassName = L"Ll20NativeBoundary";
        if (!RegisterClassW(&wc)) Require(GetLastError() == ERROR_CLASS_ALREADY_EXISTS, "RegisterClassW failed");
        window = CreateWindowExW(0, wc.lpszClassName, L"Ll20 native test", WS_OVERLAPPEDWINDOW,
                                 0, 0, 96, 96, nullptr, nullptr, wc.hInstance, nullptr);
        Require(window != nullptr, "CreateWindowExW failed: " + std::to_string(GetLastError()));
        DXGI_SWAP_CHAIN_DESC1 desc {}; desc.Width = 64; desc.Height = 64; desc.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
        desc.SampleDesc.Count = 1; desc.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT; desc.BufferCount = 2;
        desc.SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD; desc.Scaling = DXGI_SCALING_STRETCH; desc.AlphaMode = DXGI_ALPHA_MODE_IGNORE;
        ComPtr<IDXGISwapChain1> first;
        const HRESULT result = context.factory->CreateSwapChainForHwnd(queue, window, &desc, nullptr, nullptr, first.GetAddressOf());
        if (FAILED(result)) { DestroyWindow(window); window = nullptr; }
        Hr("CreateSwapChainForHwnd(DIRECT queue)", result);
        Hr("QueryInterface IDXGISwapChain3", first.As(&chain));
    }
    ~NativeChain() { chain.Reset(); if (window) DestroyWindow(window); }
    NativeChain(const NativeChain&) = delete;
    NativeChain& operator=(const NativeChain&) = delete;
};

bool SameObject(IUnknown* a, IUnknown* b)
{
    if (!a || !b) return a == b;
    ComPtr<IUnknown> x, y;
    Hr("IUnknown identity A", a->QueryInterface(IID_PPV_ARGS(x.GetAddressOf())));
    Hr("IUnknown identity B", b->QueryInterface(IID_PPV_ARGS(y.GetAddressOf())));
    return x.Get() == y.Get();
}
using NativeGetDevice = HRESULT(STDMETHODCALLTYPE*)(IDXGIDeviceSubObject*, REFIID, void**);
NativeGetDevice OriginalGetDevice(IDXGIDeviceSubObject* object)
{ return reinterpret_cast<NativeGetDevice>((*reinterpret_cast<void***>(object))[7]); }
struct Observation { HRESULT hr; ComPtr<IUnknown> value; };
Observation Observe(IDXGIDeviceSubObject* object, REFIID iid, NativeGetDevice native = nullptr, const Fixture* fixture = nullptr)
{
    void* output = nullptr;
    const HRESULT result = fixture ? fixture->getDevice(object, &iid, &output) : native ? native(object, iid, &output) : object->GetDevice(iid, &output);
    Observation observed { result, {} }; observed.value.Attach(static_cast<IUnknown*>(output)); return observed;
}
void SameObservation(const Observation& actual, const Observation& wanted, const char* context)
{
    Require(actual.hr == wanted.hr, std::string(context) + ": native HRESULT changed");
    Require(SameObject(actual.value.Get(), wanted.value.Get()), std::string(context) + ": native COM output changed");
}
ComPtr<ID3D12CommandQueue> HostQueue(const Fixture& fixture, IDXGIDeviceSubObject* object)
{
    ComPtr<ID3D12CommandQueue> queue;
    Hr("Fixture DLL GetDevice(CommandQueue)", fixture.getDevice(object, &IID_ID3D12CommandQueue, reinterpret_cast<void**>(queue.GetAddressOf())));
    Require(queue != nullptr, "Host compatibility returned empty queue"); return queue;
}

// Exact pinned post20 private association ABI prefix, used to observe lifetime and explicit
// invalidation through native DXGI Get/SetPrivateDataInterface semantics.
constexpr GUID AssociationId { 0x3d81fe6e, 0xa501, 0x4af6, { 0x9e, 0xab, 0x43, 0x71, 0xbd, 0x20, 0xdf, 0x67 } };
struct QueueBindingView : IUnknown
{
    virtual HRESULT STDMETHODCALLTYPE Resolve(void**) = 0;
    virtual void STDMETHODCALLTYPE Invalidate() = 0;
    virtual DanielSwapchainInterop::BindResult STDMETHODCALLTYPE Retry(IDXGISwapChain*) = 0;
};
struct PrivateDataObservation
{
    HRESULT result;
    UINT bytes = sizeof(IUnknown*);
    ComPtr<IUnknown> stored;
};
PrivateDataObservation ObservePrivateData(IDXGIDeviceSubObject* object, REFGUID key, const char* stage)
{
    PrivateDataObservation observed {};
    observed.result = object->GetPrivateData(key, &observed.bytes, observed.stored.GetAddressOf());
    Event("private_data_observation", ",\"stage\":" + Quote(stage) + ",\"hresult\":" + Quote(Hex(observed.result)) +
          ",\"buffer_capacity\":" + std::to_string(sizeof(IUnknown*)) + ",\"returned_bytes\":" + std::to_string(observed.bytes) +
          ",\"pointer_null\":" + (observed.stored ? "false" : "true"));
    return observed;
}
ComPtr<QueueBindingView> Association(IDXGIDeviceSubObject* object, bool required = true)
{
    auto observed = ObservePrivateData(object, AssociationId, required ? "association_required" : "association_optional");
    auto& stored = observed.stored; const auto bytes = observed.bytes; const auto result = observed.result;
    if (!required && result == DXGI_ERROR_NOT_FOUND) return {};
    // Accept only an explicit pointer-sized null interface in optional reads.
    // Required reads and every other successful malformed size remain strict.
    if (!required && result == S_OK && bytes == sizeof(IUnknown*) && !stored) return {};
    Hr("Native GetPrivateData association", result);
    Require(bytes == sizeof(IUnknown*) && stored != nullptr, "Native DXGI association malformed");
    ComPtr<QueueBindingView> view;
    Hr("QueryInterface association", stored->QueryInterface(AssociationId, reinterpret_cast<void**>(view.GetAddressOf())));
    return view;
}
void BindingQueue(QueueBindingView* view, ID3D12CommandQueue* expected)
{
    ComPtr<ID3D12CommandQueue> queue;
    Hr("Retained association Resolve", view->Resolve(reinterpret_cast<void**>(queue.GetAddressOf())));
    Require(SameObject(queue.Get(), expected), "Retained association changed queue");
}

void CopyRoundTrip(ID3D12CommandQueue* queue)
{
    ComPtr<ID3D12Device> device;
    Hr("Resolved queue GetDevice", queue->GetDevice(IID_PPV_ARGS(device.GetAddressOf())));
    D3D12_RESOURCE_DESC desc {}; desc.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER; desc.Width = 64;
    desc.Height = 1; desc.DepthOrArraySize = 1; desc.MipLevels = 1; desc.SampleDesc.Count = 1; desc.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
    D3D12_HEAP_PROPERTIES uploadHeap {}; uploadHeap.Type = D3D12_HEAP_TYPE_UPLOAD;
    D3D12_HEAP_PROPERTIES readHeap {}; readHeap.Type = D3D12_HEAP_TYPE_READBACK;
    ComPtr<ID3D12Resource> upload, readback;
    Hr("Create upload buffer", device->CreateCommittedResource(&uploadHeap, D3D12_HEAP_FLAG_NONE, &desc, D3D12_RESOURCE_STATE_GENERIC_READ, nullptr, IID_PPV_ARGS(upload.GetAddressOf())));
    Hr("Create readback buffer", device->CreateCommittedResource(&readHeap, D3D12_HEAP_FLAG_NONE, &desc, D3D12_RESOURCE_STATE_COPY_DEST, nullptr, IID_PPV_ARGS(readback.GetAddressOf())));
    const std::array<std::uint32_t, 4> expected { 0x12345678, 0x9070abcd, 0, 0xffffffff };
    void* mapped = nullptr; D3D12_RANGE noRead { 0, 0 };
    Hr("Map upload", upload->Map(0, &noRead, &mapped)); std::memcpy(mapped, expected.data(), sizeof(expected));
    D3D12_RANGE written { 0, sizeof(expected) }; upload->Unmap(0, &written);
    ComPtr<ID3D12CommandAllocator> allocator; ComPtr<ID3D12GraphicsCommandList> list; ComPtr<ID3D12Fence> fence;
    Hr("CreateCommandAllocator", device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(allocator.GetAddressOf())));
    Hr("CreateCommandList", device->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, allocator.Get(), nullptr, IID_PPV_ARGS(list.GetAddressOf())));
    list->CopyBufferRegion(readback.Get(), 0, upload.Get(), 0, sizeof(expected)); Hr("CommandList Close", list->Close());
    ID3D12CommandList* lists[] { list.Get() }; queue->ExecuteCommandLists(1, lists);
    Hr("CreateFence", device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(fence.GetAddressOf())));
    Hr("Resolved queue Signal", queue->Signal(fence.Get(), 1));
    HANDLE event = CreateEventW(nullptr, FALSE, FALSE, nullptr); Require(event != nullptr, "CreateEventW failed");
    const HRESULT eventResult = fence->SetEventOnCompletion(1, event);
    const DWORD wait = SUCCEEDED(eventResult) ? WaitForSingleObject(event, 10000) : WAIT_FAILED;
    CloseHandle(event); Hr("Fence SetEventOnCompletion", eventResult); Require(wait == WAIT_OBJECT_0, "WARP fence timeout/failure");
    D3D12_RANGE readRange { 0, sizeof(expected) }; Hr("Map readback", readback->Map(0, &readRange, &mapped));
    const bool equal = std::memcmp(mapped, expected.data(), sizeof(expected)) == 0; readback->Unmap(0, &noRead);
    Require(equal, "WARP command-list copy readback mismatch"); commandCopyExecuted = true;
    Event("warp_copy", ",\"pass\":true,\"bytes\":16,\"real_command_list\":true,\"fence_completed\":true,\"physical_gpu\":false");
}

struct Alias { const GUID* iid; ComPtr<IDXGIDeviceSubObject> object; NativeGetDevice original; DWORD protection; };
DWORD VtableProtection(IDXGIDeviceSubObject* object, unsigned slot = 7)
{
    auto* entry = &(*reinterpret_cast<void***>(object))[slot]; MEMORY_BASIC_INFORMATION memory {};
    Require(VirtualQuery(entry, &memory, sizeof(memory)) == sizeof(memory), "VirtualQuery native vtable failed"); return memory.Protect;
}
std::vector<Alias> Aliases(IDXGISwapChain3* chain)
{
    const GUID* ids[] { &IID_IDXGISwapChain, &IID_IDXGISwapChain1, &IID_IDXGISwapChain2, &IID_IDXGISwapChain3, &IID_IDXGISwapChain4, &IID_IDXGIDeviceSubObject };
    std::vector<Alias> aliases;
    for (auto* iid : ids)
    {
        ComPtr<IDXGIDeviceSubObject> object; const auto hr = chain->QueryInterface(*iid, reinterpret_cast<void**>(object.GetAddressOf()));
        if (hr == E_NOINTERFACE) continue;
        Hr("Query native swapchain alias", hr); Require(object != nullptr, "Native alias QueryInterface returned null");
        const auto original = OriginalGetDevice(object.Get()); const auto protect = VtableProtection(object.Get());
        aliases.push_back({ iid, std::move(object), original, protect });
    }
    Require(aliases.size() >= 4, "Expected native swapchain aliases unavailable"); return aliases;
}

void BootstrapContract(Fixture& fixture)
{
    std::array<std::wstring, 7> strings { L"C:\\Ll20-İ\\store", L"C:\\Ll20-İ\\runtime", L"C:\\Ll20-İ\\data", L"C:\\Ll20-İ\\private.ini",
                                        L"C:\\Ll20-İ\\log.txt", L"C:\\Ll20-İ\\game", L"native-game-id" };
    Contract::HostArgs args; args.storeDirectory = strings[0].c_str(); args.runtimeDirectory = strings[1].c_str(); args.dataDirectory = strings[2].c_str();
    args.iniPath = strings[3].c_str(); args.logPath = strings[4].c_str(); args.gameDirectory = strings[5].c_str(); args.gameId = strings[6].c_str();
    for (unsigned mode : { 0u, 1u })
    {
        fixture.mode(mode); args.loaderVersion = mode ? "v0.10.0-pre.1" : "v0.9.0-pre3";
        Require(Contract::Bootstrap(fixture.api, args) == Contract::StartResult::Started, "Native DLL valid ABI bootstrap refused");
        const auto* retained = fixture.retained();
        Require(retained == &args && retained->dataDirectory == strings[2].c_str() && std::wcscmp(retained->dataDirectory, strings[2].c_str()) == 0,
                "Native DLL HostArgs pointer/UTF-16 layout mismatch");
        Require(fixture.startCalls() == 1, "Bootstrap start call duplicated");
    }
    fixture.mode(1); args.loaderVersion = "v0.9.0-pre3";
    Require(Contract::Bootstrap(fixture.api, args) == Contract::StartResult::VersionMismatch && fixture.startCalls() == 0, "Mixed versions entered Start");
    fixture.mode(3); Require(Contract::Bootstrap(fixture.api, args) == Contract::StartResult::AbiMismatch && fixture.startCalls() == 0, "Wrong ABI entered Start");
    fixture.mode(4); Require(Contract::Bootstrap(fixture.api, args) == Contract::StartResult::VersionMismatch && fixture.startCalls() == 0, "Null version entered Start");
    fixture.mode(0); args.gameId = L"";
    Require(Contract::Bootstrap(fixture.api, args) == Contract::StartResult::InvalidPaths && fixture.startCalls() == 0, "Empty game ID entered Start");
    args.gameId = strings[6].c_str(); fixture.mode(2);
    Require(Contract::Bootstrap(fixture.api, args) == Contract::StartResult::Refused && fixture.startCalls() == 1, "Native DLL refusal replaced");
    Event("bootstrap_contract", ",\"checks\":7,\"native_dll_abi\":true,\"utf16\":true,\"vendor_host_loaded\":false,\"frame_generation_ready\":false");
}

void FirstPresentWithBinding(NativeContext& context, Fixture& fixture, NativeChain& native,
                             ID3D12CommandQueue* queue, QueueBindingView* association)
{
    auto beforePresent = HostQueue(fixture, native.chain.Get());
    Require(SameObject(beforePresent.Get(), queue), "Pre-Present host lookup changed the creation queue");
    context.CheckDebug("before_first_native_present");
    // This is a real first DXGI Present after the production Bind, not a TEST
    // probe. The HWND stays hidden and no frame pixels or vendor Evaluate are
    // observed. Even S_OK is only the native API result, not display evidence.
    Event("first_native_present_begin", ",\"sync_interval\":0,\"flags\":0,\"hidden_hwnd\":true,\"bind_already_completed\":true");
    firstNativePresentCalled = true;
    firstNativePresentResult = native.chain->Present(0, 0);
    Event("first_native_present_result", ",\"hresult\":" + Quote(Hex(firstNativePresentResult)) +
          ",\"s_ok\":" + (firstNativePresentResult == S_OK ? "true" : "false") +
          ",\"occluded\":" + (firstNativePresentResult == DXGI_STATUS_OCCLUDED ? "true" : "false") +
          ",\"other_success\":" + (SUCCEEDED(firstNativePresentResult) && firstNativePresentResult != S_OK && firstNativePresentResult != DXGI_STATUS_OCCLUDED ? "true" : "false") +
          ",\"displayed_frame_observed\":false,\"vendor_evaluate_executed\":false");
    context.CheckDebug("after_first_native_present");
    Hr("First native Present after Bind", firstNativePresentResult);
    auto afterPresent = HostQueue(fixture, native.chain.Get());
    Require(SameObject(afterPresent.Get(), queue) && SameObject(afterPresent.Get(), beforePresent.Get()),
            "First native Present changed the host-visible creation queue");
    Require(SameObject(Association(native.chain.Get()).Get(), association), "First native Present replaced or lost the association");
    BindingQueue(association, queue);
    bindingSurvivedFirstPresent = true;
    Event("first_present_binding", ",\"creation_queue_identity_preserved\":true,\"association_identity_preserved\":true,\"displayed_frame_observed\":false");
    CopyRoundTrip(afterPresent.Get());
}

void NativeBinding(NativeContext& context, Fixture& fixture)
{
    auto queue = context.Queue(); NativeChain native(context, queue.Get()); auto aliases = Aliases(native.chain.Get());
    Require(!Association(native.chain.Get(), false), "New native swapchain already has a test binding");
    Event("first_present_sequence", ",\"stage\":\"created_before_bind\",\"native_present_calls\":0,\"association_present\":false");
    const auto resizeProtection = VtableProtection(native.chain.Get(), 39);
    Require(DanielSwapchainInterop::Bind(native.chain.Get(), queue.Get()), "Production Bind rejected native WARP swapchain/queue");
    auto association = Association(native.chain.Get()); BindingQueue(association.Get(), queue.Get());
    Event("first_present_sequence", ",\"stage\":\"bound_before_first_native_present\",\"native_present_calls\":0,\"association_present\":true");
    for (auto& alias : aliases)
    {
        Require(VtableProtection(alias.object.Get()) == alias.protection, "Native vtable page protection not restored");
        Require(SameObject(HostQueue(fixture, alias.object.Get()).Get(), queue.Get()), "Host alias resolved wrong native queue");
        SameObservation(Observe(alias.object.Get(), IID_ID3D12CommandQueue), Observe(alias.object.Get(), IID_ID3D12CommandQueue, alias.original), "Non-host GetDevice");
        SameObservation(Observe(alias.object.Get(), IID_ID3D12Device, nullptr, &fixture), Observe(alias.object.Get(), IID_ID3D12Device, alias.original), "Host device passthrough");
    }
    Require(VtableProtection(native.chain.Get(), 39) == resizeProtection, "Resize vtable page protection not restored");
    Require(fixture.getDevice(native.chain.Get(), &IID_ID3D12CommandQueue, nullptr) == E_POINTER, "Host null output did not return E_POINTER");
    DanielRuntime::PublishFixtureModule(nullptr, 0);
    SameObservation(Observe(aliases[0].object.Get(), IID_ID3D12CommandQueue, nullptr, &fixture), Observe(aliases[0].object.Get(), IID_ID3D12CommandQueue, aliases[0].original), "Unpublished fixture caller");
    fixture.Publish();
    FirstPresentWithBinding(context, fixture, native, queue.Get(), association.Get());
    Event("binding", ",\"aliases_checked\":" + std::to_string(aliases.size()) + ",\"native_page_protection_restored\":true,\"real_return_address\":true");
}

void SelectionInput(NativeContext& context, Fixture& fixture)
{
    auto queue = context.Queue(); auto copyQueue = context.Queue(D3D12_COMMAND_LIST_TYPE_COPY); NativeChain native(context, queue.Get());
    State::Instance().activeFgNvngx = FGNvngxReplacement::Custom;
    Require(!DanielSwapchainInterop::Bind(native.chain.Get(), queue.Get()), "Non-Daniel selection published association");
    State::Instance().activeFgNvngx = FGNvngxReplacement::Daniel;
    Require(!DanielSwapchainInterop::Bind(nullptr, queue.Get()), "Null swapchain accepted");
    Require(!DanielSwapchainInterop::Bind(native.chain.Get(), nullptr), "Null creation input accepted");
    Require(!DanielSwapchainInterop::Bind(native.chain.Get(), context.device.Get()), "Device accepted in place of DIRECT queue");
    Require(!DanielSwapchainInterop::Bind(native.chain.Get(), copyQueue.Get()), "COPY queue accepted in place of DIRECT queue");
    Require(!Association(native.chain.Get(), false), "Rejected native input left a published association");
    Require(DanielSwapchainInterop::Bind(native.chain.Get(), queue.Get()), "Valid binding failed after rejected inputs");
    Require(SameObject(HostQueue(fixture, native.chain.Get()).Get(), queue.Get()), "Recovery bound wrong queue");
}

void Lifetime(NativeContext& context, Fixture& fixture)
{
    auto firstQueue = context.Queue(); auto secondQueue = context.Queue();
    auto first = std::make_unique<NativeChain>(context, firstQueue.Get()); NativeChain second(context, secondQueue.Get());
    Require(DanielSwapchainInterop::Bind(first->chain.Get(), firstQueue.Get()), "First chain Bind failed");
    Require(DanielSwapchainInterop::Bind(second.chain.Get(), secondQueue.Get()), "Second chain Bind failed");
    auto resolved = HostQueue(fixture, first->chain.Get());
    Require(SameObject(resolved.Get(), firstQueue.Get()), "First chain used another chain's queue");
    Require(SameObject(HostQueue(fixture, second.chain.Get()).Get(), secondQueue.Get()), "Second chain used another chain's queue");
    Require(DanielSwapchainInterop::Bind(first->chain.Get(), firstQueue.Get()), "Repeat binding failed");
    firstQueue.Reset(); CopyRoundTrip(HostQueue(fixture, first->chain.Get()).Get());
    first.reset(); CopyRoundTrip(resolved.Get());
    Require(SameObject(HostQueue(fixture, second.chain.Get()).Get(), secondQueue.Get()), "Destroyed first chain corrupted second association");
    Event("lifetime", ",\"original_queue_reference_released\":true,\"swapchain_released\":true,\"retained_queue_copy_succeeded\":true,\"leak_freedom_claimed\":false");
}

void ResizeImplicit(NativeContext& context, Fixture& fixture)
{
    auto queue = context.Queue(); NativeChain native(context, queue.Get());
    Require(DanielSwapchainInterop::Bind(native.chain.Get(), queue.Get()), "Bind before implicit resize failed");
    auto binding = Association(native.chain.Get());
    Hr("Native ResizeBuffers without queue replacement", native.chain->ResizeBuffers(2, 80, 80, DXGI_FORMAT_UNKNOWN, 0));
    BindingQueue(binding.Get(), queue.Get());
    Require(SameObject(HostQueue(fixture, native.chain.Get()).Get(), queue.Get()), "Implicit resize lost unchanged creation queue");
}

void ResizeExplicit(NativeContext& context, Fixture& fixture)
{
    auto queue = context.Queue(); auto replacement = context.Queue(); NativeChain native(context, queue.Get());
    const auto original = OriginalGetDevice(native.chain.Get());
    Require(DanielSwapchainInterop::Bind(native.chain.Get(), queue.Get()), "Bind before explicit resize failed");
    auto binding = Association(native.chain.Get()); auto retained = HostQueue(fixture, native.chain.Get());
    const UINT masks[] { 1, 1 }; IUnknown* queues[] { replacement.Get(), replacement.Get() };
    Hr("Native ResizeBuffers1 explicit queues", native.chain->ResizeBuffers1(2, 80, 80, DXGI_FORMAT_UNKNOWN, 0, masks, queues));
    ComPtr<ID3D12CommandQueue> invalid;
    const auto result = binding->Resolve(reinterpret_cast<void**>(invalid.GetAddressOf()));
    Require(result == E_NOINTERFACE && !invalid, "Retained association resolved stale queue after successful explicit resize");
    Require(!Association(native.chain.Get(), false), "Explicit resize left association in native DXGI private data");
    SameObservation(Observe(native.chain.Get(), IID_ID3D12CommandQueue, nullptr, &fixture), Observe(native.chain.Get(), IID_ID3D12CommandQueue, original), "Explicit resize fallback");
    CopyRoundTrip(retained.Get()); CopyRoundTrip(replacement.Get());
    Event("resize", ",\"explicit_queue_success\":true,\"retained_binding_invalidated\":true,\"native_private_data_cleared\":true");
}

void ResizeFailure(NativeContext& context, Fixture& fixture)
{
    auto queue = context.Queue(); NativeChain native(context, queue.Get());
    Require(DanielSwapchainInterop::Bind(native.chain.Get(), queue.Get()), "Bind before failed resize test failed");
    auto binding = Association(native.chain.Get());
    ComPtr<ID3D12Resource> outstanding;
    Hr("Acquire backbuffer to force native resize failure", native.chain->GetBuffer(0, IID_PPV_ARGS(outstanding.GetAddressOf())));
    context.CheckDebug("before_expected_resize_failure");
    const UINT masks[] { 1, 1 }; IUnknown* queues[] { queue.Get(), queue.Get() };
    const auto failed = native.chain->ResizeBuffers1(2, 80, 80, DXGI_FORMAT_UNKNOWN, 0, masks, queues);
    Event("expected_api_failure", ",\"operation\":\"ResizeBuffers1 with retained backbuffer\",\"hresult\":" + Quote(Hex(failed)));
    Require(FAILED(failed), "Native resize unexpectedly succeeded with outstanding backbuffer");
    context.CheckDebug("expected_resize_failure", true); outstanding.Reset();
    BindingQueue(binding.Get(), queue.Get());
    Require(SameObject(HostQueue(fixture, native.chain.Get()).Get(), queue.Get()), "Failed resize invalidated still-current queue");
}

void ManualUnbind(NativeContext& context, Fixture& fixture)
{
    auto queue = context.Queue(); auto native = std::make_unique<NativeChain>(context, queue.Get());
    const auto original = OriginalGetDevice(native->chain.Get());
    Require(DanielSwapchainInterop::Bind(native->chain.Get(), queue.Get()), "Bind before private-data clear failed");
    auto retained = HostQueue(fixture, native->chain.Get());
    Hr("Native SetPrivateDataInterface(clear)", native->chain->SetPrivateDataInterface(AssociationId, nullptr));
    Require(!Association(native->chain.Get(), false), "Native private-data clear retained association");
    SameObservation(Observe(native->chain.Get(), IID_ID3D12CommandQueue, nullptr, &fixture), Observe(native->chain.Get(), IID_ID3D12CommandQueue, original), "Private-data clear fallback");
    queue.Reset(); native.reset(); CopyRoundTrip(retained.Get());
    Event("manual_unbind", ",\"native_private_data_clear\":true,\"resolved_com_reference_survived\":true,\"production_unbind_api_claimed\":false");
}

void NativePrivateDataClear(NativeContext& context)
{
    constexpr GUID key { 0x6bd15284, 0x9b18, 0x46c1, { 0x85, 0x79, 0x2c, 0xd6, 0x40, 0x5e, 0xba, 0x13 } };
    auto queue = context.Queue(); auto native = std::make_unique<NativeChain>(context, queue.Get());
    Hr("Probe SetPrivateDataInterface(queue)", native->chain->SetPrivateDataInterface(key, queue.Get()));
    auto first = ObservePrivateData(native->chain.Get(), key, "probe_interface_before_clear");
    Hr("Probe GetPrivateData stored interface", first.result);
    Require(first.bytes == sizeof(IUnknown*) && first.stored && SameObject(first.stored.Get(), queue.Get()), "Stored native interface differs from queue");
    ComPtr<ID3D12CommandQueue> retainedFirst;
    Hr("Probe retained queue QueryInterface", first.stored.As(&retainedFirst)); first.stored.Reset();
    Hr("Probe SetPrivateDataInterface(null)", native->chain->SetPrivateDataInterface(key, nullptr));
    auto interfaceCleared = ObservePrivateData(native->chain.Get(), key, "probe_after_interface_null");
    // Characterize returned size; do not predict an 8-byte or zero-byte form.
    const bool interfaceEmpty = (SUCCEEDED(interfaceCleared.result) || interfaceCleared.result == DXGI_ERROR_NOT_FOUND) && !interfaceCleared.stored;

    Hr("Probe restore interface before raw clear", native->chain->SetPrivateDataInterface(key, queue.Get()));
    auto second = ObservePrivateData(native->chain.Get(), key, "probe_raw_before_clear");
    Hr("Probe GetPrivateData restored interface", second.result);
    Require(second.bytes == sizeof(IUnknown*) && second.stored && SameObject(second.stored.Get(), queue.Get()), "Restored native interface differs from queue");
    ComPtr<ID3D12CommandQueue> retainedSecond;
    Hr("Probe second retained queue QueryInterface", second.stored.As(&retainedSecond)); second.stored.Reset();
    Hr("Probe SetPrivateData(size zero, null)", native->chain->SetPrivateData(key, 0, nullptr));
    auto rawCleared = ObservePrivateData(native->chain.Get(), key, "probe_after_zero_size_clear");
    const bool rawEmpty = (SUCCEEDED(rawCleared.result) || rawCleared.result == DXGI_ERROR_NOT_FOUND) && !rawCleared.stored;
    queue.Reset(); native.reset();
    CopyRoundTrip(retainedFirst.Get()); CopyRoundTrip(retainedSecond.Get());
    Event("native_private_data_clear", ",\"interface_clear_empty\":" + std::string(interfaceEmpty ? "true" : "false") +
          ",\"zero_size_clear_empty\":" + (rawEmpty ? "true" : "false") +
          ",\"both_retained_queue_copies_succeeded\":true,\"leak_freedom_claimed\":false,\"production_bind_called\":false");
    Require(interfaceEmpty && rawEmpty, "Native private-data clear retained an interface or returned an unexpected read error");
}

bool ObserveInvalidatedBinding(QueueBindingView* binding, const char* stage)
{
    ComPtr<ID3D12CommandQueue> queue;
    const auto result = binding->Resolve(reinterpret_cast<void**>(queue.GetAddressOf()));
    const bool invalid = result == E_NOINTERFACE && !queue;
    Event("retained_binding_observation", ",\"stage\":" + Quote(stage) + ",\"hresult\":" + Quote(Hex(result)) +
          ",\"pointer_null\":" + (queue ? "false" : "true") + ",\"invalidated\":" + (invalid ? "true" : "false"));
    return invalid;
}

bool ObserveOtherQueue(const Fixture& fixture, IDXGISwapChain3* chain, ID3D12CommandQueue* expected,
                       ComPtr<ID3D12CommandQueue>& queue, const char* stage)
{
    const auto result = fixture.getDevice(chain, &IID_ID3D12CommandQueue, reinterpret_cast<void**>(queue.GetAddressOf()));
    const bool same = SUCCEEDED(result) && queue && SameObject(queue.Get(), expected);
    Event("isolation_queue_observation", ",\"stage\":" + Quote(stage) + ",\"hresult\":" + Quote(Hex(result)) +
          ",\"pointer_null\":" + (queue ? "false" : "true") + ",\"creation_queue_identity_preserved\":" + (same ? "true" : "false"));
    return same;
}

void ResizeCancelIsolation(NativeContext& context, Fixture& fixture)
{
    auto queueA = context.Queue(); auto queueB = context.Queue(); auto replacement = context.Queue();
    NativeChain a(context, queueA.Get()), b(context, queueB.Get());
    Require(DanielSwapchainInterop::Bind(a.chain.Get(), queueA.Get()), "Isolation A Bind failed");
    Require(DanielSwapchainInterop::Bind(b.chain.Get(), queueB.Get()), "Isolation B Bind failed");
    auto retainedA = Association(a.chain.Get()); auto retainedB = HostQueue(fixture, b.chain.Get());
    Require(SameObject(retainedB.Get(), queueB.Get()), "Isolation initial B identity differs");
    const UINT masks[] { 1, 1 }; IUnknown* queues[] { replacement.Get(), replacement.Get() };
    Hr("Isolation A explicit ResizeBuffers1", a.chain->ResizeBuffers1(2, 80, 80, DXGI_FORMAT_UNKNOWN, 0, masks, queues));
    const bool aInvalid = ObserveInvalidatedBinding(retainedA.Get(), "A_after_resize_before_cancel");
    const auto cleared = ObservePrivateData(a.chain.Get(), AssociationId, "A_after_resize_before_cancel");
    (void)cleared; // Observe raw native representation; optional Association cannot gate this case.
    ComPtr<ID3D12CommandQueue> before;
    const bool beforeOk = ObserveOtherQueue(fixture, b.chain.Get(), queueB.Get(), before, "B_before_cancel");
    DanielSwapchainInterop::CancelPending(a.chain.Get());
    Event("cancel_pending_boundary", ",\"production_endpoint_called\":true,\"full_wrapper_executed\":false");
    ComPtr<ID3D12CommandQueue> after;
    const bool afterOk = ObserveOtherQueue(fixture, b.chain.Get(), queueB.Get(), after, "B_after_cancel");
    CopyRoundTrip(retainedB.Get());
    if (afterOk) CopyRoundTrip(after.Get());
    context.CheckDebug("resize_cancel_isolation_observed");
    Require(aInvalid, "A retained binding survived successful explicit resize");
    Require(beforeOk && afterOk, "CancelPending on resized A broke B host queue lookup");
}

void ResizeRepeatIsolation(NativeContext& context, Fixture& fixture)
{
    auto queueA = context.Queue(); auto queueB = context.Queue(); auto replacement = context.Queue();
    NativeChain a(context, queueA.Get()), b(context, queueB.Get());
    Require(DanielSwapchainInterop::Bind(a.chain.Get(), queueA.Get()), "Repeat isolation A Bind failed");
    Require(DanielSwapchainInterop::Bind(b.chain.Get(), queueB.Get()), "Repeat isolation B Bind failed");
    auto retainedA = Association(a.chain.Get()); auto retainedB = HostQueue(fixture, b.chain.Get());
    Require(SameObject(retainedB.Get(), queueB.Get()), "Repeat isolation initial B identity differs");
    const UINT masks[] { 1, 1 }; IUnknown* queues[] { replacement.Get(), replacement.Get() };
    Hr("Isolation A first explicit ResizeBuffers1", a.chain->ResizeBuffers1(2, 80, 80, DXGI_FORMAT_UNKNOWN, 0, masks, queues));
    const bool aInvalid = ObserveInvalidatedBinding(retainedA.Get(), "A_after_first_resize");
    const auto first = ObservePrivateData(a.chain.Get(), AssociationId, "A_before_second_resize"); (void)first;
    ComPtr<ID3D12CommandQueue> before;
    const bool beforeOk = ObserveOtherQueue(fixture, b.chain.Get(), queueB.Get(), before, "B_before_second_resize");
    Hr("Isolation A second explicit ResizeBuffers1", a.chain->ResizeBuffers1(2, 96, 96, DXGI_FORMAT_UNKNOWN, 0, masks, queues));
    const auto second = ObservePrivateData(a.chain.Get(), AssociationId, "A_after_second_resize"); (void)second;
    ComPtr<ID3D12CommandQueue> after;
    const bool afterOk = ObserveOtherQueue(fixture, b.chain.Get(), queueB.Get(), after, "B_after_second_resize");
    auto queueC = context.Queue(); NativeChain c(context, queueC.Get());
    const bool cBound = DanielSwapchainInterop::Bind(c.chain.Get(), queueC.Get());
    Event("isolation_new_bind", ",\"stage\":\"C_after_second_resize\",\"bound\":" + std::string(cBound ? "true" : "false"));
    ComPtr<ID3D12CommandQueue> resolvedC;
    const bool cOk = cBound && ObserveOtherQueue(fixture, c.chain.Get(), queueC.Get(), resolvedC, "C_after_bind");
    CopyRoundTrip(retainedB.Get());
    if (afterOk) CopyRoundTrip(after.Get());
    if (cOk) CopyRoundTrip(resolvedC.Get());
    context.CheckDebug("resize_repeat_isolation_observed");
    Require(aInvalid, "A retained binding survived first explicit resize");
    Require(beforeOk && afterOk && cOk, "Repeated explicit resize on A broke B host lookup or new C Bind");
}

void BeginControlledGate(const NativeFixture::InstallGateLease& gate)
{
    Event("pending_test_scope", ",\"controlled_atomic_gate\":true,\"gate_owned\":" + std::string(gate.Owns() ? "true" : "false") +
          ",\"concurrent_installer_executed\":false,\"full_wrapper_executed\":false,\"vendor_host_loaded\":false,\"production_cpp_included_unchanged\":true");
    Require(gate.Owns(), "Test could not acquire the actual production install gate");
    controlledAtomicGateUsed = true;
}

void ObserveBindResult(DanielSwapchainInterop::BindResult result, const char* stage)
{
    using Result = DanielSwapchainInterop::BindResult;
    const char* name = result == Result::Bound ? "Bound" : result == Result::RetryLater ? "RetryLater" :
                       result == Result::Rejected ? "Rejected" : "Unknown";
    Event("binding_result", ",\"stage\":" + Quote(stage) + ",\"result\":" + Quote(name) +
          ",\"enum_value\":" + std::to_string(static_cast<unsigned>(result)));
}

ComPtr<QueueBindingView> StartPending(NativeChain& native, ID3D12CommandQueue* queue)
{
    const auto initial = DanielSwapchainInterop::TryBind(native.chain.Get(), queue);
    ObserveBindResult(initial, "TryBind_held_gate");
    Require(initial == DanielSwapchainInterop::BindResult::RetryLater, "Held real gate must produce RetryLater");
    auto binding = Association(native.chain.Get());
    ComPtr<ID3D12CommandQueue> exposed;
    const auto result = binding->Resolve(reinterpret_cast<void**>(exposed.GetAddressOf()));
    Event("pending_binding_observation", ",\"stage\":\"before_gate_release\",\"hresult\":" + Quote(Hex(result)) +
          ",\"pointer_null\":" + (exposed ? "false" : "true"));
    Require(result == E_NOINTERFACE && !exposed, "Pending record exposed its creation queue before installation");
    return binding;
}

void PendingRetryPresent(NativeContext& context, Fixture& fixture)
{
    auto queue = context.Queue(); NativeChain native(context, queue.Get());
    Require(!Association(native.chain.Get(), false), "New pending test chain already has a binding");
    Event("first_present_sequence", ",\"stage\":\"created_before_pending_bind\",\"native_present_calls\":0,\"association_present\":false");
    NativeFixture::InstallGateLease gate; BeginControlledGate(gate);
    auto retained = StartPending(native, queue.Get());
    gate.Release();
    Event("install_gate", ",\"stage\":\"released_before_retry\",\"gate_owned\":" + std::string(gate.Owns() ? "true" : "false"));
    const auto retried = DanielSwapchainInterop::RetryPending(native.chain.Get());
    ObserveBindResult(retried, "RetryPending_released_gate");
    Require(retried == DanielSwapchainInterop::BindResult::Bound, "Released gate did not allow pending native binding");
    Require(SameObject(Association(native.chain.Get()).Get(), retained.Get()), "Retry replaced the pending association");
    BindingQueue(retained.Get(), queue.Get());
    Event("first_present_sequence", ",\"stage\":\"retried_bound_before_first_native_present\",\"native_present_calls\":0,\"association_present\":true");
    FirstPresentWithBinding(context, fixture, native, queue.Get(), retained.Get());
}

void PendingResizeCancel(NativeContext& context, Fixture& fixture)
{
    auto queueA = context.Queue(); auto replacement = context.Queue(); NativeChain a(context, queueA.Get());
    NativeFixture::InstallGateLease gate; BeginControlledGate(gate);
    auto retainedA = StartPending(a, queueA.Get());
    const UINT masks[] { 1, 1 }; IUnknown* queues[] { replacement.Get(), replacement.Get() };
    Hr("Pending A real explicit ResizeBuffers1", a.chain->ResizeBuffers1(2, 80, 80, DXGI_FORMAT_UNKNOWN, 0, masks, queues));
    // No successful Bind precedes this resize in this isolated process. Check
    // the actual record instead of assuming anything about native vtable sharing.
    Require(SameObject(Association(a.chain.Get()).Get(), retainedA.Get()), "Real resize retired pending record before CancelPending boundary");
    Event("pending_resize_boundary", ",\"association_identity_preserved\":true,\"full_wrapper_executed\":false");
    DanielSwapchainInterop::CancelPending(a.chain.Get());
    Event("cancel_pending_boundary", ",\"production_endpoint_called\":true,\"full_wrapper_executed\":false");
    gate.Release();
    Event("install_gate", ",\"stage\":\"released_after_cancel\",\"gate_owned\":" + std::string(gate.Owns() ? "true" : "false"));
    const auto retried = DanielSwapchainInterop::RetryPending(a.chain.Get());
    ObserveBindResult(retried, "RetryPending_after_resize_cancel");
    // Public retry can reject solely because metadata was detached. The retained
    // record itself must also reject, regardless of its private-data storage.
    const auto retainedRetry = retainedA->Retry(a.chain.Get());
    ObserveBindResult(retainedRetry, "RetainedRetry_after_resize_cancel");
    const bool oldInvalid = ObserveInvalidatedBinding(retainedA.Get(), "pending_A_after_resize_cancel_retry");
    // Bind B only now: a preceding B Bind could also hook A's native vtable and
    // let the resize hook hide a broken CancelPending implementation.
    auto queueB = context.Queue(); NativeChain b(context, queueB.Get());
    const bool bBound = DanielSwapchainInterop::Bind(b.chain.Get(), queueB.Get());
    Event("isolation_new_bind", ",\"stage\":\"B_after_pending_cancel\",\"bound\":" + std::string(bBound ? "true" : "false"));
    ComPtr<ID3D12CommandQueue> resolvedB;
    const bool bOk = bBound && ObserveOtherQueue(fixture, b.chain.Get(), queueB.Get(), resolvedB, "B_after_pending_cancel_bind");
    if (bOk) CopyRoundTrip(resolvedB.Get());
    context.CheckDebug("pending_resize_cancel_observed");
    Require(retried == DanielSwapchainInterop::BindResult::Rejected, "Canceled pending association was retried or revived");
    Require(retainedRetry == DanielSwapchainInterop::BindResult::Rejected, "Retained canceled record was retried or revived");
    Require(oldInvalid, "Canceled pending record exposed its old creation queue");
    Require(bOk, "Pending cancellation closed an independent B binding or queue lookup");
}
}

int wmain(int argc, wchar_t** argv)
{
    std::setvbuf(stdout, nullptr, _IONBF, 0); SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
    std::string name = argc > 1 ? Utf8(argv[1]) : "missing";
    DWORD session = 0; ProcessIdToSessionId(GetCurrentProcessId(), &session);
    Event("scope", ",\"case\":" + Quote(name) + ",\"source_commit\":\"59b2160d596caa6050e85a92b13043108a278688\",\"native_windows\":true,\"process_session\":" +
          std::to_string(session) + ",\"host_is_fixture_dll\":true,\"vendor_host_loaded\":false,\"full_product_executed\":false,\"frame_generation_executed\":false,\"physical_gpu_executed\":false");
    bool passed = false;
    try
    {
        Require(argc == 3, "Usage: native_driver.exe CASE ABSOLUTE_FIXTURE_DLL"); Fixture fixture(argv[2]);
        if (name == "bootstrap-abi") BootstrapContract(fixture);
        else
        {
            NativeContext context;
            if (name == "native-binding") NativeBinding(context, fixture);
            else if (name == "native-private-data-clear") NativePrivateDataClear(context);
            else if (name == "selection-input") SelectionInput(context, fixture);
            else if (name == "rebind-lifetime") Lifetime(context, fixture);
            else if (name == "resize-implicit") ResizeImplicit(context, fixture);
            else if (name == "resize-explicit") ResizeExplicit(context, fixture);
            else if (name == "resize-failure") ResizeFailure(context, fixture);
            else if (name == "manual-unbind") ManualUnbind(context, fixture);
            else if (name == "resize-cancel-isolation") ResizeCancelIsolation(context, fixture);
            else if (name == "resize-repeat-isolation") ResizeRepeatIsolation(context, fixture);
            else if (name == "pending-retry-present") PendingRetryPresent(context, fixture);
            else if (name == "pending-resize-cancel") PendingResizeCancel(context, fixture);
            else throw std::runtime_error("Unknown test case");
            context.CheckDebug("case_complete");
        }
        passed = true;
    }
    catch (const std::exception& error) { Event("failure", ",\"message\":" + Quote(error.what())); }
    Event("final", ",\"case\":" + Quote(name) + ",\"pass\":" + (passed ? "true" : "false") + ",\"native_windows_executed\":true,\"warp_adapter_observed\":" +
          (warpObserved ? "true" : "false") + ",\"warp_copy_executed\":" + (commandCopyExecuted ? "true" : "false") + ",\"debug_layer_enabled\":" +
          (debugEnabled ? "true" : "false") + ",\"d3d12_debug_layer_enabled\":" + (debugEnabled ? "true" : "false") +
          ",\"dxgi_factory_debug_requested\":" + (dxgiFactoryDebugRequested ? "true" : "false") +
          ",\"dxgi_factory_debug_accepted\":" + (dxgiFactoryDebugAccepted ? "true" : "false") +
          ",\"d3d12_info_queue_available\":" + (d3d12InfoQueueAvailable ? "true" : "false") +
          ",\"dxgi_info_queue_available\":" + (dxgiInfoQueueAvailable ? "true" : "false") +
          ",\"first_native_present_called\":" + (firstNativePresentCalled ? "true" : "false") +
          ",\"first_native_present_hresult\":" + (firstNativePresentCalled ? Quote(Hex(firstNativePresentResult)) : "null") +
          ",\"first_native_present_s_ok\":" + (firstNativePresentCalled && firstNativePresentResult == S_OK ? "true" : "false") +
          ",\"first_native_present_occluded\":" + (firstNativePresentCalled && firstNativePresentResult == DXGI_STATUS_OCCLUDED ? "true" : "false") +
          ",\"binding_survived_first_present\":" + (bindingSurvivedFirstPresent ? "true" : "false") +
          ",\"controlled_atomic_gate_used\":" + (controlledAtomicGateUsed ? "true" : "false") +
          ",\"concurrent_installer_executed\":false,\"full_wrapper_executed\":false" +
          ",\"displayed_frame_observed\":false,\"vendor_evaluate_executed\":false" +
          ",\"real_vendor_host_loaded\":false,\"frame_generation_executed\":false,\"physical_gpu_executed\":false");
    return passed ? 0 : 1;
}
