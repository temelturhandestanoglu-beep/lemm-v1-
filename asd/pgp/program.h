#pragma once
#include "fixture.h"
#include "offline.h"

namespace pgp {
using Sub=D3D12_STATE_SUBOBJECT;
using Object=ComPtr<ID3D12StateObject>;
static constexpr LPCWSTR Pre[]={L"BeforeTriangle",L"BeforePacked"};
static constexpr LPCWSTR Pixel[]={L"ShadeTriangle"};
static constexpr LPCWSTR Vertex[]={L"FloatVS",L"PackedVS"};
static constexpr LPCWSTR Fragment=L"VoxelPS";

// Arrays must not move: partial and generic descriptors reference the exact
// subobjects in the state object under construction, not copies of them.
struct Builder {
    std::array<Sub,28> items{};
    UINT size=0;
    const Sub* add(D3D12_STATE_SUBOBJECT_TYPE type,const void* payload) {
        require(payload && size<items.size(),"subobject capacity");
        items[size]={type,payload};
        return &items[size++];
    }
    Object create(Scene& s,D3D12_STATE_OBJECT_TYPE type,Capture* offline) {
        D3D12_STATE_OBJECT_DESC desc{type,size,items.data()};
        if (offline) {
            // Preserve subobject addresses: partial definitions retain pointers
            // into this exact array. The builder is consumed by this call.
            for (UINT i=0;i<size;++i) {
                if (items[i].Type==D3D12_STATE_SUBOBJECT_TYPE_GLOBAL_ROOT_SIGNATURE)
                    items[i]={D3D12_STATE_SUBOBJECT_TYPE_GLOBAL_SERIALIZED_ROOT_SIGNATURE,&offline->serialized};
                if (items[i].Type==D3D12_STATE_SUBOBJECT_TYPE_EXISTING_COLLECTION)
                    items[i]={D3D12_STATE_SUBOBJECT_TYPE_EXISTING_COLLECTION_BY_KEY,&offline->existing};
            }
            offline->save(desc);
            return {};
        }
        Object result;
        check(s.device->CreateStateObject(&desc,IID_PPV_ARGS(&result)),
              type==D3D12_STATE_OBJECT_TYPE_COLLECTION?"collection":"link");
        return result;
    }
};

struct Library {
    D3D12_EXPORT_DESC name{};
    D3D12_DXIL_LIBRARY_DESC lib{};
    void add(Builder& b,LPCWSTR role,D3D12_SHADER_BYTECODE code) {
        name={role,L"*",D3D12_EXPORT_FLAG_NONE};
        lib={code,1,&name};
        b.add(D3D12_STATE_SUBOBJECT_TYPE_DXIL_LIBRARY,&lib);
    }
};

struct Part {
    LPCWSTR shader{};
    std::array<const Sub*,5> refs{};
    D3D12_PARTIAL_GRAPHICS_PROGRAM_DESC desc{};
    void add(Builder& b,LPCWSTR name,LPCWSTR symbol,D3D12_PARTIAL_GRAPHICS_PROGRAM_TYPE type,
             std::initializer_list<const Sub*> fields) {
        require(fields.size()<=refs.size(),"partial capacity");
        shader=symbol;
        std::copy(fields.begin(),fields.end(),refs.begin());
        desc={name,1,&shader,UINT(fields.size()),refs.data(),type};
        b.add(D3D12_STATE_SUBOBJECT_TYPE_PARTIAL_GRAPHICS_PROGRAM,&desc);
    }
};

// Only the two triangle layouts in the sealed profile are eligible. Line
// rendering differed in controlled WARP comparisons, even with explicit
// linkage. Reject it before creating or binding any partial program.
inline Object prepare(Scene& s,Capture* offline=nullptr) {
    Builder b;
    D3D12_GLOBAL_ROOT_SIGNATURE root{s.root.Get()};
    b.add(D3D12_STATE_SUBOBJECT_TYPE_GLOBAL_ROOT_SIGNATURE,&root);
    Library lib[3];
    lib[0].add(b,Vertex[0],s.states[1].VS);
    lib[1].add(b,Vertex[1],s.states[3].VS);
    lib[2].add(b,Fragment,s.states[1].PS);
    auto* topology=b.add(D3D12_STATE_SUBOBJECT_TYPE_PRIMITIVE_TOPOLOGY,&s.states[1].PrimitiveTopologyType);
    const Sub* input[]={
        b.add(D3D12_STATE_SUBOBJECT_TYPE_INPUT_LAYOUT,&s.states[1].InputLayout),
        b.add(D3D12_STATE_SUBOBJECT_TYPE_INPUT_LAYOUT,&s.states[3].InputLayout)};
    D3D12_RT_FORMAT_ARRAY rt{{s.states[1].RTVFormats[0]},1};
    auto* color=b.add(D3D12_STATE_SUBOBJECT_TYPE_RENDER_TARGET_FORMATS,&rt);
    auto* depth=b.add(D3D12_STATE_SUBOBJECT_TYPE_DEPTH_STENCIL_FORMAT,&s.states[1].DSVFormat);
    D3D12_PIXEL_SHADER_PARTIAL_PROGRAM_FIELDS_DESC fields{};
    fields.LateLinkBlendSubobject=TRUE;
    fields.LateLinkRasterizerSubobject=TRUE;
    fields.LateLinkDepthStencilSubobject=TRUE;
    auto* controls=b.add(D3D12_STATE_SUBOBJECT_TYPE_PIXEL_SHADER_PARTIAL_PROGRAM_FIELDS,&fields);
    Part pre[2],pixel;
    for (int i=0;i<2;i++)
        pre[i].add(b,Pre[i],Vertex[i],D3D12_PARTIAL_GRAPHICS_PROGRAM_TYPE_PRERASTERIZATION_SHADER,
                   {topology,input[i]});
    pixel.add(b,Pixel[0],Fragment,D3D12_PARTIAL_GRAPHICS_PROGRAM_TYPE_PIXEL_SHADER,
              {topology,color,depth,controls});
    return b.create(s,D3D12_STATE_OBJECT_TYPE_COLLECTION,offline);
}

struct Program {
    Object object;
    ComPtr<ID3D12PipelineState> legacy;
    D3D12_SET_PROGRAM_DESC binding{};

