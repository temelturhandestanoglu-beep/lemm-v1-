#pragma once
#include "CommandListProxy.h"
#include <misc/CheckedHookTransaction.h>
#include "SubmissionTls.h"
#include <detours/detours.h>
#include <atomic>
#include <intrin.h>
#include <mutex>

// G1 Create/Execute wrap for lmxxf submission.
// Default: disarmed. Product must not call Arm until G1/P3 gates.
// Harness arms on a test device/queue, then uses ordinary CreateCommandList /
// ExecuteCommandLists so the Detours path matches the game.
namespace DlssNr::Submission::Hooks
{
// The public submission callback receives the logical game list explicitly.
// LogicalList's lower-level callback remains queue/context only.
using BetweenFn = void (*)(ID3D12CommandQueue*, ID3D12CommandList*, void*);
struct BetweenState
{
    BetweenFn fn = nullptr;
    void* ctx = nullptr;
};

inline std::mutex g_mu;
inline std::atomic<bool> g_armed { false };
inline std::atomic<bool> g_expandEnabled { false };
// Product: ProxyWrap starts OFF; swapchain ctor enables it (Streamline-safe). Harness: SetProxyWrap(true) after Arm.
// Harnesses can SetProxyWrap(true) after Arm.
inline std::atomic<bool> g_proxyWrap { false };
// Games can retain lists created before the first swapchain (UE, KCD2's CryEngine). Wrap only calls from the host
// executable, or the game module that created the device, during boot; Streamline and vendor modules stay native.
inline std::atomic<bool> g_earlyExeWrap { false };
inline std::atomic<HMODULE> g_deviceModule { nullptr };
inline std::atomic<uint32_t> g_earlyWrappedLists { 0 };
inline std::atomic<bool> g_wrapOpenLists { false };
inline std::recursive_mutex& g_executeMu = DlssNr::Submission::g_submissionMutex104;
inline BetweenFn g_between = nullptr;
inline void* g_betweenCtx = nullptr;
// g_onListRecycled, which a proxy calls once its recording can never be executed (a successful Reset, its final
// Release), is defined in CommandListProxy.h: the proxy needs it, and this header includes that one.

using PFN_CreateCommandList = HRESULT(WINAPI*)(ID3D12Device*, UINT, D3D12_COMMAND_LIST_TYPE, ID3D12CommandAllocator*,
                                               ID3D12PipelineState*, REFIID, void**);
using PFN_CreateCommandList1 = HRESULT(WINAPI*)(ID3D12Device*, UINT, D3D12_COMMAND_LIST_TYPE, D3D12_COMMAND_LIST_FLAGS,
                                                REFIID, void**);
using PFN_ExecuteCommandLists = void(WINAPI*)(ID3D12CommandQueue*, UINT, ID3D12CommandList* const*);

inline PFN_CreateCommandList o_CreateCommandList = nullptr;
inline PFN_CreateCommandList1 o_CreateCommandList1 = nullptr;
inline PFN_ExecuteCommandLists o_ExecuteCommandLists = nullptr;
// Observation-only execution mode does not arm CreateCommandList or expansion.
struct ExecuteObserver {
    UINT64 (*before)(ID3D12CommandQueue*, UINT, ID3D12CommandList* const*) = nullptr;
    void (*after)(ID3D12CommandQueue*, UINT64) = nullptr;
};
inline std::atomic<const ExecuteObserver*> g_executeObserver { nullptr };
// Independent passive GPU leases may coexist with the public-FFX guide observer.
// Neither observer replaces the original queue call or enables list proxies.
inline std::atomic<const ExecuteObserver*> g_fastExecuteObserver { nullptr };
inline PFN_ExecuteCommandLists g_executeHookTarget = nullptr;

inline bool IsArmed() { return g_armed.load(std::memory_order_acquire); }
inline bool ExpandEnabled() { return g_expandEnabled.load(std::memory_order_acquire); }
inline void SetExpandEnabled(bool on) { g_expandEnabled.store(on, std::memory_order_release); }
inline bool ProxyWrapEnabled() { return g_proxyWrap.load(std::memory_order_acquire); }
inline void SetProxyWrap(bool on) { g_proxyWrap.store(on, std::memory_order_release); }
inline void SetEarlyExeWrap(bool on) { g_earlyExeWrap.store(on, std::memory_order_release); }
inline void SetWrapOpenLists(bool on) { g_wrapOpenLists.store(on, std::memory_order_release); }

inline HMODULE ModuleOf(void* address)
{
    HMODULE module = nullptr;
    return GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                              reinterpret_cast<LPCWSTR>(address), &module)
               ? module
               : nullptr;
}

