// All tracking, suffix recording, queue proofs, conversion and handoff code is included unchanged.
#define NOMINMAX
#include <windows.h>
#include <d3d12.h>
#include <d3d12sdklayers.h>
#include <dxgi1_6.h>
#include <algorithm>
#include <cmath>
#include <iostream>
#include <iomanip>
#include <stdexcept>
#include <string>
#include <vector>
#include <dlssnr/amd/Dx12SceneDepth.h>

using namespace Dx12SceneDepth;
void Require(bool condition,const char* msg) { if(!condition) throw std::runtime_error(msg); }
void Ok(HRESULT hr,const char* msg) { if(FAILED(hr)) {std::cerr<<msg<<" HRESULT "<<std::hex<<hr<<std::dec<<'\n';throw std::runtime_error(msg);} }
#include "ownership_helpers.h"
using namespace NativeEvidence;
static unsigned rawCalls=0,rawCount=0;
static unsigned conversionCalls=0;
static ID3D12GraphicsCommandList* lastConversionList=nullptr;
static ID3D12GraphicsCommandList* lastSuffixList=nullptr;
void WINAPI Raw(ID3D12CommandQueue* q,UINT n,ID3D12CommandList* const* lists) {
    ++rawCalls;rawCount=n;
    if(internalDepth) {++conversionCalls;lastConversionList=static_cast<ID3D12GraphicsCommandList*>(lists[n-1]);}
    else if(n>1) lastSuffixList=static_cast<ID3D12GraphicsCommandList*>(lists[n-1]);
    std::string order;
    for(UINT i=0;i<n;++i){if(i)order+=',';order+=Id(lists[i]);}
    journal.Event("raw_execute",{{"queue",Id(q)},{"count",Number(n)},{"lists",order},
        {"kind",internalDepth?"conversion":"game_or_snapshot"}});
    q->ExecuteCommandLists(n,lists);
}
void WINAPI Barrier(ID3D12GraphicsCommandList* l,UINT n,const D3D12_RESOURCE_BARRIER* b) { l->ResourceBarrier(n,b); }
struct List { ComPtr<ID3D12CommandAllocator> a; ComPtr<ID3D12GraphicsCommandList> l; };
struct Gate {
    ComPtr<ID3D12Fence> fence;
    Gate()=default;
    Gate(const Gate&)=delete;
    Gate& operator=(const Gate&)=delete;
    Gate(Gate&&)=default;
    Gate& operator=(Gate&&)=delete;
    void Open(){journal.Event("gate_open",{{"fence",Id(fence.Get())}});Ok(fence->Signal(1),"open gate");}
    ~Gate(){if(fence) fence->Signal(1);}
};
// Value metadata and a borrowed plane address. It never keeps Capture alive.
struct CaptureInfo {
    D3D12_PLACED_SUBRESOURCE_FOOTPRINT footprint{};
    UINT mode=0;UINT64 bytes=0,serial=0;uintptr_t identity=0;
    ID3D12Resource* plane=nullptr;
};
struct Fixture
{
    static constexpr UINT W=17,H=9;
    Tracker& tracker=Tracker::Instance();
    ComPtr<ID3D12Device> dev;
    ComPtr<ID3D12CommandQueue> a,b;
    ComPtr<ID3D12InfoQueue> info;
    ComPtr<ID3D12DescriptorHeap> dsv;
    ComPtr<ID3D12Resource> source,aux;
    DXGI_FORMAT format;
    NativeListTargets targets;
    UINT dsvStride=0;
    unsigned texels=0;
    NativeHooks observers;
    Fixture(DXGI_FORMAT f):format(f) {
        ComPtr<ID3D12Debug> dbg; Ok(D3D12GetDebugInterface(IID_PPV_ARGS(&dbg)),"debug");dbg->EnableDebugLayer();
        ComPtr<IDXGIFactory4> factory;
        Ok(CreateDXGIFactory2(DXGI_CREATE_FACTORY_DEBUG,IID_PPV_ARGS(&factory)),"factory");
        ComPtr<IDXGIAdapter> warp;Ok(factory->EnumWarpAdapter(IID_PPV_ARGS(&warp)),"warp");
        Ok(D3D12CreateDevice(warp.Get(),D3D_FEATURE_LEVEL_11_0,IID_PPV_ARGS(&dev)),"device");
        Ok(dev.As(&info),"info queue");
        D3D12_COMMAND_QUEUE_DESC q{};
        Ok(dev->CreateCommandQueue(&q,IID_PPV_ARGS(&a)),"queue A");
        Ok(dev->CreateCommandQueue(&q,IID_PPV_ARGS(&b)),"queue B");
        Require(Identity(a.Get())!=Identity(b.Get()),"two independent owners");
        amdQueueHook.Bind((*reinterpret_cast<void***>(a.Get()))[10],Raw,true);
        DlssNr::Submission::NoteRawExecuteCommandLists(Raw);
        auto probe=Make(false);auto** v=*reinterpret_cast<void***>(probe.l.Get());
        targets={v[10],v[26],v[55],nullptr,nullptr};
        ComPtr<ID3D12GraphicsCommandList4> ext;
        if(SUCCEEDED(probe.l.As(&ext))) {auto** v4=*reinterpret_cast<void***>(ext.Get()); targets.begin=v4[68];targets.end=v4[69];}
        listTargets=&targets;
        observers.Install(a.Get(),probe.l.Get());
        Ok(probe.l->Close(),"probe close");
        journal.Event("queues",{{"A",Id(a.Get())},{"B",Id(b.Get())},{"device",Id(dev.Get())}});
        D3D12_DESCRIPTOR_HEAP_DESC hd{};hd.Type=D3D12_DESCRIPTOR_HEAP_TYPE_DSV;hd.NumDescriptors=2;
        Ok(dev->CreateDescriptorHeap(&hd,IID_PPV_ARGS(&dsv)),"DSV heap");dsvStride=dev->GetDescriptorHandleIncrementSize(hd.Type);
        source=Depth(0);aux=Depth(1);
        tracker.Present(a.Get(),W,H,true,true);
        auto game=Make();Pass(game,source.Get(),0.25f);Submit(game,a.Get());Drain(a.Get());
        tracker.Present(a.Get(),W,H,true,true);
    }
    D3D12_CPU_DESCRIPTOR_HANDLE Dsv(unsigned i) {auto h=dsv->GetCPUDescriptorHandleForHeapStart();h.ptr+=dsvStride*i;return h;}
    ComPtr<ID3D12Resource> Depth(unsigned index) {
        D3D12_RESOURCE_DESC d{};d.Dimension=D3D12_RESOURCE_DIMENSION_TEXTURE2D;d.Width=W;d.Height=H;
        d.DepthOrArraySize=d.MipLevels=d.SampleDesc.Count=1;d.Format=format;d.Flags=D3D12_RESOURCE_FLAG_ALLOW_DEPTH_STENCIL;
        D3D12_HEAP_PROPERTIES hp{};hp.Type=D3D12_HEAP_TYPE_DEFAULT;hp.CreationNodeMask=hp.VisibleNodeMask=1;
        ComPtr<ID3D12Resource> r;Ok(dev->CreateCommittedResource(&hp,D3D12_HEAP_FLAG_NONE,&d,D3D12_RESOURCE_STATE_COMMON,
            nullptr,IID_PPV_ARGS(&r)),"depth");dev->CreateDepthStencilView(r.Get(),nullptr,Dsv(index));return r;
    }
    ComPtr<ID3D12Resource> Buffer(UINT64 bytes,D3D12_HEAP_TYPE heap,D3D12_RESOURCE_STATES state) {
        D3D12_HEAP_PROPERTIES hp{};hp.Type=heap;hp.CreationNodeMask=hp.VisibleNodeMask=1;
        auto d=BufferDesc(bytes);ComPtr<ID3D12Resource> r;
        Ok(dev->CreateCommittedResource(&hp,D3D12_HEAP_FLAG_NONE,&d,state,nullptr,IID_PPV_ARGS(&r)),"buffer");return r;
    }
    List Make(bool known=true) {
        List game;Ok(dev->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT,IID_PPV_ARGS(&game.a)),"allocator");
        Ok(dev->CreateCommandList(0,D3D12_COMMAND_LIST_TYPE_DIRECT,game.a.Get(),nullptr,IID_PPV_ARGS(&game.l)),"list");
        if(known) NewRecording(game.l.Get());
        return game;
    }
    void Tr(List& game,ID3D12Resource* r,D3D12_RESOURCE_STATES from,D3D12_RESOURCE_STATES to,bool observe=true) {
        D3D12_RESOURCE_BARRIER x{};x.Type=D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        x.Transition={r,D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES,from,to};
        game.l->ResourceBarrier(1,&x);if(observe) tracker.OnBarrier(game.l.Get(),1,&x,Barrier);
    }
    void Pass(List& game,ID3D12Resource* r,float z,unsigned draws=8) {
        Tr(game,r,D3D12_RESOURCE_STATE_COMMON,D3D12_RESOURCE_STATE_DEPTH_WRITE);
        game.l->ClearDepthStencilView(Dsv(r==source.Get()?0:1),D3D12_CLEAR_FLAG_DEPTH,z,0,0,nullptr);
        for(unsigned i=0;i<draws;++i)tracker.OnDraw(game.l.Get());
        Tr(game,r,D3D12_RESOURCE_STATE_DEPTH_WRITE,D3D12_RESOURCE_STATE_COMMON);
    }
    void Exec(ID3D12CommandQueue* q,UINT n,ID3D12CommandList* const* ls) {
        std::string order;
        for(UINT i=0;i<n;++i){if(i)order+=',';order+=Id(ls[i]);}
        journal.Event("submit_request",{{"queue",Id(q)},{"count",Number(n)},{"lists",order}});
        const unsigned before=rawCalls;PhysicalExecute(q,n,ls,Raw);Require(rawCalls==before+1,"raw forwarded once");
        journal.Event("submit_return",{{"queue",Id(q)},{"raw_call_delta",Number(rawCalls-before)}});
    }
    void Submit(List& l,ID3D12CommandQueue* q) {
        Ok(l.l->Close(),"close game");ID3D12CommandList* ls[]={l.l.Get()};Exec(q,1,ls);
    }
    void Drain(ID3D12CommandQueue* q) {
        ComPtr<ID3D12Fence> fence;Ok(dev->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&fence)),"drain fence");
        Ok(q->Signal(fence.Get(),1),"drain signal");
        HANDLE event=CreateEventW(nullptr,FALSE,FALSE,nullptr);Require(event!=nullptr,"event");
        Ok(fence->SetEventOnCompletion(1,event),"event arm");const auto wait=WaitForSingleObject(event,8000);CloseHandle(event);
        Require(wait==WAIT_OBJECT_0 && fence->GetCompletedValue()==1,"drain timeout/removed");
    }
    Gate Block(ID3D12CommandQueue* q) {
        Gate g;Ok(dev->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&g.fence)),"gate");
        Ok(q->Wait(g.fence.Get(),1),"fixture gate wait");
        journal.Event("fixture_wait",{{"queue",Id(q)},{"fence",Id(g.fence.Get())},{"value","1"}});return g;
    }
    ComPtr<Capture> Cap(ID3D12Resource* r) {
        ComPtr<Capture> c;Ok(Capture::Get(r,c),"selected resource has attachment");return c;
    }
    CaptureInfo DescribeCapture() {
        auto c=Cap(source.Get());
        return {c->footprint,c->mode,c->bytes,c->serial,reinterpret_cast<uintptr_t>(c.Get()),c->plane.resource.Get()};
    }
    static float Pattern(UINT x,UINT y,float base) {
        if(x>=1 && x<6 && y>=2 && y<5)return .25f;
        if(x>=11 && x<17 && y>=1 && y<3)return .375f;
        if(x>=3 && x<5 && y>=7 && y<9)return .4375f;
        return base;
    }
    void PatternPass(List& game,float base) {
        Tr(game,source.Get(),D3D12_RESOURCE_STATE_COMMON,D3D12_RESOURCE_STATE_DEPTH_WRITE);
        game.l->ClearDepthStencilView(Dsv(0),D3D12_CLEAR_FLAG_DEPTH,base,0,0,nullptr);
        const D3D12_RECT rectangles[]={{1,2,6,5},{11,1,17,3},{3,7,5,9}};
        const float values[]={.25f,.375f,.4375f};
        for(unsigned i=0;i<3;++i)game.l->ClearDepthStencilView(Dsv(0),D3D12_CLEAR_FLAG_DEPTH,values[i],0,1,rectangles+i);
        for(unsigned i=0;i<8;++i)tracker.OnDraw(game.l.Get());
        Tr(game,source.Get(),D3D12_RESOURCE_STATE_DEPTH_WRITE,D3D12_RESOURCE_STATE_COMMON);
    }
    void CheckTexels(ID3D12Resource* res,D3D12_PLACED_SUBRESOURCE_FOOTPRINT fp,UINT mode,float z,bool pattern=false) {
        void* ptr=nullptr;Ok(res->Map(0,nullptr,&ptr),"map texels");
        const auto size=res->GetDesc().Width;
        const auto file=journal.Dump(ptr,static_cast<size_t>(size));
        journal.Event("readback",{{"file",file},{"bytes",Number(size)},{"width",Number(W)},{"height",Number(H)},
            {"offset",Number(fp.Offset)},{"row_pitch",Number(fp.Footprint.RowPitch)},{"mode",Number(mode)},
            {"footprint_format",Number(fp.Footprint.Format)},{"pattern",pattern?"asymmetric_rects":"uniform"},{"base",Float(z)}});
        for(UINT y=0;y<H;++y)for(UINT x=0;x<W;++x) {
            const auto* src=static_cast<unsigned char*>(ptr)+fp.Offset+y*fp.Footprint.RowPitch+x*(mode==2?2:4);
            float got;
            if(mode==2){uint16_t i;std::memcpy(&i,src,2);got=i/65535.f;}
            else if(mode==1){uint32_t i;std::memcpy(&i,src,4);got=(i&0xffffff)/16777215.f;}
            else std::memcpy(&got,src,4);
            const float expected=pattern?Pattern(x,y,z):z;
            Require(std::isfinite(got) && std::abs(got-expected)<0.00004f,"wrong pattern/texel stride");++texels;
        }
        D3D12_RANGE empty{0,0};res->Unmap(0,&empty);
    }
    void CheckCapture(ID3D12Resource* buffer,float z,const CaptureInfo& c,ID3D12CommandQueue* queue) {
        auto rb=Buffer(c.bytes,D3D12_HEAP_TYPE_READBACK,D3D12_RESOURCE_STATE_COPY_DEST);
        auto l=Make(false);l.l->CopyBufferRegion(rb.Get(),0,buffer,0,c.bytes);
        Ok(l.l->Close(),"readback close");ID3D12CommandList* ls[]={l.l.Get()};queue->ExecuteCommandLists(1,ls);
        Drain(queue); CheckTexels(rb.Get(),c.footprint,c.mode,z);
    }
    void CheckOutput(GuideLease& lease,float expected,bool pattern=false) {
        auto* out=lease.Source(a.Get());Require(out!=nullptr && !lease.Source(b.Get()),"guide owner");
        auto rd=out->GetDesc();D3D12_PLACED_SUBRESOURCE_FOOTPRINT fp{};UINT64 size=0;
        dev->GetCopyableFootprints(&rd,0,1,0,&fp,nullptr,nullptr,&size);
        auto rb=Buffer(size,D3D12_HEAP_TYPE_READBACK,D3D12_RESOURCE_STATE_COPY_DEST);
        auto l=Make(false);lease.Recorded(out);
        D3D12_TEXTURE_COPY_LOCATION src{},dst{};src.pResource=out;src.Type=D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        dst.pResource=rb.Get();dst.Type=D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;dst.PlacedFootprint=fp;
        Tr(l,out,D3D12_RESOURCE_STATE_COMMON,D3D12_RESOURCE_STATE_COPY_SOURCE,false);
        l.l->CopyTextureRegion(&dst,0,0,0,&src,nullptr);
        Tr(l,out,D3D12_RESOURCE_STATE_COPY_SOURCE,D3D12_RESOURCE_STATE_COMMON,false);
        Ok(l.l->Close(),"guide close");ID3D12CommandList* ls[]={l.l.Get()};
        ComPtr<ID3D12Fence> fence;Ok(dev->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&fence)),"guide fence");
        lease.BeforeSubmit();a->ExecuteCommandLists(1,ls);auto hr=a->Signal(fence.Get(),3);
        lease.FrameSignal(fence.Get(),3,hr);Ok(hr,"guide signal");
        Drain(a.Get());CheckTexels(rb.Get(),fp,0,expected,pattern);
    }
    GuideLease Frame(float z) {
        auto l=Make();Pass(l,source.Get(),z);Submit(l,a.Get());Drain(a.Get());
        auto result=tracker.Present(a.Get(),W,H,true,true);Drain(a.Get());return result;
    }
    void Formats() {
        const auto c=DescribeCapture();
        Require(c.bytes%4==0,"DWORD padding");
        for(unsigned i=0;i<34;++i) { auto lease=Frame(.25f);if(i>=30)CheckOutput(lease,.25f); }
        auto latest=Frame(.375f);CheckOutput(latest,.375f);
        auto patterned=Make();PatternPass(patterned,.125f);Submit(patterned,a.Get());Drain(a.Get());
        auto pattern=tracker.Present(a.Get(),W,H,true,true);Drain(a.Get());CheckOutput(pattern,.125f,true);
        std::cout<<"format="<<int(format)<<" footprint="<<int(c.footprint.Footprint.Format)<<" pitch="<<c.footprint.Footprint.RowPitch
                 <<" bytes="<<c.bytes<<" texels="<<texels<<'\n';
    }
    void Cases() {
        auto& book=SubmissionBook::Instance();const auto cap=DescribeCapture();
        auto first=Make();Pass(first,source.Get(),.125f);Ok(first.l->Close(),"first close");
        Require(!book.Take(),"recording cannot publish");
        ID3D12CommandList* ls[]={first.l.Get()};Exec(a.Get(),1,ls);Require(rawCount==2,"suffix missing");
        auto second=Make();Pass(second,source.Get(),.75f);Submit(second,a.Get());Drain(a.Get());
        auto snap=book.Take();Require(snap && !book.Take(),"newest consumed once");
        CheckCapture(snap->plane.resource.Get(),.75f,cap,a.Get());
        snap.reset();
        auto unknown=Make(false);Pass(unknown,source.Get(),.5f);Submit(unknown,a.Get());Drain(a.Get());
        Require(rawCount==1 && !book.Take(),"unknown recording appended");
        std::vector<std::shared_ptr<Snapshot>> pins;
        for(unsigned i=0;i<3;++i){Exec(a.Get(),1,ls);Drain(a.Get());pins.push_back(book.Take());Require(bool(pins.back()),"pool admission");}
        // Two frozen buffers plus one accepted-but-unconsumed; gate the newest to prevent its immediate recycling.
        pins.pop_back();auto pressure=Block(a.Get());Exec(a.Get(),1,ls);Require(rawCount==2,"pool third admission");
        auto missed=Make();Pass(missed,source.Get(),.125f);Ok(missed.l->Close(),"missed close");
        ID3D12CommandList* missedLists[]={missed.l.Get()};
        Exec(a.Get(),1,missedLists);Require(rawCount==1 && !book.Take(),"later pool miss invalidates older sample");
        pressure.Open();Drain(a.Get());pins.clear();book.Service();
        auto old=Make();Pass(old,source.Get(),.875f);
        tracker.Present(a.Get(),0,0,true,false);for(unsigned i=0;i<6;++i)tracker.Present(b.Get(),W,H,true,true);
        tracker.Present(a.Get(),W,H,true,true);
        auto select=Make();Pass(select,source.Get(),.25f);Submit(select,a.Get());Drain(a.Get());
        tracker.Present(a.Get(),W,H,true,true);
        // Same source's stable attachment survives the session and owner switches.
        Require(DescribeCapture().identity==cap.identity,"source attachment replaced");
        auto current=Make();Pass(current,source.Get(),.25f);Ok(current.l->Close(),"current close");Ok(old.l->Close(),"old close");
        ID3D12CommandList* pair[]={current.l.Get(),old.l.Get()};
        auto gate=Block(a.Get());Exec(a.Get(),2,pair);Require(rawCount==2 && !book.Take(),"old tail veto");
        Drain(b.Get());gate.Open();Drain(a.Get());CheckCapture(cap.plane,.875f,cap,a.Get());
        // Reset against a new allocator while the previous incarnation is queued.
        auto delayed=Block(a.Get());ID3D12CommandList* cur[]={current.l.Get()};Exec(a.Get(),1,cur);
        auto frozen=book.Take();Require(bool(frozen),"snapshot before reset");
        ComPtr<ID3D12CommandAllocator> replacement;
        Ok(dev->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT,IID_PPV_ARGS(&replacement)),"replacement allocator");
        Ok(current.l->Reset(replacement.Get(),nullptr),"reset while previous allocator busy");NewRecording(current.l.Get());
        Require(!NativeRecord::Read(current.l.Get())->tagged,"reset stamp");
        Drain(b.Get()); Require(frozen->proof.fence->GetCompletedValue()<frozen->proof.value,"foreign completion");
        delayed.Open();Drain(a.Get());CheckCapture(frozen->plane.resource.Get(),.25f,cap,a.Get());
        frozen.reset();book.Service();
        ID3D12CommandList* prior[]={old.l.Get()};Exec(b.Get(),1,prior);Drain(b.Get());
        Require(rawCount==1 && !book.Take(),"foreign replay published");
        CheckCapture(cap.plane,.875f,cap,b.Get());
        std::cout<<"late-replay reset A-B-A old-tail pool-miss once-only newest raw-once OK\n";
    }
    void Conditions() {
        const auto cap=DescribeCapture();auto& book=SubmissionBook::Instance();auto seed=Make();
        Pass(seed,source.Get(),.125f);Submit(seed,a.Get());Drain(a.Get());book.Take();
        auto predicate=Buffer(8,D3D12_HEAP_TYPE_DEFAULT,D3D12_RESOURCE_STATE_COMMON);
        auto up=Buffer(16,D3D12_HEAP_TYPE_UPLOAD,D3D12_RESOURCE_STATE_GENERIC_READ);
        void* mapped=nullptr;Ok(up->Map(0,nullptr,&mapped),"upload");
        const UINT64 data[]={0,0x987654321abcdef0ull};std::memcpy(mapped,data,sizeof(data));up->Unmap(0,nullptr);
        auto check=Buffer(8,D3D12_HEAP_TYPE_READBACK,D3D12_RESOURCE_STATE_COPY_DEST);
        auto l=Make();l.l->CopyBufferRegion(check.Get(),0,up.Get(),0,8);
        l.l->CopyBufferRegion(predicate.Get(),0,up.Get(),0,8);
        Tr(l,predicate.Get(),D3D12_RESOURCE_STATE_COPY_DEST,D3D12_RESOURCE_STATE_PREDICATION,false);
        // EQUAL_ZERO suppresses commands when the stored value equals zero.
        l.l->SetPredication(predicate.Get(),0,D3D12_PREDICATION_OP_EQUAL_ZERO);
        NativeRecord::Read(l.l.Get())->stamp.Predication(true);
        l.l->CopyBufferRegion(check.Get(),0,up.Get(),8,8);
        Pass(l,source.Get(),.875f);Submit(l,a.Get());Drain(a.Get());
        Require(rawCount==1 && !book.Take(),"predicate published");
        Ok(check->Map(0,nullptr,&mapped),"control readback");UINT64 control;std::memcpy(&control,mapped,8);check->Unmap(0,nullptr);
        Require(control==0,"real conditional control was not skipped");
        CheckCapture(cap.plane,.125f,cap,a.Get());
        auto pass=Make();
        ComPtr<ID3D12GraphicsCommandList4> l4;Ok(pass.l.As(&l4),"renderpass interface");
        Tr(pass,aux.Get(),D3D12_RESOURCE_STATE_COMMON,D3D12_RESOURCE_STATE_DEPTH_WRITE,false);
        Tr(pass,source.Get(),D3D12_RESOURCE_STATE_COMMON,D3D12_RESOURCE_STATE_DEPTH_WRITE);
        pass.l->ClearDepthStencilView(Dsv(0),D3D12_CLEAR_FLAG_DEPTH,.625f,0,0,nullptr);
        for(unsigned i=0;i<8;++i)tracker.OnDraw(pass.l.Get());
        D3D12_RENDER_PASS_DEPTH_STENCIL_DESC ds{};ds.cpuDescriptor=Dsv(1);
        ds.DepthBeginningAccess.Type=D3D12_RENDER_PASS_BEGINNING_ACCESS_TYPE_PRESERVE;
        ds.DepthEndingAccess.Type=D3D12_RENDER_PASS_ENDING_ACCESS_TYPE_PRESERVE;
        ds.StencilBeginningAccess.Type=D3D12_RENDER_PASS_BEGINNING_ACCESS_TYPE_NO_ACCESS;
        ds.StencilEndingAccess.Type=D3D12_RENDER_PASS_ENDING_ACCESS_TYPE_NO_ACCESS;
        auto r=NativeRecord::Read(pass.l.Get());
        l4->BeginRenderPass(0,nullptr,&ds,D3D12_RENDER_PASS_FLAG_SUSPENDING_PASS);r->stamp.BeginPass(true);
        Tr(pass,source.Get(),D3D12_RESOURCE_STATE_DEPTH_WRITE,D3D12_RESOURCE_STATE_COMMON);
        l4->EndRenderPass();r->stamp.EndPass();Require(!r->stamp.Eligible(),"suspended gap");
        l4->BeginRenderPass(0,nullptr,&ds,D3D12_RENDER_PASS_FLAG_RESUMING_PASS);r->stamp.BeginPass(false);
        l4->EndRenderPass();r->stamp.EndPass();
        Tr(pass,aux.Get(),D3D12_RESOURCE_STATE_DEPTH_WRITE,D3D12_RESOURCE_STATE_COMMON,false);
        Submit(pass,a.Get());Drain(a.Get());Require(rawCount==1 && !book.Take(),"renderpass published");
        CheckCapture(cap.plane,.125f,cap,a.Get());
        auto outside=Make();Pass(outside,source.Get(),.625f);Submit(outside,a.Get());Drain(a.Get());
        auto good=book.Take();Require(bool(good),"outside pass lost");
        CheckCapture(good->plane.resource.Get(),.625f,cap,a.Get());
        std::cout<<"conditional-control="<<control<<" unknown predicate renderpass suspended positive OK\n";
    }
    void UnknownMiss() {
        auto& book=SubmissionBook::Instance();
        auto first=Make();Pass(first,source.Get(),.125f);Submit(first,a.Get());Drain(a.Get());
        Require(rawCount==2,"initial pending snapshot");
        // Leave the accepted P unconsumed. Q is an observed write of this same selected source,
        // but its recording state is unknown, so it cannot supply a replacement depth sample.
        auto unknown=Make(false);Pass(unknown,source.Get(),.875f);Submit(unknown,a.Get());Drain(a.Get());
        Require(rawCount==1,"unknown state injected a copy");
        Require(!book.Take(),"unknown selected-source miss left P fresh");
        auto unrelated=Make(false);Submit(unrelated,a.Get());Drain(a.Get());
        Require(!book.Take(),"unrelated unknown list invented a sample");
        std::cout<<"unknown-selected-source-miss invalidates-unconsumed-P OK\n";
    }
    ComPtr<ID3D12Fence> Marker(ID3D12CommandQueue* queue,UINT64 value=1) {
        ComPtr<ID3D12Fence> fence;Ok(dev->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&fence)),"marker fence");
        Ok(queue->Signal(fence.Get(),value),"marker signal");return fence;
    }
    void Completion(const char* name,ID3D12CommandQueue* queue,ID3D12Fence* fence,UINT64 target,bool complete) {
        const auto done=fence->GetCompletedValue();
        journal.Event("completion",{{"name",name},{"queue",Id(queue)},{"fence",Id(fence)},
            {"target",Number(target)},{"completed",Number(done)},{"expected_complete",complete?"true":"false"}});
        Require(done!=UINT64_MAX,"completion must not be device removal");
        Require(complete?done>=target:done<target,"independent completion expectation");
    }
    void ForeignComplete() {
        auto foreign=Marker(b.Get(),1000);Drain(b.Get());Completion("foreign",b.Get(),foreign.Get(),1000,true);
    }
    void QueuePattern(float value,std::vector<List>& retained) {
        auto game=Make();Pass(game,source.Get(),value);Submit(game,a.Get());retained.push_back(std::move(game));
    }
    void DisabledService() { tracker.Present(nullptr,0,0,false,false); }
    void Rearm() {
        tracker.Present(a.Get(),W,H,true,true);
        auto select=Make();Pass(select,source.Get(),.25f);Submit(select,a.Get());Drain(a.Get());
        tracker.Present(a.Get(),W,H,true,true);
    }
    GuideLease Warm(float value=.25f) {
        for(unsigned i=0;i<34;++i) { auto ignored=Frame(.25f); }
        auto result=Frame(value);Require(result.Source(a.Get())!=nullptr,"warm guide missing");return result;
    }
    struct GuideRead {
        List commands;
        ComPtr<ID3D12Resource> readback;
        ComPtr<ID3D12Fence> frame;
        D3D12_PLACED_SUBRESOURCE_FOOTPRINT footprint{};
        ID3D12Resource* borrowedSource=nullptr;
        UINT64 value=3;
    };
    GuideRead PrepareGuideRead(GuideLease& lease) {
        GuideRead read;read.borrowedSource=lease.Source(a.Get());Require(read.borrowedSource!=nullptr,"guide source absent");
        auto desc=read.borrowedSource->GetDesc();UINT64 size=0;
        dev->GetCopyableFootprints(&desc,0,1,0,&read.footprint,nullptr,nullptr,&size);
        read.readback=Buffer(size,D3D12_HEAP_TYPE_READBACK,D3D12_RESOURCE_STATE_COPY_DEST);
        read.commands=Make(false);
        lease.Recorded(read.borrowedSource);
        Tr(read.commands,read.borrowedSource,D3D12_RESOURCE_STATE_COMMON,D3D12_RESOURCE_STATE_COPY_SOURCE,false);
        D3D12_TEXTURE_COPY_LOCATION src{},dst{};
        src.pResource=read.borrowedSource;src.Type=D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        dst.pResource=read.readback.Get();dst.Type=D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;dst.PlacedFootprint=read.footprint;
        read.commands.l->CopyTextureRegion(&dst,0,0,0,&src,nullptr);
        Tr(read.commands,read.borrowedSource,D3D12_RESOURCE_STATE_COPY_SOURCE,D3D12_RESOURCE_STATE_COMMON,false);
        Ok(read.commands.l->Close(),"guide read close");
        Ok(dev->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&read.frame)),"guide frame fence");
        journal.Event("guide_record",{{"output",Id(read.borrowedSource)},{"list",Id(read.commands.l.Get())},
            {"frame_fence",Id(read.frame.Get())},{"frame_value",Number(read.value)}});
        return read;
    }
    HRESULT SubmitGuide(GuideLease& lease,GuideRead& read,bool frameSignal=true) {
        lease.BeforeSubmit();ID3D12CommandList* lists[]={read.commands.l.Get()};
        a->ExecuteCommandLists(1,lists);
        journal.Event("guide_execute",{{"queue",Id(a.Get())},{"list",Id(read.commands.l.Get())},{"output",Id(read.borrowedSource)}});
        if(!frameSignal) {journal.Event("frame_signal_omitted");return E_ABORT;}
        const auto hr=a->Signal(read.frame.Get(),read.value);
        lease.FrameSignal(read.frame.Get(),read.value,hr);
        journal.Event("guide_receipt",{{"queue",Id(a.Get())},{"fence",Id(read.frame.Get())},
            {"value",Number(read.value)},{"hr",std::to_string(static_cast<int32_t>(hr))}});
        return hr;
    }
    void Ownership() {
        Phase phase("ownership");
        const auto cap=DescribeCapture();auto witness=Watch(cap.plane,"capture-C");
        auto old=Make();Pass(old,source.Get(),.125f);Ok(old.l->Close(),"late recording close");
        for(unsigned i=0;i<6;++i)tracker.Present(a.Get(),W,H,true,true);
        DisabledService();tracker.Present(b.Get(),W+1,H+1,true,true);
        tracker.Present(a.Get(),W,H,true,true);
        auto selection=Make();Pass(selection,source.Get(),.25f);Submit(selection,a.Get());Drain(a.Get());
        tracker.Present(a.Get(),W,H,true,true);
        Require(DescribeCapture().identity==cap.identity,"sidecar changed across pause/extent/owner");
        auto gate=Block(a.Get());
        ID3D12CommandList* lists[]={old.l.Get()};Exec(a.Get(),1,lists);
        Require(rawCount==1 && !SubmissionBook::Instance().Take(),"old generation published snapshot");
        auto receipt=Marker(a.Get());
        ComPtr<ID3D12CommandAllocator> replacement;
        Ok(dev->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT,IID_PPV_ARGS(&replacement)),"late reset allocator");
        Ok(old.l->Reset(replacement.Get(),nullptr),"late successful reset");NewRecording(old.l.Get());
        ForeignComplete();Completion("late-A-blocked",a.Get(),receipt.Get(),1,false);
        journal.Event("lifetime_check",{{"object","capture-C"},{"destroyed",Number(witness->destroyed.load())},{"expected","0"}});
        Require(witness->destroyed==0,"source sidecar died before delayed GPU read");
        gate.Open();Drain(a.Get());Completion("late-A-complete",a.Get(),receipt.Get(),1,true);
        CheckCapture(cap.plane,.125f,cap,a.Get());
        Ok(old.l->Close(),"reset empty close");old.l.Reset();old.a.Reset();selection.l.Reset();selection.a.Reset();
        DisabledService();SubmissionBook::Instance().Service(true);
        source.Reset();aux.Reset();
        DisabledService();SubmissionBook::Instance().Service(true);
        journal.Event("lifetime_check",{{"object","capture-C"},{"destroyed",Number(witness->destroyed.load())},{"expected","1"},
            {"plane_bytes",Number(planeBytes.load())}});
        Require(witness->destroyed==1,"capture sidecar failed final release");
        Require(planeBytes.load()==0,"ownership case leaked charged private planes");
        std::cout<<"source-only-sidecar late-reset pause extent A-B-A final-release OK\n";
    }
    void GuideOverlap() {
        Phase phase("guide-overlap");
        auto first=std::make_unique<GuideLease>(Warm(.25f));
        auto second=std::make_unique<GuideLease>(tracker.Present(a.Get(),W,H,true,true));
        auto* output=first->Source(a.Get());Require(second->Source(a.Get())==output,"two stale handoffs must share output");
        const auto outputIdentity=Id(output);
        auto witness=Watch(output,"guide-O-shared");
        auto holdB=std::make_unique<GuideLease>(Frame(.375f));
        auto holdC=std::make_unique<GuideLease>(Frame(.4375f));
        Require(holdB->Source(a.Get()) && holdC->Source(a.Get()) && holdB->Source(a.Get())!=output &&
            holdC->Source(a.Get())!=output && holdB->Source(a.Get())!=holdC->Source(a.Get()),"three output slots not distinct");
        journal.Event("handoffs",{{"shared",Id(output)},{"other1",Id(holdB->Source(a.Get()))},{"other2",Id(holdC->Source(a.Get()))}});
        auto read1=PrepareGuideRead(*first);auto read2=PrepareGuideRead(*second);
        Ok(SubmitGuide(*first,read1),"first guide signal");Drain(a.Get());
        auto gate=Block(a.Get());Ok(SubmitGuide(*second,read2),"second guide signal");
        auto marker=Marker(a.Get());first.reset();second.reset();GuideLease::Service();
        ForeignComplete();Completion("guide-F1",a.Get(),read1.frame.Get(),read1.value,true);
        Completion("guide-F2",a.Get(),read2.frame.Get(),read2.value,false);Completion("guide-marker",a.Get(),marker.Get(),1,false);
        const auto before=conversionCalls;
        std::vector<List> retained;QueuePattern(.125f,retained);
        {auto unavailable=tracker.Present(a.Get(),W,H,true,true);}
        journal.Event("conversion_blocked",{{"before",Number(before)},{"after",Number(conversionCalls)},
            {"output",Id(output)},{"destroyed",Number(witness->destroyed.load())}});
        Require(conversionCalls==before,"outstanding guide output was overwritten");
        Require(witness->destroyed==0,"outstanding guide output was destroyed");
        CheckTexels(read1.readback.Get(),read1.footprint,0,.25f);
        gate.Open();Drain(a.Get());Completion("guide-F2-complete",a.Get(),read2.frame.Get(),read2.value,true);
        GuideLease::Service();CheckTexels(read2.readback.Get(),read2.footprint,0,.25f);
        auto recovered=std::make_unique<GuideLease>(Frame(.125f));
        Require(recovered->Source(a.Get())==output,"only retired shared output should be reusable");
        Require(conversionCalls>before,"guide completion did not restore conversion progress");
        CheckOutput(*recovered,.125f);recovered.reset();holdB.reset();holdC.reset();DisabledService();
        journal.Event("guide_recovered",{{"conversion_calls",Number(conversionCalls)},{"output",outputIdentity},
            {"destroyed",Number(witness->destroyed.load())}});
        Require(witness->destroyed==1,"retired shared output was not eventually released");
        std::cout<<"two-CPU-handoffs two-frame-fences foreign-owner-veto gated-overlap recovery OK\n";
    }
    void SignalFaults() {
        auto& book=SubmissionBook::Instance();
        {
            Phase phase("snapshot-signal-failure");
            std::vector<List> retained;QueuePattern(.25f,retained);Drain(a.Get());
            const auto cap=DescribeCapture();auto gate=Block(a.Get());
            const auto failures=NativeHooks::failuresSeen;NativeHooks::FailNext(a.Get());QueuePattern(.125f,retained);
            Require(NativeHooks::failuresSeen==failures+1 && rawCount==2,"snapshot Signal fault not exercised");
            Require(!book.Take(),"failed snapshot Signal published freshness");
            auto fence=NativeHooks::failedFence;const auto value=NativeHooks::failedValue;
            auto* failedList=lastSuffixList;const auto resets=NativeHooks::ResetCount(failedList);
            book.Service();Completion("snapshot-cover-blocked",a.Get(),fence.Get(),value,false);
            std::vector<std::shared_ptr<Snapshot>> pins;
            QueuePattern(.375f,retained);pins.push_back(book.Take());Require(bool(pins.back()),"second snapshot admission");
            QueuePattern(.4375f,retained);pins.push_back(book.Take());Require(bool(pins.back()),"third snapshot admission");
            QueuePattern(.5f,retained);Require(rawCount==1 && !book.Take(),"busy failed snapshot slot reused");
            ForeignComplete();Completion("snapshot-owner-veto",a.Get(),fence.Get(),value,false);
            Require(NativeHooks::ResetCount(failedList)==resets,"failed snapshot reset before completion");
            gate.Open();Drain(a.Get());Completion("snapshot-cover-complete",a.Get(),fence.Get(),value,true);
            pins.clear();book.Service();Require(!book.Take(),"covered failed snapshot became fresh retroactively");
            QueuePattern(.625f,retained);Drain(a.Get());auto fresh=book.Take();Require(bool(fresh),"snapshot recovery missing");
            CheckCapture(fresh->plane.resource.Get(),.625f,cap,a.Get());fresh.reset();DisabledService();
            journal.Event("fault_recovered",{{"stage","snapshot"},{"failed_fence",Id(fence.Get())},{"value",Number(value)}});
        }
        {
            Phase phase("conversion-signal-failure");Rearm();
            auto prior=std::make_unique<GuideLease>(Warm(.25f));auto* priorOutput=prior->Source(a.Get());
            std::vector<List> retained;QueuePattern(.375f,retained);Drain(a.Get());auto gate=Block(a.Get());
            const auto failures=NativeHooks::failuresSeen;NativeHooks::FailNext(a.Get());
            {auto fallback=tracker.Present(a.Get(),W,H,true,true);Require(fallback.Source(a.Get())==priorOutput,"failed conversion replaced prior output");}
            Require(NativeHooks::failuresSeen==failures+1,"conversion Signal fault not exercised");
            auto fence=NativeHooks::failedFence;const auto value=NativeHooks::failedValue;
            auto* failedList=lastConversionList;const auto resets=NativeHooks::ResetCount(failedList);
            std::vector<std::shared_ptr<Snapshot>> pins;
            QueuePattern(.4375f,retained);pins.push_back(book.Take());Require(bool(pins.back()),"conversion-overlap snapshot two");
            QueuePattern(.5f,retained);pins.push_back(book.Take());Require(bool(pins.back()),"conversion-overlap snapshot three");
            QueuePattern(.625f,retained);Require(rawCount==1,"conversion input snapshot reused before completion");
            DisabledService();Completion("conversion-cover-blocked",a.Get(),fence.Get(),value,false);
            ForeignComplete();Completion("conversion-owner-veto",a.Get(),fence.Get(),value,false);
            Require(NativeHooks::ResetCount(failedList)==resets,"failed conversion reset before completion");
            gate.Open();Drain(a.Get());Completion("conversion-cover-complete",a.Get(),fence.Get(),value,true);
            pins.clear();prior.reset();DisabledService();Require(!book.Take(),"failed conversion resurrected freshness");
            Rearm();auto recovered=std::make_unique<GuideLease>(Warm(.125f));CheckOutput(*recovered,.125f);
            recovered.reset();DisabledService();
            journal.Event("fault_recovered",{{"stage","conversion"},{"failed_fence",Id(fence.Get())},{"value",Number(value)}});
        }
        for(unsigned omit=0;omit<2;++omit) {
            Phase phase(omit?"guide-missing-frame-signal":"guide-frame-signal-failure");Rearm();
            auto lease=std::make_unique<GuideLease>(Warm(.25f));auto* output=lease->Source(a.Get());
            auto witness=Watch(output,omit?"guide-O-missing":"guide-O-failed");
            auto read=PrepareGuideRead(*lease);auto gate=Block(a.Get());
            const auto failures=NativeHooks::failuresSeen;
            if(!omit)NativeHooks::FailNext(a.Get(),read.frame.Get());
            const auto hr=SubmitGuide(*lease,read,!omit);
            Require(FAILED(hr),"guide fault/missing receipt not exercised");
            if(!omit)Require(NativeHooks::failuresSeen==failures+1,"guide Signal injector not hit");
            lease.reset();DisabledService();
            auto cover=NativeHooks::lastSignalFence;const auto target=NativeHooks::lastSignalValue;
            Require(cover && cover.Get()!=read.frame.Get() && NativeHooks::lastSignalOwner==Id(a.Get()) &&
                SUCCEEDED(NativeHooks::lastSignalResult),"guide service did not issue independent same-owner cover");
            Completion("guide-cover-blocked",a.Get(),cover.Get(),target,false);
            ForeignComplete();Completion("guide-cover-owner-veto",a.Get(),cover.Get(),target,false);
            journal.Event("lifetime_check",{{"object",witness->name},{"destroyed",Number(witness->destroyed.load())},{"expected","0"}});
            Require(witness->destroyed==0,"guide output released before covering fence");
            gate.Open();Drain(a.Get());Completion("guide-cover-complete",a.Get(),cover.Get(),target,true);
            CheckTexels(read.readback.Get(),read.footprint,0,.25f);DisabledService();
            journal.Event("lifetime_check",{{"object",witness->name},{"destroyed",Number(witness->destroyed.load())},{"expected","1"}});
            Require(witness->destroyed==1,"guide output not retired after covering fence");
            journal.Event("fault_recovered",{{"stage",omit?"guide_missing":"guide_failed"},{"cover_fence",Id(cover.Get())},{"value",Number(target)}});
        }
        Require(NativeHooks::failuresLeft==0,"unconsumed Signal injection");
        Require(NativeHooks::failuresSeen==3,"must inject exactly snapshot, conversion and guide Signal failures");
        std::cout<<"snapshot conversion guide failed-Signal missing-frame-receipt real-cover recovery OK\n";
    }
    unsigned Debug() {
        Drain(a.Get());Drain(b.Get());
        Ok(dev->GetDeviceRemovedReason(),"device removed");
        unsigned errors=0;
        for(UINT64 i=0;i<info->GetNumStoredMessages();++i) {
            SIZE_T bytes=0;Ok(info->GetMessage(i,nullptr,&bytes),"message size");
            std::vector<char> buf(bytes);auto* msg=reinterpret_cast<D3D12_MESSAGE*>(buf.data());
            Ok(info->GetMessage(i,msg,&bytes),"message");
            journal.Event("debug_message",{{"severity",Number(msg->Severity)},{"id",Number(msg->ID)},{"message",msg->pDescription}});
            if(msg->Severity<=D3D12_MESSAGE_SEVERITY_ERROR) { ++errors; std::cerr<<msg->pDescription<<'\n'; }
        }
        const auto discarded=info->GetNumMessagesDiscardedByMessageCountLimit();
        journal.debugErrors=errors;
        journal.Event("debug_summary",{{"errors",Number(errors)},{"discarded",Number(discarded)},
            {"stored",Number(info->GetNumStoredMessages())}});
        Require(!discarded,"debug messages were discarded");
        Require(!errors,"debug layer errors");std::cout<<"debug-errors="<<errors<<'\n';return errors;
    }
};
int main(int argc,char** argv) {
    bool begun=false;
    try {
        Require(argc==2 || argc==3,"usage: depth_warp.exe <case> [output-directory]");
        const std::string label=argv[1]; DXGI_FORMAT f=DXGI_FORMAT_D32_FLOAT;
        Require(label=="d16" || label=="d24s8" || label=="d32" || label=="d32s8" ||
                label=="lifecycle" || label=="conditions" || label=="unknown-miss" || label=="ownership" ||
                label=="guide-overlap" || label=="signal-faults","unknown case");
        journal.Begin(label,argc==3?std::filesystem::path(argv[2]):std::filesystem::path("."));begun=true;
        if(label=="d16") f=DXGI_FORMAT_D16_UNORM;
        if(label=="d24s8")f=DXGI_FORMAT_D24_UNORM_S8_UINT;
        if(label=="d32s8")f=DXGI_FORMAT_D32_FLOAT_S8X24_UINT;
        unsigned errors=0;
        {
            Fixture fix(f);
            if(label=="lifecycle")fix.Cases();
            else if(label=="conditions")fix.Conditions();
            else if(label=="unknown-miss")fix.UnknownMiss();
            else if(label=="ownership")fix.Ownership();
            else if(label=="guide-overlap")fix.GuideOverlap();
            else if(label=="signal-faults")fix.SignalFaults();
            else fix.Formats();
            errors=fix.Debug();
        }
        journal.Finish(true,errors);
        std::cout<<"PASS "<<label<<'\n';return 0;
    } catch(const std::exception& e){if(begun)journal.Finish(false,journal.debugErrors,e.what());std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}
}
