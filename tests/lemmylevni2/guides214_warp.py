"""Lemmylevni 2.1.14 (P0): the guides frame generation receives, 2.1.13 against 2.1.14, on D3D12 WARP, bit for bit.

The guide work of Context::Frame is cut out of both headers (b78b5356 for 2.1.13 and the current one) and compiled
twice into one test: the frame's prologue (the texture set made in `if (!input)`, the backbuffer copied into `input`),
the guide block (synthetic depth or the real depth copy, then RecordMotion), RecordMotion, RecordFlow, FlowReady with
its densify program, CreateGuideViews, ClearGuide, ReadSceneCut/QueueSceneCut, F5Ready, ResetSize and the code after
ExecuteCommandLists. Each version gets its own list, run on the same WARP queue in turn. FidelityFX Optical Flow is
replaced by a small compute pass that derives vectors and a scene-change score from the colour it is given, through a
view of that texture's own format as FidelityFX makes it (so it sees what B3 changed: 8-bit frames read in place, RGB10A2 converted), and binds its own descriptor
heap as FidelityFX does. F5 is a stand-in that writes motion through its own heap on valid frames.

After every submitted frame the test reads back and compares on their own: the motion and depth guides, the flow
vectors and the held motion, and the flags (flow valid, F5 used, scene cut). Sequences: warm-up, steady frames, real
depth on and off, a failure after the guides and before the submission, F5 on and failing mid-frame, a resize,
FidelityFX failing; the backbuffer format RGBA8 -> BGRA8 -> RGB10A2 -> RGBA8 in the same context (ResetSize as Frame
calls it); and Black Ops II at 2560x1440, DXGI format 28 R8G8B8A8_UNORM: with real scene depth on every frame as its
29 November 2026 logs show it, with the synthetic depth the current colour-only 32-bit bridge gives it, and with the
two alternating in one context. Sizes 1920x1080, 2560x1440 and 3840x2160. The D3D12 debug layer validates
every submission when it is available; --gbv adds GPU-based validation (WARP214_AGILITY_DIR provides the layer).

  python tests/lemmylevni2/guides214_warp.py [--gbv] [--sizes 1920x1080,...] [<2.1.13 PresentExperimental.h>]
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import os
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
AMD = ROOT / 'OptiScaler/dlssnr/amd'
BASE = 'b78b5356fda0624f7f3f0bdeec8029e1e37f2f0c'


def cut(text, start, end, include_end=False):
    i = text.index(start)
    j = text.index(end, i + len(start))
    return text[i:j + (len(end) if include_end else 0)]


def pieces(text):
    text = text.lstrip('\ufeff').replace('\r\n', '\n')
    frame = cut(text, '    bool Frame(ID3D12Resource* back,', '    ComPtr<ID3D12DescriptorHeap> composeHeap;')
    p = {
        'CTOR': cut(text, '        D3D12_DESCRIPTOR_HEAP_DESC hd {};\n        hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;\n'
                    '        hd.NumDescriptors = 2;', '    ComPtr<ID3D12Resource> Texture('),
        'TEXTURE': cut(text, '    ComPtr<ID3D12Resource> Texture(DXGI_FORMAT f,', '    // Bind these views once per resource set.'),
        'VIEWS': cut(text, '    void CreateGuideViews()', '    void CreateFlowViews()'),
        'FLOW': cut(text, '    void CreateFlowViews()', '    // openfg-dump'),
        'RECORD_FLOW': cut(text, '    bool RecordFlow(bool realDepth)', '    // Lemmylevni 2.0: the motion engine asked for.'),
        'F5': cut(text, '    // Lemmylevni 2.0: the motion engine asked for.', "    // One frame's guide motion from the engine asked for."),
        'RECORD_MOTION': cut(text, '    void RecordMotion(', '    // With neural off only the optical-flow guides are made'),
        'RESET': cut(text, '    bool resizeMissed = false;\n    void ResetSize()', '    // The mochizuki network and what NR keeps with it'),
        'CREATE': cut(frame, '        if (!input)\n        {\n', '        if (desc.Width != width || desc.Height != height || desc.Format != format)')
        .replace('AmdPreSr::ResidualStabilizer', 'Nothing'),
        'BLOCK': cut(frame, '        Transition(cmd.Get(), back, backState, D3D12_RESOURCE_STATE_COPY_SOURCE);',
                     'RecordMotion(realDepth, flowValid, sceneCut, flowJustValid, usedF5);', include_end=True),
        'SUBMIT': cut(frame, '            queue->ExecuteCommandLists(1, lists);',
                      '        Check(queue->Signal(fence.Get(), ++serial));')[len('            queue->ExecuteCommandLists(1, lists);'):],
    }
    # 2.1.17 clears the one idle CPU event on resize. Keep the actual helper in
    # the fixture too. These guide tests use the WARP queue's own wait mechanism.
    if 'ClearCompletion();' in p['RESET']:
        p['RESET'] = cut(text, '    HANDLE idleCompletion = nullptr;', '    ~Context()') + p['RESET']
    # Only extract the guide path. The late reference callback belongs to the NR consumer
    # and is exercised by references216.py. The rotation and persistent SRV update affect guides.
    p['ROTATE'] = ''
    if '    void ReferenceBarriers(' in p['FLOW']:
        p['FLOW'] = p['FLOW'].replace(cut(p['FLOW'], '    void ReferenceBarriers(', '    bool FlowReady()'), '')
        p['ROTATE'] = cut(frame, '        if (references.Rotate(input)', '        Check(allocator->Reset());')
    # Test counters, nothing else: every RecordFlow that got past FlowReady, and every PresentCompose dispatch into
    # flowInput (the copy B3 removes for R8G8B8A8_UNORM frames).
    rf = p['RECORD_FLOW']
    assert rf.count('        if (!FlowReady())\n            return false;\n') == 1
    assert rf.count('cmd->SetPipelineState(pipeline.Get());') == 1
    rf = rf.replace('        if (!FlowReady())\n            return false;\n',
                    '        if (!FlowReady())\n            return false;\n        ++flowAttempts;\n')
    p['RECORD_FLOW'] = rf.replace('cmd->SetPipelineState(pipeline.Get());',
                                  'cmd->SetPipelineState(pipeline.Get());\n        ++flowInputCopies;')
    p['TRANSITION'] = cut(text, 'inline void Transition(ID3D12GraphicsCommandList* c, ID3D12Resource* r,', '\n}\n') + '\n}\n'
    p['CHECK'] = cut(text, 'inline void Check(HRESULT h)\n', '// The backbuffers NR takes')
    return p


PRELUDE = r'''
#include "warp214.h"
#include "PresentShaders212.h"
#include "FrameReferences216.h"
#include "../Status222.h"
#include <functional>
#include <utility>
#include <memory>
#include <stdexcept>
#include <string>
using Microsoft::WRL::ComPtr;
#define LOG_INFO(...) ((void) 0)
#define LOG_WARN(...) ((void) 0)
#define LOG_ERROR(...) ((void) 0)
namespace DlssNr::Perf212
{
enum class Stage { Allocate };
struct Scope { explicit Scope(Stage) {} };
}
@CHECK@
@TRANSITION@
// The product's configuration, as far as the guides read it.
template <class T> struct Opt { T v {}; T value_or_default() const { return v; } };
struct Cfg
{
    Opt<int> LegacyFlowEngine;
    Opt<double> LegacyFlowCamera, LegacyFlowEdges, LegacyFlowStillHud, LegacyFlowBackground;
    Opt<bool> FGXeFGDepthInverted;
};
struct Config { static Cfg* Instance() { static Cfg c; return &c; } };
struct Nothing
{
    Nothing() = default;
    explicit Nothing(ID3D12Device*) {}
    void InvalidateHistory() {}
    void Invalidate() {}
};
static ID3D12Device* g_device = nullptr;
static bool g_ffxDispatchFails = false;

// F5's stand-in: motion arrives and leaves in NON_PIXEL_SHADER_RESOURCE (F5Flow.cpp); from its second frame it writes
// every pixel through its own descriptor heap.
struct F5Flow
{
    struct Settings { double camera = 0, edges = 0, stillHud = 0, background = 0; };
    ComPtr<ID3D12DescriptorHeap> gpuHeap, cpuHeap;
    bool failed = false, failNext = false;
    int frames = 0;
    bool Init(ID3D12Device* d)
    {
        D3D12_DESCRIPTOR_HEAP_DESC hd {};
        hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
        hd.NumDescriptors = 1;
        hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
        Check(d->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&gpuHeap)));
        hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_NONE;
        Check(d->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&cpuHeap)));
        return true;
    }
    bool Failed() const { return failed; }
    const char* Error() const { return "stand-in failure"; }
    bool Ready() const { return true; }
    void Reset() { frames = 0; }
    bool ReadSceneCut() { return false; }
    bool Record(ID3D12GraphicsCommandList* c, ID3D12Resource*, DXGI_FORMAT, ID3D12Resource*, bool, ID3D12Resource* motion,
                UINT, UINT, const Settings&)
    {
        if (failNext)
        {
            failed = true;
            failNext = false;
            return false;
        }
        if (++frames < 2)
            return false;
        D3D12_UNORDERED_ACCESS_VIEW_DESC u {};
        u.Format = DXGI_FORMAT_R16G16_FLOAT;
        u.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D;
        g_device->CreateUnorderedAccessView(motion, nullptr, &u, gpuHeap->GetCPUDescriptorHandleForHeapStart());
        g_device->CreateUnorderedAccessView(motion, nullptr, &u, cpuHeap->GetCPUDescriptorHandleForHeapStart());
        ID3D12DescriptorHeap* heaps[] = { gpuHeap.Get() };
        c->SetDescriptorHeaps(1, heaps);
        Transition(c, motion, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
        const float v[4] = { .25f * frames, -.5f * frames, 0, 0 };
        c->ClearUnorderedAccessViewFloat(gpuHeap->GetGPUDescriptorHandleForHeapStart(),
                                         cpuHeap->GetCPUDescriptorHandleForHeapStart(), motion, v, 0, nullptr);
        Transition(c, motion, D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
        return true;
    }
};

// FidelityFX Optical Flow's interface as RecordFlow and FlowReady use it, served by a compute pass.
#define FFX_OPTICALFLOW_CONTEXT_COUNT 1
typedef int FfxErrorCode;
enum { FFX_OK = 0 };
enum { FFX_API_RESOURCE_STATE_COMPUTE_READ = 1, FFX_API_RESOURCE_STATE_COMMON = 2, FFX_API_RESOURCE_USAGE_UAV = 4,
       FFX_API_BACKBUFFER_TRANSFER_FUNCTION_SRGB = 1 };
struct FfxInterface {};
struct FfxDevice {};
struct FfxDimensions2D { uint32_t width, height; };
struct FfxOpticalflowContextDescription { FfxInterface backendInterface; FfxDimensions2D resolution; };
struct FfxCreateResourceDescription { FfxDimensions2D resourceDescription; };
struct FfxOpticalflowSharedResourceDescriptions { FfxCreateResourceDescription opticalFlowVector, opticalFlowSCD; };
struct FfxOpticalflowContext { UINT w = 0, h = 0, seed = 0; ComPtr<ID3D12DescriptorHeap> heap; };
struct FfxResourceDescription { ID3D12Resource* resource; int usage; };
struct FfxApiResource { ID3D12Resource* resource; int state; };
struct FfxFloatCoords2D { float x, y; };
struct FfxOpticalflowDispatchDescription
{
    void* commandList;
    FfxApiResource color, opticalFlowVector, opticalFlowSCD;
    bool reset;
    int backbufferTransferFunction;
    FfxFloatCoords2D minMaxLuminance;
};
static size_t ffxGetScratchMemorySizeDX12(int) { return 256; }
static FfxDevice OptiFfxGetDeviceDX12(ID3D12Device*) { return {}; }
static FfxErrorCode ffxGetInterfaceDX12(FfxInterface*, FfxDevice, void*, size_t, int) { return FFX_OK; }
static FfxErrorCode OptiFfxOpticalflowContextCreate(FfxOpticalflowContext* c, const FfxOpticalflowContextDescription* d)
{
    c->w = d->resolution.width;
    c->h = d->resolution.height;
    c->seed = 0;
    D3D12_DESCRIPTOR_HEAP_DESC hd {};
    hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
    hd.NumDescriptors = 3;
    hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
    Check(g_device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&c->heap)));
    return FFX_OK;
}
static FfxErrorCode OptiFfxOpticalflowGetSharedResourceDescriptions(FfxOpticalflowContext* c,
                                                                    FfxOpticalflowSharedResourceDescriptions* s)
{
    s->opticalFlowVector.resourceDescription = { (c->w + 7) / 8, (c->h + 7) / 8 };
    s->opticalFlowSCD.resourceDescription = { 3, 1 };
    return FFX_OK;
}
static void OptiFfxOpticalflowContextDestroy(FfxOpticalflowContext* c) { c->heap.Reset(); }
static FfxResourceDescription ffxGetResourceDescriptionDX12(ID3D12Resource* r, int usage = 0) { return { r, usage }; }
static FfxApiResource OptiFfxGetResourceDX12(ID3D12Resource* r, FfxResourceDescription, const wchar_t*, int state)
{
    return { r, state };
}
static void* OptiFfxGetCommandListDX12(ID3D12GraphicsCommandList* c) { return c; }

static const char kFakeFlow[] = R"(Texture2D<float4> colour:register(t0); RWTexture2D<int2> vectors:register(u0);
RWTexture2D<uint> scd:register(u1); cbuffer C:register(b0){uint w,h,seed,pad;}
[numthreads(8,8,1)] void main(uint3 p:SV_DispatchThreadID){
 uint vw,vh; vectors.GetDimensions(vw,vh);
 if(p.x<vw&&p.y<vh){uint2 s=min(p.xy*8+3,uint2(w-1,h-1)); float4 c=colour.Load(int3(s,0));
  vectors[p.xy]=int2(int(round((c.r-c.b)*96.0))+int(seed%5)-2,int(round((c.g-.5)*64.0)));}
 if(p.x<3&&p.y==0){bool cut=seed%13==12; scd[uint2(p.x,0)]=p.x==0?asuint(cut?.6f:.1f):p.x==1?(cut?1u:0u):0u;}})";
static ComPtr<ID3D12RootSignature> g_flowRoot;
static ComPtr<ID3D12PipelineState> g_flowPso;
static FfxErrorCode OptiFfxOpticalflowContextDispatch(FfxOpticalflowContext* ctx, const FfxOpticalflowDispatchDescription* d)
{
    if (g_ffxDispatchFails)
        return 1;
    if (!g_flowPso)
    {
        D3D12_DESCRIPTOR_RANGE ranges[2] {};
        ranges[0] = { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 1, 0, 0, 0 };
        ranges[1] = { D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 2, 0, 0, 1 };
        D3D12_ROOT_PARAMETER params[2] {};
        params[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        params[0].DescriptorTable = { 2, ranges };
        params[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        params[1].Constants = { 0, 0, 4 };
        D3D12_ROOT_SIGNATURE_DESC rd {};
        rd.NumParameters = 2;
        rd.pParameters = params;
        ComPtr<ID3DBlob> b, e;
        Check(D3D12SerializeRootSignature(&rd, D3D_ROOT_SIGNATURE_VERSION_1, &b, &e));
        Check(g_device->CreateRootSignature(0, b->GetBufferPointer(), b->GetBufferSize(), IID_PPV_ARGS(&g_flowRoot)));
        ComPtr<ID3DBlob> code;
        Check(D3DCompile(kFakeFlow, sizeof(kFakeFlow) - 1, "fake flow", nullptr, nullptr, "main", "cs_5_0", 0, 0, &code, &e));
        D3D12_COMPUTE_PIPELINE_STATE_DESC pd {};
        pd.pRootSignature = g_flowRoot.Get();
        pd.CS = { code->GetBufferPointer(), code->GetBufferSize() };
        Check(g_device->CreateComputePipelineState(&pd, IID_PPV_ARGS(&g_flowPso)));
    }
    auto* c = static_cast<ID3D12GraphicsCommandList*>(d->commandList);
    if (d->reset)
        ctx->seed = 0;
    const UINT seed = ctx->seed++;
    if (d->color.state != FFX_API_RESOURCE_STATE_COMPUTE_READ || d->opticalFlowVector.state != FFX_API_RESOURCE_STATE_COMMON ||
        d->opticalFlowSCD.state != FFX_API_RESOURCE_STATE_COMMON)
        throw std::runtime_error("fake flow: unexpected resource states");
    // As FidelityFX: a view of the colour texture's own format, its own heap bound to the list.
    const UINT stride = g_device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
    auto cpu = ctx->heap->GetCPUDescriptorHandleForHeapStart();
    D3D12_SHADER_RESOURCE_VIEW_DESC sv {};
    sv.Format = d->color.resource->GetDesc().Format;
    sv.ViewDimension = D3D12_SRV_DIMENSION_TEXTURE2D;
    sv.Shader4ComponentMapping = D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
    sv.Texture2D.MipLevels = 1;
    g_device->CreateShaderResourceView(d->color.resource, &sv, cpu);
    cpu.ptr += stride;
    D3D12_UNORDERED_ACCESS_VIEW_DESC uv {};
    uv.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D;
    uv.Format = DXGI_FORMAT_R16G16_SINT;
    g_device->CreateUnorderedAccessView(d->opticalFlowVector.resource, nullptr, &uv, cpu);
    cpu.ptr += stride;
    uv.Format = DXGI_FORMAT_R32_UINT;
    g_device->CreateUnorderedAccessView(d->opticalFlowSCD.resource, nullptr, &uv, cpu);
    ID3D12DescriptorHeap* heaps[] = { ctx->heap.Get() };
    c->SetDescriptorHeaps(1, heaps);
    c->SetComputeRootSignature(g_flowRoot.Get());
    c->SetPipelineState(g_flowPso.Get());
    c->SetComputeRootDescriptorTable(0, ctx->heap->GetGPUDescriptorHandleForHeapStart());
    const UINT k[4] = { ctx->w, ctx->h, seed, 0 };
    c->SetComputeRoot32BitConstants(1, 4, k, 0);
    Transition(c, d->opticalFlowVector.resource, D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
    Transition(c, d->opticalFlowSCD.resource, D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
    const auto vd = d->opticalFlowVector.resource->GetDesc();
    c->Dispatch((UINT(vd.Width) + 7) / 8, (vd.Height + 7) / 8, 1);
    Transition(c, d->opticalFlowVector.resource, D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_COMMON);
    Transition(c, d->opticalFlowSCD.resource, D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_COMMON);
    return FFX_OK;
}
'''

CONTEXT = r'''
struct @NAME@
{
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12CommandQueue> queue;
    ComPtr<ID3D12CommandAllocator> allocator;
    ComPtr<ID3D12GraphicsCommandList> cmd;
    ComPtr<ID3D12Resource> input, motion, depth, output;
    LemmySdr::FrameReferences<ComPtr<ID3D12Resource>> references;
    ComPtr<ID3D12Resource> retired[2], olderGuides[2];
    UINT64 retiredUntil = 0, olderUntil = 0, serial = 0;
    bool depthHalf = false;
    ComPtr<ID3D12DescriptorHeap> heap, clearCpu;
    ComPtr<ID3D12RootSignature> root;
    ComPtr<ID3D12PipelineState> pipeline;
    FfxOpticalflowContext flowContext {};
    std::vector<unsigned char> flowScratch;
    ComPtr<ID3D12Resource> flowInput, flowSparse, flowScd, flowHeld, flowScdReadback;
    ComPtr<ID3D12DescriptorHeap> flowHeap, flowScdClear;
    ComPtr<ID3D12RootSignature> flowRoot;
    ComPtr<ID3D12PipelineState> flowDensify;
    bool flowCreated = false, flowFailed = false, sceneReadbackPending = false;
    UINT flowFrames = 0;
    UINT flowAttempts = 0, flowInputCopies = 0; // test counters (see pieces())
    std::unique_ptr<F5Flow> f5;
    bool f5Reported = false, f5WasValid = false, lastUsedF5 = false;
    std::unique_ptr<Nothing> mochizuki, stabilizer, koruma;
    // The filter runs after guide generation. Observe its history reset without changing pixels.
    struct BoilHistory
    {
        UINT resets = 0;
        void Invalidate() { ++resets; }
    } boil;
    bool stableLast = false, lastFlowValid = false;
    struct Grid { UINT width = 0, height = 0; } foveationGrid;
    UINT width = 0, height = 0;
    DXGI_FORMAT format = DXGI_FORMAT_UNKNOWN;
    Warp214::Gpu* warp = nullptr; // not `gpu`: 2.1.13's guide block has a local of that name
    @NAME@(Warp214::Gpu& g, ID3D12Device* d) : device(d), queue(g.queue), warp(&g)
    {
        Check(d->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&allocator)));
        Check(d->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, allocator.Get(), nullptr, IID_PPV_ARGS(&cmd)));
        Check(cmd->Close());
@CTOR@
@TEXTURE@
@VIEWS@
@FLOW@
@RECORD_FLOW@
@F5@
@RECORD_MOTION@
@RESET@
    struct Result { bool flowValid, usedF5, sceneCut; };
    // Frame's guide work for one backbuffer: its texture set when there is none, the copy into `input`, the guide
    // block, the end of the list. `beforeClose` records the readbacks. Without `submit` the list is closed and never
    // executed, as when a later step of Frame throws.
    Result Guides(ID3D12Resource* back, D3D12_RESOURCE_STATES backState, ID3D12Resource* realDepth, bool submit,
                  const std::function<void()>& beforeClose)
    {
        auto desc = back->GetDesc();
@CREATE@
@ROTATE@
        Check(allocator->Reset());
        Check(cmd->Reset(allocator.Get(), nullptr));
@BLOCK@
        Transition(cmd.Get(), input.Get(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_STATE_COMMON);
        Transition(cmd.Get(), motion.Get(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,
                   D3D12_RESOURCE_STATE_COMMON);
        Transition(cmd.Get(), depth.Get(), D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, D3D12_RESOURCE_STATE_COMMON);
        (void) flowJustValid;
        const Result out { flowValid, usedF5, sceneCut };
        if (!submit)
        {
            Check(cmd->Close());
            return out;
        }
        beforeClose();
        Check(cmd->Close());
        ID3D12CommandList* lists[] = { cmd.Get() };
        queue->ExecuteCommandLists(1, lists);
@SUBMIT@
        warp->Wait();
        ++serial;
        warp->Messages();
        ++warp->validated;
        return out;
    }
};
'''

MAIN = r'''
struct Probe
{
    Warp214::Readback motion, depth, sparse, held;
    bool flow = false;
    template <class C> void Record(Warp214::Gpu& g, C& c)
    {
        const auto common = D3D12_RESOURCE_STATE_COMMON;
        g.Record(c.cmd.Get(), c.motion.Get(), common, motion);
        g.Record(c.cmd.Get(), c.depth.Get(), common, depth);
        flow = c.flowSparse && c.flowHeld;
        if (flow)
        {
            g.Record(c.cmd.Get(), c.flowSparse.Get(), common, sparse);
            g.Record(c.cmd.Get(), c.flowHeld.Get(), common, held);
        }
    }
};

struct Step
{
    bool realDepth = false, f5 = false, f5Fails = false, ffxFails = false, throws = false, resize = false;
    DXGI_FORMAT format = DXGI_FORMAT_UNKNOWN;
};

static std::vector<unsigned char> Pixels(const Warp214::Scene& scene, UINT i, DXGI_FORMAT f, UINT w, UINT h)
{
    std::vector<unsigned char> rgba, nr;
    scene.Make(i, rgba, nr);
    if (f == DXGI_FORMAT_B8G8R8A8_UNORM)
        for (size_t p = 0; p < rgba.size(); p += 4)
            std::swap(rgba[p], rgba[p + 2]);
    else if (f == DXGI_FORMAT_R10G10B10A2_UNORM)
        for (UINT y = 0; y < h; ++y)
            for (UINT x = 0; x < w; ++x)
            {
                unsigned char* q = &rgba[(size_t(y) * w + x) * 4];
                const uint32_t lo = (x + 3 * y + i) & 3u;
                const uint32_t v = (uint32_t(q[0]) * 4 + lo) | ((uint32_t(q[1]) * 4 + (lo ^ 1u)) << 10) |
                                   ((uint32_t(q[2]) * 4 + (lo ^ 2u)) << 20) | (uint32_t((x + y) & 3u) << 30);
                std::memcpy(q, &v, 4);
            }
    return rgba;
}

static std::vector<float> DepthPixels(UINT i, UINT w, UINT h)
{
    std::vector<float> d(size_t(w) * h);
    for (UINT y = 0; y < h; ++y)
        for (UINT x = 0; x < w; ++x)
        {
            const uint32_t k = Warp214::Scene::Hash(x * 131u + y * 977u + i * 7u);
            d[size_t(y) * w + x] = .05f + .9f * float((x / 37 + y / 23 + i) % 17) / 17.f + float(k & 255) * 1e-5f;
        }
    return d;
}

// The flow vectors only on a frame Optical Flow wrote them, the held motion only on a frame densify wrote it (every
// texel each time); before their first write both textures hold whatever the allocation held, which nothing reads.
static void Compare(Warp214::Gpu& g, const Probe& a, const Probe& b, const std::string& where, bool vectors, bool held)
{
    auto same = [&](const char* what, const Warp214::Readback& x, const Warp214::Readback& y)
    {
        const auto d = Warp214::Diff(g.Bytes(x), g.Bytes(y), x.width, x.texel);
        if (!d.empty())
            Warp214::Fail(where + ": " + what + " differs from 2.1.13, " + d);
    };
    same("motion guide (R16G16_FLOAT)", a.motion, b.motion);
    same("depth guide (R32_FLOAT)", a.depth, b.depth);
    if (a.flow != b.flow)
        Warp214::Fail(where + ": only one version has the Optical Flow textures");
    if (a.flow && vectors)
        same("flow vectors (what Optical Flow made of the colour it read)", a.sparse, b.sparse);
    if (a.flow && held)
        same("held motion", a.held, b.held);
}

struct Totals
{
    UINT frames = 0, flowFrames = 0, f5Frames = 0, realDepthFrames = 0, unsubmitted = 0;
    // Per backbuffer format: Optical Flow frames, and PresentCompose copies into flowInput of 2.1.13 and 2.1.14.
    std::map<int, std::array<UINT, 3>> copies;
};
static const char* FormatName(int f)
{
    return f == DXGI_FORMAT_R8G8B8A8_UNORM ? "RGBA8" : f == DXGI_FORMAT_B8G8R8A8_UNORM ? "BGRA8" : "RGB10A2";
}

static void Sequence(Warp214::Gpu& g, const char* name, UINT w, UINT h, DXGI_FORMAT first, const std::vector<Step>& steps,
                     Totals& total, bool rotate = false)
{
    Ctx213 a(g, g.device.Get());
    Ctx214 b(g, g.device.Get());
    auto resetSize = [&]() {
        const UINT before = b.boil.resets;
        a.ResetSize();
        const auto generation = DlssNr::Status222::monitor.Ticket();
        b.ResetSize();
        if (DlssNr::Status222::monitor.Ticket() != generation + 1)
            Warp214::Fail("ResetSize must expire the previous status sample exactly once");
        if (b.boil.resets != before + 1)
            Warp214::Fail("ResetSize must invalidate Boiling Filter history exactly once");
    };
    Warp214::Scene scene(w, h, w + 7 * h);
    std::map<int, ComPtr<ID3D12Resource>> backs;
    auto back = [&](DXGI_FORMAT f)
    {
        auto& r = backs[int(f)];
        if (!r)
            r = g.Texture(w, h, f, D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET);
        return r.Get();
    };
    auto realDepth = g.Texture(w, h, DXGI_FORMAT_R32_FLOAT, D3D12_RESOURCE_FLAG_NONE);
    DXGI_FORMAT format = first;
    Probe pa, pb;
    Totals t;
    for (UINT i = 0; i < steps.size(); ++i)
    {
        const Step& s = steps[i];
        const std::string where = std::string(name) + " " + std::to_string(w) + "x" + std::to_string(h) + " frame " +
                                  std::to_string(i);
        if (s.format != DXGI_FORMAT_UNKNOWN && s.format != format)
        {
            // A new backbuffer format: Frame skips frames until ResizeWatch confirms it, then calls ResetSize.
            format = s.format;
            resetSize();
        }
        if (s.resize)
            resetSize();
        Config::Instance()->LegacyFlowEngine.v = s.f5 ? 1 : 0;
        if (s.f5Fails)
        {
            if (a.f5)
                a.f5->failNext = true;
            if (b.f5)
                b.f5->failNext = true;
        }
        g_ffxDispatchFails = s.ffxFails;
        ID3D12Resource* bb = back(format);
        const auto pixels = Pixels(scene, i, format, w, h);
        g.Upload(g.cmd.Get(), bb, D3D12_RESOURCE_STATE_COMMON, pixels.data());
        if (s.realDepth)
        {
            const auto z = DepthPixels(i, w, h);
            g.Upload(g.cmd.Get(), realDepth.Get(), D3D12_RESOURCE_STATE_COMMON, z.data());
        }
        g.Run();
        const UINT attemptsA = a.flowAttempts, attemptsB = b.flowAttempts;
        const UINT copiesA = a.flowInputCopies, copiesB = b.flowInputCopies;
        Ctx213::Result ra {};
        Ctx214::Result rb {};
        try
        {
            ra = a.Guides(bb, D3D12_RESOURCE_STATE_COMMON, s.realDepth ? realDepth.Get() : nullptr, !s.throws,
                          [&] { pa.Record(g, a); });
            rb = b.Guides(bb, D3D12_RESOURCE_STATE_COMMON, s.realDepth ? realDepth.Get() : nullptr, !s.throws,
                          [&] { pb.Record(g, b); });
        }
        catch (const std::exception& e)
        {
            Warp214::Fail(where + ": " + e.what());
        }
        if (ra.flowValid != rb.flowValid || ra.usedF5 != rb.usedF5 || ra.sceneCut != rb.sceneCut)
            Warp214::Fail(where + ": flags differ (flow valid, F5, scene cut)");
        // B3, asserted on every frame: 2.1.13 converts the colour into flowInput whenever Optical Flow runs; 2.1.14 only
        // for RGB10A2, and an 8-bit (RGBA8 or BGRA8) context never makes flowInput at all.
        const UINT attempts = a.flowAttempts - attemptsA;
        if (b.flowAttempts - attemptsB != attempts)
            Warp214::Fail(where + ": Optical Flow ran a different number of times");
        const UINT oldCopies = a.flowInputCopies - copiesA, newCopies = b.flowInputCopies - copiesB;
        const bool direct = format == DXGI_FORMAT_R8G8B8A8_UNORM || format == DXGI_FORMAT_B8G8R8A8_UNORM;
        const UINT expected = direct ? 0u : attempts;
        if (oldCopies != attempts)
            Warp214::Fail(where + ": 2.1.13 made " + std::to_string(oldCopies) + " flowInput copies for " +
                          std::to_string(attempts) + " Optical Flow runs");
        if (newCopies != expected)
            Warp214::Fail(where + ": 2.1.14 made " + std::to_string(newCopies) + " flowInput copies, expected " +
                          std::to_string(expected) + " for " + FormatName(format));
        if (b.flowCreated && direct == bool(b.flowInput))
            Warp214::Fail(where + ": 2.1.14 flowInput exists for the wrong format");
        if (a.flowCreated && !a.flowInput)
            Warp214::Fail(where + ": 2.1.13 lost flowInput");
        auto& c = t.copies[int(format)];
        c[0] += attempts;
        c[1] += oldCopies;
        c[2] += newCopies;
        if (s.throws)
        {
            ++t.unsubmitted;
            continue;
        }
        if (rotate)
        {
            if (!b.references.Prepare([&]() { return uint64_t(w) * h * 4; },
                                      [&]() { return b.Texture(format, D3D12_RESOURCE_FLAG_NONE); }))
                Warp214::Fail(where + ": cannot allocate reference textures");
            b.references.current = i + 1;
        }
        Compare(g, pa, pb, where, attempts > 0 && !s.ffxFails, ra.flowValid && !ra.usedF5);
        ++t.frames;
        t.flowFrames += ra.flowValid && !ra.usedF5;
        t.f5Frames += ra.usedF5;
        t.realDepthFrames += s.realDepth;
    }
    std::printf("PASS %s %ux%u: %u frames identical (motion, depth, flow vectors, held motion, flags); %u with valid "
                "Optical Flow, %u F5, %u real depth, %u lists never submitted\n",
                name, w, h, t.frames, t.flowFrames, t.f5Frames, t.realDepthFrames, t.unsubmitted);
    std::fflush(stdout);
    total.frames += t.frames;
    total.flowFrames += t.flowFrames;
    total.f5Frames += t.f5Frames;
    total.realDepthFrames += t.realDepthFrames;
    total.unsubmitted += t.unsubmitted;
    for (auto& [f, c] : t.copies)
        for (int k = 0; k < 3; ++k)
            total.copies[f][k] += c[k];
}

int main(int argc, char** argv)
{
    bool gbv = false;
    std::vector<std::pair<UINT, UINT>> sizes;
    for (int i = 1; i < argc; ++i)
    {
        UINT w = 0, h = 0;
        if (!std::strcmp(argv[i], "--gbv"))
            gbv = true;
        else if (std::sscanf(argv[i], "%ux%u", &w, &h) == 2)
            sizes.emplace_back(w, h);
    }
    Warp214::Gpu g;
    g.Init(true, gbv);
    g_device = g.device.Get();
    std::printf("guides214_warp: %s\n", g.Mode());
    // As tests/lemmylevni2/guides214.py: warm-up, steady, real depth on and off, a failure before the submission,
    // steady, F5 and F5 failing mid-frame, steady, a resize, steady, FidelityFX failing, then synthetic guides.
    std::vector<Step> main;
    auto add = [](std::vector<Step>& v, int n, Step s)
    {
        for (int i = 0; i < n; ++i)
        {
            v.push_back(s);
            s.resize = false;
            s.format = DXGI_FORMAT_UNKNOWN;
        }
    };
    Step plain, real, thrown, f5, f5Fails, resize, ffx;
    real.realDepth = true;
    thrown.throws = true;
    f5.f5 = true;
    f5Fails.f5 = f5Fails.f5Fails = true;
    resize.resize = true;
    ffx.ffxFails = true;
    add(main, 12, plain);
    add(main, 3, real);
    add(main, 1, thrown);
    add(main, 6, plain);
    add(main, 5, f5);
    add(main, 1, f5Fails);
    add(main, 10, plain);
    add(main, 1, resize);
    add(main, 12, plain);
    add(main, 1, ffx);
    add(main, 4, plain);
    // The backbuffer format in the same context: RGBA8 -> BGRA8 -> RGB10A2 -> RGBA8, ten frames each.
    std::vector<Step> formats;
    for (DXGI_FORMAT f : { DXGI_FORMAT_R8G8B8A8_UNORM, DXGI_FORMAT_B8G8R8A8_UNORM, DXGI_FORMAT_R10G10B10A2_UNORM,
                           DXGI_FORMAT_R8G8B8A8_UNORM })
    {
        Step s;
        s.format = f;
        add(formats, 10, s);
    }
    // Black Ops II, 29 November 2026 logs: 2560x1440, DXGI format 28, the shared texture, real scene depth. The
    // current 32-bit bridge (tools/dx9-x86) hands over colour only, so BO2 through it gets the synthetic depth: both,
    // and the two alternating in one context.
    std::vector<Step> bo2, bo2Synthetic, bo2Mix;
    add(bo2, 30, real);
    add(bo2Synthetic, 30, plain);
    add(bo2Mix, 10, plain);
    add(bo2Mix, 10, real);
    add(bo2Mix, 10, plain);
    add(bo2Mix, 5, real);
    add(bo2Mix, 5, plain);
    Totals total;
    Sequence(g, "rotating colour references RGBA8>BGRA8>RGB10A2>RGBA8", 640, 368,
             DXGI_FORMAT_R8G8B8A8_UNORM, formats, total, true);
    for (auto [w, h] : sizes)
    {
        Sequence(g, "guides", w, h, DXGI_FORMAT_R8G8B8A8_UNORM, main, total);
        if (w < 3840)
        {
            Sequence(g, "guides BGRA8", w, h, DXGI_FORMAT_B8G8R8A8_UNORM, main, total);
            Sequence(g, "guides RGB10A2", w, h, DXGI_FORMAT_R10G10B10A2_UNORM, main, total);
        }
        Sequence(g, "formats RGBA8>BGRA8>RGB10A2>RGBA8", w, h, DXGI_FORMAT_R8G8B8A8_UNORM, formats, total);
        if (w == 2560 && h == 1440)
        {
            Sequence(g, "Black Ops II (RGBA8, real depth)", w, h, DXGI_FORMAT_R8G8B8A8_UNORM, bo2, total);
            Sequence(g, "Black Ops II (RGBA8, synthetic depth)", w, h, DXGI_FORMAT_R8G8B8A8_UNORM, bo2Synthetic, total);
            Sequence(g, "Black Ops II (RGBA8, real and synthetic depth alternating)", w, h, DXGI_FORMAT_R8G8B8A8_UNORM,
                     bo2Mix, total);
        }
    }
    std::printf("TOTAL guides214_warp: %u frames identical; %u with valid Optical Flow, %u F5, %u real depth, %u "
                "never submitted; %s, %llu submissions validated, %llu warnings\n",
                total.frames, total.flowFrames, total.f5Frames, total.realDepthFrames, total.unsubmitted, g.Mode(),
                static_cast<unsigned long long>(g.validated), static_cast<unsigned long long>(g.warnings));
    for (auto& [f, c] : total.copies)
        std::printf("B3 %s: %u Optical Flow runs; flowInput copies 2.1.13 %u, 2.1.14 %u (asserted per frame)\n",
                    FormatName(f), c[0], c[1], c[2]);
    return 0;
}
'''


def source(old, new):
    out = PRELUDE.replace('@CHECK@', new['CHECK']).replace('@TRANSITION@', new['TRANSITION'])
    for name, p in (('Ctx213', old), ('Ctx214', new)):
        ctx = CONTEXT.replace('@NAME@', name)
        for key in ('CTOR', 'TEXTURE', 'VIEWS', 'FLOW', 'RECORD_FLOW', 'F5', 'RECORD_MOTION', 'RESET', 'CREATE', 'BLOCK',
                    'SUBMIT', 'ROTATE'):
            ctx = ctx.replace('@' + key + '@', p[key])
        out += ctx
    return out + '#include <array>\n#include <map>\n' + MAIN


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--gbv', action='store_true')
    ap.add_argument('--sizes', default='1920x1080,2560x1440,3840x2160')
    ap.add_argument('--emit', help='write the generated C++ here and stop (syntax checks)')
    ap.add_argument('prior', nargs='?')
    args = ap.parse_args()
    if args.prior:
        old_text = Path(args.prior).read_text(encoding='utf-8-sig')
    else:
        old_text = subprocess.check_output(['git', 'show', BASE + ':OptiScaler/dlssnr/amd/PresentExperimental.h'],
                                           cwd=ROOT).decode('utf-8-sig')
    new_text = (AMD / 'PresentExperimental.h').read_text(encoding='utf-8-sig')
    code = source(pieces(old_text), pieces(new_text))
    assert code.count('references.Rotate(input)') == 1 and 'BindReference(' not in code
    assert 'void ClearGuide(' in code and code.count('bool FlowReadsInput()') == 1, 'pieces of the 2.1.14 header'
    if args.emit:
        Path(args.emit).write_text(code, encoding='utf-8')
        return
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        (tmp / 'guides214_warp.cpp').write_text(code, encoding='utf-8')
        exe = tmp / 'guides214_warp.exe'
        subprocess.run(['cl', '/nologo', '/std:c++20', '/O2', '/EHsc', '/MT', '/utf-8', '/bigobj', '/DNOMINMAX',
                        '/I' + str(ROOT / 'tests'), '/I' + str(AMD), str(tmp / 'guides214_warp.cpp'),
                        '/Fe:' + str(exe), '/Fo:' + str(tmp) + os.sep], cwd=tmp, check=True)
        agility = os.environ.get('WARP214_AGILITY_DIR')
        if agility:
            shutil.copytree(agility, tmp / 'D3D12')
        cmd = [str(exe)] + (['--gbv'] if args.gbv else []) + args.sizes.split(',')
        r = subprocess.run(cmd, cwd=tmp, capture_output=True, text=True, timeout=3000)
        sys.stdout.write(r.stdout)
        if r.returncode:
            sys.stdout.write(r.stderr)
            raise SystemExit(f'FAIL guides214_warp: exit {r.returncode}')


if __name__ == '__main__':
    main()