// The module a D3D12 call comes from. Streamline's interposer only passes the game's calls on (Forza Horizon 6 makes
// its device and early lists through it), so behind it the first frame outside it counts. Streamline's own calls,
// with no such frame above, come from none.
inline HMODULE CallerModule(void* address)
{
    const HMODULE caller = ModuleOf(address);
    const HMODULE interposer = GetModuleHandleW(L"sl.interposer.dll");
    if (!caller || caller != interposer)
        return caller;
    const HMODULE self = ModuleOf(reinterpret_cast<void*>(&CallerModule));
    void* frames[32] {};
    const USHORT count = CaptureStackBackTrace(0, 32, frames, nullptr);
    bool behind = false;
    for (USHORT i = 0; i < count; ++i)
    {
        const HMODULE module = ModuleOf(frames[i]);
        if (module == interposer)
            behind = true;
        else if (behind)
            return module;
        else if (module != self)
            return nullptr;
    }
    return nullptr;
}

// The module that called D3D12CreateDevice, when it is the game's own: in the game's folder, neither OptiScaler nor
// one of the vendor libraries that ship beside games (Streamline, NGX, FidelityFX, XeSS).
inline void NoteDeviceCaller(void* address)
{
    const HMODULE module = CallerModule(address);
    if (!module || module == GetModuleHandleW(nullptr))
        return;
    wchar_t path[MAX_PATH] {}, exe[MAX_PATH] {};
    if (!GetModuleFileNameW(module, path, MAX_PATH) || !GetModuleFileNameW(nullptr, exe, MAX_PATH) ||
        module == ModuleOf(reinterpret_cast<void*>(&NoteDeviceCaller)))
        return;
    std::wstring file = path, game = exe;
    for (auto* s : { &file, &game })
        for (auto& c : *s)
            c = towlower(c);
    const auto cut = game.find_last_of(L"\\/");
    // The exe's folder, or the one above it (KCD2: Bin\Win64...\WHGame.DLL beside the exe)
    auto root = game.substr(0, cut == std::wstring::npos ? 0 : cut);
    if (const auto up = root.find_last_of(L"\\/"); up != std::wstring::npos)
        root.resize(up);
    const auto name = file.substr(file.find_last_of(L"\\/") + 1);
    if (root.empty() || file.rfind(root, 0) != 0)
        return;
    for (const wchar_t* vendor :
         { L"sl.", L"nvngx", L"_nvngx", L"amd_fidelityfx", L"ffx", L"libxess", L"dxgi", L"d3d" })
        if (name.rfind(vendor, 0) == 0)
            return;
    g_deviceModule.store(module, std::memory_order_release);
}

inline bool IsHostExecutableCaller(void* address)
{
    const HMODULE caller = CallerModule(address);
    return caller && (caller == GetModuleHandleW(nullptr) || caller == g_deviceModule.load(std::memory_order_acquire));
}

inline bool ShouldWrapCreate(void* caller)
{
    return ProxyWrapEnabled() || (g_earlyExeWrap.load(std::memory_order_acquire) && IsHostExecutableCaller(caller));
}

inline void SetBetween(BetweenFn fn, void* ctx)
{
    std::lock_guard<std::mutex> lock(g_mu);
    g_between = fn;
    g_betweenCtx = ctx;
}

inline BetweenState GetBetween()
{
    std::lock_guard<std::mutex> lock(g_mu);
    return { g_between, g_betweenCtx };
}

