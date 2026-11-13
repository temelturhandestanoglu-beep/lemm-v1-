#pragma once
#include "AmdPreSr.h"
#include "FoveationMath.h"
#include "FoveationLifetime.h"
#include "FoveationStatus.h"
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <array>
#include <mutex>
#include <stdexcept>
#include <string>

// Mochizuki-only host port of OpenNR-OptiScaler's real smaller-grid inference.
// Upstream: 710dee8165726738edd767727cfec835261a5e5d, Foveation.h.
// Warp mathematics: FoveatedDLSS5, MIT; see Licenses/FoveatedDLSS5_LICENSE.txt.
// Every slot below has explicit command-list-reset and GPU-fence retirement.
namespace AmdPreSr::Foveation
{
inline constexpr char Shader[] = R"(
Texture2D<float4> colour:register(t0);Texture2D<float> depth:register(t1);Texture2D<float2> motion:register(t2);
Texture2D<float4> warped:register(t3);Texture2D<float4> result:register(t4);
RWTexture2D<float4> warpedOut:register(u0);RWTexture2D<float2> motionOut:register(u1);RWTexture2D<float> depthOut:register(u2);
RWTexture2D<float4> output:register(u3);
cbuffer Params:register(b0){uint2 full,work,guide;float2 motionExtent,motionScale;uint flags;float sigma;
 float4 ax,ay;float2 jitterStep;}
// One axis, p = (a, b, e, g): the density integral G over tau = |2n - 1|, its inverse (Newton in the fall-off only:
// the ramp's slope is at least e), and the maps between full (n) and working (v) normalized positions.
float G(float t,float4 p){if(t<=p.x)return t;float k=1-p.z,area=p.y*(1-.5*k);
 if(t>=p.x+p.y)return p.x+area+p.z*(t-p.x-p.y);float q=(t-p.x)/p.y,q2=q*q;return p.x+p.y*(q-k*(q2*q-.5*q2*q2));}
float GInv(float g,float4 p){if(g<=p.x)return g;float k=1-p.z,area=p.y*(1-.5*k);
 if(g>=p.x+area)return p.x+p.y+(g-p.x-area)/p.z;float r=(g-p.x)/p.y,q=r;
 [unroll]for(int i=0;i<4;++i){float q2=q*q;q=saturate(q-(q-k*(q2*q-.5*q2*q2)-r)/(1-k*(3*q2-2*q2*q)));}
 return p.x+p.y*q;}
float Warp1(float n,float4 p){if(p.w>=1)return n;float t=2*n-1;return .5+.5*sign(t)*G(abs(t),p)/p.w;}
float Unwarp1(float v,float4 p){if(p.w>=1)return v;float s=2*v-1;return .5+.5*sign(s)*GInv(abs(s)*p.w,p);}
float2 Warp(float2 n){return float2(Warp1(n.x,ax),Warp1(n.y,ay));}
float2 Unwarp(float2 v){return float2(Unwarp1(v.x,ax),Unwarp1(v.y,ay));}
float Snap(float x){float r=round(x);return abs(x-r)<2e-3?r:x;}

// Colour: the full pixels under the working texel, by coverage (one pixel, exactly, in the centre).
[numthreads(8,8,1)]void WarpColour(uint3 id:SV_DispatchThreadID){
 if(any(id.xy>=work))return;
 float2 lo=float2(Unwarp1(float(id.x)/work.x,ax),Unwarp1(float(id.y)/work.y,ay))*full;
 float2 hi=float2(Unwarp1(float(id.x+1)/work.x,ax),Unwarp1(float(id.y+1)/work.y,ay))*full;
 lo=clamp(float2(Snap(lo.x),Snap(lo.y)),0,full);hi=clamp(float2(Snap(hi.x),Snap(hi.y)),0,full);
 float4 sum=0;float total=0;int2 a=int2(floor(lo)),b=min(int2(ceil(hi)),int2(full));
 for(int y=a.y;y<b.y&&y<a.y+8;++y){float cy=min(hi.y,y+1)-max(lo.y,y);
  for(int x=a.x;x<b.x&&x<a.x+8;++x){float c=cy*(min(hi.x,x+1)-max(lo.x,x));sum+=c*colour.Load(int3(x,y,0));total+=c;}}
 warpedOut[id.xy]=sum/max(total,1e-6);}

// Guides at the working texel's centre: depth nearest (a blend would invent a surface), motion carried through the
// warp (previous = current + vector + the jitter step, in full pixels), in working pixels at scale 1.
[numthreads(8,8,1)]void WarpGuides(uint3 id:SV_DispatchThreadID){
 if(any(id.xy>=work))return;
 float2 v=(float2(id.xy)+.5)/work,n=Unwarp(v);
 uint2 t=min(uint2(saturate(n)*guide),guide-1);
 if(flags&1)depthOut[id.xy]=depth.Load(int3(t,0));
 float2 m=0;
 uint2 tm=min(uint2(saturate(n)*motionExtent),uint2(motionExtent)-1);
 if(flags&2)m=(Warp(n+motion.Load(int3(tm,0))*motionScale/motionExtent+jitterStep/full)-v)*work;
 if(flags&2)motionOut[id.xy]=m;}

// Back on the full frame: the game's pixel plus the network's change around its working position, joint bilateral
// on the warped input's luminance against this pixel's. In the centre the position is a texel and this is the answer.
float L(float3 c){float y=max(dot(c,float3(.2126,.7152,.0722)),0);return y/(1+y);}
[numthreads(8,8,1)]void UnwarpResult(uint3 id:SV_DispatchThreadID){
 if(any(id.xy>=full))return;
 float4 c=colour.Load(int3(id.xy,0));
 float2 p=Warp((float2(id.xy)+.5)/full)*work-.5;p=float2(Snap(p.x),Snap(p.y));
 int2 b=int2(floor(p));float2 f=p-b;float y=L(c.rgb);
 float4 sum=0,plain=0;float total=0;
 [unroll]for(int j=0;j<4;++j){int2 o=int2(j&1,j>>1),q=clamp(b+o,0,int2(work)-1);
  float wb=(o.x?f.x:1-f.x)*(o.y?f.y:1-f.y);if(wb<=0)continue;
  float4 w=warped.Load(int3(q,0)),d=result.Load(int3(q,0))-w;
  float r=(L(w.rgb)-y)/sigma,wr=wb*exp(-r*r);
  sum+=wr*d;total+=wr;plain+=wb*d;}
 float3 change=(total>1e-4?sum/total:plain).rgb;
 if(any(isnan(change))||any(isinf(change)))change=0;
 output[id.xy]=float4(clamp(c.rgb+change,-65504,65504),c.a);}
)";