    void classic(Scene& s,const Graphics& g) {
        check(s.device->CreateGraphicsPipelineState(&g,IID_PPV_ARGS(&legacy)),"classic PSO");
    }
    void link(Scene& s,UINT i,ID3D12StateObject* collection,Capture* offline=nullptr) {
        const auto& g=s.states[i];
        if (collection || (offline && offline->hasCollection)) {
            require(g.PrimitiveTopologyType==D3D12_PRIMITIVE_TOPOLOGY_TYPE_TRIANGLE,
                    "partial non-triangle");
        }
        const bool packed=g.InputLayout.NumElements==2;
        Builder b;
        LPCWSTR names[2]={};
        const Sub* refs[8]={};
        UINT n=0;
        D3D12_EXISTING_COLLECTION_DESC existing{collection,0,nullptr};
        D3D12_GLOBAL_ROOT_SIGNATURE root{s.root.Get()};
        D3D12_RT_FORMAT_ARRAY rt{{g.RTVFormats[0]},1};
        Library libs[2];
        if (collection || (offline && offline->hasCollection)) {
            b.add(D3D12_STATE_SUBOBJECT_TYPE_EXISTING_COLLECTION,&existing);
            names[0]=Pre[packed];
            names[1]=Pixel[0];
        } else {
            b.add(D3D12_STATE_SUBOBJECT_TYPE_GLOBAL_ROOT_SIGNATURE,&root);
            libs[0].add(b,Vertex[packed],g.VS);
            libs[1].add(b,Fragment,g.PS);
            names[0]=Vertex[packed];
            names[1]=Fragment;
            refs[n++]=b.add(D3D12_STATE_SUBOBJECT_TYPE_PRIMITIVE_TOPOLOGY,&g.PrimitiveTopologyType);
            refs[n++]=b.add(D3D12_STATE_SUBOBJECT_TYPE_INPUT_LAYOUT,&g.InputLayout);
            refs[n++]=b.add(D3D12_STATE_SUBOBJECT_TYPE_RENDER_TARGET_FORMATS,&rt);
            refs[n++]=b.add(D3D12_STATE_SUBOBJECT_TYPE_DEPTH_STENCIL_FORMAT,&g.DSVFormat);
        }
        const auto& r=g.RasterizerState;
        D3D12_RASTERIZER_DESC2 raster{r.FillMode,r.CullMode,r.FrontCounterClockwise,
            FLOAT(r.DepthBias),r.DepthBiasClamp,r.SlopeScaledDepthBias,r.DepthClipEnable,
            D3D12_LINE_RASTERIZATION_MODE_ALIASED,r.ForcedSampleCount,r.ConservativeRaster};
        refs[n++]=b.add(D3D12_STATE_SUBOBJECT_TYPE_RASTERIZER,&raster);
        refs[n++]=b.add(D3D12_STATE_SUBOBJECT_TYPE_BLEND,&g.BlendState);
        refs[n++]=b.add(D3D12_STATE_SUBOBJECT_TYPE_DEPTH_STENCIL,&g.DepthStencilState);
        D3D12_GENERIC_PROGRAM_DESC program{L"Voxel",2,names,n,refs};
        b.add(D3D12_STATE_SUBOBJECT_TYPE_GENERIC_PROGRAM,&program);
        object=b.create(s,D3D12_STATE_OBJECT_TYPE_EXECUTABLE,offline);
        if (offline) return;
        ComPtr<ID3D12StateObjectProperties1> props;
        check(object.As(&props),"properties");
        binding.Type=D3D12_PROGRAM_TYPE_GENERIC_PIPELINE;
        auto& id=binding.GenericPipeline.ProgramIdentifier;
        id=props->GetProgramIdentifier(program.ProgramName);
        require(std::ranges::any_of(id.OpaqueData,[](UINT64 v){return v!=0;}),"missing program");
    }
    bool adaptive(Scene& s,UINT i,ID3D12StateObject* shared) {
        if (s.states[i].PrimitiveTopologyType!=D3D12_PRIMITIVE_TOPOLOGY_TYPE_TRIANGLE) {
            classic(s,s.states[i]);
            return false;
        }
        require(shared!=nullptr,"no collection");
        link(s,i,shared);
        return true;
    }
    Buffer draw(Scene& s,unsigned index) const {
        if (legacy) return dc_draw::draw(s.device.Get(),s.root.Get(),legacy.Get(),index);
        require(object.Get()!=nullptr,"missing object");
        return dc_draw::render(s.device.Get(),s.root.Get(),nullptr,index,
            [this](ID3D12GraphicsCommandList* list) {
                ComPtr<ID3D12GraphicsCommandList10> modern;
                check(list->QueryInterface(IID_PPV_ARGS(&modern)),"command list 10");
                modern->SetProgram(&binding);
            });
    }
};
} // namespace pgp
