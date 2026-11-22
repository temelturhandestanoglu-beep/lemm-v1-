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
static unsigned rawCalls=0,rawCount=0;
void WINAPI Raw(ID3D12CommandQueue* q,UINT n,ID3D12CommandList* const* lists) {
    ++rawCalls;rawCount=n;q->ExecuteCommandLists(n,lists);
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
    void Open(){Ok(fence->Signal(1),"open gate");}
    ~Gate(){if(fence) fence->Signal(1);}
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
        const unsigned before=rawCalls;PhysicalExecute(q,n,ls,Raw);Require(rawCalls==before+1,"raw forwarded once");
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
        Ok(q->Wait(g.fence.Get(),1),"fixture gate wait");return g;
    }
    ComPtr<Capture> Cap(ID3D12Resource* r) {
        ComPtr<Capture> c;Ok(Capture::Get(r,c),"selected resource has attachment");return c;
    }
    void CheckTexels(ID3D12Resource* res,D3D12_PLACED_SUBRESOURCE_FOOTPRINT fp,UINT mode,float z) {
        void* ptr=nullptr;Ok(res->Map(0,nullptr,&ptr),"map texels");
        for(UINT y=0;y<H;++y)for(UINT x=0;x<W;++x) {
            const auto* src=static_cast<unsigned char*>(ptr)+fp.Offset+y*fp.Footprint.RowPitch+x*(mode==2?2:4);
            float got;
            if(mode==2){uint16_t i;std::memcpy(&i,src,2);got=i/65535.f;}
            else if(mode==1){uint32_t i;std::memcpy(&i,src,4);got=(i&0xffffff)/16777215.f;}
            else std::memcpy(&got,src,4);
            Require(std::isfinite(got) && std::abs(got-z)<0.00004f,"wrong pattern/texel stride");++texels;
        }
        D3D12_RANGE empty{0,0};res->Unmap(0,&empty);
    }
    void CheckCapture(ID3D12Resource* buffer,float z,const Capture& c,ID3D12CommandQueue* queue) {
        auto rb=Buffer(c.bytes,D3D12_HEAP_TYPE_READBACK,D3D12_RESOURCE_STATE_COPY_DEST);
        auto l=Make(false);l.l->CopyBufferRegion(rb.Get(),0,buffer,0,c.bytes);
        Ok(l.l->Close(),"readback close");ID3D12CommandList* ls[]={l.l.Get()};queue->ExecuteCommandLists(1,ls);
        Drain(queue); CheckTexels(rb.Get(),c.footprint,c.mode,z);
    }
    void CheckOutput(GuideLease& lease,float expected) {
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
        Drain(a.Get());CheckTexels(rb.Get(),fp,0,expected);
    }
    GuideLease Frame(float z) {
        auto l=Make();Pass(l,source.Get(),z);Submit(l,a.Get());Drain(a.Get());
        auto result=tracker.Present(a.Get(),W,H,true,true);Drain(a.Get());return result;
    }
    void Formats() {
        auto c=Cap(source.Get());
        Require(c->bytes%4==0,"DWORD padding");
        for(unsigned i=0;i<34;++i) { auto lease=Frame(.25f);if(i>=30)CheckOutput(lease,.25f); }
        auto latest=Frame(.375f);CheckOutput(latest,.375f);
        std::cout<<"format="<<int(format)<<" footprint="<<int(c->footprint.Footprint.Format)<<" pitch="<<c->footprint.Footprint.RowPitch
                 <<" bytes="<<c->bytes<<" texels="<<texels<<'\n';
    }
    void Cases() {
        auto& book=SubmissionBook::Instance();auto cap=Cap(source.Get());
        auto first=Make();Pass(first,source.Get(),.125f);Ok(first.l->Close(),"first close");
        Require(!book.Take(),"recording cannot publish");
        ID3D12CommandList* ls[]={first.l.Get()};Exec(a.Get(),1,ls);Require(rawCount==2,"suffix missing");
        auto second=Make();Pass(second,source.Get(),.75f);Submit(second,a.Get());Drain(a.Get());
        auto snap=book.Take();Require(snap && !book.Take(),"newest consumed once");
        CheckCapture(snap->plane.resource.Get(),.75f,*cap.Get(),a.Get());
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
        Require(Cap(source.Get()).Get()==cap.Get(),"source attachment replaced");
        auto current=Make();Pass(current,source.Get(),.25f);Ok(current.l->Close(),"current close");Ok(old.l->Close(),"old close");
        ID3D12CommandList* pair[]={current.l.Get(),old.l.Get()};
        auto gate=Block(a.Get());Exec(a.Get(),2,pair);Require(rawCount==2 && !book.Take(),"old tail veto");
        Drain(b.Get());gate.Open();Drain(a.Get());CheckCapture(cap->plane.resource.Get(),.875f,*cap.Get(),a.Get());
        // Reset against a new allocator while the previous incarnation is queued.
        auto delayed=Block(a.Get());ID3D12CommandList* cur[]={current.l.Get()};Exec(a.Get(),1,cur);
        auto frozen=book.Take();Require(bool(frozen),"snapshot before reset");
        ComPtr<ID3D12CommandAllocator> replacement;
        Ok(dev->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT,IID_PPV_ARGS(&replacement)),"replacement allocator");
        Ok(current.l->Reset(replacement.Get(),nullptr),"reset while previous allocator busy");NewRecording(current.l.Get());
        Require(!NativeRecord::Read(current.l.Get())->tagged,"reset stamp");
        Drain(b.Get()); Require(frozen->proof.fence->GetCompletedValue()<frozen->proof.value,"foreign completion");
        delayed.Open();Drain(a.Get());CheckCapture(frozen->plane.resource.Get(),.25f,*cap.Get(),a.Get());
        frozen.reset();book.Service();
        ID3D12CommandList* prior[]={old.l.Get()};Exec(b.Get(),1,prior);Drain(b.Get());
        Require(rawCount==1 && !book.Take(),"foreign replay published");
        CheckCapture(cap->plane.resource.Get(),.875f,*cap.Get(),b.Get());
        std::cout<<"late-replay reset A-B-A old-tail pool-miss once-only newest raw-once OK\n";
    }
    void Conditions() {
        auto cap=Cap(source.Get());auto& book=SubmissionBook::Instance();auto seed=Make();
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
        CheckCapture(cap->plane.resource.Get(),.125f,*cap.Get(),a.Get());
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
        CheckCapture(cap->plane.resource.Get(),.125f,*cap.Get(),a.Get());
        auto outside=Make();Pass(outside,source.Get(),.625f);Submit(outside,a.Get());Drain(a.Get());
        auto good=book.Take();Require(bool(good),"outside pass lost");
        CheckCapture(good->plane.resource.Get(),.625f,*cap.Get(),a.Get());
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
    void Debug() {
        Drain(a.Get());Drain(b.Get());
        Ok(dev->GetDeviceRemovedReason(),"device removed");
        unsigned errors=0;
        for(UINT64 i=0;i<info->GetNumStoredMessages();++i) {
            SIZE_T bytes=0;Ok(info->GetMessage(i,nullptr,&bytes),"message size");
            std::vector<char> buf(bytes);auto* msg=reinterpret_cast<D3D12_MESSAGE*>(buf.data());
            Ok(info->GetMessage(i,msg,&bytes),"message");
            if(msg->Severity<=D3D12_MESSAGE_SEVERITY_ERROR) { ++errors; std::cerr<<msg->pDescription<<'\n'; }
        }
        Require(!errors,"debug layer errors");std::cout<<"debug-errors="<<errors<<'\n';
    }
};
int main(int argc,char** argv) {
    try {
        Require(argc==2,"case");
        const std::string label=argv[1]; DXGI_FORMAT f=DXGI_FORMAT_D32_FLOAT;
        Require(label=="d16" || label=="d24s8" || label=="d32" || label=="d32s8" ||
                label=="lifecycle" || label=="conditions" || label=="unknown-miss","unknown case");
        if(label=="d16") f=DXGI_FORMAT_D16_UNORM;
        if(label=="d24s8")f=DXGI_FORMAT_D24_UNORM_S8_UINT;
        if(label=="d32s8")f=DXGI_FORMAT_D32_FLOAT_S8X24_UINT;
        Fixture fix(f);
        if(label=="lifecycle")fix.Cases();
        else if(label=="conditions")fix.Conditions();
        else if(label=="unknown-miss")fix.UnknownMiss();
        else fix.Formats();
        fix.Debug();
        std::cout<<"PASS "<<label<<'\n';return 0;
    } catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}
}
