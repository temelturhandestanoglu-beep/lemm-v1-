// Native test utility. The five lifetime methods are generated without source edits.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d12.h>
#include <d3d12sdklayers.h>
#include <dxgi1_6.h>
#include <wrl/client.h>
#include <array>
#include <atomic>
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <optional>
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>
#include "build_identity.h"
#include "production/FrameProvenance.h"

using Microsoft::WRL::ComPtr;
// The standalone WARP probe has no game-host journal. Forward each real D3D
// operation exactly once at the same lexical boundary as the extracted source.
enum class GuideDetail {
    PostWait, PostFenceRead, PostFenceArm, PostFenceWait,
    FrameFenceRead, FrameFenceArm, FrameFenceWait, ReleaseBackBuffer
};
namespace GuideProgress {
struct Scope { explicit Scope(GuideDetail) noexcept {} };
template<class Function> decltype(auto) Call(GuideDetail, Function&& call) {
    return std::forward<Function>(call)();
}
}


static void Require(bool condition, const char* message)
{
    if (!condition) throw std::runtime_error(message);
}
static void Check(HRESULT result, const char* message)
{
    if (FAILED(result)) {
        std::ostringstream error;
        error << message << " HRESULT=0x" << std::hex << static_cast<unsigned long>(result);
        throw std::runtime_error(error.str());
    }
}
static std::uint64_t NowUs()
{
    static const auto origin = [] { LARGE_INTEGER value{}; QueryPerformanceCounter(&value); return value.QuadPart; }();
    static const auto frequency = [] { LARGE_INTEGER value{}; QueryPerformanceFrequency(&value); return value.QuadPart; }();
    LARGE_INTEGER value{};
    QueryPerformanceCounter(&value);
    return static_cast<std::uint64_t>((value.QuadPart - origin) * 1000000 / frequency);
}
static const char* Bool(bool value) { return value ? "true" : "false"; }
template<class T> static std::uintptr_t Identity(T* pointer) { return reinterpret_cast<std::uintptr_t>(pointer); }

struct Writer
{
    std::ofstream stream;
    unsigned sequence = 0;
    explicit Writer(const std::string& file) : stream(file, std::ios::binary | std::ios::trunc)
    { Require(stream.good(), "cannot open event output"); }
    void Emit(const std::string& body)
    {
        stream << "{\"seq\":" << sequence++ << ",\"qpcUs\":" << NowUs() << ',' << body << "}\n";
        stream.flush();
        Require(stream.good(), "event output failed");
    }
};

struct EventAudit
{
    unsigned created = 0, waited = 0, closed = 0;
    DWORD milliseconds = 0;
    long result = -1;
    bool injected = false;
};
static thread_local EventAudit eventAudit;
static thread_local bool injectEarlyWake = false;

static HANDLE ProbeCreateEventW(LPSECURITY_ATTRIBUTES attributes, BOOL manual, BOOL initial, LPCWSTR name)
{
    const auto handle = ::CreateEventW(attributes, manual, initial, name);
    Require(handle != nullptr, "real CreateEventW failed");
    ++eventAudit.created;
    return handle;
}
static DWORD ProbeWaitForSingleObject(HANDLE handle, DWORD milliseconds)
{
    ++eventAudit.waited;
    eventAudit.milliseconds = milliseconds;
    if (injectEarlyWake) {
        // Deliberately signal this real event while the real D3D12 fence is pending.
        Require(::SetEvent(handle) != FALSE, "controlled early SetEvent failed");
        eventAudit.injected = true;
        injectEarlyWake = false;
    }
    const auto result = ::WaitForSingleObject(handle, milliseconds);
    eventAudit.result = static_cast<long>(result);
    return result;
}
static BOOL ProbeCloseHandle(HANDLE handle)
{
    const auto result = ::CloseHandle(handle);
    Require(result != FALSE, "real CloseHandle failed");
    ++eventAudit.closed;
    return result;
}

