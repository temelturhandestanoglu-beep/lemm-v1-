// Controlled WARP graphics round-trip. Accepted bytes must match the independent
// MSVC D3D12 descriptor oracle before the device or any PSO is created.
#define ENGINE_SCENE_FIXTURE
#include "pipeline_warp.cpp"
#include "../records.h"
#include "../extended.h"
#include "graphic_pins.h"
#include <set>

namespace {
using Wire = asd_gc::Buffer;
using Desc = asd_gc::Graphics;
constexpr unsigned N=32, Side=64;
constexpr D3D12_INPUT_ELEMENT_DESC declaration[]={
    {"ATTRIBUTE",0,DXGI_FORMAT_R32G32B32_FLOAT,0,0,D3D12_INPUT_CLASSIFICATION_PER_VERTEX_DATA,0},
    {"ATTRIBUTE",1,DXGI_FORMAT_R32G32_FLOAT,0,12,D3D12_INPUT_CLASSIFICATION_PER_VERTEX_DATA,0},
    {"ATTRIBUTE",2,DXGI_FORMAT_R8G8B8A8_UNORM,1,0,D3D12_INPUT_CLASSIFICATION_PER_INSTANCE_DATA,1},
    {"ATTRIBUTE",3,DXGI_FORMAT_R32G32_FLOAT,1,4,D3D12_INPUT_CLASSIFICATION_PER_INSTANCE_DATA,1}
};

Desc oracle(unsigned i,unsigned depth) {
    const unsigned flags=i%16;
    Desc d{};
    d.VS=i<16?D3D12_SHADER_BYTECODE{vs0,sizeof(vs0)}:D3D12_SHADER_BYTECODE{vs1,sizeof(vs1)};
    d.PS=i<16?D3D12_SHADER_BYTECODE{ps0,sizeof(ps0)}:D3D12_SHADER_BYTECODE{ps1,sizeof(ps1)};
    d.InputLayout={declaration,4};
    d.PrimitiveTopologyType=D3D12_PRIMITIVE_TOPOLOGY_TYPE_TRIANGLE;
    d.NumRenderTargets=1;
    d.RTVFormats[0]=(flags&1)?DXGI_FORMAT_R16G16B16A16_FLOAT:DXGI_FORMAT_R8G8B8A8_UNORM;
    d.SampleMask=UINT_MAX;
    d.SampleDesc={(flags&2)?4u:1u,0};
    for (auto& slot:d.BlendState.RenderTarget) slot=extended_blend(0);
    if (flags&4) d.BlendState.RenderTarget[0]=extended_blend(1);
    auto& r=d.RasterizerState;
    r.CullMode=D3D12_CULL_MODE_NONE;
    r.FillMode=D3D12_FILL_MODE_SOLID;
    r.DepthClipEnable=TRUE;
    r.MultisampleEnable=d.SampleDesc.Count==4;
    auto& ds=d.DepthStencilState;
    ds.StencilReadMask=ds.StencilWriteMask=255;
    ds.FrontFace={D3D12_STENCIL_OP_KEEP,D3D12_STENCIL_OP_KEEP,D3D12_STENCIL_OP_KEEP,
                  D3D12_COMPARISON_FUNC_ALWAYS};
    ds.BackFace=ds.FrontFace;
    ds.DepthFunc=D3D12_COMPARISON_FUNC_ALWAYS;
    if (flags&8) {
        ds.DepthEnable=TRUE;
        ds.DepthWriteMask=D3D12_DEPTH_WRITE_MASK_ALL;
        ds.DepthFunc=D3D12_COMPARISON_FUNC_LESS_EQUAL;
        d.DSVFormat=depth==24?DXGI_FORMAT_D24_UNORM_S8_UINT:DXGI_FORMAT_D32_FLOAT_S8X24_UINT;
    }
    return d;
}

using Records=std::array<Wire,N>;
Records receive(unsigned depth) {
    std::map<Wire,unsigned> allowed;
    for (unsigned i=0;i<N;++i) {
        asd_gc::Encoder e;
        e.encode(oracle(i,depth),rootPin);
        require(allowed.emplace(std::move(e.db.data),i).second,"oracle collision");
    }
    auto number=[](){
        unsigned n{};
        require(std::fread(&n,sizeof(n),1,stdin)==1,"short batch");
        return n;
    };
    require(_setmode(_fileno(stdin),_O_BINARY)!=-1,"stdin mode");
    const auto count=number();
    require(count<=N,"count");
    Records result;
    for(unsigned j=0;j<count;++j) {
        const auto n=number();
        require(n && n<=256*1024,"size");
        Wire record(n);
        require(std::fread(record.data(),1,n,stdin)==n,"short record");
        auto found=allowed.find(record);
        require(found!=allowed.end(),"unknown renderer recipe");
        auto& entry=result[found->second];
        require(entry.empty(),"duplicate recipe");
        entry=std::move(record);
    }
    require(std::fgetc(stdin)==EOF && !std::ferror(stdin),"trailing data");
    return result;
}

struct Prepared {
    ComPtr<ID3D12RootSignature> root;
    State pso;