class Passes
{
    using Resource = Microsoft::WRL::ComPtr<ID3D12Resource>;
    static constexpr unsigned kSlots = 3;
    static constexpr UINT kViews = 9;
    struct Constants
    {
        UINT full[2], work[2], guide[2];
        float motionExtent[2], motionScale[2];
        UINT flags;
        float sigma;
        Axis x, y;
        float jitterStep[2];
    };
    static_assert(sizeof(Constants) == 22 * 4);
    struct Slot
    {
        Microsoft::WRL::ComPtr<ID3D12Fence> fence;
        Microsoft::WRL::ComPtr<ID3D12DescriptorHeap> heap;
        // Identity-only pointers. Holding a COM reference here would prevent the
        // real Release-to-zero hook from proving that a discarded list is gone.
        ID3D12CommandList* producer = nullptr;
        ID3D12CommandList* consumer = nullptr;
        Microsoft::WRL::ComPtr<ID3D12CommandQueue> queue;
        Resource colour, motion, depth, result;
        Resource warpedColour, warpedMotion, warpedDepth, output;
        Lease lease;
        Constants constants{};
        Grid grid{};
        std::uint64_t nextSignal = 0;
    };
    Microsoft::WRL::ComPtr<ID3D12Device> device;
    Microsoft::WRL::ComPtr<IUnknown> deviceIdentity;
    Microsoft::WRL::ComPtr<ID3D12RootSignature> root;
    Microsoft::WRL::ComPtr<ID3D12PipelineState> warpColour, warpGuides, unwarp;
    std::array<Slot, kSlots> slots;
    unsigned active = kSlots;
    mutable std::mutex mutex;
    Snapshot diagnostic{};
    struct FormatCapability {DXGI_FORMAT format = DXGI_FORMAT_UNKNOWN; bool read = false, write = false;};
    std::array<FormatCapability, 16> formats{};
    unsigned formatCount = 0;