// This observer still owns and releases an actual native COM reference. The
// counter means non-empty lease releases, not physical GPU allocation destruction.
struct ResourceLease
{
    ComPtr<ID3D12Resource> resource;
    unsigned releases = 0;
    explicit operator bool() const { return resource.Get() != nullptr; }
    ID3D12Resource* Get() const { return resource.Get(); }
    void Reset()
    {
        if (resource) {
            ++releases;
            resource.Reset();
        }
    }
};

static std::string status;
struct Context
{
    unsigned id;
    ComPtr<ID3D12Fence> fence, postFence;
    UINT64 serial = 1, postSerial = 0;
    ResourceLease heldBack, postFrame, postTarget, postMotion, postDepth;
    bool stopped = false, timedOut = false, resizeMissed = false;
    bool frameSubmissionUnconfirmed = false, postSubmissionUnconfirmed = false;
    unsigned resetSizeCalls = 0;
    Context(unsigned identity, ID3D12Device* device) : id(identity)
    { Check(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence)), "main fence"); }
    void ResetSize()
    {
        ++resetSizeCalls;
        throw std::runtime_error("ResetSize is deliberately outside this native probe");
    }
    unsigned PostHeld() const
    { return unsigned(bool(postFrame)) + unsigned(bool(postTarget)) + unsigned(bool(postMotion)) + unsigned(bool(postDepth)); }
    unsigned PostReleases() const
    { return postFrame.releases + postTarget.releases + postMotion.releases + postDepth.releases; }

#define CreateEventW ProbeCreateEventW
#define WaitForSingleObject ProbeWaitForSingleObject
#define CloseHandle ProbeCloseHandle
#define LOG_WARN(...) ((void)0)
#include "production_methods.inl"
#undef LOG_WARN
#undef CloseHandle
#undef WaitForSingleObject
#undef CreateEventW
};

static void WaitReal(ID3D12Fence* fence, UINT64 target, DWORD milliseconds = 10000)
{
    const auto before = fence->GetCompletedValue();
    Require(before != UINT64_MAX, "removed device before native wait");
    if (before >= target) return;
    const auto done = ::CreateEventW(nullptr, FALSE, FALSE, nullptr);
    Require(done != nullptr, "fixture event creation failed");
    const auto registered = fence->SetEventOnCompletion(target, done);
    if (FAILED(registered)) {
        ::CloseHandle(done);
        Check(registered, "fixture fence registration");
    }
    const auto result = ::WaitForSingleObject(done, milliseconds);
    ::CloseHandle(done);
    const auto after = fence->GetCompletedValue();
    Require(result == WAIT_OBJECT_0 && after != UINT64_MAX && after >= target, "real GPU completion timed out");
}

struct Device
{
    ComPtr<IDXGIFactory4> factory;
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12InfoQueue1> info;
    std::atomic<unsigned> callbackSerious{0};
    DWORD cookie = 0;
    bool callbackRegistered = false, filterVerified = false, software = false;