// Wrap a newly created DIRECT list as CommandListProxy. Non-DIRECT: pass through.
inline HRESULT WrapNewList(ID3D12Device* device, ID3D12CommandAllocator* alloc, ID3D12GraphicsCommandList* real,
                           REFIID riid, void** out, ID3D12PipelineState* initial = nullptr)
{
    if (!device || !alloc || !real || !out)
        return E_INVALIDARG;
    CommandListProxy* proxy = nullptr;
    const HRESULT hr = CommandListProxy::Create(device, alloc, real, &proxy, initial);
    if (FAILED(hr))
        return hr;
    const HRESULT qi = proxy->QueryInterface(riid, out);
    proxy->Release();
    return qi;
}

inline HRESULT WrapClosedList(ID3D12Device* device, ID3D12GraphicsCommandList* real, REFIID riid, void** out)
{
    if (!device || !real || !out)
        return E_INVALIDARG;
    CommandListProxy* proxy = nullptr;
    const HRESULT hr = CommandListProxy::CreateClosed(device, real, &proxy);
    if (FAILED(hr))
        return hr;
    const HRESULT qi = proxy->QueryInterface(riid, out);
    proxy->Release();
    return qi;
}

inline HRESULT CreateProxiedCommandList(ID3D12Device* device, UINT nodeMask, D3D12_COMMAND_LIST_TYPE type,
                                        ID3D12CommandAllocator* alloc, ID3D12PipelineState* initial, REFIID riid,
                                        void** out)
{
    if (!device || !alloc || !out)
        return E_INVALIDARG;
    *out = nullptr;
    if (type != D3D12_COMMAND_LIST_TYPE_DIRECT)
        return device->CreateCommandList(nodeMask, type, alloc, initial, riid, out);

    SuppressProxyWrap suppress;
    ID3D12GraphicsCommandList* real = nullptr;
    const HRESULT hr = device->CreateCommandList(nodeMask, type, alloc, initial, IID_PPV_ARGS(&real));
    if (FAILED(hr))
        return hr;
    Dx12SceneDepth::NewRecording(real);
    const HRESULT wrap = WrapNewList(device, alloc, real, riid, out, initial);
    real->Release();
    return wrap;
}

inline HRESULT WINAPI hkCreateCommandList(ID3D12Device* device, UINT nodeMask, D3D12_COMMAND_LIST_TYPE type,
                                          ID3D12CommandAllocator* alloc, ID3D12PipelineState* initial, REFIID riid,
                                          void** out)
{
    // Opt-in only for proxy-original/split-original until real-game boundary validation.
    if (!IsArmed() || !ShouldWrapCreate(_ReturnAddress()) || !g_wrapOpenLists.load(std::memory_order_acquire) ||
        g_suppressProxyWrap || type != D3D12_COMMAND_LIST_TYPE_DIRECT || !out)
    {
        const auto hr=o_CreateCommandList(device,nodeMask,type,alloc,initial,riid,out);
        if(type==D3D12_COMMAND_LIST_TYPE_DIRECT) Dx12SceneDepth::Created(hr,out);
        return hr;
    }
    ID3D12GraphicsCommandList* real = nullptr;
    const HRESULT hr = o_CreateCommandList(device, nodeMask, type, alloc, initial, IID_PPV_ARGS(&real));
    if (FAILED(hr))
        return hr;
    Dx12SceneDepth::NewRecording(real);
    const HRESULT wrap = WrapNewList(device, alloc, real, riid, out, initial);
    real->Release();
    if (FAILED(wrap))
        *out = nullptr;
    else if (!ProxyWrapEnabled())
        g_earlyWrappedLists.fetch_add(1, std::memory_order_relaxed);
    return wrap;
}

inline HRESULT WINAPI hkCreateCommandList1(ID3D12Device* device, UINT nodeMask, D3D12_COMMAND_LIST_TYPE type,
                                           D3D12_COMMAND_LIST_FLAGS flags, REFIID riid, void** out)
{
    if (!IsArmed() || !ShouldWrapCreate(_ReturnAddress()) || g_suppressProxyWrap ||
        type != D3D12_COMMAND_LIST_TYPE_DIRECT || !o_CreateCommandList1)
        return o_CreateCommandList1 ? o_CreateCommandList1(device, nodeMask, type, flags, riid, out) : E_NOINTERFACE;

    // Create closed real list, wrap as proxy; allocator binds on first Reset.
    ID3D12GraphicsCommandList* real = nullptr;
    const HRESULT hr = o_CreateCommandList1(device, nodeMask, type, flags, IID_PPV_ARGS(&real));
    if (FAILED(hr))
        return hr;
    const HRESULT wrap = WrapClosedList(device, real, riid, out);
    real->Release();
    if (FAILED(wrap) && out)
        *out = nullptr;
    else if (SUCCEEDED(wrap) && !ProxyWrapEnabled())
        g_earlyWrappedLists.fetch_add(1, std::memory_order_relaxed);
    return wrap;
}

