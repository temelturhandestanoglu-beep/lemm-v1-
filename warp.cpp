#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d12.h>
#include <d3d12sdklayers.h>
#include <dxgi1_6.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <iterator>
#include <limits>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>
#include "amd/LegacyGuideSafety.h"

#pragma comment(lib, "d3d12.lib")
#pragma comment(lib, "dxgi.lib")
#pragma comment(lib, "d3dcompiler.lib")
using Microsoft::WRL::ComPtr;

static std::string Read(const char* p) {
    std::ifstream f(p, std::ios::binary);
    if (!f) throw std::runtime_error(std::string("Cannot read ") + p);
    return {std::istreambuf_iterator<char>(f), std::istreambuf_iterator<char>()};
}
static void Check(HRESULT hr, const char* what) {
    if (FAILED(hr)) { std::ostringstream o; o << what << ": 0x" << std::hex << unsigned(hr); throw std::runtime_error(o.str()); }
}
// The fixtures only upload exact representable finite half values. Generic decode
// is needed because the hardware sampler's bilinear result is stored as RG16F.
static uint16_t Half(float f) {
    uint32_t u; std::memcpy(&u, &f, 4);
    const uint32_t sign = (u >> 16) & 0x8000;
    int e = int((u >> 23) & 255) - 127 + 15;
    uint32_t m = u & 0x7fffff;
    if (e <= 0) return uint16_t(sign); // No subnormal fixture inputs.
    if (e >= 31) return uint16_t(sign | 0x7c00);
    m += 0x1000;
    if (m & 0x800000) { m = 0; ++e; }
    return uint16_t(sign | (uint32_t(e) << 10) | (m >> 13));
}
static float Float(uint16_t h) {
    const float s = (h & 0x8000) ? -1.f : 1.f;
    const unsigned e = (h >> 10) & 31, m = h & 1023;
    if (e == 31) return m ? std::numeric_limits<float>::quiet_NaN() : s * std::numeric_limits<float>::infinity();
    return e ? s * std::ldexp(1.f + float(m) / 1024.f, int(e) - 15) : s * std::ldexp(float(m), -24);
}
struct Warp {
    ComPtr<IDXGIFactory4> factory;
    ComPtr<IDXGIAdapter1> adapter;
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12CommandQueue> queue;
    ComPtr<ID3D12Fence> fence;
    ComPtr<ID3D12InfoQueue> info;
    ComPtr<ID3D12RootSignature> root;
    HANDLE event = nullptr;
    UINT64 serial = 0;
    bool debug = false, software = false; unsigned shadersCompiled = 0, dispatchesCompleted = 0;
    std::string description, compileMessages;
    ~Warp() { if (event) CloseHandle(event); }
    void Init() {
        ComPtr<ID3D12Debug> layer;
        if (SUCCEEDED(D3D12GetDebugInterface(IID_PPV_ARGS(&layer)))) { layer->EnableDebugLayer(); debug = true; }
        Check(CreateDXGIFactory1(IID_PPV_ARGS(&factory)), "CreateDXGIFactory1");
        Check(factory->EnumWarpAdapter(IID_PPV_ARGS(&adapter)), "EnumWarpAdapter");
        DXGI_ADAPTER_DESC1 ad{}; Check(adapter->GetDesc1(&ad), "GetDesc1");
        software = (ad.Flags & DXGI_ADAPTER_FLAG_SOFTWARE) != 0;
        for (wchar_t c : ad.Description) { if (!c) break; description += c < 128 ? char(c) : '?'; }
        if (!software) throw std::runtime_error("EnumWarpAdapter did not return a software adapter");
        Check(D3D12CreateDevice(adapter.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&device)), "D3D12CreateDevice(WARP)");
        if (debug) device.As(&info);
        D3D12_COMMAND_QUEUE_DESC q{}; q.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
        Check(device->CreateCommandQueue(&q, IID_PPV_ARGS(&queue)), "CreateCommandQueue");
        Check(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence)), "CreateFence");
        event = CreateEventW(nullptr, FALSE, FALSE, nullptr);
        if (!event) throw std::runtime_error("CreateEventW");
        D3D12_DESCRIPTOR_RANGE ranges[4] = {
            {D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 3, 0, 0, 0},
            {D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 2, 0, 0, 3},
            {D3D12_DESCRIPTOR_RANGE_TYPE_SRV, 5, 3, 0, 5},
            {D3D12_DESCRIPTOR_RANGE_TYPE_UAV, 1, 2, 0, 10}
        };
        D3D12_ROOT_PARAMETER params[2]{};
        params[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        params[0].DescriptorTable = {4, ranges};
        params[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        params[1].Constants = {0, 0, 7};
        D3D12_ROOT_SIGNATURE_DESC rd{}; rd.NumParameters = 2; rd.pParameters = params;
        ComPtr<ID3DBlob> blob, errors;
        const HRESULT hr = D3D12SerializeRootSignature(&rd, D3D_ROOT_SIGNATURE_VERSION_1, &blob, &errors);
        if (FAILED(hr) && errors) throw std::runtime_error(std::string("Root signature: ") + static_cast<const char*>(errors->GetBufferPointer()));
        Check(hr, "D3D12SerializeRootSignature");
        Check(device->CreateRootSignature(0, blob->GetBufferPointer(), blob->GetBufferSize(), IID_PPV_ARGS(&root)), "CreateRootSignature");
    }
    ComPtr<ID3D12Resource> Texture(UINT w, UINT h, DXGI_FORMAT format, bool out) {
        D3D12_HEAP_PROPERTIES hp{}; hp.Type = D3D12_HEAP_TYPE_DEFAULT;
        D3D12_RESOURCE_DESC d{}; d.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D; d.Width = w; d.Height = h; d.DepthOrArraySize = 1; d.MipLevels = 1; d.SampleDesc.Count = 1; d.Format = format;
        d.Flags = out ? D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS : D3D12_RESOURCE_FLAG_NONE;
        ComPtr<ID3D12Resource> r;
        Check(device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &d, out ? D3D12_RESOURCE_STATE_UNORDERED_ACCESS : D3D12_RESOURCE_STATE_COPY_DEST, nullptr, IID_PPV_ARGS(&r)), "Create texture");
        return r;
    }
    ComPtr<ID3D12Resource> Buffer(UINT64 bytes, bool upload) {
        D3D12_HEAP_PROPERTIES hp{}; hp.Type = upload ? D3D12_HEAP_TYPE_UPLOAD : D3D12_HEAP_TYPE_READBACK;
        D3D12_RESOURCE_DESC d{}; d.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER; d.Width = bytes; d.Height = 1; d.DepthOrArraySize = 1; d.MipLevels = 1; d.SampleDesc.Count = 1; d.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        ComPtr<ID3D12Resource> r;
        Check(device->CreateCommittedResource(&hp, D3D12_HEAP_FLAG_NONE, &d, upload ? D3D12_RESOURCE_STATE_GENERIC_READ : D3D12_RESOURCE_STATE_COPY_DEST, nullptr, IID_PPV_ARGS(&r)), "Create buffer");
        return r;
    }
    static void Barrier(ID3D12GraphicsCommandList* l, ID3D12Resource* r, D3D12_RESOURCE_STATES a, D3D12_RESOURCE_STATES b) {
        D3D12_RESOURCE_BARRIER v{}; v.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION; v.Transition = {r, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, a, b}; l->ResourceBarrier(1, &v);
    }
    struct Transfer { ComPtr<ID3D12Resource> resource; D3D12_PLACED_SUBRESOURCE_FOOTPRINT foot{}; UINT64 bytes = 0; };
    Transfer Staging(ID3D12Resource* texture, bool upload) {
        Transfer t; auto d = texture->GetDesc();
        device->GetCopyableFootprints(&d, 0, 1, 0, &t.foot, nullptr, nullptr, &t.bytes);
        t.resource = Buffer(t.bytes, upload); return t;
    }
    void Upload(ID3D12GraphicsCommandList* l, ID3D12Resource* dst, Transfer& t, const void* pixels, UINT width, UINT height, UINT stride) {
        void* p = nullptr; D3D12_RANGE empty{0, 0}; Check(t.resource->Map(0, &empty, &p), "Map upload");
        std::memset(p, 0, size_t(t.bytes));
        for (UINT y = 0; y < height; ++y) std::memcpy(static_cast<char*>(p) + t.foot.Offset + size_t(y) * t.foot.Footprint.RowPitch, static_cast<const char*>(pixels) + size_t(y) * width * stride, size_t(width) * stride);
        t.resource->Unmap(0, nullptr);
        D3D12_TEXTURE_COPY_LOCATION a{}, b{}; a.pResource = t.resource.Get(); a.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT; a.PlacedFootprint = t.foot; b.pResource = dst; b.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        l->CopyTextureRegion(&b, 0, 0, 0, &a, nullptr);
        Barrier(l, dst, D3D12_RESOURCE_STATE_COPY_DEST, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
    }
    void CopyBack(ID3D12GraphicsCommandList* l, ID3D12Resource* src, Transfer& t) {
        Barrier(l, src, D3D12_RESOURCE_STATE_UNORDERED_ACCESS, D3D12_RESOURCE_STATE_COPY_SOURCE);
        D3D12_TEXTURE_COPY_LOCATION a{}, b{}; a.pResource = src; a.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX; b.pResource = t.resource.Get(); b.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT; b.PlacedFootprint = t.foot;
        l->CopyTextureRegion(&b, 0, 0, 0, &a, nullptr);
    }
    std::vector<std::string> Errors() {
        std::vector<std::string> out; if (!info) return out;
        for (UINT64 i = 0; i < info->GetNumStoredMessagesAllowedByRetrievalFilter(); ++i) {
            SIZE_T size = 0; if (FAILED(info->GetMessage(i, nullptr, &size))) continue;
            std::vector<char> bytes(size); auto* m = reinterpret_cast<D3D12_MESSAGE*>(bytes.data());
            if (SUCCEEDED(info->GetMessage(i, m, &size)) && (m->Severity == D3D12_MESSAGE_SEVERITY_ERROR || m->Severity == D3D12_MESSAGE_SEVERITY_CORRUPTION)) out.emplace_back(m->pDescription, m->DescriptionByteLength);
        }
        return out;
    }
};