    static void CALLBACK Message(D3D12_MESSAGE_CATEGORY, D3D12_MESSAGE_SEVERITY severity,
                                  D3D12_MESSAGE_ID, LPCSTR text, void* context)
    {
        if (severity == D3D12_MESSAGE_SEVERITY_CORRUPTION || severity == D3D12_MESSAGE_SEVERITY_ERROR) {
            ++static_cast<Device*>(context)->callbackSerious;
            std::cerr << "D3D12 serious: " << text << '\n';
        }
    }
    Device()
    {
        ComPtr<ID3D12Debug> debug;
        Check(D3D12GetDebugInterface(IID_PPV_ARGS(&debug)), "D3D12 debug interface required");
        debug->EnableDebugLayer();
        Check(CreateDXGIFactory2(DXGI_CREATE_FACTORY_DEBUG, IID_PPV_ARGS(&factory)), "DXGI factory");
        ComPtr<IDXGIAdapter1> adapter;
        Check(factory->EnumWarpAdapter(IID_PPV_ARGS(&adapter)), "WARP adapter");
        DXGI_ADAPTER_DESC1 description{};
        Check(adapter->GetDesc1(&description), "WARP adapter description");
        software = (description.Flags & DXGI_ADAPTER_FLAG_SOFTWARE) != 0;
        Require(software, "the probe requires a software WARP adapter");
        Check(D3D12CreateDevice(adapter.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&device)), "WARP device");
        Check(device.As(&info), "D3D12 live info queue required");
        const D3D12_MESSAGE_SEVERITY severities[] = {D3D12_MESSAGE_SEVERITY_CORRUPTION, D3D12_MESSAGE_SEVERITY_ERROR};
        D3D12_INFO_QUEUE_FILTER filter{};
        filter.AllowList.NumSeverities = 2;
        filter.AllowList.pSeverityList = const_cast<D3D12_MESSAGE_SEVERITY*>(severities);
        // The Windows debug runtime initially denies INFO messages. Establish
        // this fixture's exact filter without clearing any stored diagnostics.
        info->ClearStorageFilter();
        Check(info->AddStorageFilterEntries(&filter), "serious storage filter");
        Check(info->SetMessageCountLimit(256), "diagnostic message limit");
        SIZE_T size = 0;
        Check(info->GetStorageFilter(nullptr, &size), "filter size");
        std::vector<unsigned char> buffer(size);
        auto* actual = reinterpret_cast<D3D12_INFO_QUEUE_FILTER*>(buffer.data());
        Check(info->GetStorageFilter(actual, &size), "filter readback");
        filterVerified = actual->AllowList.NumSeverities == 2 && actual->AllowList.NumCategories == 0 &&
                         actual->AllowList.NumIDs == 0 && actual->DenyList.NumSeverities == 0 &&
                         actual->DenyList.NumCategories == 0 && actual->DenyList.NumIDs == 0 &&
                         actual->AllowList.pSeverityList[0] == severities[0] && actual->AllowList.pSeverityList[1] == severities[1];
        Require(filterVerified, "storage filter did not match requested serious severities");
        // Register last: if earlier construction throws, there is no callback
        // referring to members of an incompletely constructed Device.
        Check(info->RegisterMessageCallback(Message, D3D12_MESSAGE_CALLBACK_IGNORE_FILTERS, this, &cookie), "live diagnostic callback");
        callbackRegistered = true;
    }
    ~Device()
    {
        if (callbackRegistered) info->UnregisterMessageCallback(cookie);
    }
    void Audit(Writer& writer)
    {
        const auto stored = info->GetNumStoredMessages();
        Require(info->GetNumStoredMessagesAllowedByRetrievalFilter() == stored,
                "retrieval filter hides diagnostic messages");
        UINT64 serious = 0;
        for (UINT64 index = 0; index < stored; ++index) {
            SIZE_T bytes = 0;
            Check(info->GetMessage(index, nullptr, &bytes), "diagnostic message size");
            std::vector<unsigned char> buffer(bytes);
            auto* message = reinterpret_cast<D3D12_MESSAGE*>(buffer.data());
            Check(info->GetMessage(index, message, &bytes), "diagnostic message readback");
            if (message->Severity == D3D12_MESSAGE_SEVERITY_CORRUPTION ||
                message->Severity == D3D12_MESSAGE_SEVERITY_ERROR) ++serious;
        }
        const auto discarded = info->GetNumMessagesDiscardedByMessageCountLimit();
        const auto removed = device->GetDeviceRemovedReason();
        std::ostringstream row;
        row << "\"event\":\"diagnostics\",\"seriousStored\":" << serious
            << ",\"discarded\":" << discarded << ",\"callbackSerious\":" << callbackSerious.load()
            << ",\"filterVerified\":" << Bool(filterVerified)
            << ",\"afterContextsDestroyed\":true,\"deviceRemovedReason\":" << static_cast<long>(removed);
        writer.Emit(row.str());
        Require(serious == 0 && discarded == 0 && callbackSerious == 0 && removed == S_OK, "native diagnostic acceptance failed");
    }
};