// Lifetime notifications only; both run under the existing ordered Execute
// mutex. A list may Reset as soon as LogicalList releases its lifecycle lock,
// so owners reserve before execution and cover/reset-proof resources after it.
struct BatchNotifications {
    void (*before)(ID3D12CommandQueue*,UINT,ID3D12CommandList* const*) = nullptr;
    void (*after)(ID3D12CommandQueue*,UINT,ID3D12CommandList* const*) = nullptr;
};

// Expand proxies in a batch: for each ILogicalCommandList, ExecuteOnWithBetween;
// non-proxies submitted via original ExecuteCommandLists in contiguous runs.
// Passive metadata only, called at existing execution sites. No observer slot or hook ownership.
inline slxefg::RecordingBook::Batch CaptureSlSubmission(ID3D12CommandQueue* queue,UINT count,ID3D12CommandList* const* lists)
{
    if(!queue || !lists || count>256 || queue->GetDesc().Type!=D3D12_COMMAND_LIST_TYPE_DIRECT)return {};
    std::vector<uintptr_t> identities;identities.reserve(count);
    for(UINT i=0;i<count;++i)identities.push_back(reinterpret_cast<uintptr_t>(lists[i]));
    auto batch=slxefg::Recordings().Before(reinterpret_cast<uintptr_t>(queue),identities);
    for(const auto& recording:batch.stamps)
        FrameLifecycle::Dx12::Recordings().Submitting(recording.listIdentity,recording.recordingGeneration);
    return batch;
}

inline void CompleteSlSubmission(ID3D12CommandQueue* queue,const slxefg::RecordingBook::Batch& stamp)
{
    // Called after actual physical Execute, while its submission order is still
    // serialized. Independent queues always receive independent native fences.
    if(!stamp.stamps.empty())
    {
        const auto point=FrameLifecycle::Dx12::Timelines().Signal(queue);
        for(const auto& recording:stamp.stamps)
            FrameLifecycle::Dx12::Recordings().Submitted(recording.listIdentity,recording.recordingGeneration,point);
    }
    slxefg::Recordings().After(stamp);
}

// Reserving before the real Execute closes the Reset-versus-Signal race. The
// shared book deliberately does not inherit Streamline's direct/256 frame gate.
struct LogicalUseSubmission103
{
    ID3D12CommandQueue* queue;
    FrameLifecycle::Dx12::GpuUseTracker103::Submission use;
    slxefg::RecordingBook::Batch stamp;
    bool completed=false;
    LogicalUseSubmission103(ID3D12CommandQueue* q,UINT count,ID3D12CommandList* const* lists)
        :queue(q),use(FrameLifecycle::Dx12::Uses().Before(lists?count:0,
             [&](std::size_t i){return reinterpret_cast<std::uintptr_t>(lists[i]);},true,q)),
         stamp(CaptureSlSubmission(q,count,lists)){}
    ~LogicalUseSubmission103()
    {
        if(completed)return;
        FrameLifecycle::Dx12::Uses().Unproven(use);
        for(const auto& recording:stamp.stamps)
            FrameLifecycle::Dx12::Recordings().Unproven(recording.listIdentity,recording.recordingGeneration);
    }
    void Complete()
    {
        const auto point=(use || !stamp.stamps.empty())?FrameLifecycle::Dx12::Timelines().Signal(queue):
            FrameLifecycle::Dx12::FencePoint{};
        if(use)FrameLifecycle::Dx12::Uses().Submitted(use,point);
        for(const auto& recording:stamp.stamps)
            FrameLifecycle::Dx12::Recordings().Submitted(recording.listIdentity,recording.recordingGeneration,point);
        slxefg::Recordings().After(stamp);completed=true;
    }
};

