// Linux test double used by ghost_cost.py. Resources retain unique identities across resize.
#include <algorithm>
#include <array>
#include <atomic>
#include <bit>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <deque>
#include <stdexcept>
#include <string>
#include <utility>
using UINT = unsigned;
using UINT64 = uint64_t;
using SIZE_T = size_t;
using HRESULT = int;
using D3D12_RESOURCE_STATES = unsigned;
enum DXGI_FORMAT { @FORMATS@ };
constexpr bool old = @OLD@;
constexpr unsigned D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE=1, D3D12_RESOURCE_STATE_UNORDERED_ACCESS=2;
constexpr unsigned D3D12_RESOURCE_DIMENSION_TEXTURE2D=3, D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE=4;
constexpr unsigned D3D12_RESOURCE_BARRIER_TYPE_TRANSITION=0,D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES=~0u;
constexpr unsigned D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV=0,D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE=1;
constexpr unsigned D3D12_SRV_DIMENSION_TEXTURE2D=3,D3D12_UAV_DIMENSION_TEXTURE2D=3;
constexpr unsigned D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING=1,D3D12_FENCE_FLAG_NONE=0;
#define FAILED(hr) ((hr)<0)
#define IID_PPV_ARGS(out) (out)
namespace Microsoft::WRL {
template<class T> struct ComPtr {
    T* ptr=nullptr;
    ComPtr(T* p=nullptr):ptr(p){}
    T* Get()const{return ptr;}
    T** operator&(){return &ptr;}
    T* operator->()const{return ptr;}
    explicit operator bool()const{return ptr!=nullptr;}
    void Reset(){ptr=nullptr;}
};
}
struct Counts {
    int desc=0,srv=0,uav=0,barriers=0,transitions=0,heaps=0,queries=0,dispatch=0,signals=0,alloc=0;
    bool operator==(const Counts&)const=default;
} counters;
struct D3D12_RESOURCE_DESC {
    UINT Width=1920, Height=1080;
    DXGI_FORMAT Format=DXGI_FORMAT_R16G16B16A16_FLOAT;
    UINT Dimension=3,DepthOrArraySize=1,Flags=0;
    struct {UINT Count=1;} SampleDesc {};
};
struct ID3D12Resource {
    D3D12_RESOURCE_DESC desc {};
    UINT state=1;
    auto GetDesc(){++counters.desc;return desc;}
};
struct D3D12_RESOURCE_BARRIER {
    UINT Type;
    struct {ID3D12Resource* pResource; UINT Subresource,StateBefore,StateAfter;} Transition;
};
struct D3D12_DESCRIPTOR_HEAP_DESC {UINT Type,NumDescriptors,Flags;};
struct D3D12_CPU_DESCRIPTOR_HANDLE {SIZE_T ptr;};
struct D3D12_GPU_DESCRIPTOR_HANDLE {UINT64 ptr;};
struct D3D12_SHADER_RESOURCE_VIEW_DESC {
    DXGI_FORMAT Format; UINT ViewDimension,Shader4ComponentMapping;struct {UINT MipLevels;} Texture2D;
};
struct D3D12_UNORDERED_ACCESS_VIEW_DESC {DXGI_FORMAT Format; UINT ViewDimension;};
struct ID3D12RootSignature {};
struct ID3D12PipelineState {};
struct ID3D12DescriptorHeap {
    SIZE_T base;
    D3D12_CPU_DESCRIPTOR_HANDLE GetCPUDescriptorHandleForHeapStart(){++counters.queries;return {base};}
    D3D12_GPU_DESCRIPTOR_HANDLE GetGPUDescriptorHandleForHeapStart(){++counters.queries;return {base};}
};
struct ID3D12Fence {
    UINT64 done=0;
    UINT64 GetCompletedValue(){return done;}
};
struct ID3D12CommandQueue {
    UINT64 last=0;
    bool fail=false;
    int Signal(ID3D12Fence*,UINT64 v){++counters.signals;last=v;return fail?-1:0;}
};
struct ID3D12Device {
    std::deque<ID3D12Resource> res;
    ID3D12Fence fence;
    ID3D12DescriptorHeap boil{0},ghost{100};
    ID3D12Resource* bound[200]{};
    int failAfter=-1;
    int CreateDescriptorHeap(D3D12_DESCRIPTOR_HEAP_DESC* h, ID3D12DescriptorHeap** out) {
        assert(h->NumDescriptors==56 || h->NumDescriptors==88);
        *out=h->NumDescriptors==56?&ghost:&boil;
        return 0;
    }
    int CreateFence(UINT,UINT,ID3D12Fence** out) {*out=&fence;return 0;}
    ID3D12Resource* Make(UINT w,UINT h,DXGI_FORMAT format){
        if(failAfter==0)throw std::bad_alloc();
        if(failAfter>0)--failAfter;
        ++counters.alloc;
        res.emplace_back().desc={w,h,format};
        return &res.back();
    }
    UINT GetDescriptorHandleIncrementSize(UINT){++counters.queries;return 1;}
    void CreateShaderResourceView(ID3D12Resource* r,D3D12_SHADER_RESOURCE_VIEW_DESC* v,D3D12_CPU_DESCRIPTOR_HANDLE dest) {
        ++counters.srv;
        assert(v->Format==r->desc.Format && dest.ptr<200);
        bound[dest.ptr]=r;
    }
    void CreateUnorderedAccessView(ID3D12Resource* r,void*,D3D12_UNORDERED_ACCESS_VIEW_DESC* v,D3D12_CPU_DESCRIPTOR_HANDLE dest) {
        ++counters.uav;
        assert(v->Format==r->desc.Format && dest.ptr<200);
        bound[dest.ptr]=r;
    }
};
struct ID3D12CommandList {};
struct ID3D12GraphicsCommandList : ID3D12CommandList {
    ID3D12Device* device;
    ID3D12Resource *last=nullptr,*input=nullptr,*answer=nullptr,*mv=nullptr,*depth=nullptr;
    size_t first=0;
    bool history=false;
    unsigned slot=0;
    explicit ID3D12GraphicsCommandList(ID3D12Device* d):device(d){}
    void SetDescriptorHeaps(UINT,ID3D12DescriptorHeap**){++counters.heaps;}
    void SetComputeRootSignature(ID3D12RootSignature*){}
    void SetComputeRootDescriptorTable(UINT,D3D12_GPU_DESCRIPTOR_HANDLE gpu){first=gpu.ptr;}
    void SetComputeRoot32BitConstants(UINT,UINT n, const void* p, UINT){
        assert(n==12);
        UINT bits=0;
        std::memcpy(&bits,static_cast<const unsigned char*>(p)+10*sizeof(UINT),sizeof(bits));
        history=(bits&1u)!=0;
        if(!old && first>=100)assert(bool(bits&2u)==(mv->desc.Width==input->desc.Width));
    }
    void SetPipelineState(ID3D12PipelineState*){}
    void ResourceBarrier(UINT n,D3D12_RESOURCE_BARRIER* b){
        ++counters.barriers;
        counters.transitions+=n;
        for(UINT i=0;i<n;++i){
            const auto& t=b[i].Transition;
            assert(t.pResource->state==t.StateBefore);
            t.pResource->state=t.StateAfter;
        }
    }
    void Dispatch(UINT x,UINT y,UINT z) {
        assert(z==1);
        ++counters.dispatch;
        if(first<100){answer=device->bound[first+7];return;}
        assert(first==100+slot*7);
        auto* a=device->bound+first;
        assert(a[0]==input && a[1]==answer && a[2]==mv && a[3]==depth);
        assert(a[4]!=a[6] && a[4]->desc.Format==DXGI_FORMAT_R32G32_UINT);
        if(history)assert(a[4]==last);
        last=a[6];
        for(int i=0;i<7;++i)assert(a[i]->state==(i<5?1u:2u));
        assert(x==(a[5]->desc.Width+7)/8 && y==(a[5]->desc.Height+7)/8);
    }
};
@CODE@
constexpr auto rgba=DXGI_FORMAT_R16G16B16A16_FLOAT;
struct Trial {
    ID3D12Device device;
    ID3D12GraphicsCommandList list{&device};
    ID3D12CommandList* lists[1]={&list};
    ID3D12CommandQueue queue;
    BoilFilter pass{&device,true};
    ID3D12Resource rgb[3], nr[3], mv[3], z[3];
    unsigned sequence=0;
    bool run(bool ghost,bool boil,bool reset=false,bool submit=true,bool complete=true,UINT width=1920,bool scaled=false) {
        counters={};
        const unsigned i=sequence++%3;
        Frame f {};
        f.width=width;f.height=1080;f.reset=reset;
        list.input=f.colour=rgb+i;
        list.mv=f.motion=mv+i;
        list.depth=f.depth=z+i;
        list.answer=nr+i;
        f.colour->desc={width,1080,rgba};
        list.answer->desc={width+11,1084,rgba};
        f.motionWidth=scaled?width/2:width;
        f.motion->desc={f.motionWidth,1080,DXGI_FORMAT_R16G16_FLOAT};
        f.depthState=f.depth->state=scaled?16:1;
        f.depth->desc={width,1080,DXGI_FORMAT_R32_FLOAT};
        auto out=pass.Record(&list,f,nr+i,true,boil?.2f:0.f,ghost);
        if(out==nr+i)return false;
        list.slot=(list.slot+1)%8;
        assert(out->state==1 && f.depth->state==f.depthState);
        if(submit)pass.Submitted(&queue,1,lists);
        if(complete)device.fence.done=queue.last;
        return true;
    }
};
int main() {
    // All possible in-bound texels on either D3D12 axis. Check division and multiplication
    // by the reciprocal, since the compiler can lower the expression either way.
    for(unsigned n=1;n<=16384;++n) {
        const float inv=1.f/n;
        for(unsigned x=0;x<n;++x) {
            assert(unsigned(((x+.5f)/n)*n)==x);
            assert(unsigned(((x+.5f)*inv)*n)==x);
        }
    }
    for(unsigned mode=0;mode<4;++mode) {
        Trial t;
        bool ghost=mode&1,boil=mode&2;
        for(unsigned i=0;i<72;++i) {
            assert(t.run(ghost,boil)==(mode!=0));
            if(!mode)assert(counters==Counts{});
            assert(counters.dispatch==int(ghost)+2*int(boil));
            assert(counters.signals==int(mode!=0));
            if(i>=8 && mode==2)assert(counters==(Counts{17,7,4,8,8,1,3,2,1,0}));
            if(i>=8 && mode==3)
                assert(counters==(old?Counts{28,12,6,12,12,2,6,3,1,0}:Counts{18,11,4,10,12,2,3,3,1,0}));
            if(i>=8 && mode==1) {
                assert(counters.transitions==4 && counters.heaps==1 && !counters.alloc);
                assert(counters.queries==(old?3:0));
                if(old)assert(counters.desc==14 && counters.srv==5 && counters.uav==2 && counters.barriers==4);
                else assert(counters.desc==4 && counters.srv==4 && !counters.uav && counters.barriers==2);
            }
        }
        std::printf("%s %c desc=%d srv=%d uav=%d barrier_calls=%d transitions=%d heap_sets=%d heap_queries=%d dispatch=%d signals=%d\n",
                 old?"d0cff78":"candidate",'A'+mode,counters.desc,counters.srv,counters.uav,counters.barriers,
                 counters.transitions,counters.heaps,counters.queries,counters.dispatch,counters.signals);
        std::fflush(stdout);
    }
    Trial t;
    assert(t.run(true,false,false,true,true,1920,true));
    assert(counters.transitions==6 && counters.barriers==(old?6:2));
    for(int i=0;i<80;++i) {
        assert(t.run(true,true));
        assert(t.run(false,true));
        assert(t.run(true,true));
        assert(t.run(true,true,true));
        assert(t.run(true,true,false,true,true,i%2?1280:1919));
    }
    // No slot rewrite before completion, including a deferred list or a failed signal.
    Trial skipped;
    for(int i=0;i<24;++i) {
        // Change direction relative to slot parity, keeping lastGhostUse in flight.
        skipped.device.fence.done=skipped.queue.last?skipped.queue.last-1:0;
        assert(skipped.run(i!=11,true,false,true,false));
    }
    Trial late;
    assert(late.run(true,false,false,false));
    assert(!late.run(true,false) && !counters.srv);
    late.pass.Submitted(&late.queue,1,late.lists);
    for(int i=0;i<7;++i)assert(late.run(true,false,false,true,false));
    assert(!late.run(true,false) && !counters.srv);
    assert(!late.run(true,false,false,true,false,1280));
    late.device.fence.done=late.queue.last;
    assert(late.run(true,false,false,true,true,1280));
    late.queue.fail=true;
    assert(late.run(true,false));
    assert(!late.run(true,false) && !counters.srv);
    Trial mismatch;
    assert(mismatch.run(true,false));
    assert(mismatch.run(true,false,false,false));
    ID3D12CommandQueue foreign;
    mismatch.pass.Submitted(&foreign,1,mismatch.lists);
    assert(!mismatch.run(true,false) && !counters.srv && !counters.uav);
    Trial fault;
    fault.device.failAfter=7;
    assert(fault.run(true,true) && fault.pass.GhostFailed() && !fault.pass.GhostActive());
    assert(counters.dispatch==2 && fault.run(true,true) && counters.dispatch==2);
}