    void create(Lab& lab,const Desc& d) {
        require(!pso && d.pRootSignature,"duplicate or missing root");
        root=d.pRootSignature;
        check(lab.d->CreateGraphicsPipelineState(&d,IID_PPV_ARGS(&pso)));
    }
};

struct Draw {
    Lab& lab;
    ComPtr<ID3D12DescriptorHeap> dsvHeap;
    Buffer upload,readback;

    Draw(Lab& l):lab(l) {
        D3D12_DESCRIPTOR_HEAP_DESC heap{};
        heap.Type=D3D12_DESCRIPTOR_HEAP_TYPE_DSV;
        heap.NumDescriptors=1;
        check(lab.d->CreateDescriptorHeap(&heap,IID_PPV_ARGS(&dsvHeap)));
        upload=lab.resource(DXGI_FORMAT_UNKNOWN,512,D3D12_HEAP_TYPE_UPLOAD,
                            D3D12_RESOURCE_STATE_GENERIC_READ,D3D12_RESOURCE_FLAG_NONE);
        readback=lab.resource(DXGI_FORMAT_UNKNOWN,Side*Side*8,D3D12_HEAP_TYPE_READBACK,
                              D3D12_RESOURCE_STATE_COPY_DEST,D3D12_RESOURCE_FLAG_NONE);
        // Two overlapping triangles. A farther red triangle follows a nearer
        // green triangle. Depth testing must reject it only for the writable DSVs.
        const float positions[][5]={
            {-1,-1,0.2f,0,1},{0,1,0.2f,0.5f,0},{1,-1,0.2f,1,1},
            {-1,-1,0.8f,0,1},{0,1,0.8f,0.5f,0},{1,-1,0.8f,1,1}};
        const struct Instance { UINT color; float x,y; } instances[]={
            {0x8000ff00,0.031f,0.017f},{0xc00000ff,0.031f,0.017f}};
        static_assert(sizeof(Instance)==12);
        void* mapped=nullptr;
        D3D12_RANGE none{0,0};
        check(upload->Map(0,&none,&mapped));
        std::memcpy(mapped,positions,sizeof(positions));
        std::memcpy(static_cast<unsigned char*>(mapped)+256,instances,sizeof(instances));
        upload->Unmap(0,nullptr);
    }

    Buffer image(DXGI_FORMAT fmt,UINT samples,D3D12_RESOURCE_FLAGS flags,D3D12_RESOURCE_STATES state) {
        D3D12_HEAP_PROPERTIES heap{};
        heap.Type=D3D12_HEAP_TYPE_DEFAULT;
        heap.CreationNodeMask=heap.VisibleNodeMask=1;
        D3D12_RESOURCE_DESC d{};
        d.Dimension=D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        d.Format=fmt;
        d.Width=d.Height=Side;
        d.DepthOrArraySize=d.MipLevels=1;
        d.SampleDesc.Count=samples;
        d.Flags=flags;
        Buffer out;
        check(lab.d->CreateCommittedResource(&heap,D3D12_HEAP_FLAG_NONE,&d,state,nullptr,
                                              IID_PPV_ARGS(&out)));
        return out;
    }