    static void Check(HRESULT hr)
    {
        if (FAILED(hr)) throw std::runtime_error("Odaklı NR D3D12 işlemi başarısız: " + std::to_string(UINT(hr)));
    }
    template<class T> bool SameDevice(T* object) const
    {
        Microsoft::WRL::ComPtr<ID3D12Device> owner;
        Microsoft::WRL::ComPtr<IUnknown> identity;
        return object && deviceIdentity && SUCCEEDED(object->GetDevice(IID_PPV_ARGS(&owner))) &&
               SUCCEEDED(owner.As(&identity)) && identity.Get() == deviceIdentity.Get();
    }
    static bool SameObject(IUnknown* a, IUnknown* b)
    {
        Microsoft::WRL::ComPtr<IUnknown> ai, bi;
        return a && b && SUCCEEDED(a->QueryInterface(IID_PPV_ARGS(&ai))) &&
               SUCCEEDED(b->QueryInterface(IID_PPV_ARGS(&bi))) && ai.Get() == bi.Get();
    }
    bool FormatSupported(DXGI_FORMAT format, bool store)
    {
        for (unsigned i = 0; i < formatCount; ++i)
            if (formats[i].format == format) return store ? formats[i].write : formats[i].read;
        D3D12_FEATURE_DATA_FORMAT_SUPPORT support{format, D3D12_FORMAT_SUPPORT1_NONE, D3D12_FORMAT_SUPPORT2_NONE};
        const bool valid = SUCCEEDED(device->CheckFeatureSupport(D3D12_FEATURE_FORMAT_SUPPORT, &support, sizeof support));
        const bool read = valid && (support.Support1 & D3D12_FORMAT_SUPPORT1_SHADER_LOAD) != 0;
        const bool write = valid && (support.Support2 & D3D12_FORMAT_SUPPORT2_UAV_TYPED_STORE) != 0;
        if (formatCount < formats.size()) formats[formatCount++] = {format, read, write};
        return store ? write : read;
    }
    static DXGI_FORMAT ColourFormat(DXGI_FORMAT f)
    {
        switch (f = ReadFormat(f))
        {
        case DXGI_FORMAT_B8G8R8A8_UNORM:
        case DXGI_FORMAT_B8G8R8X8_UNORM: return DXGI_FORMAT_R8G8B8A8_UNORM;
        case DXGI_FORMAT_R8G8B8A8_UNORM:
        case DXGI_FORMAT_R10G10B10A2_UNORM:
        case DXGI_FORMAT_R16G16B16A16_FLOAT:
        case DXGI_FORMAT_R32G32B32A32_FLOAT:
        case DXGI_FORMAT_R11G11B10_FLOAT: return f;
        // Do not silently reinterpret sRGB/HDR or an unknown typeless view as another transfer.
        default: return DXGI_FORMAT_UNKNOWN;
        }
    }
    static bool MotionFormat(DXGI_FORMAT f)
    {
        switch (ReadFormat(f))
        {
        case DXGI_FORMAT_R16G16_FLOAT:
        case DXGI_FORMAT_R32G32_FLOAT:
        case DXGI_FORMAT_R16G16_SNORM:
        case DXGI_FORMAT_R16G16_UNORM: return true;
        default: return false;
        }
    }
    static bool Texture(ID3D12Resource* r, UINT width, UINT height)
    {
        if (!r || !width || !height || width > kMaxExtent || height > kMaxExtent) return false;
        const auto d = r->GetDesc();
        return d.Dimension == D3D12_RESOURCE_DIMENSION_TEXTURE2D && d.DepthOrArraySize == 1 &&
               d.SampleDesc.Count == 1 && d.MipLevels >= 1 && d.Width >= width && d.Height >= height &&
               d.Width <= kMaxExtent && d.Height <= kMaxExtent && !(d.Flags & D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE);
    }
    static void Barrier(ID3D12GraphicsCommandList* c, ID3D12Resource* r,
                        D3D12_RESOURCE_STATES from, D3D12_RESOURCE_STATES to)
    {
        if (!r || from == to) return;
        D3D12_RESOURCE_BARRIER b{};
        b.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        b.Transition = {r, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, from, to};
        c->ResourceBarrier(1, &b);
    }
    Resource Make(UINT w, UINT h, DXGI_FORMAT format)
    {
        D3D12_HEAP_PROPERTIES hp{};
        hp.Type = D3D12_HEAP_TYPE_DEFAULT;
        D3D12_RESOURCE_DESC rd{};
        rd.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        rd.Width = w; rd.Height = h; rd.DepthOrArraySize = 1; rd.MipLevels = 1;
        rd.Format = format; rd.SampleDesc.Count = 1;
        rd.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
        Resource r;
        Check(device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &rd,
              D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, nullptr, IID_PPV_ARGS(&r)));
        return r;
    }
    void Fit(Resource& r, UINT w, UINT h, DXGI_FORMAT format)
    {
        if (r && r->GetDesc().Width == w && r->GetDesc().Height == h && r->GetDesc().Format == format) return;
        // Caller has already proved that every old recording was reset and its GPU fence completed.
        auto next = Make(w, h, format);
        r = std::move(next);
    }
    void Build()
    {
        // Publish only a complete shader set; a failed build cannot leave a half-ready pipeline.
        Microsoft::WRL::ComPtr<ID3D12RootSignature> nextRoot;
        Microsoft::WRL::ComPtr<ID3D12PipelineState> nextColour, nextGuides, nextUnwarp;
        D3D12_DESCRIPTOR_RANGE ranges[2] = {{D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 5, 0, 0, 0},
                                          {D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 4, 0, 0, 5}};
        D3D12_ROOT_PARAMETER params[2]{};
        params[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        params[0].DescriptorTable = {2, ranges};
        params[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        params[1].Constants = {0, 0, sizeof(Constants) / 4};
        D3D12_ROOT_SIGNATURE_DESC rd{};
        rd.NumParameters = 2; rd.pParameters = params;
        Microsoft::WRL::ComPtr<ID3DBlob> blob, error;
        Check(D3D12SerializeRootSignature(&rd, D3D_ROOT_SIGNATURE_VERSION_1, &blob, &error));
        Check(device->CreateRootSignature(0, blob->GetBufferPointer(), blob->GetBufferSize(), IID_PPV_ARGS(&nextRoot)));
        auto compile = [&](const char* entry, Microsoft::WRL::ComPtr<ID3D12PipelineState>& out)
        {
            Microsoft::WRL::ComPtr<ID3DBlob> code, errors;
            Check(D3DCompile(Shader, sizeof(Shader) - 1, "Lemmylevni odakli NR", nullptr, nullptr,
                             entry, "cs_5_0", D3DCOMPILE_OPTIMIZATION_LEVEL3, 0, &code, &errors));
            D3D12_COMPUTE_PIPELINE_STATE_DESC pd{};
            pd.pRootSignature = nextRoot.Get();
            pd.CS = {code->GetBufferPointer(), code->GetBufferSize()};
            Check(device->CreateComputePipelineState(&pd, IID_PPV_ARGS(&out)));
        };
        compile("WarpColour", nextColour); compile("WarpGuides", nextGuides); compile("UnwarpResult", nextUnwarp);
        root = std::move(nextRoot); warpColour = std::move(nextColour);
        warpGuides = std::move(nextGuides); unwarp = std::move(nextUnwarp);
    }
    void Srv(D3D12_CPU_DESCRIPTOR_HANDLE& cpu, ID3D12Resource* r, DXGI_FORMAT f, UINT stride)
    {
        D3D12_SHADER_RESOURCE_VIEW_DESC d{};
        d.Format = f; d.ViewDimension = D3D12_SRV_DIMENSION_TEXTURE2D;
        d.Shader4ComponentMapping = D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING; d.Texture2D.MipLevels = 1;
        device->CreateShaderResourceView(r, &d, cpu); cpu.ptr += stride;
    }
    void Uav(D3D12_CPU_DESCRIPTOR_HANDLE& cpu, ID3D12Resource* r, DXGI_FORMAT f, UINT stride)
    {
        D3D12_UNORDERED_ACCESS_VIEW_DESC d{};
        d.Format = f; d.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D;
        device->CreateUnorderedAccessView(r, nullptr, &d, cpu); cpu.ptr += stride;
    }
    void Bind(ID3D12GraphicsCommandList* c, const Slot& s, ID3D12PipelineState* pipeline)
    {
        auto heap = s.heap.Get();
        c->SetDescriptorHeaps(1, &heap);
        c->SetComputeRootSignature(root.Get());
        c->SetComputeRootDescriptorTable(0, s.heap->GetGPUDescriptorHandleForHeapStart());
        c->SetComputeRoot32BitConstants(1, sizeof(Constants) / 4, &s.constants, 0);
        c->SetPipelineState(pipeline);
    }
    static void RetainUnknown(Slot& s) noexcept
    {
        // An unsubmitted replayable list or a failed Signal gives no legal release proof.
        // Keep the bounded COM references until the process terminates, never free them by frame age.
        s.fence.Detach(); s.heap.Detach(); s.queue.Detach();
        s.colour.Detach(); s.motion.Detach(); s.depth.Detach(); s.result.Detach();
        s.warpedColour.Detach(); s.warpedMotion.Detach(); s.warpedDepth.Detach(); s.output.Detach();
    }

  public:
    explicit Passes(ID3D12Device* d) : device(d)
    {
        if (d) d->QueryInterface(IID_PPV_ARGS(&deviceIdentity));
    }
    ~Passes()
    {
        bool retain = false;
        for (auto& s : slots)
            if (!s.lease.CanReuse(s.fence ? s.fence->GetCompletedValue() : 0)) {retain = true; RetainUnknown(s);}
        if (retain) {root.Detach(); warpColour.Detach(); warpGuides.Detach(); unwarp.Detach(); device.Detach(); deviceIdentity.Detach();}
    }
    Passes(const Passes&) = delete;
    Passes& operator=(const Passes&) = delete;
    struct Options
    {
        float jitterStepX = 0, jitterStepY = 0;
        UINT allocWidth = 0, allocHeight = 0;
        float sigma = .08f;
    };
    // Returning f unchanged is an explicit safe bypass. No fake reduced image is fed to the runtime.
    // Call End on the final producer/consumer list after Record/Unwarp, even when NR refused the frame.
    Frame Warp(ID3D12GraphicsCommandList* c, const Frame& f, const Grid& grid, const Options& o)
    {
        std::lock_guard lock(mutex);
        diagnostic.requestedGrid = grid;
        diagnostic.grid = MakeGrid(f.width, f.height, Preset(0));
        if (active != kSlots) {diagnostic.reason = Reason::UnprovenOwnership; return f;}
        if (!grid.Active()) {diagnostic.reason = Reason::Off; return f;}
        const UINT gw = f.afterUpscale && f.guideWidth ? f.guideWidth : f.width;
        const UINT gh = f.afterUpscale && f.guideHeight ? f.guideHeight : f.height;
        const UINT mw = f.motionWidth ? f.motionWidth : gw, mh = f.motionHeight ? f.motionHeight : gh;
        const UINT aw = (std::max)(grid.workWidth, o.allocWidth), ah = (std::max)(grid.workHeight, o.allocHeight);
        const UINT outWidth = f.colour ? UINT(f.colour->GetDesc().Width) : 0;
        const UINT outHeight = f.colour ? f.colour->GetDesc().Height : 0;
        const DXGI_FORMAT colourFormat = f.colour ? ReadFormat(f.colour->GetDesc().Format) : DXGI_FORMAT_UNKNOWN;
        const DXGI_FORMAT workingFormat = ColourFormat(colourFormat);
        const DXGI_FORMAT depthFormat = f.depth ? DepthReadFormat(f.depth->GetDesc().Format) : DXGI_FORMAT_R32_FLOAT;
        const DXGI_FORMAT motionFormat = f.motion ? ReadFormat(f.motion->GetDesc().Format) : DXGI_FORMAT_R16G16_FLOAT;
        if (!c || !device || c->GetType() != D3D12_COMMAND_LIST_TYPE_DIRECT || !SameDevice(c) ||
            !SameDevice(f.colour) || !Texture(f.colour, f.width, f.height) || f.width != grid.width ||
            f.height != grid.height || aw > kMaxExtent || ah > kMaxExtent || workingFormat == DXGI_FORMAT_UNKNOWN ||
            !Finite(o.sigma) || o.sigma <= 0 || !Finite(o.jitterStepX) || !Finite(o.jitterStepY) ||
            !Finite(f.motionScaleX) || !Finite(f.motionScaleY) ||
            (f.depth && (!SameDevice(f.depth) || !Texture(f.depth, gw, gh) || depthFormat == DXGI_FORMAT_UNKNOWN)) ||
            (f.motion && (!SameDevice(f.motion) || !Texture(f.motion, mw, mh) || !MotionFormat(motionFormat))) ||
            !FormatSupported(colourFormat, false) || !FormatSupported(workingFormat, true) ||
            !FormatSupported(DXGI_FORMAT_R16G16B16A16_FLOAT, true) ||
            (f.depth && (!FormatSupported(depthFormat, false) || !FormatSupported(DXGI_FORMAT_R32_FLOAT, true))) ||
            (f.motion && (!FormatSupported(motionFormat, false) || !FormatSupported(DXGI_FORMAT_R16G16_FLOAT, true))))
        {diagnostic.reason = Reason::Unsupported; return f;}
        unsigned chosen = kSlots;
        for (unsigned i = 0; i < kSlots; ++i)
            if (slots[i].lease.CanReuse(slots[i].fence ? slots[i].fence->GetCompletedValue() : 0)) {chosen = i; break;}
        if (chosen == kSlots) {diagnostic.reason = Reason::WaitingForGpu; return f;}
        auto& s = slots[chosen];
        try
        {
            // Everything that can fail is prepared before any command-list mutation.
            if (!root) Build();
            if (!s.fence) Check(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&s.fence)));
            if (!s.heap)
            {
                D3D12_DESCRIPTOR_HEAP_DESC hd{}; hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
                hd.NumDescriptors = kViews; hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
                Check(device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&s.heap)));
            }
            Fit(s.warpedColour, aw, ah, workingFormat);
            if (f.motion) Fit(s.warpedMotion, aw, ah, DXGI_FORMAT_R16G16_FLOAT); else s.warpedMotion.Reset();
            if (f.depth) Fit(s.warpedDepth, aw, ah, DXGI_FORMAT_R32_FLOAT); else s.warpedDepth.Reset();
            Fit(s.output, outWidth, outHeight, DXGI_FORMAT_R16G16B16A16_FLOAT);
            s.colour = f.colour; s.depth = f.depth; s.motion = f.motion; s.result.Reset();
            const UINT stride = device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
            auto cpu = s.heap->GetCPUDescriptorHandleForHeapStart();
            Srv(cpu, f.colour, colourFormat, stride);
            Srv(cpu, f.depth, depthFormat, stride); Srv(cpu, f.motion, motionFormat, stride);
            Srv(cpu, s.warpedColour.Get(), workingFormat, stride);
            Srv(cpu, nullptr, DXGI_FORMAT_R16G16B16A16_FLOAT, stride);
            Uav(cpu, s.warpedColour.Get(), workingFormat, stride);
            Uav(cpu, s.warpedMotion.Get(), DXGI_FORMAT_R16G16_FLOAT, stride);
            Uav(cpu, s.warpedDepth.Get(), DXGI_FORMAT_R32_FLOAT, stride);
            Uav(cpu, s.output.Get(), DXGI_FORMAT_R16G16B16A16_FLOAT, stride);
            s.constants = {{f.width, f.height}, {grid.workWidth, grid.workHeight}, {gw, gh},
                           {float(mw), float(mh)}, {f.motionScaleX, f.motionScaleY},
                           (f.depth ? 1u : 0u) | (f.motion ? 2u : 0u), o.sigma, grid.x, grid.y,
                           {o.jitterStepX, o.jitterStepY}};
            if (!s.lease.Record(1, s.fence->GetCompletedValue()))
            {diagnostic.reason = Reason::WaitingForGpu; return f;}
            s.producer = c; s.consumer = nullptr; s.queue.Reset(); s.grid = grid;
            active = chosen;
            const auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, write = D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
            Barrier(c, f.colour, f.colourState, read); Barrier(c, f.depth, f.depthState, read);
            Barrier(c, f.motion, f.motionState, read);
            Barrier(c, s.warpedColour.Get(), read, write);
            Barrier(c, s.warpedMotion.Get(), read, write); Barrier(c, s.warpedDepth.Get(), read, write);
            Bind(c, s, warpColour.Get());
            c->Dispatch((grid.workWidth + 7) / 8, (grid.workHeight + 7) / 8, 1);
            if (f.motion || f.depth)
            {
                c->SetPipelineState(warpGuides.Get());
                c->Dispatch((grid.workWidth + 7) / 8, (grid.workHeight + 7) / 8, 1);
            }
            Barrier(c, s.warpedColour.Get(), write, read);
            Barrier(c, s.warpedMotion.Get(), write, read); Barrier(c, s.warpedDepth.Get(), write, read);
            Barrier(c, f.colour, read, f.colourState); Barrier(c, f.depth, read, f.depthState);
            Barrier(c, f.motion, read, f.motionState);
            Frame out = f;
            out.colour = s.warpedColour.Get(); out.colourState = read;
            out.width = grid.workWidth; out.height = grid.workHeight;
            out.motion = f.motion ? s.warpedMotion.Get() : nullptr; out.motionState = read;
            out.motionScaleX = out.motionScaleY = 1; out.motionWidth = out.motionHeight = 0;
            out.depth = f.depth ? s.warpedDepth.Get() : nullptr; out.depthState = read;
            out.afterUpscale = false; out.guideWidth = out.guideHeight = 0;
            out.fixedWidth = out.fixedHeight = 0;
            diagnostic.grid = grid;
            diagnostic.reason = Reason::Recorded;
            return out;
        }
        catch (const std::exception&)
        {
            // Allocation or shader failure happened before recording. Release
            // partial allocations immediately so normal NR retains its VRAM.
            if (active == kSlots && s.lease.CanReuse(s.fence ? s.fence->GetCompletedValue() : 0)) s = Slot{};
            diagnostic.reason = Reason::Failed;
            return f;
        }
    }
    Frame Warp(ID3D12GraphicsCommandList* c, const Frame& f, const Grid& grid)
    {return Warp(c, f, grid, Options{});}
    // Call only for the frame returned by this instance's most recent successful Warp.
    // Allocation is already complete; failure leaves the original frame as the caller's safe fallback.
    ID3D12Resource* Unwarp(ID3D12GraphicsCommandList* c, const Frame& f, ID3D12Resource* result,
                            ID3D12GraphicsCommandList* recordedProducer = nullptr)
    {
        std::lock_guard lock(mutex);
        unsigned selected = active;
        if (recordedProducer) {
            selected = kSlots;
            for (unsigned i=0;i<kSlots;++i) if (slots[i].producer==recordedProducer &&
                slots[i].lease.recorded && !slots[i].lease.resetMask && !slots[i].lease.poisoned) {selected=i;break;}
        }
        if (selected == kSlots) return nullptr;
        auto& s = slots[selected];
        if (!c || !SameDevice(c) || !SameDevice(result) || c->GetType() != D3D12_COMMAND_LIST_TYPE_DIRECT ||
            f.colour != s.colour.Get() || f.width != s.grid.width || f.height != s.grid.height ||
            !Texture(result, s.grid.workWidth, s.grid.workHeight) ||
            !FormatSupported(ReadFormat(result->GetDesc().Format), false))
        {diagnostic.reason = Reason::Unsupported; return nullptr;}
        const UINT stride = device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
        auto cpu = s.heap->GetCPUDescriptorHandleForHeapStart(); cpu.ptr += 4 * stride;
        Srv(cpu, result, ReadFormat(result->GetDesc().Format), stride);
        s.result = result;
        const auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, write = D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
        Barrier(c, f.colour, f.colourState, read); Barrier(c, s.output.Get(), read, write);
        Bind(c, s, unwarp.Get());
        c->Dispatch((f.width + 7) / 8, (f.height + 7) / 8, 1);
        Barrier(c, s.output.Get(), write, read); Barrier(c, f.colour, read, f.colourState);
        return s.output.Get();
    }
    void End(ID3D12GraphicsCommandList* finalList)
    {
        std::lock_guard lock(mutex);
        if (active == kSlots) return;
        auto& s = slots[active];
        if (!finalList) s.lease.Poison();
        else
        {
            if (finalList != s.producer) s.consumer = finalList;
            s.lease.Seal(s.consumer ? 3u : 1u);
            ++diagnostic.recordings;
        }
        active = kSlots;
    }
    void Submitted(ID3D12CommandQueue* q, UINT n, ID3D12CommandList* const* lists)
    {
        if (!q || !lists) return;
        std::lock_guard lock(mutex);
        for (auto& s : slots)
        {
            if (!s.lease.recorded || s.lease.poisoned) continue;
            bool matches = false;
            for (UINT i = 0; i < n; ++i)
                matches |= (!(s.lease.resetMask & 1u) && lists[i] == s.producer) ||
                           (!(s.lease.resetMask & 2u) && s.consumer && lists[i] == s.consumer);
            if (!matches) continue;
            if (!s.lease.sealed || !SameDevice(q) || q->GetDesc().Type != D3D12_COMMAND_LIST_TYPE_DIRECT ||
                (s.queue && !SameObject(q, s.queue.Get())))
            {s.lease.Poison(); diagnostic.reason = Reason::UnprovenOwnership; continue;}
            s.queue = q;
            const auto completed = s.fence->GetCompletedValue();
            const auto previous = (std::max)(completed, s.nextSignal);
            if (completed == UINT64_MAX || previous >= UINT64_MAX - 1)
            {s.lease.Poison(); diagnostic.reason = Reason::UnprovenOwnership; continue;}
            const auto target = previous + 1;
            const bool signaled = SUCCEEDED(q->Signal(s.fence.Get(), target));
            s.lease.Signal(target, signaled); s.nextSignal = target;
            diagnostic.reason = signaled ? Reason::Submitted : Reason::UnprovenOwnership;
            if (signaled) ++diagnostic.submissions;
        }
    }
    void Reset(ID3D12CommandList* list, bool succeeded)
    {
        if (!list || !succeeded) return;
        std::lock_guard lock(mutex);
        for (auto& s : slots)
        {
            unsigned which = list == s.producer ? 1u : 0u;
            if (s.consumer && list == s.consumer) which |= 2u;
            if (which) s.lease.Reset(which, true);
        }
    }
    void Poison(ID3D12CommandList* list)
    {
        if (!list) return;
        std::lock_guard lock(mutex);
        for (auto& s : slots)
            if (list == s.producer || list == s.consumer) s.lease.Poison();
        diagnostic.reason = Reason::UnprovenOwnership;
    }
    void Idle()
    {
        std::lock_guard lock(mutex);
        for (unsigned i = 0; i < kSlots; ++i)
            if (i != active && slots[i].lease.CanReuse(slots[i].fence ? slots[i].fence->GetCompletedValue() : 0))
                slots[i] = Slot{};
        diagnostic.reason = Reason::Off;
    }
    Snapshot Status() const {std::lock_guard lock(mutex); return diagnostic;}
};
} // namespace AmdPreSr::Foveation