namespace safety = AmdPresentExperimental::LegacyGuideSafety;
using R = ComPtr<ID3D12Resource>;
using P2 = std::array<uint16_t,2>;
using P4 = std::array<uint16_t,4>;
using Counts = std::array<UINT,8>;

struct Case { UINT w,h,pattern; bool measure, write; };
enum Pattern { Clean, Mixed, Majority, Rejected, InvalidFlow, InvalidGuide, Repair, Occluded };

struct Actual { Counts counts; bool inputUsable; };

Actual run(Warp& d, ID3D12PipelineState* pso, Case c) {
    const auto [w,h,pattern,measure,write] = c;
    const UINT fw=(w+1)/2, fh=(h+1)/2;
    const UINT n=w*h, nf=fw*fh;
    std::vector<P4> guide(n, {Half(2),Half(-1),0,0}), flow(nf,{Half(2),Half(-1),Half(.5f),Half(1)});
    std::vector<uint8_t> masks(nf,0);
    std::vector<float> z(nf,4), prev(nf,4), luma(nf,.5f), nearz(n,.25f);
    const UINT repairCell=3+3*fw;
    for (UINT i=0;i<nf;++i) {
        const bool bad = (pattern==Mixed && i%4==0) || (pattern==Majority && (i%4)<3) ||
                         pattern==Rejected || ((pattern==Repair || pattern==Occluded) && i==repairCell);
        if (bad) { flow[i][3]=Half(.1f); masks[i]=255; }
        if (pattern==InvalidFlow && i%5==0) flow[i][3]=0x7e00;
    }
    if (pattern==InvalidGuide) guide[0][0]=0x7e00;
    if (pattern==Occluded) std::fill(prev.begin(),prev.end(),8.f);
    const bool paired=pattern==Repair || pattern==Occluded;
    Counts expected{};
    std::vector<P2> expectedNr(n),expectedFg(n);
    for (UINT y=0;y<h;++y) for(UINT x=0;x<w;++x) {
        UINT p=y*w+x, cell=(y*fh/h)*fw+x*fw/w;
        const bool guideInvalid=pattern==InvalidGuide && p==0;
        const bool invalid=guideInvalid || (pattern==InvalidFlow && cell%5==0);
        const bool weak=masks[cell]!=0;
        const bool repaired=pattern==Repair && cell==repairCell;
        const bool lost=weak && !repaired;
        P2 normal={Half(2),Half(-1)}, zero={0,0}, sentinel={Half(-7),Half(-7)};
        expectedNr[p]=guideInvalid?zero:normal;
        expectedFg[p]=measure && write ? (invalid||lost?zero:normal) : sentinel;
        if(measure){
            ++expected[0]; expected[1]+=invalid;
            if(!invalid){expected[3]+=weak;expected[4]+=weak;expected[5]+=lost;expected[6]+=repaired;expected[7]+=write&&lost;}
        }
    }
    ComPtr<ID3D12CommandAllocator> allocator; ComPtr<ID3D12GraphicsCommandList> list;
    Check(d.device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT,IID_PPV_ARGS(&allocator)),"allocator");
    Check(d.device->CreateCommandList(0,D3D12_COMMAND_LIST_TYPE_DIRECT,allocator.Get(),pso,IID_PPV_ARGS(&list)),"command list");
    DXGI_FORMAT fmts[8]={DXGI_FORMAT_R16G16B16A16_FLOAT,DXGI_FORMAT_R16G16B16A16_FLOAT,DXGI_FORMAT_R8_UNORM,
        DXGI_FORMAT_R32_FLOAT,DXGI_FORMAT_R32_FLOAT,DXGI_FORMAT_R32_FLOAT,DXGI_FORMAT_R32_FLOAT,DXGI_FORMAT_R32_FLOAT};
    const UINT sizes[8]={8,8,1,4,4,4,4,4}, slots[8]={0,1,2,5,6,7,8,9};
    const void* inputs[8]={guide.data(),flow.data(),masks.data(),z.data(),prev.data(),luma.data(),luma.data(),nearz.data()};
    D3D12_DESCRIPTOR_HEAP_DESC hd{}; hd.NumDescriptors=11; hd.Flags=D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
    ComPtr<ID3D12DescriptorHeap> heap, clearHeap; Check(d.device->CreateDescriptorHeap(&hd,IID_PPV_ARGS(&heap)),"descriptor heap");
    hd.Flags=D3D12_DESCRIPTOR_HEAP_FLAG_NONE; Check(d.device->CreateDescriptorHeap(&hd,IID_PPV_ARGS(&clearHeap)),"clear heap");
    const UINT step=d.device->GetDescriptorHandleIncrementSize(hd.Type);
    auto cpu=[&](UINT i,bool clear=false){auto a=(clear?clearHeap.Get():heap.Get())->GetCPUDescriptorHandleForHeapStart(); a.ptr+=i*step;return a;};
    auto gpu=[&](UINT i){auto a=heap->GetGPUDescriptorHandleForHeapStart();a.ptr+=i*step;return a;};
    R textures[8]; Warp::Transfer up[8];
    for(UINT i=0;i<8;++i) {
        const bool full=i==0 || i==7;
        UINT tw=full?w:fw, th=full?h:fh;
        textures[i]=d.Texture(tw,th,fmts[i],false);
        up[i]=d.Staging(textures[i].Get(),true);
        d.Upload(list.Get(),textures[i].Get(),up[i],inputs[i],tw,th,sizes[i]);
        D3D12_SHADER_RESOURCE_VIEW_DESC s{};s.Format=fmts[i];s.Shader4ComponentMapping=D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
        s.ViewDimension=D3D12_SRV_DIMENSION_TEXTURE2D;s.Texture2D.MipLevels=1;
        d.device->CreateShaderResourceView(textures[i].Get(),&s,cpu(slots[i]));
    }
    R nr=d.Texture(w,h,DXGI_FORMAT_R16G16_FLOAT,true),fg=d.Texture(w,h,DXGI_FORMAT_R16G16_FLOAT,true);
    D3D12_UNORDERED_ACCESS_VIEW_DESC u{};u.Format=DXGI_FORMAT_R16G16_FLOAT;u.ViewDimension=D3D12_UAV_DIMENSION_TEXTURE2D;
    d.device->CreateUnorderedAccessView(nr.Get(),nullptr,&u,cpu(3));d.device->CreateUnorderedAccessView(fg.Get(),nullptr,&u,cpu(10));
    d.device->CreateUnorderedAccessView(fg.Get(),nullptr,&u,cpu(10,true));
    auto counterRead=d.Buffer(32,false);
    auto desc=counterRead->GetDesc();desc.Flags=D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
    D3D12_HEAP_PROPERTIES hp{};hp.Type=D3D12_HEAP_TYPE_DEFAULT;
    R counters;Check(d.device->CreateCommittedResource(&hp,D3D12_HEAP_FLAG_NONE,&desc,D3D12_RESOURCE_STATE_UNORDERED_ACCESS,nullptr,IID_PPV_ARGS(&counters)),"counters");
    u={};u.Format=DXGI_FORMAT_R32_TYPELESS;u.ViewDimension=D3D12_UAV_DIMENSION_BUFFER;u.Buffer.NumElements=8;u.Buffer.Flags=D3D12_BUFFER_UAV_FLAG_RAW;
    d.device->CreateUnorderedAccessView(counters.Get(),nullptr,&u,cpu(4));d.device->CreateUnorderedAccessView(counters.Get(),nullptr,&u,cpu(4,true));
    ID3D12DescriptorHeap* heaps[]={heap.Get()};list->SetDescriptorHeaps(1,heaps);list->SetComputeRootSignature(d.root.Get());list->SetComputeRootDescriptorTable(0,gpu(0));
    const UINT constants[]={w,h,fw,fh,measure,paired,write};
    list->SetComputeRoot32BitConstants(1,7,constants,0);
    auto order=[&](ID3D12Resource* r){D3D12_RESOURCE_BARRIER b{};b.Type=D3D12_RESOURCE_BARRIER_TYPE_UAV;b.UAV.pResource=r;list->ResourceBarrier(1,&b);};
    const UINT poison[4]={13,13,13,13},zero[4]={}; const float sentinel[4]={-7,-7,0,0};
    list->ClearUnorderedAccessViewUint(gpu(4),cpu(4,true),counters.Get(),poison,0,nullptr);order(counters.Get());
    list->ClearUnorderedAccessViewUint(gpu(4),cpu(4,true),counters.Get(),zero,0,nullptr);order(counters.Get());
    list->ClearUnorderedAccessViewFloat(gpu(10),cpu(10,true),fg.Get(),sentinel,0,nullptr);order(fg.Get());
    list->Dispatch((w+7)/8,(h+7)/8,1);
    auto nrRead=d.Staging(nr.Get(),false),fgRead=d.Staging(fg.Get(),false);
    d.CopyBack(list.Get(),nr.Get(),nrRead);d.CopyBack(list.Get(),fg.Get(),fgRead);
    Warp::Barrier(list.Get(),counters.Get(),D3D12_RESOURCE_STATE_UNORDERED_ACCESS,D3D12_RESOURCE_STATE_COPY_SOURCE);
    list->CopyBufferRegion(counterRead.Get(),0,counters.Get(),0,32);
    Check(list->Close(),"Close");ID3D12CommandList* lists[]={list.Get()};d.queue->ExecuteCommandLists(1,lists);
    Check(d.queue->Signal(d.fence.Get(),++d.serial),"Signal");Check(d.fence->SetEventOnCompletion(d.serial,d.event),"SetEventOnCompletion");
    if(WaitForSingleObject(d.event,30000)!=WAIT_OBJECT_0)throw std::runtime_error("30s WARP timeout");
    Check(d.device->GetDeviceRemovedReason(),"GetDeviceRemovedReason");
    auto checkTexture=[&](auto& read, const auto& exp,const char* name){
        void* p; D3D12_RANGE range{0,SIZE_T(read.bytes)},empty{};Check(read.resource->Map(0,&range,&p),"Map texture");
        for(UINT y=0;y<h;++y)for(UINT x=0;x<w;++x){
            P2 got;std::memcpy(&got,(char*)p+read.foot.Offset+y*read.foot.Footprint.RowPitch+x*4,4);
            if(got!=exp[y*w+x]){std::ostringstream e;e<<name<<" mismatch frame="<<d.serial<<" xy="<<x<<","<<y<<" pattern="<<pattern<<" got="<<Float(got[0])<<","<<Float(got[1])<<" expected="<<Float(exp[y*w+x][0])<<","<<Float(exp[y*w+x][1]);throw std::runtime_error(e.str());}
        }
        read.resource->Unmap(0,&empty);
    };
    checkTexture(nrRead,expectedNr,"NR");checkTexture(fgRead,expectedFg,"FG");
    Counts got{};void* p;D3D12_RANGE range{0,32},empty{};Check(counterRead->Map(0,&range,&p),"Map counter");std::memcpy(got.data(),p,32);counterRead->Unmap(0,&empty);
    for(UINT i=0;i<8;++i)if(got[i]!=expected[i])throw std::runtime_error("Counter "+std::to_string(i)+" frame "+std::to_string(d.serial)+" got="+std::to_string(got[i])+" expected="+std::to_string(expected[i]));
    return {got, pattern==Clean || pattern==Repair || pattern==Occluded || (pattern==Mixed && write)};
}
int main() {
    try {
        Warp d;d.Init();const auto code=Read("FgMotion.dxil");
        D3D12_COMPUTE_PIPELINE_STATE_DESC pd{};pd.pRootSignature=d.root.Get();pd.CS={code.data(),code.size()};
        ComPtr<ID3D12PipelineState> pso;Check(d.device->CreateComputePipelineState(&pd,IID_PPV_ARGS(&pso)),"CreateComputePipelineState exact production DXIL");
        std::cout<<"D3D12 WARP "<<d.description<<" debug="<<d.debug<<" bytes="<<code.size()<<std::endl;
        uint64_t checked=0,gates=0;
        for(auto dims:{std::pair<UINT,UINT>{32,24},{33,25},{96,48}}){
            safety::Gate gate;UINT clean=0;
            for(UINT repeat=0;repeat<12;++repeat) for(UINT pat:{Clean,Clean,Clean,Mixed,Majority,Rejected,InvalidFlow,InvalidGuide,Repair,Occluded,Clean}){
                Case c{dims.first,dims.second,pat,true,true};auto a=run(d,pso.Get(),c);checked+=2ull*c.w*c.h;
                safety::Sample s{};s.frame.source.identity=1;s.frame.source.generation=1;s.frame.epoch=1;s.frame.serial=d.serial;s.frame.width=c.w;s.frame.height=c.h;s.flowValid=true;
                std::memcpy(&s.counters,a.counts.data(),sizeof(s.counters));
                const auto fence=reinterpret_cast<uintptr_t>(d.fence.Get());
                if(!gate.Publish(s,{fence,d.serial},{fence,d.fence->GetCompletedValue()},true,a.counts[7]))throw std::runtime_error("Fence-backed publish failed");
                auto result=gate.Evaluate(s.frame);clean=a.inputUsable?clean+1:0;
                if(result.eligible!=(clean>=2) || result.resetHistory!=(clean<=2))throw std::runtime_error("Gate reset/recovery mismatch frame="+std::to_string(d.serial));
                ++gates;
            }
            for(bool measure:{false,true})for(UINT pat:{Mixed,InvalidGuide}){Case c{dims.first,dims.second,pat,measure,false};run(d,pso.Get(),c);checked+=2ull*c.w*c.h;}
            auto errors=d.Errors();if(!errors.empty())throw std::runtime_error(errors.front());
            std::cout<<"checked "<<dims.first<<"x"<<dims.second<<" fence="<<d.serial<<std::endl;
        }
        std::cout<<"PASS dispatches="<<d.serial<<" output vectors="<<checked<<" counter words="<<d.serial*8<<" fence-backed gate decisions="<<gates<<std::endl;
    }catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<std::endl;return 1;}
}