static ComPtr<ID3D12Resource> Buffer(ID3D12Device* device, UINT64 bytes, D3D12_HEAP_TYPE heap,
                                    D3D12_RESOURCE_STATES state)
{
    D3D12_HEAP_PROPERTIES properties{};
    properties.Type = heap;
    properties.CreationNodeMask = properties.VisibleNodeMask = 1;
    D3D12_RESOURCE_DESC description{};
    description.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER;
    description.Width = bytes;
    description.Height = 1;
    description.DepthOrArraySize = description.MipLevels = 1;
    description.SampleDesc.Count = 1;
    description.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
    ComPtr<ID3D12Resource> result;
    Check(device->CreateCommittedResource(&properties, D3D12_HEAP_FLAG_NONE, &description, state,
                                         nullptr, IID_PPV_ARGS(&result)), "native buffer");
    return result;
}

struct Work
{
    Context& context;
    ComPtr<ID3D12CommandQueue> queue;
    ComPtr<ID3D12CommandAllocator> allocator;
    ComPtr<ID3D12GraphicsCommandList> commands;
    ComPtr<ID3D12Fence> gate;
    ComPtr<ID3D12Resource> readback;
    bool post, submitted = false;
    unsigned copies;

    Work(ID3D12Device* device, Context& owner, bool isPost, bool gated, std::uint32_t seed)
        : context(owner), post(isPost), copies(isPost ? 4u : 1u)
    {
        D3D12_COMMAND_QUEUE_DESC description{};
        description.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
        Check(device->CreateCommandQueue(&description, IID_PPV_ARGS(&queue)), "native queue");
        Check(device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&allocator)), "allocator");
        Check(device->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, allocator.Get(), nullptr,
                                       IID_PPV_ARGS(&commands)), "command list");
        if (gated) Check(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&gate)), "gate fence");
        if (post) {
            Check(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&context.postFence)), "post fence");
            context.postSerial = 1;
        }
        const unsigned wordsPerSource = post ? 16u : 64u;
        const UINT64 sourceBytes = UINT64(wordsPerSource) * sizeof(std::uint32_t);
        ResourceLease* leases[] = {&context.postFrame, &context.postTarget, &context.postMotion, &context.postDepth};
        std::vector<ComPtr<ID3D12Resource>> uploads;
        for (unsigned sourceIndex = 0; sourceIndex < copies; ++sourceIndex) {
            auto upload = Buffer(device, sourceBytes, D3D12_HEAP_TYPE_UPLOAD, D3D12_RESOURCE_STATE_GENERIC_READ);
            auto source = Buffer(device, sourceBytes, D3D12_HEAP_TYPE_DEFAULT, D3D12_RESOURCE_STATE_COPY_DEST);
            void* pointer = nullptr;
            D3D12_RANGE empty{0, 0};
            Check(upload->Map(0, &empty, &pointer), "upload map");
            auto* words = static_cast<std::uint32_t*>(pointer);
            for (unsigned index = 0; index < wordsPerSource; ++index) words[index] = seed + sourceIndex * 256u + index;
            const D3D12_RANGE written{0, static_cast<SIZE_T>(sourceBytes)};
            upload->Unmap(0, &written);
            commands->CopyBufferRegion(source.Get(), 0, upload.Get(), 0, sourceBytes);
            D3D12_RESOURCE_BARRIER barrier{};
            barrier.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
            barrier.Transition.pResource = source.Get();
            barrier.Transition.StateBefore = D3D12_RESOURCE_STATE_COPY_DEST;
            barrier.Transition.StateAfter = D3D12_RESOURCE_STATE_COPY_SOURCE;
            barrier.Transition.Subresource = D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES;
            commands->ResourceBarrier(1, &barrier);
            if (post) leases[sourceIndex]->resource = std::move(source);
            else context.heldBack.resource = std::move(source);
            uploads.push_back(std::move(upload));
        }
        Check(commands->Close(), "initialization list close");
        ComPtr<ID3D12Fence> initialized;
        Check(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&initialized)), "initialization fence");
        ID3D12CommandList* initialization[] = {commands.Get()};
        queue->ExecuteCommandLists(1, initialization);
        try {
            Check(queue->Signal(initialized.Get(), 1), "initialization signal");
            WaitReal(initialized.Get(), 1);
        } catch (const std::exception& error) {
            // Work is not fully constructed, so ~Work cannot guard this path.
            // Terminate while uploads, allocator, list and leases are all still
            // in this scope; stack unwinding would release possibly live inputs.
            std::cerr << "unconfirmed initialization was retained: " << error.what() << '\n';
            std::_Exit(3);
        }
        // This drain is setup only. No targeted lifetime method has run and the
        // separately gated workload below has not been submitted yet.
        Check(allocator->Reset(), "initialization allocator reset");
        Check(commands->Reset(allocator.Get(), nullptr), "copy list reset");
        readback = Buffer(device, 256, D3D12_HEAP_TYPE_READBACK, D3D12_RESOURCE_STATE_COPY_DEST);
        if (post) {
            context.heldBack.resource = context.postFrame.resource;
            Check(queue->Signal(context.fence.Get(), 1), "completed main signal before post");
            WaitReal(context.fence.Get(), 1);
        }
        for (unsigned sourceIndex = 0; sourceIndex < copies; ++sourceIndex) {
            auto* source = post ? leases[sourceIndex]->Get() : context.heldBack.Get();
            commands->CopyBufferRegion(readback.Get(), sourceIndex * sourceBytes, source, 0, sourceBytes);
        }
        Check(commands->Close(), "target list close");
    }
    ID3D12Fence* Cover() const { return post ? context.postFence.Get() : context.fence.Get(); }
    void Submit(Writer& writer, const char* name)
    {
        if (gate) Check(queue->Wait(gate.Get(), 1), "actual queue gate wait");
        ID3D12CommandList* list[] = {commands.Get()};
        queue->ExecuteCommandLists(1, list);
        submitted = true;
        Check(queue->Signal(Cover(), 1), "covering fence signal");
        // Deliberately no drain. Every pending observation below sees this
        // executed resource-using command list behind an unopened native gate.
        std::ostringstream row;
        row << "\"event\":\"submission\",\"case\":\"" << name << "\",\"context\":" << context.id
            << ",\"queue\":" << Identity(queue.Get()) << ",\"mainFence\":" << Identity(context.fence.Get())
            << ",\"postFence\":" << Identity(context.postFence.Get()) << ",\"gate\":" << Identity(gate.Get())
            << ",\"copies\":" << copies << ",\"target\":1,\"completed\":" << Cover()->GetCompletedValue()
            << ",\"gateValue\":" << (gate ? gate->GetCompletedValue() : 0);
        writer.Emit(row.str());
    }
    void Open(Writer& writer, const char* name)
    {
        Require(gate.Get() != nullptr, "missing workload gate");
        const auto before = gate->GetCompletedValue();
        const auto pending = Cover()->GetCompletedValue();
        Require(before == 0 && pending == 0, "pending precondition lost before gate opening");
        Check(gate->Signal(1), "controlled CPU gate signal");
        std::ostringstream row;
        row << "\"event\":\"gate_open\",\"case\":\"" << name << "\",\"before\":" << before
            << ",\"after\":" << gate->GetCompletedValue() << ",\"completedBefore\":" << pending << ",\"target\":1";
        writer.Emit(row.str());
    }
    void Complete() { WaitReal(Cover(), 1); }
    void Readback(Writer& writer, const char* name)
    {
        Require(Cover()->GetCompletedValue() == 1, "readback before actual covering completion");
        void* pointer = nullptr;
        const D3D12_RANGE readable{0, 256};
        Check(readback->Map(0, &readable, &pointer), "readback map");
        const auto* words = static_cast<const std::uint32_t*>(pointer);
        std::ostringstream row;
        row << "\"event\":\"readback\",\"case\":\"" << name << "\",\"words\":[";
        for (unsigned index = 0; index < 64; ++index) { if (index) row << ','; row << words[index]; }
        row << ']';
        const D3D12_RANGE written{0, 0};
        readback->Unmap(0, &written);
        writer.Emit(row.str());
    }
    ~Work()
    {
        if (!submitted) return;
        try {
            // Failure cleanup must also open the real gate before waiting. It
            // happens after observations, never before tested retirement calls.
            if (gate) Check(gate->Signal(1), "cleanup gate release");
            WaitReal(Cover(), 1);
        } catch (const std::exception& error) {
            std::cerr << "unsafe cleanup was stopped: " << error.what() << '\n';
            std::_Exit(3); // retain driver-owned objects until process teardown
        }
    }
};

