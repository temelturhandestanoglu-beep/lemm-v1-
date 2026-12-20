"""Lemmylevni 2.1.14: the guide work of Context::Frame, run from the header's own code over a sequence of frames.

The guide block of Frame, RecordMotion, RecordFlow and (2.1.14) ClearGuide are cut out of PresentExperimental.h and
compiled against a recording command list. The list checks every barrier's state-before against the tracked state,
that a UAV clear uses the descriptor heap bound at the time and the slot of the resource it clears, and keeps the
content of each texture as a label. After each frame the guides frame generation receives must hold what 2.1.13 gave
it: densify's motion on a valid FidelityFX frame, F5's motion, otherwise zero; the real depth or 0.5. FidelityFX must
read a colour holding the frame's codes in NON_PIXEL_SHADER_RESOURCE.

The counter is the unnecessary work: clears of a guide that the same frame's densify overwrites, and clears of a
synthetic depth that already holds 0.5. 2.1.13 records both on every frame (RED, exit 1 with --expect-waste
reversed); 2.1.14 must record none of them in the steady frames while keeping every other result.

  python3 tests/lemmylevni2/guides214.py [--root DIR] [--expect-waste]
"""
from pathlib import Path
import argparse
import subprocess
import sys
import tempfile

ap = argparse.ArgumentParser()
ap.add_argument('--root', default=str(Path(__file__).resolve().parents[2]))
ap.add_argument('--expect-waste', action='store_true', help='pass only if the steady frames clear guides (2.1.13)')
args = ap.parse_args()
src = (Path(args.root) / 'OptiScaler/dlssnr/amd/PresentExperimental.h').read_text(encoding='utf-8-sig')


def cut(start, end, text=src, include_end=False):
    i = text.index(start)
    j = text.index(end, i + len(start))
    return text[i:j + (len(end) if include_end else 0)]


record_flow = cut('    bool RecordFlow(bool realDepth)', '    bool ReadSceneCut()')
record_motion = cut('    void RecordMotion(', '    // With neural off only the optical-flow guides are made')
new = 'void ClearGuide(' in src
helpers = cut('    // The guide clear every frame recorded before 2.1.14', '    void CreateFlowViews()') if new else ''
frame = cut('    bool Frame(ID3D12Resource* back,', '    ComPtr<ID3D12DescriptorHeap> composeHeap;')
copy = '        cmd->CopyResource(input.Get(), back);'
block = cut('        cmd->SetDescriptorHeaps(1, heaps);', 'RecordMotion(realDepth, flowValid, sceneCut, flowJustValid, usedF5);',
            frame[frame.index(copy):], include_end=True)
submit = cut('            queue->ExecuteCommandLists(1, lists);', '        Check(queue->Signal(fence.Get(), ++serial));', frame)
submit = submit[len('            queue->ExecuteCommandLists(1, lists);'):]