inline void ExecuteExpanded(ID3D12CommandQueue* queue, UINT num, ID3D12CommandList* const* lists, BetweenFn between,
                            void* betweenCtx, PFN_ExecuteCommandLists rawExec, const BatchNotifications* notifications = nullptr)
{
    if (!queue || !lists || !rawExec)
        return;
    if (PhysicalSubmissionScope104::Contains(queue,num,lists))
    {
        rawExec(queue,num,lists);
        return;
    }
    // Keep all ordinary/unsplit lists in their original contiguous batch. Splitting
    // every unsplit proxy into separate Executes would itself change resource decay.
    std::lock_guard<std::recursive_mutex> submitLock(g_executeMu);
    if(notifications && notifications->before)notifications->before(queue,num,lists);
    std::vector<ID3D12CommandList*> run;
    std::vector<ID3D12CommandList*> slRun;
    run.reserve(num);
    const auto flush = [&]()
    {
        if (!run.empty())
        {
            LogicalUseSubmission103 submission(queue,static_cast<UINT>(slRun.size()),slRun.data());
            Dx12SceneDepth::PhysicalExecute(queue,static_cast<UINT>(run.size()),run.data(),rawExec);
            submission.Complete();
            run.clear();slRun.clear();
        }
    };
    for (UINT i = 0; i < num; ++i)
    {
        ILogicalCommandList* logical = nullptr;
        if (FAILED(lists[i]->QueryInterface(__uuidof(ILogicalCommandList), reinterpret_cast<void**>(&logical))) ||
            !logical)
        {
            run.push_back(lists[i]);
            slRun.push_back(lists[i]);
            continue;
        }
        if (auto* native = logical->UnsplitNativeList())
        {
            run.push_back(native);
            slRun.push_back(lists[i]);
            g_unsplitProxySubmissions.fetch_add(1, std::memory_order_relaxed);
        }
        else
        {
            flush();
            struct Invocation
            {
                BetweenFn fn;
                ID3D12CommandList* list;
                void* ctx;
            } invocation { between, lists[i], betweenCtx };
            const BetweenCallback invoke = [](ID3D12CommandQueue* q, void* ctx)
            {
                auto* call = static_cast<Invocation*>(ctx);
                call->fn(q, call->list, call->ctx);
            };
            LogicalUseSubmission103 submission(queue,1,lists+i);
            const HRESULT hr =
                logical->ExecuteOnWithBetween(queue, between ? invoke : nullptr, between ? &invocation : nullptr);
            if (FAILED(hr))
                g_submissionFailures.fetch_add(1, std::memory_order_relaxed);
            else submission.Complete();
        }
        logical->Release();
    }
    flush();
    if(notifications && notifications->after)notifications->after(queue,num,lists);
}

inline void WINAPI hkExecuteCommandLists(ID3D12CommandQueue* queue, UINT num, ID3D12CommandList* const* lists)
{
    if(Dx12SceneDepth::internalDepth || PhysicalSubmissionScope104::Contains(queue,num,lists) || Dx12SceneDepth::forwardingNative) {
        Dx12SceneDepth::PhysicalExecute(queue,num,lists,o_ExecuteCommandLists);
        return;
    }
    if (!IsArmed())
    {
        const auto observer = g_executeObserver.load(std::memory_order_acquire);
        const auto fast = g_fastExecuteObserver.load(std::memory_order_acquire);
        const UINT64 fastTicket = fast ? fast->before(queue, num, lists) : 0;
        const UINT64 ticket = observer ? observer->before(queue, num, lists) : 0;
        LogicalUseSubmission103 submission(queue,num,lists);
        Dx12SceneDepth::PhysicalExecute(queue,num,lists,o_ExecuteCommandLists);
        submission.Complete();
        if (observer && ticket) observer->after(queue, ticket);
        if (fast && fastTicket) fast->after(queue, fastTicket);
        return;
    }
    const auto between = GetBetween();
    ExecuteExpanded(queue, num, lists, between.fn, between.ctx, o_ExecuteCommandLists);
}

