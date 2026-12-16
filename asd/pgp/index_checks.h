#pragma once
#include "index.h"

namespace pgp {
inline void index_checks(Scene& s,const std::array<Buffer,64>& gold) {
    StartupIndex idx;
    idx.prepare(s);
    for (UINT i=64;i-- > 0;) {
        Program p;
        idx.get(s,i,p);
        require(p.draw(s,Scene::index(i))==gold[i],"indexed pixels");
    }
    require(idx.hits==4,"indexed hits");
    auto g=s.states[2];
    auto miss=[&](const char* what) {
        require(!idx.find(s,g),what);
        g=s.states[2];
    };
    auto relocated=s.vs;
    g.VS=Scene::code(relocated);
    auto copy=s.rows[2].input;
    std::string name=copy[0].SemanticName;
    copy[0].SemanticName=name.c_str();
    g.InputLayout.pInputElementDescs=copy.data();
    require(idx.find(s,g)!=nullptr,"relocated exact bytes");
    copy[0].SemanticIndex^=1;
    miss("input alias");
    g.DepthStencilState.DepthFunc=D3D12_COMPARISON_FUNC_GREATER;
    miss("depth alias");
    g.BlendState.RenderTarget[7].RenderTargetWriteMask^=1;
    miss("blend alias");
    g.RasterizerState.DepthBias^=1;
    miss("rasterizer alias");
    g.SampleDesc.Quality^=1;
    miss("sample alias");
    g.GS=g.VS;
    miss("extra stage");
    g.CachedPSO={s.ps.data(),s.ps.size()};
    miss("cached shader");
    g.VS.BytecodeLength-=1;
    miss("short shader");
    // Same addresses after a write must not reuse the earlier state.
    for (auto* bytes : {&s.vs,&s.ps,&s.signature}) {
        bytes->back()^=1;
        miss("mutated bytes");
        bytes->back()^=1;
    }
    require(idx.find(s,g)!=nullptr,"restored bytes");
    std::puts("INDEX_CHECK hits=4 cold=60 equal=262144 different=0 relocated=1 rejected=11");

    // Keep both DXIL programs, layouts, samplers and fixed states intact.
    // Swapping actual root slots requires swapping command-list bindings too.
    ComPtr<ID3D12RootSignatureDeserializer> reader;
    check(D3D12CreateRootSignatureDeserializer(s.signature.data(),s.signature.size(),
          IID_PPV_ARGS(&reader)),"read source root");
    auto desc=*reader->GetRootSignatureDesc();
    require(desc.NumParameters==2 && desc.pParameters[0].ParameterType==D3D12_ROOT_PARAMETER_TYPE_CBV &&
            desc.pParameters[1].ParameterType==D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE,"slot shape");
    D3D12_ROOT_PARAMETER slots[]={desc.pParameters[1],desc.pParameters[0]};
    desc.pParameters=slots;
    ComPtr<ID3DBlob> blob;
    check(D3D12SerializeRootSignature(&desc,D3D_ROOT_SIGNATURE_VERSION_1,&blob,nullptr),"swap parameters");
    require(s.signature.size()!=blob->GetBufferSize() ||
            std::memcmp(blob->GetBufferPointer(),s.signature.data(),s.signature.size()),"unchanged root");
    ComPtr<ID3D12RootSignature> root;
    check(s.device->CreateRootSignature(0,blob->GetBufferPointer(),blob->GetBufferSize(),
          IID_PPV_ARGS(&root)),"alternate root");
    for (UINT i=0;i<7;++i) {
        g=s.states[i];
        g.pRootSignature=root.Get();
        require(!idx.find(s,g),"substituted root");
        Program p;
        p.classic(s,g);
        require(dc_draw::render(s.device.Get(),root.Get(),p.legacy.Get(),Scene::index(i),
                [](ID3D12GraphicsCommandList*){},true)==gold[i],"alternate root image");
    }
    std::puts("ROOT_CHECK roots=2 same_dxil=1 slot_reversal=1 draws=7 equal=28672 different=0 reused=0");
}
} // namespace pgp