template<class Function>
static void Observe(Writer& writer, const char* name, const char* step, Context& context,
                    Work& work, const char* method, Function operation, bool earlyWake = false,
                    const Context* other = nullptr)
{
    eventAudit = {};
    injectEarlyWake = earlyWake;
    const auto begin = NowUs();
    const std::optional<bool> result = operation();
    const auto elapsed = NowUs() - begin;
    injectEarlyWake = false;
    std::ostringstream row;
    row << "\"event\":\"state\",\"case\":\"" << name << "\",\"step\":\"" << step
        << "\",\"context\":" << context.id << ",\"method\":\"" << method << "\",\"result\":"
        << (result.has_value() ? Bool(*result) : "null")
        << ",\"mainTarget\":" << context.serial << ",\"mainCompleted\":" << context.fence->GetCompletedValue()
        << ",\"postTarget\":" << context.postSerial << ",\"postCompleted\":" << (context.postFence ? context.postFence->GetCompletedValue() : 0)
        << ",\"gateValue\":" << (work.gate ? work.gate->GetCompletedValue() : 0)
        << ",\"held\":" << Bool(bool(context.heldBack)) << ",\"heldReleases\":" << context.heldBack.releases
        << ",\"postHeld\":" << context.PostHeld() << ",\"postReleases\":" << context.PostReleases()
        << ",\"stopped\":" << Bool(context.stopped) << ",\"timedOut\":" << Bool(context.timedOut)
        << ",\"resetSizeCalls\":" << context.resetSizeCalls
        << ",\"waitMs\":" << eventAudit.milliseconds << ",\"created\":" << eventAudit.created
        << ",\"waited\":" << eventAudit.waited << ",\"closed\":" << eventAudit.closed
        << ",\"waitResult\":" << eventAudit.result << ",\"injected\":" << Bool(eventAudit.injected)
        << ",\"elapsedUs\":" << elapsed;
    if (other) {
        row << ",\"otherContext\":" << other->id << ",\"otherMainTarget\":" << other->serial
            << ",\"otherMainCompleted\":" << other->fence->GetCompletedValue()
            << ",\"otherHeld\":" << Bool(bool(other->heldBack)) << ",\"otherHeldReleases\":" << other->heldBack.releases;
    }
    writer.Emit(row.str());
}