inline HRESULT ArmPassiveExecuteObserver(ID3D12CommandQueue* queue, const ExecuteObserver* observer, bool fast)
{
    if (!queue || !observer || !observer->before || !observer->after) return E_INVALIDARG;
    std::lock_guard<std::mutex> lock(g_mu);
    if (IsArmed()) return E_UNEXPECTED; // Never mix this mode with command-list proxies.
    auto& slot = fast ? g_fastExecuteObserver : g_executeObserver;
    const auto current = slot.load(std::memory_order_acquire);
    const auto target = reinterpret_cast<PFN_ExecuteCommandLists>((*reinterpret_cast<void***>(queue))[10]);
    if (current) return current == observer && target == g_executeHookTarget ? S_FALSE : E_UNEXPECTED;
    if (g_executeObserver.load(std::memory_order_acquire) || g_fastExecuteObserver.load(std::memory_order_acquire))
    {
        // A different queue implementation needs its own trampoline; do not
        // claim it is observed just because another device was hooked first.
        if (target != g_executeHookTarget) return E_UNEXPECTED;
        slot.store(observer, std::memory_order_release);
        return S_OK;
    }
    o_ExecuteCommandLists = target;
    const LONG err = HookSafety::CheckedTransaction(
        [] { return DetourTransactionBegin(); },
        [] { return DetourUpdateThread(GetCurrentThread()); },
        [] { return DetourAttach(reinterpret_cast<PVOID*>(&o_ExecuteCommandLists), hkExecuteCommandLists); },
        [] { return DetourTransactionCommit(); },
        [] { return DetourTransactionAbort(); });
    if (err != NO_ERROR) { o_ExecuteCommandLists=nullptr;return HRESULT_FROM_WIN32(err); }
    g_executeHookTarget = target;
    slot.store(observer, std::memory_order_release);
    return S_OK;
}
inline HRESULT ArmExecuteObserver(ID3D12CommandQueue* queue, const ExecuteObserver* observer)
{
    return ArmPassiveExecuteObserver(queue, observer, false);
}
inline HRESULT ArmFastExecuteObserver(ID3D12CommandQueue* queue, const ExecuteObserver* observer)
{
    return ArmPassiveExecuteObserver(queue, observer, true);
}

inline HRESULT Arm(ID3D12Device* device, ID3D12CommandQueue* queue)
{
    if (!device || !queue)
        return E_INVALIDARG;
    std::lock_guard<std::mutex> lock(g_mu);
    if (g_armed.load(std::memory_order_relaxed))
        return S_FALSE;

    if (g_executeObserver.load(std::memory_order_acquire) || g_fastExecuteObserver.load(std::memory_order_acquire))
        return E_UNEXPECTED;
    void** devVt = *reinterpret_cast<void***>(device);
    void** queueVt = *reinterpret_cast<void***>(queue);
    // ID3D12Device::CreateCommandList is vtable slot 12 (same as D3D12_Hooks).
    o_CreateCommandList = reinterpret_cast<PFN_CreateCommandList>(devVt[12]);
    // ID3D12CommandQueue::ExecuteCommandLists is vtable slot 10.
    o_ExecuteCommandLists = reinterpret_cast<PFN_ExecuteCommandLists>(queueVt[10]);

    // Optional CreateCommandList1 on ID3D12Device4 (slot 51) — may be absent.
    ID3D12Device4* dev4 = nullptr;
    if (SUCCEEDED(device->QueryInterface(IID_PPV_ARGS(&dev4))))
    {
        void** vt4 = *reinterpret_cast<void***>(dev4);
        o_CreateCommandList1 = reinterpret_cast<PFN_CreateCommandList1>(vt4[51]);
        dev4->Release();
    }

    void* implementation=queueVt[10];
    const bool native=Dx12SceneDepth::NativeImplementation(device,queue);
    LONG err=DetourTransactionBegin();
    if(err==NO_ERROR) {
        err=DetourUpdateThread(GetCurrentThread());
        if(err==NO_ERROR) err=DetourAttach(reinterpret_cast<PVOID*>(&o_CreateCommandList),hkCreateCommandList);
        if(err==NO_ERROR && o_CreateCommandList1)
            err=DetourAttach(reinterpret_cast<PVOID*>(&o_CreateCommandList1),hkCreateCommandList1);
        if(err==NO_ERROR) err=DetourAttach(reinterpret_cast<PVOID*>(&o_ExecuteCommandLists),hkExecuteCommandLists);
        if(err==NO_ERROR) err=DetourTransactionCommit();
        else DetourTransactionAbort();
    }
    if (err != NO_ERROR)
    {
        o_CreateCommandList = nullptr;
        o_CreateCommandList1 = nullptr;
        o_ExecuteCommandLists = nullptr;
        return HRESULT_FROM_WIN32(err);
    }
    Dx12SceneDepth::submissionQueueHook.Bind(implementation,o_ExecuteCommandLists,native);
    NoteRawExecuteCommandLists(o_ExecuteCommandLists);
    g_armed.store(true, std::memory_order_release);
    g_expandEnabled.store(true, std::memory_order_release);
    return S_OK;
}

