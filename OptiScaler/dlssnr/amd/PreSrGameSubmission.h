#pragma once
#include "AmdPreSr.h"
#include "ExplicitStage.h"
#include "PreSrSubmissionState.h"
#include "../submission/SubmissionTls.h"
#include "../submission/CommandListProxy.h"
#include <cstdio>
#include <string>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <array>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <functional>
#include <map>
#include <algorithm>
#include <vector>

namespace AmdPreSr::PreSrSubmission {
inline constexpr char StableShader[] = R"(
Texture2D<float4> source : register(t0);
float4 vs(uint id:SV_VertexID):SV_Position {
 float2 p=float2((id<<1)&2,id&2);return float4(p*float2(2,-2)+float2(-1,1),0,1);
}
float4 ps(float4 p:SV_Position):SV_Target {return source.Load(int3(uint2(p.xy),0));}
)";
class GameSubmissions {
    template<class T> using Ptr=Microsoft::WRL::ComPtr<T>;
    static DXGI_FORMAT RawFormat(DXGI_FORMAT format) {
        format=ReadFormat(format);
        if(format==DXGI_FORMAT_R8G8B8A8_UNORM_SRGB)return DXGI_FORMAT_R8G8B8A8_UNORM;
        if(format==DXGI_FORMAT_B8G8R8A8_UNORM_SRGB || format==DXGI_FORMAT_B8G8R8A8_TYPELESS)return DXGI_FORMAT_B8G8R8A8_UNORM;
        if(format==DXGI_FORMAT_B8G8R8X8_UNORM_SRGB || format==DXGI_FORMAT_B8G8R8X8_TYPELESS)return DXGI_FORMAT_B8G8R8X8_UNORM;
        return format;
    }
    static void Check(HRESULT hr) {if(FAILED(hr))throw std::runtime_error("pre-SR owned recording failed");}
    static void Barrier(ID3D12GraphicsCommandList* c,ID3D12Resource* r,D3D12_RESOURCE_STATES a,D3D12_RESOURCE_STATES b) {
        if(a==b)return;
        D3D12_RESOURCE_BARRIER barrier{};barrier.Type=D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        barrier.Transition={r,D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES,a,b};c->ResourceBarrier(1,&barrier);
    }
  public:
    struct Slot {
        State state;
        DlssNr::AmdBridge::ExplicitStage stage{};
        Ptr<ID3D12Resource> stageDestination;
        ID3D12CommandList* game=nullptr; // identity; holding the proxy would prevent final Release notification
        Ptr<ID3D12CommandAllocator> alloc[3];
        Ptr<ID3D12GraphicsCommandList> list[3]; // inputs, mandatory outputs, admitted effects
        Ptr<ID3D12Resource> stable,render;
        std::array<Ptr<ID3D12Resource>,6> retained; // original colour, guides/exposure, result, first pass
        Ptr<ID3D12Fence> fence;
        Ptr<IUnknown> queueIdentity;
        Ptr<ID3D12RootSignature> root;
        Ptr<ID3D12PipelineState> pipeline;
        Ptr<ID3D12DescriptorHeap> srv,rtv;
        UINT64 value=0;
        std::uint64_t admittedModelEpoch=0;
        bool effectsRecorded=false;
        bool runtimeRecorded=false;
        bool submitted=false;
        bool inFlight=false;
        // Set aside (see Parkable): kept until its game list's Reset/Release, never submits again.
        bool parked=false;
        DXGI_FORMAT sourceFormat=DXGI_FORMAT_UNKNOWN;
        // Diagnostics only (never read by the lifetime logic).
        bool gameIsProxy=false;
        unsigned long long reservedAt=0,submittingSeen=0,submittedSeen=0,recycledSeen=0;
    };
  private:
    Ptr<ID3D12Device> device;
    std::array<std::unique_ptr<Slot>,3> slots;
    // Slots set aside because their game list's Reset/Release comes late (1.4.7).
    // Engines that rotate a pool of command lists (Black Flag Resynced) Reset a
    // list long after the GPU finished it; the strict three-slot ring then
    // refused every frame although nothing was still in use. Such a slot keeps
    // its private copy (a replay of its game list can only rewrite that) and a
    // new slot takes its place in the ring.
    // 8 was reached in about one frame in twenty in Black Flag Resynced (amd_bridge.log of
    // 1.4.7: 257 refusals in 4919 frames, each "all set-aside slots in use", each one frame
    // long), which showed as NR dropping out. Reset spares beyond two are freed at once, so
    // the cap only bounds the worst case (two render-size textures per slot).
    static constexpr size_t MaxParked=24;
    std::vector<std::unique_ptr<Slot>> parked;
    template<class F> void Each(F&& f) {
        for(auto& s:slots)if(s)f(*s);
        for(auto& s:parked)if(s)f(*s);
    }
    std::mutex mutex;
    std::uint64_t submittedModelEpoch=0;
    // Reserve owns allocation preparation; lifecycle callbacks only take mutex.
    // Native Reset/Release hooks synchronously call Recycled even for our lists.
    std::mutex reservationMutex;
    ReservationRing ring;
    std::map<DXGI_FORMAT,std::pair<Ptr<ID3D12RootSignature>,Ptr<ID3D12PipelineState>>> pipelines;
    // Diagnostics only: why a reservation was refused, and the lifecycle events
    // seen. Nothing here feeds Reusable/Done; the decisions are unchanged.
    struct Events {
        unsigned long long reserves=0,refusals=0,submittingCalls=0,submittingMatches=0,submittedMatches=0,
            signals=0,signalFailures=0,poisons=0,recycledCalls=0,recycledMatches=0,frames=0,
            parks=0,unparks=0,freed=0;
    } events;
    std::string refusal;          // reason of the last refusal (stable text, no counters)
    std::string refusalDetail;    // the same with the slot's numbers
    unsigned long long refusalRun=0; // refusals in a row with the same reason
    unsigned long long recovered=0;  // a reservation succeeded after this many refusals in a row
    unsigned long long reportedParks=0;
    // Diagnostics: OptiScaler's command-list proxy reports Reset/Release to
    // Recycled; a native game list does not pass through it.
    static bool IsProxy(ID3D12CommandList* list) {
        DlssNr::Submission::ILogicalCommandList* logical=nullptr;
        if(FAILED(list->QueryInterface(__uuidof(DlssNr::Submission::ILogicalCommandList),reinterpret_cast<void**>(&logical)))||!logical)
            return false;
        logical->Release();return true;
    }
    static const char* Stage(const Slot& s,UINT64 completed) {
        const auto& l=s.state.lifetime;
        if(l.poisoned)return "poisoned (a signal or notification failed)";
        if(s.inFlight)return "in ExecuteCommandLists: Submitted() not seen after Submitting()";
        if(!s.submitted && !l.target)return "never executed: the game list never reached ExecuteCommandLists through the hook";
        if(!l.target)return "executed, but no fence Signal recorded";
        if(completed==UINT64_MAX)return "fence reports UINT64_MAX (device removed?)";
        if(completed<l.target)return "fence Signal recorded, GPU not there yet";
        if((l.resetMask&l.requiredMask)!=l.requiredMask)return "GPU done, but the game list's Reset/Release (Recycled) never arrived";
        return "reusable";
    }
    void Refuse(const char* reason,const Slot* s=nullptr,unsigned index=0) {
        std::string detail=reason;
        if(s) {
            const auto completed=s->fence?s->fence->GetCompletedValue():0;
            const auto& l=s->state.lifetime;
            char b[700];
            std::snprintf(b,sizeof b,
                " | slot %u: %s | game list %p (%s), reserved by reservation #%llu; inFlight=%d submitted=%d"
                " recorded=%d sealed=%d poisoned=%d resetMask=%u/%u fence target=%llu completed=%llu;"
                " on this slot: Submitting %llu, Submitted %llu, Recycled %llu;"
                " network recorded=%d private submit began=%d effects submitted=%d",
                index,Stage(*s,completed),(void*)s->game,s->gameIsProxy?"OptiScaler proxy":"native list, not a proxy",
                s->reservedAt,(int)s->inFlight,(int)s->submitted,(int)l.recorded,(int)l.sealed,(int)l.poisoned,
                l.resetMask,l.requiredMask,(unsigned long long)l.target,(unsigned long long)completed,
                s->submittingSeen,s->submittedSeen,s->recycledSeen,
                (int)s->runtimeRecorded,(int)s->state.attempted,(int)s->effectsRecorded);
            detail+=b;
            reason=Stage(*s,completed);
        }
        if(refusal==reason)++refusalRun; else {refusal=reason;refusalRun=1;}
        refusalDetail=detail;
        ++events.refusals;
    }
    static bool Reusable(const Slot& s) {
        return !s.inFlight && s.state.lifetime.CanReuse(s.fence->GetCompletedValue());
    }
    // The ring slot may be set aside instead of refusing the frame only when
    // nothing of it can still reach the GPU or the runtime: executed and its
    // fence passed (its network job already went through Begin), or never
    // executed and holding no network recording. So the runtime never has more
    // recordings outstanding than with the plain three-slot ring.
    static bool Parkable(const Slot& s) {
        const auto& l=s.state.lifetime;
        if(s.inFlight || l.poisoned || !l.recorded || !l.sealed || !s.fence)return false;
        if(l.target) {
            const auto completed=s.fence->GetCompletedValue();
            return completed!=UINT64_MAX && completed>=l.target && (s.state.attempted || !s.runtimeRecorded);
        }
        return !s.submitted && !s.runtimeRecorded;
    }
    static bool Done(const Slot& s) {
        const auto completed=s.fence?s.fence->GetCompletedValue():0;
        return !s.inFlight && !s.state.lifetime.poisoned && (!s.state.lifetime.target ||
            (completed!=UINT64_MAX&&completed>=s.state.lifetime.target));
    }
    void Build(Slot& s,const Frame& frame) {
        auto desc=frame.colour->GetDesc();
        s.sourceFormat=desc.Format;
        if(desc.Dimension!=D3D12_RESOURCE_DIMENSION_TEXTURE2D || desc.SampleDesc.Count!=1 ||
           desc.DepthOrArraySize!=1 || !frame.width || !frame.height || frame.width>desc.Width || frame.height>desc.Height)
            throw std::runtime_error("pre-SR stable destination: unsupported source extent");
        // Raw channel views match the runtime. CopyTextureRegion preserves all
        // fallback source bits. Accepted effects convert once to the original
        // typed format (UNORM quantization is intentional, not byte equivalence).
        const auto format=RawFormat(desc.Format);
        D3D12_FEATURE_DATA_FORMAT_SUPPORT support{format};
        Check(device->CheckFeatureSupport(D3D12_FEATURE_FORMAT_SUPPORT,&support,sizeof support));
        if(!(support.Support1&D3D12_FORMAT_SUPPORT1_RENDER_TARGET) || !(support.Support1&D3D12_FORMAT_SUPPORT1_SHADER_LOAD))
            throw std::runtime_error("pre-SR stable destination: source format has no render-target/raw-load support");
        desc.Alignment=0;desc.MipLevels=1;desc.DepthOrArraySize=1;
        desc.SampleDesc={1,0};desc.Flags=desc.Format==format?D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET:D3D12_RESOURCE_FLAG_NONE;
        D3D12_HEAP_PROPERTIES heap{};heap.Type=D3D12_HEAP_TYPE_DEFAULT;
        Check(device->CreateCommittedResource(&heap,D3D12_HEAP_FLAG_NONE,&desc,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,nullptr,IID_PPV_ARGS(&s.stable)));
        s.render=s.stable;
        if(desc.Format!=format) {
            // Preserve the source resource's declared sRGB/typeless format for
            // SR. A raw typed RTV writes a compatible scratch allocation, then
            // a bitwise copy fills stable; no automatic sRGB decode/encode.
            desc.Format=format;desc.Flags=D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET;
            Check(device->CreateCommittedResource(&heap,D3D12_HEAP_FLAG_NONE,&desc,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,nullptr,IID_PPV_ARGS(&s.render)));
        }
        Check(device->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&s.fence)));
        DlssNr::Submission::SuppressProxyWrap suppress;
        for(unsigned i=0;i<3;++i) {
            Check(device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT,IID_PPV_ARGS(&s.alloc[i])));
            DlssNr::Submission::SuppressProxyWrap native;
            Check(device->CreateCommandList(0,D3D12_COMMAND_LIST_TYPE_DIRECT,s.alloc[i].Get(),nullptr,IID_PPV_ARGS(&s.list[i])));
        }
        if(const auto cached=pipelines.find(format);cached!=pipelines.end()) {
            s.root=cached->second.first;s.pipeline=cached->second.second;
        } else {
            D3D12_DESCRIPTOR_RANGE range{D3D12_DESCRIPTOR_RANGE_TYPE_SRV,1,0,0,0};
            D3D12_ROOT_PARAMETER parameter{};parameter.ParameterType=D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
            parameter.DescriptorTable={1,&range};parameter.ShaderVisibility=D3D12_SHADER_VISIBILITY_PIXEL;
            D3D12_ROOT_SIGNATURE_DESC rd{1,&parameter,0,nullptr,D3D12_ROOT_SIGNATURE_FLAG_ALLOW_INPUT_ASSEMBLER_INPUT_LAYOUT};
            Ptr<ID3DBlob> blob,error,vs,ps;
            Check(D3D12SerializeRootSignature(&rd,D3D_ROOT_SIGNATURE_VERSION_1,&blob,&error));
            Check(device->CreateRootSignature(0,blob->GetBufferPointer(),blob->GetBufferSize(),IID_PPV_ARGS(&s.root)));
            Check(D3DCompile(StableShader,sizeof StableShader,"pre-SR stable",nullptr,nullptr,"vs","vs_5_0",0,0,&vs,&error));
            Check(D3DCompile(StableShader,sizeof StableShader,"pre-SR stable",nullptr,nullptr,"ps","ps_5_0",0,0,&ps,&error));
            D3D12_GRAPHICS_PIPELINE_STATE_DESC p{};p.pRootSignature=s.root.Get();
            p.VS={vs->GetBufferPointer(),vs->GetBufferSize()};p.PS={ps->GetBufferPointer(),ps->GetBufferSize()};
            auto& blend=p.BlendState.RenderTarget[0];blend.RenderTargetWriteMask=D3D12_COLOR_WRITE_ENABLE_ALL;
            blend.SrcBlend=D3D12_BLEND_ONE;blend.DestBlend=D3D12_BLEND_ZERO;blend.BlendOp=D3D12_BLEND_OP_ADD;
            blend.SrcBlendAlpha=D3D12_BLEND_ONE;blend.DestBlendAlpha=D3D12_BLEND_ZERO;blend.BlendOpAlpha=D3D12_BLEND_OP_ADD;
            blend.LogicOp=D3D12_LOGIC_OP_NOOP;
            for(unsigned i=1;i<8;++i)p.BlendState.RenderTarget[i]=blend;
            p.DepthStencilState.DepthFunc=D3D12_COMPARISON_FUNC_ALWAYS;
            p.DepthStencilState.FrontFace={D3D12_STENCIL_OP_KEEP,D3D12_STENCIL_OP_KEEP,D3D12_STENCIL_OP_KEEP,D3D12_COMPARISON_FUNC_ALWAYS};
            p.DepthStencilState.BackFace=p.DepthStencilState.FrontFace;
            p.RasterizerState.FillMode=D3D12_FILL_MODE_SOLID;p.RasterizerState.CullMode=D3D12_CULL_MODE_NONE;
            p.RasterizerState.DepthClipEnable=TRUE;p.DepthStencilState.DepthEnable=FALSE;p.DepthStencilState.StencilEnable=FALSE;
            p.SampleMask=UINT_MAX;p.PrimitiveTopologyType=D3D12_PRIMITIVE_TOPOLOGY_TYPE_TRIANGLE;
            p.NumRenderTargets=1;p.RTVFormats[0]=format;p.SampleDesc.Count=1;
            Check(device->CreateGraphicsPipelineState(&p,IID_PPV_ARGS(&s.pipeline)));
            pipelines.emplace(format,std::make_pair(s.root,s.pipeline));
        }
        D3D12_DESCRIPTOR_HEAP_DESC hd{};hd.Type=D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;hd.NumDescriptors=1;hd.Flags=D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
        Check(device->CreateDescriptorHeap(&hd,IID_PPV_ARGS(&s.srv)));
        hd.Type=D3D12_DESCRIPTOR_HEAP_TYPE_RTV;hd.Flags=D3D12_DESCRIPTOR_HEAP_FLAG_NONE;
        Check(device->CreateDescriptorHeap(&hd,IID_PPV_ARGS(&s.rtv)));
        device->CreateRenderTargetView(s.render.Get(),nullptr,s.rtv->GetCPUDescriptorHandleForHeapStart());
        s.retained[0]=frame.colour;s.retained[1]=frame.motion;s.retained[2]=frame.depth;s.retained[3]=frame.exposure;
    }
  public:
    explicit GameSubmissions(ID3D12Device* d):device(d){}
    // This is a transition boundary, not resource reclamation. Completed game
    // recordings may still be replayed, so their stable copies stay retained.
    bool Quiescent() {
        std::lock_guard lock(mutex);bool ready=true;
        Each([&](const Slot& s){
            if(s.inFlight || s.state.lifetime.poisoned){ready=false;return;}
            const auto target=s.state.lifetime.target;
            if(target){const auto completed=s.fence?s.fence->GetCompletedValue():UINT64_MAX;
                if(completed==UINT64_MAX || completed<target)ready=false;}
            else {
                // Successful Reset/final Release can cancel a recording before
                // it ever reaches a queue. Its sealed, fully reset lease is
                // already reusable; no covering fence exists or is required.
                // Keep submitted/unknown work blocked, including failed signals.
                const auto& lease=s.state.lifetime;
                const bool cancelled=!s.submitted && lease.recorded && lease.CanReuse(0);
                if((s.runtimeRecorded || s.submitted) && !cancelled)ready=false;
            }
        });return ready;
    }
    // No waits and no age expiry. Every successful/failed admitted recording
    // consumes one of three reservations, so descriptor rings cannot lap GPU.
    Slot* Reserve(ID3D12CommandList* game,const Frame& f,const std::function<void(ID3D12CommandList*)>& recycle) {
        std::lock_guard reservation(reservationMutex);
        {
            std::lock_guard lock(mutex);
            ++events.frames;
            if(!game) {Refuse("no game command list");return nullptr;}
            if(game->GetType()!=D3D12_COMMAND_LIST_TYPE_DIRECT) {
                Refuse(game->GetType()==D3D12_COMMAND_LIST_TYPE_COMPUTE?"game command list is COMPUTE, not DIRECT":
                       "game command list is not DIRECT");return nullptr;}
            if(!f.colour) {Refuse("no colour resource");return nullptr;}
            if(!f.width || !f.height) {Refuse("colour extent is zero");return nullptr;}
        }
        const auto sourceDesc=f.colour->GetDesc();
        {
            std::lock_guard lock(mutex);
            char b[200];
            if(sourceDesc.Dimension!=D3D12_RESOURCE_DIMENSION_TEXTURE2D) {Refuse("colour is not a 2D texture");return nullptr;}
            if(sourceDesc.SampleDesc.Count!=1) {std::snprintf(b,sizeof b,"colour is multisampled (%u samples)",sourceDesc.SampleDesc.Count);Refuse(b);return nullptr;}
            if(sourceDesc.DepthOrArraySize!=1) {std::snprintf(b,sizeof b,"colour is an array (%u slices)",sourceDesc.DepthOrArraySize);Refuse(b);return nullptr;}
            if(f.width>sourceDesc.Width || f.height>sourceDesc.Height) {
                std::snprintf(b,sizeof b,"render extent %ux%u larger than the colour resource %llux%u",f.width,f.height,
                              (unsigned long long)sourceDesc.Width,sourceDesc.Height);Refuse(b);return nullptr;}
        }
        const bool gameIsProxy=IsProxy(game);
        std::unique_ptr<Slot> entry;
        std::vector<std::unique_ptr<Slot>> retire;
        {
            std::lock_guard lock(mutex);
            if(!ring.ReadyNext([&](unsigned i){const auto& s=slots[i];return !s || Reusable(*s);})) {
                auto& current=slots[ring.next];
                // A set-aside slot whose game list has been reset since takes the place first.
                const auto spare=std::find_if(parked.begin(),parked.end(),
                    [](const std::unique_ptr<Slot>& p){return p && Reusable(*p);});
                if(!Parkable(*current) || (spare==parked.end() && parked.size()>=MaxParked)) {
                    Refuse(Parkable(*current)?"slot not reusable (all set-aside slots in use)":"slot not reusable",
                           current.get(),ring.next);
                    return nullptr;
                }
                current->parked=true;++events.parks;
                if(spare!=parked.end()) {(*spare)->parked=false;++events.unparks;std::swap(*spare,current);}
                else parked.push_back(std::move(current));
            }
            // A reusable recording is reset and GPU-retired. Detach it while
            // native Reset, Release and recycle callbacks run without mutex.
            // Other live game-list notifications retain their normal locking.
            entry=std::move(slots[ring.next]);
            // Reset set-aside slots beyond two spares are freed outside the mutex.
            size_t spares=0;
            for(auto& p:parked)if(p && Reusable(*p) && ++spares>2)retire.push_back(std::move(p));
            std::erase_if(parked,[](const std::unique_ptr<Slot>& p){return !p;});
            events.freed+=retire.size();
        }
        for(auto& old:retire)for(auto& l:old->list)recycle(l.Get());
        retire.clear();
        if(entry)for(auto& l:entry->list)recycle(l.Get());
        const auto desc=f.colour->GetDesc();
        if(entry && entry->sourceFormat==desc.Format && entry->stable->GetDesc().Width==desc.Width &&
            entry->stable->GetDesc().Height==desc.Height) {
            for(unsigned i=0;i<3;++i) {
                entry->list[i]->Close(); // closed lists and discarded open tails are both reset below
                Check(entry->alloc[i]->Reset());Check(entry->list[i]->Reset(entry->alloc[i].Get(),nullptr));
            }
            entry->state={};entry->admittedModelEpoch=0;entry->effectsRecorded=entry->runtimeRecorded=entry->submitted=entry->inFlight=false;
            entry->parked=false;
            entry->queueIdentity.Reset();entry->retained={};
            entry->stage={};entry->stageDestination.Reset();
            entry->retained[0]=f.colour;entry->retained[1]=f.motion;entry->retained[2]=f.depth;entry->retained[3]=f.exposure;
        } else {
            auto next=std::make_unique<Slot>();Build(*next,f);entry=std::move(next);
        }
        entry->game=game;entry->state.lifetime.Record(1);entry->state.lifetime.Seal(1);
        entry->gameIsProxy=gameIsProxy;entry->submittingSeen=entry->submittedSeen=entry->recycledSeen=0;
        auto* result=entry.get();
        {
            std::lock_guard lock(mutex);
            entry->reservedAt=++events.reserves;
            if(refusalRun) {recovered=refusalRun;refusal.clear();refusalRun=0;}
            slots[ring.next]=std::move(entry);ring.Advance();
        }
        return result;
    }
    bool HasStageRecording(ID3D12CommandList* game,const DlssNr::AmdBridge::ExplicitStage& f) {
        std::lock_guard lock(mutex);
        bool found=false;
        Each([&](Slot& s){if(s.game==game && !s.state.lifetime.resetMask &&
            s.stage.source==f.source && s.stage.destination==f.destination &&
            s.stage.width==f.width && s.stage.height==f.height &&
            s.stage.sourceState==f.sourceState && s.stage.destinationState==f.destinationState)found=true;});
        return found;
    }
    // Only copy commands touch the game producer; no descriptor bindings or
    // runtime/session resources can survive in a legally replayed recording.
    void Initialize(Slot& s,ID3D12GraphicsCommandList* game,const Frame& f) {
        Barrier(game,f.colour,f.colourState,D3D12_RESOURCE_STATE_COPY_SOURCE);
        Barrier(game,s.stable.Get(),D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,D3D12_RESOURCE_STATE_COPY_DEST);
        D3D12_TEXTURE_COPY_LOCATION dst{s.stable.Get(),D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX,{}};
        D3D12_TEXTURE_COPY_LOCATION src{f.colour,D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX,{}};
        game->CopyTextureRegion(&dst,0,0,0,&src,nullptr);
        Barrier(game,s.stable.Get(),D3D12_RESOURCE_STATE_COPY_DEST,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
        Barrier(game,f.colour,D3D12_RESOURCE_STATE_COPY_SOURCE,f.colourState);
    }
    // Called with frameMutex and no backend job lock. Actual COM identity is
    // checked before any shared private guide/effect resource reaches a queue.
    bool Begin(Slot& s,ID3D12CommandQueue* q) {
        std::lock_guard lock(mutex);
        Ptr<IUnknown> identity; if(!q || q->GetDesc().Type!=D3D12_COMMAND_LIST_TYPE_DIRECT || FAILED(q->QueryInterface(IID_PPV_ARGS(&identity)))||!identity)return false;
        if(s.parked || !s.state.Begin())return false;
        bool foreign=false;
        Each([&](Slot& other){if(&other!=&s && other.submitted && !Done(other) &&
            other.queueIdentity.Get()!=identity.Get())foreign=true;});
        if(foreign)return false;
        s.queueIdentity=identity;s.submitted=true;s.inFlight=true;return true;
    }
    void Write(Slot& s,ID3D12Resource* result,UINT width,UINT height) {
        auto* c=s.list[2].Get();
        D3D12_SHADER_RESOURCE_VIEW_DESC srv{};srv.Format=RawFormat(result->GetDesc().Format);
        srv.ViewDimension=D3D12_SRV_DIMENSION_TEXTURE2D;srv.Shader4ComponentMapping=D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;srv.Texture2D.MipLevels=1;
        device->CreateShaderResourceView(result,&srv,s.srv->GetCPUDescriptorHandleForHeapStart());
        Barrier(c,result,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE);
        Barrier(c,s.render.Get(),D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,D3D12_RESOURCE_STATE_RENDER_TARGET);
        auto* heap=s.srv.Get();c->SetDescriptorHeaps(1,&heap);c->SetGraphicsRootSignature(s.root.Get());c->SetPipelineState(s.pipeline.Get());
        c->SetGraphicsRootDescriptorTable(0,s.srv->GetGPUDescriptorHandleForHeapStart());
        D3D12_VIEWPORT view{0,0,float(width),float(height),0,1};D3D12_RECT rect{0,0,LONG(width),LONG(height)};
        c->RSSetViewports(1,&view);c->RSSetScissorRects(1,&rect);auto rtv=s.rtv->GetCPUDescriptorHandleForHeapStart();
        c->OMSetRenderTargets(1,&rtv,FALSE,nullptr);c->IASetPrimitiveTopology(D3D_PRIMITIVE_TOPOLOGY_TRIANGLELIST);c->DrawInstanced(3,1,0,0);
        Barrier(c,s.render.Get(),D3D12_RESOURCE_STATE_RENDER_TARGET,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
        if(s.render.Get()!=s.stable.Get()) {
            Barrier(c,s.render.Get(),D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,D3D12_RESOURCE_STATE_COPY_SOURCE);
            Barrier(c,s.stable.Get(),D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,D3D12_RESOURCE_STATE_COPY_DEST);
            D3D12_TEXTURE_COPY_LOCATION dst{s.stable.Get(),D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX,{}};
            D3D12_TEXTURE_COPY_LOCATION src{s.render.Get(),D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX,{}};
            const D3D12_BOX region{0,0,0,width,height,1};c->CopyTextureRegion(&dst,0,0,0,&src,&region);
            Barrier(c,s.stable.Get(),D3D12_RESOURCE_STATE_COPY_DEST,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
            Barrier(c,s.render.Get(),D3D12_RESOURCE_STATE_COPY_SOURCE,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
        }
        Barrier(c,result,D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
    }
    void AdmitModelOutput(Slot& slot,std::uint64_t epoch) {
        std::lock_guard lock(mutex);slot.admittedModelEpoch=epoch;
    }
    std::uint64_t TakeSubmittedModelEpoch() {
        std::lock_guard lock(mutex);
        const auto epoch=submittedModelEpoch;submittedModelEpoch=0;return epoch;
    }
    void Submitting(ID3D12CommandQueue* q,UINT count,ID3D12CommandList* const* lists) {
        std::lock_guard lock(mutex);
        ++events.submittingCalls;
        // Mark every lease before querying COM: even an exceptional identity
        // query must preserve ownership and let the original batch execute.
        Each([&](Slot& s){if(!s.state.lifetime.resetMask)for(UINT i=0;i<count;++i)if(lists[i]==s.game) {
            s.inFlight=true;s.submitted=true;++s.submittingSeen;++events.submittingMatches;break;
        }});
        Ptr<IUnknown> identity;
        try {if(!q || FAILED(q->QueryInterface(IID_PPV_ARGS(&identity))) || !identity)return;} catch(...) {return;}
        Each([&](Slot& s){if(!s.state.lifetime.resetMask)for(UINT i=0;i<count;++i)if(lists[i]==s.game) {
            s.queueIdentity=identity;break;
        }});
    }
    void Submitted(ID3D12CommandQueue* q,UINT count,ID3D12CommandList* const* lists) {
        std::lock_guard lock(mutex);
        try {
        Each([&](Slot& s){if(s.inFlight)for(UINT i=0;i<count;++i)if(lists[i]==s.game) {
            // Signal after the complete game continuation, including every replay.
            // LogicalList already orders cross-queue replay on its own fence.
            Ptr<IUnknown> identity;
            const bool valid=q&&SUCCEEDED(q->QueryInterface(IID_PPV_ARGS(&identity)))&&identity;
            s.submitted=true;if(valid)s.queueIdentity=identity;
            ++s.submittedSeen;++events.submittedMatches;
            const auto completed=s.fence->GetCompletedValue();
            if(!valid || completed==UINT64_MAX || s.value>=UINT64_MAX-1) {s.state.lifetime.Poison();++events.poisons;break;}
            const auto value=++s.value;
            const bool signalled=SUCCEEDED(q->Signal(s.fence.Get(),value));
            ++(signalled?events.signals:events.signalFailures);
            s.state.lifetime.Signal(value,signalled);
            if(signalled && s.admittedModelEpoch>submittedModelEpoch)
                submittedModelEpoch=s.admittedModelEpoch;
            s.admittedModelEpoch=0;
            s.inFlight=false;break;
        }});
        } catch(...) {
            // A later generation at the same game-list address cannot turn a
            // missing old signal into proof. Quarantine every unresolved ticket.
            Each([&](Slot& s){if(s.inFlight)for(UINT i=0;i<count;++i)if(lists[i]==s.game)s.state.lifetime.Poison();});
            throw;
        }
    }
    void Recycled(ID3D12CommandList* list) {
        std::lock_guard lock(mutex);
        ++events.recycledCalls;
        Each([&](Slot& s){if(s.game==list) {s.state.lifetime.Reset(1,true);++s.recycledSeen;++events.recycledMatches;}});
    }
    // Diagnostics: a line to log when the refusal starts, when its reason
    // changes, for the first 10 in a row and then every 600th; empty otherwise.
    std::string RecoveryReport() {
        std::lock_guard lock(mutex);
        if(!recovered)return {};
        char b[200];
        std::snprintf(b,sizeof b,"AMD pre-SR diag: a reservation succeeded again after %llu refusals in a row (reservation #%llu)",
                      recovered,events.reserves);
        recovered=0;
        return b;
    }
    // Diagnostics: a line when slots start being set aside, then at 10, 100, 1000... of them.
    std::string ParkReport() {
        std::lock_guard lock(mutex);
        const auto n=events.parks;
        if(!n || n==reportedParks)return {};
        bool due=n==1;
        for(unsigned long long m=10;m && m<=n;m*=10)if(n==m)due=true;
        if(!due)return {};
        reportedParks=n;
        char b[300];
        std::snprintf(b,sizeof b,"AMD pre-SR: the game reset its command list late; slot set aside instead of refusing the"
                      " frame (%llu so far, now %zu set aside, %llu taken back, %llu freed; reservation #%llu)",
                      n,parked.size(),events.unparks,events.freed,events.reserves);
        return b;
    }
    std::string RefusalReport() {
        std::lock_guard lock(mutex);
        if(!refusalRun)return {};
        if(!(refusalRun<=10 || refusalRun%600==0))return {};
        char b[700];
        std::snprintf(b,sizeof b,
            "AMD pre-SR diag: refused #%llu (%llu in a row): %s || totals: frames %llu, reserved %llu, refused %llu;"
            " ExecuteCommandLists calls %llu (with a reserved list %llu), Submitted %llu, fence signals %llu (failed %llu),"
            " poisoned %llu, list Reset/Release notifications %llu (for a reserved list %llu);"
            " set aside now %zu (set aside %llu, taken back %llu, freed %llu)",
            events.refusals,refusalRun,"%s",events.frames,events.reserves,events.refusals,events.submittingCalls,
            events.submittingMatches,events.submittedMatches,events.signals,events.signalFailures,events.poisons,
            events.recycledCalls,events.recycledMatches,parked.size(),events.parks,events.unparks,events.freed);
        std::string line=b;
        const auto at=line.find("%s");
        if(at!=std::string::npos)line.replace(at,2,refusalDetail);
        return line;
    }
};
}