int main(int argc, char** argv)
{
    try {
        std::string events, manifest;
        Require(argc == 5, "usage: pending-gpu.exe --events PATH --manifest-sha SHA256");
        for (int index = 1; index < argc; index += 2) {
            const std::string key = argv[index];
            if (key == "--events") events = argv[index + 1];
            else if (key == "--manifest-sha") manifest = argv[index + 1];
            else throw std::runtime_error("unknown argument");
        }
        Require(!events.empty() && manifest.size() == 64 && manifest.find_first_not_of("0123456789abcdef") == std::string::npos,
                "missing output or invalid manifest SHA256");
        Writer writer(events);
        Device device;
        writer.Emit(std::string("\"event\":\"begin\",\"schema\":1,\"windows\":true,\"warp\":true,") +
                    "\"privateHost\":false,\"actualGame\":false,\"physicalGpu\":false,\"debugLayer\":true,\"softwareAdapter\":true," +
                    "\"resetSizeMode\":\"fail-fast-unreached\",\"eventMode\":\"real-win32-controlled-wake\"," +
                    "\"leaseMode\":\"real-com-observed-reset\",\"revision\":\"" + kProductionRevision +
                    "\",\"sourceSha256\":\"" + kProductionSourceSha256 + "\",\"manifestSha256\":\"" + manifest + "\"");
        {
            Context main(1, device.device.Get()), independent(2, device.device.Get()), post(3, device.device.Get());
            Work a(device.device.Get(), main, false, true, 0x13570000);
            Work b(device.device.Get(), independent, false, false, 0x24680000);
            Work p(device.device.Get(), post, true, true, 0x35790000);
            a.Submit(writer, "main");
            Observe(writer, "main", "ready", main, a, "setup", [] { return std::optional<bool>{}; });
            Observe(writer, "main", "wait0", main, a, "WaitForFrame", [&] { return main.WaitForFrame(0); });
            Observe(writer, "main", "release0", main, a, "ReleaseBackBuffer", [&] { main.ReleaseBackBuffer(0); return std::optional<bool>{}; });
            Observe(writer, "main", "resume_pending", main, a, "Resume", [&] { return main.Resume(); });
            Observe(writer, "main", "timeout", main, a, "WaitForFrame", [&] { return main.WaitForFrame(20); });
            Observe(writer, "main", "spurious", main, a, "WaitForFrame", [&] { return main.WaitForFrame(20); }, true);
            b.Submit(writer, "independent");
            b.Complete();
            Observe(writer, "independent", "release_done", independent, b, "ReleaseBackBuffer", [&] { independent.ReleaseBackBuffer(0); return std::optional<bool>{}; }, false, &main);
            b.Readback(writer, "independent");
            a.Open(writer, "main");
            a.Complete();
            Observe(writer, "main", "resume_done", main, a, "Resume", [&] { return main.Resume(); });
            Observe(writer, "main", "wait_done", main, a, "WaitForFrame", [&] { return main.WaitForFrame(0); });
            Observe(writer, "main", "resume_again", main, a, "Resume", [&] { return main.Resume(); });
            a.Readback(writer, "main");

            p.Submit(writer, "post");
            Observe(writer, "post", "ready", post, p, "setup", [] { return std::optional<bool>{}; });
            Observe(writer, "post", "wait_post0", post, p, "WaitForPost", [&] { return post.WaitForPost(0); });
            Observe(writer, "post", "wait_frame0", post, p, "WaitForFrame", [&] { return post.WaitForFrame(0); });
            Observe(writer, "post", "release0", post, p, "ReleaseBackBuffer", [&] { post.ReleaseBackBuffer(0); return std::optional<bool>{}; });
            Observe(writer, "post", "resume_pending", post, p, "Resume", [&] { return post.Resume(); });
            Observe(writer, "post", "timeout", post, p, "WaitForFrame", [&] { return post.WaitForFrame(20); });
            Observe(writer, "post", "spurious", post, p, "WaitForPost", [&] { return post.WaitForPost(20); }, true);
            p.Open(writer, "post");
            p.Complete();
            Observe(writer, "post", "wait_post_done", post, p, "WaitForPost", [&] { return post.WaitForPost(0); });
            Observe(writer, "post", "resume_done", post, p, "Resume", [&] { return post.Resume(); });
            Observe(writer, "post", "wait_done", post, p, "WaitForFrame", [&] { return post.WaitForFrame(0); });
            Observe(writer, "post", "resume_again", post, p, "Resume", [&] { return post.Resume(); });
            p.Readback(writer, "post");
        }
        device.Audit(writer);
        writer.Emit("\"event\":\"end\",\"completedCases\":3");
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "pending GPU probe failed: " << error.what() << '\n';
        return 1;
    }
}