// Product path: wrap CreateCommandList only. Execute expand rides AmdBridge's existing
// queue ExecuteCommandLists hook (no second Detour). Mutual exclusion vs graphics tracker.
inline HRESULT ArmCreate(ID3D12Device* device)
{
    if (!device)
        return E_INVALIDARG;
    std::lock_guard<std::mutex> lock(g_mu);
    if (g_armed.load(std::memory_order_relaxed))
    {
        g_expandEnabled.store(true, std::memory_order_release);
        return S_FALSE;
    }
    if (g_executeObserver.load(std::memory_order_acquire) || g_fastExecuteObserver.load(std::memory_order_acquire))
        return E_UNEXPECTED;
    void** devVt = *reinterpret_cast<void***>(device);
    o_CreateCommandList = reinterpret_cast<PFN_CreateCommandList>(devVt[12]);
    ID3D12Device4* dev4 = nullptr;
    if (SUCCEEDED(device->QueryInterface(IID_PPV_ARGS(&dev4))))
    {
        void** vt4 = *reinterpret_cast<void***>(dev4);
        o_CreateCommandList1 = reinterpret_cast<PFN_CreateCommandList1>(vt4[51]);
        dev4->Release();
    }
    DetourTransactionBegin();
    DetourUpdateThread(GetCurrentThread());
    if (o_CreateCommandList)
        DetourAttach(reinterpret_cast<PVOID*>(&o_CreateCommandList), hkCreateCommandList);
    if (o_CreateCommandList1)
        DetourAttach(reinterpret_cast<PVOID*>(&o_CreateCommandList1), hkCreateCommandList1);
    const LONG err = DetourTransactionCommit();
    if (err != NO_ERROR)
    {
        o_CreateCommandList = nullptr;
        o_CreateCommandList1 = nullptr;
        return HRESULT_FROM_WIN32(err);
    }
    g_armed.store(true, std::memory_order_release);
    g_expandEnabled.store(true, std::memory_order_release);
    return S_OK;
}

inline void Disarm()
{
    std::lock_guard<std::mutex> lock(g_mu);
    if (!g_armed.load(std::memory_order_relaxed))
        return;
    g_earlyExeWrap.store(false, std::memory_order_release);
    DetourTransactionBegin();
    DetourUpdateThread(GetCurrentThread());
    if (o_CreateCommandList)
        DetourDetach(reinterpret_cast<PVOID*>(&o_CreateCommandList), hkCreateCommandList);
    if (o_CreateCommandList1)
        DetourDetach(reinterpret_cast<PVOID*>(&o_CreateCommandList1), hkCreateCommandList1);
    if (o_ExecuteCommandLists)
        DetourDetach(reinterpret_cast<PVOID*>(&o_ExecuteCommandLists), hkExecuteCommandLists);
    if (DetourTransactionCommit() != NO_ERROR)
        return;
    if (o_ExecuteCommandLists) {
        Dx12SceneDepth::submissionQueueHook.Bind(nullptr,nullptr,false);
        NoteRawExecuteCommandLists(nullptr);
    }
    o_CreateCommandList = nullptr;
    o_CreateCommandList1 = nullptr;
    o_ExecuteCommandLists = nullptr;
    g_between = nullptr;
    g_betweenCtx = nullptr;
    g_armed.store(false, std::memory_order_release);
    g_expandEnabled.store(false, std::memory_order_release);
    g_proxyWrap.store(false, std::memory_order_release);
    g_wrapOpenLists.store(false, std::memory_order_release);
}
} // namespace DlssNr::Submission::Hooks