    Wire render(const Prepared& state,const Desc& d) {
        auto* cmd=lab.list.Get();
        auto fmt=d.RTVFormats[0];
        auto samples=d.SampleDesc.Count;
        auto rt=image(fmt,samples,D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET,
                      D3D12_RESOURCE_STATE_RENDER_TARGET);
        Buffer depth,resolved;
        auto rtv=lab.rtv[0],dsv=dsvHeap->GetCPUDescriptorHandleForHeapStart();
        lab.d->CreateRenderTargetView(rt.Get(),nullptr,rtv);
        check(lab.allocator->Reset());
        check(cmd->Reset(lab.allocator.Get(),state.pso.Get()));
        if(d.DepthStencilState.DepthEnable) {
            depth=image(d.DSVFormat,samples,D3D12_RESOURCE_FLAG_ALLOW_DEPTH_STENCIL,
                        D3D12_RESOURCE_STATE_DEPTH_WRITE);
            lab.d->CreateDepthStencilView(depth.Get(),nullptr,dsv);
            cmd->ClearDepthStencilView(dsv,D3D12_CLEAR_FLAG_DEPTH,1.0f,0,0,nullptr);
        }
        const float clear[4]{};
        cmd->ClearRenderTargetView(rtv,clear,0,nullptr);
        cmd->OMSetRenderTargets(1,&rtv,FALSE,depth?&dsv:nullptr);
        cmd->SetGraphicsRootSignature(state.root.Get());
        const D3D12_VIEWPORT viewport{0,0,float(Side),float(Side),0,1};
        const D3D12_RECT scissor{0,0,Side,Side};
        cmd->RSSetViewports(1,&viewport);
        cmd->RSSetScissorRects(1,&scissor);
        const auto base=upload->GetGPUVirtualAddress();
        const D3D12_VERTEX_BUFFER_VIEW views[]={{base,120,20},{base+256,24,12}};
        cmd->IASetVertexBuffers(0,2,views);
        cmd->IASetPrimitiveTopology(D3D_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        cmd->DrawInstanced(3,1,0,0);
        cmd->DrawInstanced(3,1,3,1);
        auto* result=rt.Get();
        if(samples>1) {
            resolved=image(fmt,1,D3D12_RESOURCE_FLAG_NONE,D3D12_RESOURCE_STATE_RESOLVE_DEST);
            lab.barrier(result,D3D12_RESOURCE_STATE_RENDER_TARGET,D3D12_RESOURCE_STATE_RESOLVE_SOURCE);
            cmd->ResolveSubresource(resolved.Get(),0,result,0,fmt);
            result=resolved.Get();
            lab.barrier(result,D3D12_RESOURCE_STATE_RESOLVE_DEST,D3D12_RESOURCE_STATE_COPY_SOURCE);
        } else lab.barrier(result,D3D12_RESOURCE_STATE_RENDER_TARGET,D3D12_RESOURCE_STATE_COPY_SOURCE);
        auto pitch=Side*(fmt==DXGI_FORMAT_R8G8B8A8_UNORM?4u:8u);
        D3D12_TEXTURE_COPY_LOCATION src{},dst{};
        src.pResource=result;
        src.Type=D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        dst.pResource=readback.Get();
        dst.Type=D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        dst.PlacedFootprint.Footprint={fmt,Side,Side,1,pitch};
        cmd->CopyTextureRegion(&dst,0,0,0,&src,nullptr);
        lab.submit();
        check(lab.fence->SetEventOnCompletion(lab.serial,nullptr));
        check(lab.d->GetDeviceRemovedReason());
        require(lab.fence->GetCompletedValue()==lab.serial,"readback incomplete");
        Wire pixels(pitch*Side);
        D3D12_RANGE read{0,pixels.size()},none{};
        void* mapped=nullptr;
        check(readback->Map(0,&read,&mapped));
        std::memcpy(pixels.data(),mapped,pixels.size());
        readback->Unmap(0,&none);
        return pixels;
    }
};
} // namespace

int main(int argc,char** argv) try {
    require(argc==2,"expected pinned profile");
    const unsigned bits=static_cast<unsigned>(std::stoul(argv[1]));
    require(bits==24 || bits==32,"depth profile");
    Records records;
    try {
        records=receive(bits);
    } catch(const std::exception& e) {
        std::printf("GRAPHIC REJECT %s\n",e.what());
        return 2;
    }
    Lab lab;
    Draw draw(lab);
    std::array<Prepared,N> prepared;
    unsigned hits=0;
    for(unsigned i=0;i<N;++i) {
        if(records[i].empty()) continue;
        asd_gc::decode(records[i],lab.d.Get(),
            [](const auto&,auto){throw std::runtime_error("unexpected compute");},
            [&](const Desc& desc,auto){prepared[i].create(lab,desc);},false);
        ++hits;
    }
    ComPtr<ID3D12RootSignature> root;
    check(lab.d->CreateRootSignature(0,rootPin,sizeof(rootPin),IID_PPV_ARGS(&root)));
    std::set<Wire> unique;
    for(unsigned i=0;i<N;++i) {
        auto desc=oracle(i,bits);
        desc.pRootSignature=root.Get();
        Prepared reference;
        reference.create(lab,desc);
        if(!prepared[i].pso) prepared[i].create(lab,desc);
        auto truth=draw.render(reference,desc);
        require(draw.render(prepared[i],desc)==truth,"graphics readback mismatch");
        require(unique.insert(std::move(truth)).second,"indistinguishable variants");
    }
    std::printf("GRAPHIC OK depth=%u hits=%u fallback=%u unique=%zu pairs=%u pixels=%u\n",
                bits,hits,N-hits,unique.size(),N,N*Side*Side);
    return 0;
} catch(const std::exception& e) {
    std::printf("GRAPHIC FAIL %s\n",e.what());
    return 1;
}
