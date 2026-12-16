#pragma once
#include "program.h"

// Closed, immutable subset of the seven DXIL states. No descriptor addresses,
// packed-struct padding, hashes, or asset names can authorize a hit. The PSOs,
// device, root, bytecode and names all have index-owned lifetimes.
namespace pgp {
struct StartupIndex {
    struct Entry {
        Graphics fixed{};
        std::array<D3D12_INPUT_ELEMENT_DESC,6> elements{};
        std::array<std::string,6> names{};
        Program program;
    };
    std::array<Entry,4> entries;
    ComPtr<ID3D12Device16> device;
    ComPtr<ID3D12RootSignature> root;
    Buffer signature,vs,packed,ps;
    unsigned hits=0;

    static bool supported(const Graphics& g) {
        return g.NumRenderTargets==1 && g.VS.pShaderBytecode && g.PS.pShaderBytecode &&
            !g.DS.BytecodeLength && !g.HS.BytecodeLength && !g.GS.BytecodeLength &&
            !g.CachedPSO.CachedBlobSizeInBytes && !g.StreamOutput.NumEntries &&
            !g.StreamOutput.NumStrides && !g.StreamOutput.RasterizedStream &&
            g.InputLayout.pInputElementDescs && (g.InputLayout.NumElements==6 || g.InputLayout.NumElements==2);
    }
    static bool same(const D3D12_SHADER_BYTECODE& a,const D3D12_SHADER_BYTECODE& b) {
        return a.BytecodeLength==b.BytecodeLength &&
            !std::memcmp(a.pShaderBytecode,b.pShaderBytecode,a.BytecodeLength);
    }
    static bool equal(const Graphics& a,const Graphics& b) {
        if (a.RasterizerState.FillMode!=b.RasterizerState.FillMode ||
            a.BlendState.RenderTarget[0].SrcBlend!=b.BlendState.RenderTarget[0].SrcBlend ||
            a.BlendState.RenderTarget[0].RenderTargetWriteMask!=b.BlendState.RenderTarget[0].RenderTargetWriteMask ||
            a.InputLayout.NumElements!=b.InputLayout.NumElements ||
            a.PrimitiveTopologyType!=b.PrimitiveTopologyType || a.IBStripCutValue!=b.IBStripCutValue ||
            a.RTVFormats[0]!=b.RTVFormats[0] || a.DSVFormat!=b.DSVFormat ||
            a.SampleDesc.Count!=b.SampleDesc.Count || a.SampleDesc.Quality!=b.SampleDesc.Quality ||
            a.NodeMask!=b.NodeMask || a.Flags!=b.Flags || a.SampleMask!=b.SampleMask) return false;
        // Win64 layouts from records.h. Compare the complete field ranges,
        // skipping the three bytes after each blend mask and two after stencil.
        using RT=D3D12_RENDER_TARGET_BLEND_DESC;
        using DS=D3D12_DEPTH_STENCIL_DESC;
        static_assert(offsetof(RT,RenderTargetWriteMask)==36 && offsetof(DS,FrontFace)==20 &&
                      offsetof(DS,StencilWriteMask)==17 && sizeof(D3D12_DEPTH_STENCILOP_DESC)==16);
        if (std::memcmp(&a.RasterizerState,&b.RasterizerState,44) ||
            std::memcmp(&a.DepthStencilState,&b.DepthStencilState,18) ||
            std::memcmp(&a.DepthStencilState.FrontFace,&b.DepthStencilState.FrontFace,16) ||
            std::memcmp(&a.DepthStencilState.BackFace,&b.DepthStencilState.BackFace,16) ||
            a.BlendState.AlphaToCoverageEnable!=b.BlendState.AlphaToCoverageEnable ||
            a.BlendState.IndependentBlendEnable!=b.BlendState.IndependentBlendEnable) return false;
        for (UINT i=0;i<8;++i)
            if (std::memcmp(&a.BlendState.RenderTarget[i],&b.BlendState.RenderTarget[i],37)) return false;
        for (UINT i=0;i<a.InputLayout.NumElements;++i) {
            const auto& x=a.InputLayout.pInputElementDescs[i];
            const auto& y=b.InputLayout.pInputElementDescs[i];
            if (!x.SemanticName || std::strcmp(x.SemanticName,y.SemanticName) ||
                x.SemanticIndex!=y.SemanticIndex || x.Format!=y.Format || x.InputSlot!=y.InputSlot ||
                x.AlignedByteOffset!=y.AlignedByteOffset || x.InputSlotClass!=y.InputSlotClass ||
                x.InstanceDataStepRate!=y.InstanceDataStepRate) return false;
        }
        return same(a.VS,b.VS) && same(a.PS,b.PS);
    }
    StartupIndex()=default;
    StartupIndex(const StartupIndex&)=delete;
    StartupIndex& operator=(const StartupIndex&)=delete;
    void prepare(Scene& s) {
        require(!device.Get(),"index lifetime");
        device=s.device;
        root=s.root;
        signature=s.signature;
        vs=s.vs;
        packed=s.packed;
        ps=s.ps;
        for (UINT i=0;i<entries.size();++i) {
            auto& entry=entries[i];
            auto& g=entry.fixed;
            g=s.states[i];
            require(supported(g) && g.pRootSignature==root.Get(),"bad startup scope");
            for (UINT j=0;j<g.InputLayout.NumElements;++j) {
                auto& e=entry.elements[j];
                e=g.InputLayout.pInputElementDescs[j];
                require(e.SemanticName!=nullptr,"bad startup name");
                entry.names[j]=e.SemanticName;
                e.SemanticName=entry.names[j].c_str();
            }
            g.InputLayout.pInputElementDescs=entry.elements.data();
            g.VS=Scene::code(i==3?packed:vs);
            g.PS=Scene::code(ps);
            require(equal(s.states[i],g),"startup shader drift");
            for (UINT j=0;j<i;++j) require(!equal(g,entries[j].fixed),"duplicate startup state");
            entry.program.classic(s,g);
        }
    }
    const Program* find(const Scene& s,const Graphics& g) const {
        if (device.Get()!=s.device.Get() || root.Get()!=s.root.Get() || g.pRootSignature!=root.Get() ||
            s.signature!=signature || !supported(g)) return nullptr;
        for (const auto& entry : entries)
            if (equal(g,entry.fixed)) return &entry.program;
        return nullptr;
    }
    void get(Scene& s,UINT i,Program& out) {
        if (const auto* p=find(s,s.states[i])) {
            ++hits;
            out.legacy=p->legacy;
        } else out.classic(s,s.states[i]);
    }
};
} // namespace pgp