harness = r'''
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>
typedef unsigned UINT; typedef uint64_t UINT64; typedef size_t SIZE_T;
enum DXGI_FORMAT : int { DXGI_FORMAT_UNKNOWN = 0, DXGI_FORMAT_R10G10B10A2_UNORM = 24, DXGI_FORMAT_R8G8B8A8_UNORM = 28,
                         DXGI_FORMAT_R16G16_FLOAT = 34, DXGI_FORMAT_R16G16_SINT = 38, DXGI_FORMAT_R32_FLOAT = 41,
                         DXGI_FORMAT_R32_UINT = 42, DXGI_FORMAT_B8G8R8A8_UNORM = 87 };
enum D3D12_RESOURCE_STATES : UINT { D3D12_RESOURCE_STATE_COMMON = 0, D3D12_RESOURCE_STATE_UNORDERED_ACCESS = 0x8,
                                    D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE = 0x40,
                                    D3D12_RESOURCE_STATE_COPY_DEST = 0x400, D3D12_RESOURCE_STATE_COPY_SOURCE = 0x800 };
enum D3D12_DESCRIPTOR_HEAP_TYPE { D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV };
enum D3D12_TEXTURE_COPY_TYPE { D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX, D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT };
struct D3D12_CPU_DESCRIPTOR_HANDLE { SIZE_T ptr; };
struct D3D12_GPU_DESCRIPTOR_HANDLE { UINT64 ptr; };
static std::string fail;
static void Expect(bool ok, const std::string& what) { if (!ok && fail.empty()) fail = what; }
static const char* Name(UINT s)
{
    return s == 0 ? "COMMON" : s == 8 ? "UAV" : s == 0x40 ? "NPSR" : s == 0x400 ? "COPY_DEST" : s == 0x800 ? "COPY_SOURCE" : "?";
}
struct ID3D12Resource { std::string name, content = "undefined"; UINT state = 0; };
struct ID3D12DescriptorHeap
{
    std::string name; UINT64 base;
    D3D12_CPU_DESCRIPTOR_HANDLE GetCPUDescriptorHandleForHeapStart() { return { SIZE_T(base) }; }
    D3D12_GPU_DESCRIPTOR_HANDLE GetGPUDescriptorHandleForHeapStart() { return { base }; }
};
struct ID3D12PipelineState { std::string name; };
struct ID3D12RootSignature { std::string name; };
template <class T> struct ComPtr
{
    T* p = nullptr;
    T* Get() const { return p; }
    T* operator->() const { return p; }
    explicit operator bool() const { return p != nullptr; }
    void Reset() { p = nullptr; }
    ComPtr& operator=(T* q) { p = q; return *this; }
};
struct ID3D12Device { UINT GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE) { return 32; } };
struct Counters { int motionClears = 0, depthClears = 0, composeDispatches = 0, densify = 0; };
static Counters counters;
static int flowReady = 0;   // FlowReady calls that returned true: RecordFlow went on to the colour and FidelityFX
static UINT64 kHeap = 0x10000, kClear = 0x20000, kFlowHeap = 0x30000, kScdClear = 0x40000;
struct ID3D12GraphicsCommandList
{
    ID3D12DescriptorHeap* bound = nullptr;
    ID3D12PipelineState* pso = nullptr;
    struct Ctx* ctx = nullptr;
    void SetDescriptorHeaps(UINT n, ID3D12DescriptorHeap* const* h) { Expect(n == 1, "heaps"); bound = h[0]; }
    void SetComputeRootSignature(ID3D12RootSignature*) {}
    void SetComputeRoot32BitConstants(UINT, UINT, const void*, UINT) {}
    void SetComputeRootDescriptorTable(UINT, D3D12_GPU_DESCRIPTOR_HANDLE) {}
    void SetPipelineState(ID3D12PipelineState* p) { pso = p; }
    void ClearUnorderedAccessViewFloat(D3D12_GPU_DESCRIPTOR_HANDLE gpu, D3D12_CPU_DESCRIPTOR_HANDLE cpu, ID3D12Resource* r,
                                       const float* v, UINT, const void*);
    void ClearUnorderedAccessViewUint(D3D12_GPU_DESCRIPTOR_HANDLE gpu, D3D12_CPU_DESCRIPTOR_HANDLE, ID3D12Resource* r,
                                      const UINT*, UINT, const void*)
    {
        Expect(bound && gpu.ptr >= bound->base && gpu.ptr < bound->base + 0x10000, "scd clear with an unbound heap");
        Expect(r->state == D3D12_RESOURCE_STATE_UNORDERED_ACCESS, "scd clear outside UAV");
    }
    void Dispatch(UINT, UINT, UINT);
    void CopyResource(ID3D12Resource* d, ID3D12Resource* s)
    {
        Expect(d->state == D3D12_RESOURCE_STATE_COPY_DEST && s->state == D3D12_RESOURCE_STATE_COPY_SOURCE, "copy states");
        d->content = s->content;
    }
};
static void Transition(ID3D12GraphicsCommandList*, ID3D12Resource* r, UINT before, UINT after)
{
    if (!r) return;
    Expect(r->state == before, std::string("barrier on ") + r->name + ": state " + Name(r->state) + ", before " + Name(before));
    r->state = after;
}
struct FfxApiResource { ID3D12Resource* resource; UINT state; };
struct FfxDesc { ID3D12Resource* r; };
enum { FFX_OK = 0, FFX_API_RESOURCE_STATE_COMPUTE_READ = 0x40, FFX_API_RESOURCE_STATE_COMMON = 0,
       FFX_API_RESOURCE_USAGE_UAV = 2, FFX_API_BACKBUFFER_TRANSFER_FUNCTION_SRGB = 1 };
static FfxDesc ffxGetResourceDescriptionDX12(ID3D12Resource* r, int = 0) { return { r }; }
static FfxApiResource OptiFfxGetResourceDX12(ID3D12Resource* r, FfxDesc, const wchar_t*, UINT state) { return { r, state }; }
static void* OptiFfxGetCommandListDX12(ID3D12GraphicsCommandList* c) { return c; }
struct FfxOpticalflowDispatchDescription
{
    void* commandList; FfxApiResource color, opticalFlowVector, opticalFlowSCD; bool reset; int backbufferTransferFunction;
    struct { float a, b; } minMaxLuminance;
};
struct FfxOpticalflowContext {};
static int OptiFfxOpticalflowContextDispatch(FfxOpticalflowContext*, const FfxOpticalflowDispatchDescription*);
struct Cfg { struct { bool value_or_default() const { return false; } } FGXeFGDepthInverted; };
struct Config { static Cfg* Instance() { static Cfg c; return &c; } };
struct F5Flow
{
    struct Settings {};
    bool failed = false, failNext = false; int frames = 0;
    void Reset() { frames = 0; }
    bool ReadSceneCut() { return false; }
    bool Failed() const { return failed; }
    bool Record(ID3D12GraphicsCommandList*, ID3D12Resource* colour, DXGI_FORMAT, ID3D12Resource*, bool,
                ID3D12Resource* motion, UINT, UINT, const Settings&)
    {
        // F5Flow.cpp: motion arrives and leaves in NON_PIXEL_SHADER_RESOURCE; written only on a valid frame.
        Expect(motion->state == D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, "F5 got motion outside NPSR");
        if (failNext) { failed = true; failNext = false; return false; }
        if (++frames < 2) return false;
        motion->content = "f5(" + colour->content + ")";
        return true;
    }
};
struct Ctx
{
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12GraphicsCommandList> cmd;
    ComPtr<ID3D12DescriptorHeap> heap, clearCpu, flowHeap, flowScdClear;
    ComPtr<ID3D12RootSignature> root, flowRoot;
    ComPtr<ID3D12PipelineState> pipeline, flowDensify;
    ComPtr<ID3D12Resource> input, motion, depth, flowInput, flowSparse, flowScd, flowHeld;
    std::unique_ptr<F5Flow> f5;
    FfxOpticalflowContext flowContext;
    UINT width = 0, height = 0, flowFrames = 0;
    DXGI_FORMAT format = DXGI_FORMAT_UNKNOWN;
    bool flowCreated = false, flowFailed = false, sceneReadbackPending = false, f5WasValid = false, lastUsedF5 = false;
    bool depthHalf = false;
    bool wantF5 = false, ffxFails = false, flowUnavailable = false;
    std::vector<std::unique_ptr<ID3D12Resource>> owned;
    ID3D12Resource* Make(const char* name)
    {
        owned.push_back(std::make_unique<ID3D12Resource>());
        owned.back()->name = name;
        return owned.back().get();
    }
    bool F5Ready(bool* = nullptr)
    {
        if (!wantF5) return false;
        if (!f5) f5 = std::make_unique<F5Flow>();
        return !f5->Failed();
    }
    F5Flow::Settings F5Settings() { return {}; }
    bool ReadSceneCut() { return false; }
    void QueueSceneCut() {}
    bool FlowReady();
@HELPERS@
@RECORD_FLOW@
@RECORD_MOTION@
    struct Result { bool flowValid, usedF5; };
    Result Guides(ID3D12Resource* back, ID3D12Resource* realDepth, bool throwBeforeSubmit)
    {
        Transition(cmd.Get(), input.Get(), D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_COPY_DEST);
        input->content = back->content;
        Transition(cmd.Get(), input.Get(), D3D12_RESOURCE_STATE_COPY_DEST, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
        ID3D12DescriptorHeap* heaps[] = { heap.Get() };
@BLOCK@
        Result out { flowValid, usedF5 };
        if (throwBeforeSubmit)
            throw std::runtime_error("a later step failed before the submission");
        // Frame's end of list, as before 2.1.14.
        Transition(cmd.Get(), input.Get(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_STATE_COMMON);
        Transition(cmd.Get(), motion.Get(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_STATE_COMMON);
        Transition(cmd.Get(), depth.Get(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_STATE_COMMON);
        (void) sceneCut; (void) flowJustValid;
@SUBMIT@
        return out;
    }
};
static Ctx* current = nullptr;
bool Ctx::FlowReady()
{
    if (flowFailed || flowUnavailable) { flowFailed = flowFailed || flowUnavailable; return false; }
    if (!flowCreated)
    {
        flowCreated = true;
        // FlowReady's rule (2.1.14: not for an R8G8B8A8_UNORM frame); the WARP test runs the header's own FlowReady.
        if (!(READS_FN)) flowInput = Make("flowInput");
        flowSparse = Make("flowSparse");
        flowScd = Make("flowScd");
        flowHeld = Make("flowHeld");
    }
    ++flowReady;
    return true;
}
void ID3D12GraphicsCommandList::ClearUnorderedAccessViewFloat(D3D12_GPU_DESCRIPTOR_HANDLE gpu, D3D12_CPU_DESCRIPTOR_HANDLE cpu,
                                                              ID3D12Resource* r, const float* v, UINT, const void*)
{
    Expect(bound && gpu.ptr >= bound->base && gpu.ptr < bound->base + 0x10000 && bound == current->heap.Get(),
           "guide clear through a descriptor heap not bound to the list");
    const UINT slot = UINT((gpu.ptr - kHeap) / 32);
    Expect(cpu.ptr - kClear == SIZE_T(slot) * 32, "guide clear: GPU and CPU slots differ");
    Expect((slot == 0 && r == current->motion.Get()) || (slot == 1 && r == current->depth.Get()), "clear slot for another guide");
    Expect(r->state == D3D12_RESOURCE_STATE_UNORDERED_ACCESS, "guide clear outside UAV");
    Expect(v[0] == (slot ? 0.5f : 0.f), "guide clear value");
    r->content = slot ? "half" : "zero";
    (slot ? counters.depthClears : counters.motionClears)++;
}
void ID3D12GraphicsCommandList::Dispatch(UINT, UINT, UINT)
{
    Ctx& c = *current;
    if (pso == c.pipeline.Get())
    {
        // PresentCompose into flowInput: an 8-bit frame's codes are kept (BGRA8 in RGBA order: a view of either loads
        // the same colour, tests/present214_warp.cpp), RGB10A2 is rounded to 8 bits.
        Expect(c.input->state == D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, "compose read input outside NPSR");
        Expect(c.flowInput->state == D3D12_RESOURCE_STATE_UNORDERED_ACCESS, "compose wrote flowInput outside UAV");
        c.flowInput->content = c.format != DXGI_FORMAT_R10G10B10A2_UNORM ? c.input->content : "rgba8(" + c.input->content + ")";
        counters.composeDispatches++;
    }
    else if (pso == c.flowDensify.Get())
    {
        Expect(c.motion->state == D3D12_RESOURCE_STATE_UNORDERED_ACCESS && c.flowHeld->state == D3D12_RESOURCE_STATE_UNORDERED_ACCESS,
               "densify outputs outside UAV");
        Expect(c.flowSparse->state == D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE &&
               c.flowScd->state == D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, "densify inputs outside NPSR");
        // Every pixel, never reading the old motion (tests/present214_warp.cpp).
        c.motion->content = "densify(" + c.flowSparse->content + ")";
        counters.densify++;
    }
    else
        Expect(false, "dispatch of an unknown program");
}
static int OptiFfxOpticalflowContextDispatch(FfxOpticalflowContext*, const FfxOpticalflowDispatchDescription* d)
{
    Ctx& c = *current;
    if (c.ffxFails) return 1;
    ID3D12Resource* colour = d->color.resource;
    Expect(d->color.state == FFX_API_RESOURCE_STATE_COMPUTE_READ && colour->state == D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,
           "FidelityFX colour outside NON_PIXEL_SHADER_RESOURCE");
    const std::string expected = c.format != DXGI_FORMAT_R10G10B10A2_UNORM ? c.input->content : "rgba8(" + c.input->content + ")";
    Expect(colour->content == expected, "FidelityFX read " + colour->content + ", expected " + expected);
    Expect(c.flowSparse->state == D3D12_RESOURCE_STATE_COMMON && c.flowScd->state == D3D12_RESOURCE_STATE_COMMON,
           "FidelityFX outputs outside COMMON");
    c.flowSparse->content = "flow(" + colour->content + ")";
    return FFX_OK;
}
struct Step { int frame; bool realDepth, f5, f5Fails, ffxFails, unavailable, throws, resize; DXGI_FORMAT format; };
struct Run { int frames = 0, steadyClears = 0, steadyFrames = 0, steadyCompose = 0, totalClears = 0; };
// Per backbuffer format: Optical Flow runs and copies into flowInput, asserted on every frame.
static int flowRuns[3] = {}, flowCopies[3] = {};
static int FormatIndex(DXGI_FORMAT f) { return f == DXGI_FORMAT_R8G8B8A8_UNORM ? 0 : f == DXGI_FORMAT_B8G8R8A8_UNORM ? 1 : 2; }
static bool RunSteps(Ctx& c, DXGI_FORMAT first, const std::vector<Step>& steps, Run& run)
{
    DXGI_FORMAT format = first;
    auto makeSize = [&]
    {
        c.width = 1920; c.height = 1080; c.format = format;
        c.input = c.Make("input"); c.motion = c.Make("motion"); c.depth = c.Make("depth");
        c.depthHalf = false;   // the creation site in Frame
    };
    makeSize();
    ID3D12Resource back { "back" }, real { "realDepth" };
    for (const Step& s : steps)
    {
        const bool newFormat = s.format != DXGI_FORMAT_UNKNOWN && s.format != format;
        if (s.resize || newFormat)
        {
            // ResetSize: the guides move to the retirement slots, new textures, a new flow context; a new backbuffer
            // format is a reset too (Frame's ResizeWatch, then ResetSize).
            format = newFormat ? s.format : format;
            c.flowCreated = false; c.flowFrames = 0; c.flowFailed = false;
            c.flowInput.Reset(); c.flowSparse.Reset(); c.flowScd.Reset(); c.flowHeld.Reset();
@RESET@
            makeSize();
        }
        c.wantF5 = s.f5;
        if (s.f5Fails && c.f5) c.f5->failNext = true;
        c.ffxFails = s.ffxFails;
        c.flowUnavailable = s.unavailable;
        back.content = "frame" + std::to_string(s.frame);
        real.content = "real" + std::to_string(s.frame);
        const Counters before = counters;
        const int readyBefore = flowReady;
        const bool steady = !s.realDepth && !s.f5 && !s.throws && c.flowFrames >= 7 && !c.flowFailed && !s.ffxFails &&
                            c.depth->content == "half" && c.depth->state == D3D12_RESOURCE_STATE_COMMON;
        Ctx::Result r {};
        bool thrown = false;
        try
        {
            r = c.Guides(&back, s.realDepth ? &real : nullptr, s.throws);
        }
        catch (const std::runtime_error&)
        {
            // Frame's caller stops the context; the next frame resets the list. Put the states back as a reset
            // list leaves them: nothing of the unsubmitted list ran.
            for (auto& o : c.owned) o->state = D3D12_RESOURCE_STATE_COMMON;
            if (c.depth->content == "half" && before.depthClears != counters.depthClears) c.depth->content = "undefined";
            if (before.motionClears != counters.motionClears && c.motion->content == "zero") c.motion->content = "undefined";
            thrown = true;
        }
        // B3, on every frame (submitted or not): one PresentCompose copy into flowInput per Optical Flow run, none
        // for an R8G8B8A8_UNORM frame (2.1.14), and then no flowInput at all.
        const int runs = flowReady - readyBefore, copies = counters.composeDispatches - before.composeDispatches;
        const bool direct = READS_INPUT && format != DXGI_FORMAT_R10G10B10A2_UNORM;   // 2.1.14: 8-bit frames
        const int expected = direct ? 0 : runs;
        Expect(copies == expected, "frame " + std::to_string(s.frame) + " (format " + std::to_string(int(format)) + "): " +
               std::to_string(copies) + " flowInput copies, expected " + std::to_string(expected));
        Expect(!(direct && c.flowInput), "flowInput made for an 8-bit frame");
        Expect(!(c.flowCreated && !direct && !c.flowInput), "no flowInput for a frame that needs the conversion");
        flowRuns[FormatIndex(format)] += runs;
        flowCopies[FormatIndex(format)] += copies;
        if (!fail.empty())
        {
            std::printf("FAIL %s (format %d)\n", fail.c_str(), int(format));
            return false;
        }
        if (thrown)
            continue;
        ++run.frames;
        // What frame generation and the runtime read this frame.
        const std::string motion = r.usedF5 ? (r.flowValid ? "f5(" + back.content + ")" : "zero")
                                   : r.flowValid ? "densify(flow(" + std::string(format != DXGI_FORMAT_R10G10B10A2_UNORM ? "" : "rgba8(") + back.content + (format != DXGI_FORMAT_R10G10B10A2_UNORM ? "" : ")") + "))"
                                                 : "zero";
        Expect(c.motion->content == motion, "frame " + std::to_string(s.frame) + ": motion " + c.motion->content + ", expected " + motion);
        const std::string depth = s.realDepth ? real.content : "half";
        Expect(c.depth->content == depth, "frame " + std::to_string(s.frame) + ": depth " + c.depth->content + ", expected " + depth);
        for (auto& o : c.owned)
            Expect(o->state == D3D12_RESOURCE_STATE_COMMON || o.get() == c.flowSparse.Get() || o.get() == c.flowScd.Get() ||
                   o.get() == c.flowHeld.Get() || o.get() == c.flowInput.Get(), o->name + " left outside COMMON");
        const int clears = counters.motionClears - before.motionClears + counters.depthClears - before.depthClears;
        run.totalClears += clears;
        if (steady && r.flowValid)
        {
            ++run.steadyFrames;
            run.steadyClears += clears;
            run.steadyCompose += counters.composeDispatches - before.composeDispatches;
        }
        if (!fail.empty())
        {
            std::printf("FAIL %s (format %d)\n", fail.c_str(), int(format));
            return false;
        }
    }
    return true;
}
int main(int argc, char** argv)
{
    const DXGI_FORMAT formats[] = { DXGI_FORMAT_R8G8B8A8_UNORM, DXGI_FORMAT_B8G8R8A8_UNORM, DXGI_FORMAT_R10G10B10A2_UNORM };
    Run run;
    auto fresh = [](Ctx& c, ID3D12Device& device, ID3D12GraphicsCommandList& list, ID3D12DescriptorHeap& heap,
                    ID3D12DescriptorHeap& clear, ID3D12DescriptorHeap& flowHeap, ID3D12DescriptorHeap& scd,
                    ID3D12PipelineState& compose, ID3D12PipelineState& densify, ID3D12RootSignature& root,
                    ID3D12RootSignature& flowRoot)
    {
        current = &c;
        c.device = &device; c.cmd = &list; c.heap = &heap; c.clearCpu = &clear; c.flowHeap = &flowHeap; c.flowScdClear = &scd;
        c.pipeline = &compose; c.flowDensify = &densify; c.root = &root; c.flowRoot = &flowRoot;
    };
    ID3D12Device device; ID3D12GraphicsCommandList list;
    ID3D12DescriptorHeap heap { "heap", kHeap }, clear { "clearCpu", kClear }, flowHeap { "flowHeap", kFlowHeap },
        scd { "flowScdClear", kScdClear };
    ID3D12PipelineState compose { "PresentCompose" }, densify { "PresentDensify" };
    ID3D12RootSignature root { "root" }, flowRoot { "flowRoot" };
    // Warm-up, steady, real depth on and off, a failure before the submission, F5 on and failing mid-frame,
    // FidelityFX failing, resize, Optical Flow unavailable.
    std::vector<Step> steps;
    int f = 0;
    auto add = [&](std::vector<Step>& v, int n, Step s)
    {
        for (int i = 0; i < n; ++i) { s.frame = f++; v.push_back(s); s.resize = false; s.format = DXGI_FORMAT_UNKNOWN; }
    };
    add(steps, 12, {});
    add(steps, 3, { 0, true });
    add(steps, 1, { 0, false, false, false, false, false, true });
    add(steps, 6, {});
    add(steps, 5, { 0, false, true });
    add(steps, 1, { 0, false, true, true });
    add(steps, 10, {});
    add(steps, 1, { 0, false, false, false, false, false, false, true });
    add(steps, 12, {});
    add(steps, 1, { 0, false, false, false, true });
    add(steps, 4, {});
    for (DXGI_FORMAT format : formats)
    {
        Ctx c;
        fresh(c, device, list, heap, clear, flowHeap, scd, compose, densify, root, flowRoot);
        if (!RunSteps(c, format, steps, run))
            return 2;
    }
    // The backbuffer format in one context: RGBA8 -> BGRA8 -> RGB10A2 -> RGBA8, twelve frames each, with a failure
    // before the submission right after each change and F5 once in between.
    std::vector<Step> change;
    for (DXGI_FORMAT format : { DXGI_FORMAT_R8G8B8A8_UNORM, DXGI_FORMAT_B8G8R8A8_UNORM, DXGI_FORMAT_R10G10B10A2_UNORM,
                                DXGI_FORMAT_R8G8B8A8_UNORM })
    {
        Step s {};
        s.format = format;
        add(change, 1, s);
        add(change, 1, { 0, false, false, false, false, false, true });
        add(change, 10, {});
    }
    add(change, 3, { 0, false, true });
    add(change, 9, {});
    {
        Ctx c;
        fresh(c, device, list, heap, clear, flowHeap, scd, compose, densify, root, flowRoot);
        if (!RunSteps(c, DXGI_FORMAT_R8G8B8A8_UNORM, change, run))
            return 2;
    }
    // Black Ops II. The 29 November 2026 logs showed 2560x1440, DXGI format 28, the shared texture and real scene
    // depth. The current 32-bit bridge (tools/dx9-x86: proxy_dxgi.cpp, dx9_wire.h, host.cpp, README.md) hands over
    // colour only, so BO2 through it gets the synthetic depth. Both are run below, and the two alternating.
    // Real depth on every frame: the synthetic depth is never made then (B2 does not apply); B1 and B3 do.
    std::vector<Step> bo2;
    add(bo2, 30, { 0, true });
    {
        Ctx c;
        fresh(c, device, list, heap, clear, flowHeap, scd, compose, densify, root, flowRoot);
        const int halfClears = counters.depthClears;
        if (!RunSteps(c, DXGI_FORMAT_R8G8B8A8_UNORM, bo2, run))
            return 2;
        if (counters.depthClears != halfClears)
        {
            std::printf("FAIL Black Ops II: the synthetic depth was cleared although real depth came every frame\n");
            return 2;
        }
    }
    // Synthetic depth, as the current bridge gives BO2: 2.1.14 clears it once for the texture (B2), 2.1.13 on every
    // frame. Then real and synthetic depth alternating in one context (10 synthetic, 10 real, 10 synthetic, 5 real,
    // 5 synthetic): 2.1.14 clears it again only on each return to the synthetic depth. Frame generation receives
    // 2.1.13's depth on every frame (RunSteps).
    const bool b2 = B2_ONCE;
    std::vector<Step> bo2s, bo2mix;
    add(bo2s, 30, {});
    add(bo2mix, 10, {});
    add(bo2mix, 10, { 0, true });
    add(bo2mix, 10, {});
    add(bo2mix, 5, { 0, true });
    add(bo2mix, 5, {});
    for (const auto* seq : { &bo2s, &bo2mix })
    {
        Ctx c;
        fresh(c, device, list, heap, clear, flowHeap, scd, compose, densify, root, flowRoot);
        const int before = counters.depthClears;
        int synthetic = 0, returns = 0;
        bool lastReal = true;
        for (const Step& s : *seq)
        {
            synthetic += !s.realDepth;
            returns += !s.realDepth && lastReal;
            lastReal = s.realDepth;
        }
        if (!RunSteps(c, DXGI_FORMAT_R8G8B8A8_UNORM, *seq, run))
            return 2;
        const int clears = counters.depthClears - before, expected = b2 ? returns : synthetic;
        if (clears != expected)
        {
            std::printf("FAIL Black Ops II (%s): %d synthetic depth clears, expected %d\n",
                        seq == &bo2s ? "synthetic depth" : "real and synthetic depth", clears, expected);
            return 2;
        }
        std::printf("Black Ops II %s: %d frames, %d synthetic depth clears (asserted)\n",
                    seq == &bo2s ? "synthetic depth" : "real and synthetic depth alternating", int(seq->size()), clears);
    }
    std::printf("%d frames over three formats, a format change in one context and Black Ops II: %d guide clears in all, "
                "%d in %d steady frames; %d flow-input copies in the steady frames; %d densify\n", run.frames,
                run.totalClears, run.steadyClears, run.steadyFrames, run.steadyCompose, counters.densify);
    const char* names[] = { "RGBA8", "BGRA8", "RGB10A2" };
    for (int i = 0; i < 3; ++i)
        std::printf("B3 %s: %d Optical Flow runs, %d flowInput copies (asserted per frame)\n", names[i], flowRuns[i],
                    flowCopies[i]);
    std::printf("guides: every frame gave frame generation 2.1.13's motion and depth; FidelityFX read the frame's codes\n");
    const bool waste = run.steadyClears > 0;
    if (argc > 1) return waste ? 0 : 1;   // --expect-waste: the 2.1.13 header
    if (waste) { std::printf("FAIL steady frames still clear guides that densify or the last clear already wrote\n"); return 1; }
    if (flowCopies[0] != 0 || flowCopies[1] != 0 || flowCopies[2] != flowRuns[2])
    {
        std::printf("FAIL flowInput copies per format\n");
        return 1;
    }
    return 0;
}
'''

reset = '                c.depthHalf = false;' if new else ''
code = (harness.replace('@HELPERS@', helpers).replace('@RECORD_FLOW@', record_flow)
        .replace('@RECORD_MOTION@', record_motion).replace('@BLOCK@', block).replace('@SUBMIT@', submit)
        .replace('@RESET@', reset).replace('READS_INPUT', 'true' if new else 'false')
        .replace('READS_FN', 'FlowReadsInput()' if new else 'false')
        .replace('B2_ONCE', 'true' if new else 'false'))
with tempfile.TemporaryDirectory() as td:
    exe = Path(td) / 'guides214'
    (Path(td) / 'guides214.cpp').write_text(code)
    flags = ['-fsanitize=address,undefined', '-fno-sanitize-recover=all'] if not args.expect_waste else []
    subprocess.run(['g++', '-std=c++20', '-O1', '-Wall', '-Werror', '-Wno-unused-variable', '-Wno-unused-but-set-variable',
                    *flags, str(Path(td) / 'guides214.cpp'), '-o', str(exe)], check=True)
    result = subprocess.run([str(exe)] + (['--expect-waste'] if args.expect_waste else []))
    sys.exit(result.returncode)
