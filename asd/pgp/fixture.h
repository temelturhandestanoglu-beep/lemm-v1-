#pragma once
#include "../records.h"
#include "../engine/dc_draw.h"
#include <dxgi1_4.h>
#include <d3d12sdklayers.h>
#include <algorithm>
#include <filesystem>
#include <set>

namespace pgp {
using Microsoft::WRL::ComPtr;
using asd_gc::Buffer;
using asd_gc::Graphics;
using asd_gc::require;
using asd_gc::View;
inline ComPtr<ID3D12InfoQueue> info;

inline void diagnostics() {
    if (!info) return;
    for (UINT64 i=0; i<info->GetNumStoredMessages() && i<24; ++i) {
        SIZE_T n=0;
        info->GetMessage(i,nullptr,&n);
        Buffer temp(n);
        auto* msg=reinterpret_cast<D3D12_MESSAGE*>(temp.data());
        if (n && SUCCEEDED(info->GetMessage(i,msg,&n)))
            std::fprintf(stderr,"PGP_VALIDATION %s\n",msg->pDescription);
    }
    info->ClearStoredMessages();
}
inline void check(HRESULT hr,const char* label) {
    if (FAILED(hr)) {
        diagnostics();
        std::fprintf(stderr,"PGP_FAIL %s hr=0x%08lx\n",label,static_cast<unsigned long>(hr));
        throw std::runtime_error(label);
    }
}

// All referenced bytes and semantic strings live until all lists have retired.
// The lab reads only rows produced in this process's private CI directory.
struct Row {
    Buffer bytes;
    Graphics sm5{},sm6{};
    std::array<D3D12_INPUT_ELEMENT_DESC,6> input{};
    std::array<std::string,6> names{};
    void load(unsigned i, Buffer& signature) {
        bytes=load_shader_blob(std::to_string(i));
        asd_gc::decode(bytes,nullptr,
            [](const auto&,View){throw std::runtime_error("unexpected compute");},
            [&](Graphics g,View root) {
                if (signature.empty()) signature.assign(root.begin(),root.end());
                require(std::ranges::equal(signature,root),"root mismatch");
                const UINT n=g.InputLayout.NumElements;
                require(n==(i==3 || i==6 ? 2u:6u),"input layout");
                for (UINT j=0;j<n;j++) {
                    input[j]=g.InputLayout.pInputElementDescs[j];
                    names[j]=input[j].SemanticName;
                    input[j].SemanticName=names[j].c_str();
                }
                g.InputLayout.pInputElementDescs=input.data();
                sm5=g;
            },false);
    }
};

struct Scene {
    ComPtr<IDXGIFactory4> factory;
    ComPtr<IDXGIAdapter> adapter;
    ComPtr<ID3D12Device16> device;
    ComPtr<ID3D12RootSignature> root;
    std::array<Row,7> rows;
    Buffer signature,vs,packed,ps;
    std::array<Graphics,64> states{};
    static unsigned index(unsigned i) { return i<4 ? i : i<7 ? i+1 : 1; }
    static D3D12_SHADER_BYTECODE code(const Buffer& b) { return {b.data(),b.size()}; }
    Scene(const Scene&)=delete;
    Scene(bool validation) {
        auto path=std::filesystem::absolute(L"WARP/d3d10warp.dll");
        require(LoadLibraryW(path.c_str())!=nullptr,"load WARP");
        if (validation) {
            ComPtr<ID3D12Debug> debug;
            check(D3D12GetDebugInterface(IID_PPV_ARGS(&debug)),"debug");
            debug->EnableDebugLayer();
        }
        check(CreateDXGIFactory1(IID_PPV_ARGS(&factory)),"factory");
        check(factory->EnumWarpAdapter(IID_PPV_ARGS(&adapter)),"WARP");
        check(D3D12CreateDevice(adapter.Get(),D3D_FEATURE_LEVEL_12_0,IID_PPV_ARGS(&device)),"device");
        if (validation) check(device.As(&info),"debug queue");
        wchar_t loaded[4096]={};
        require(GetModuleFileNameW(GetModuleHandleW(L"d3d10warp.dll"),loaded,4096)
                && std::filesystem::equivalent(path,loaded),"wrong WARP module");
        D3D12_FEATURE_DATA_PARTIAL_GRAPHICS_PROGRAMS tier{};
        D3D12_FEATURE_DATA_SHADER_MODEL sm{D3D_SHADER_MODEL_6_8};
        check(device->CheckFeatureSupport1(D3D12_FEATURE_SHADER_MODEL,&sm,sizeof(sm),D3D12_SDK_VERSION),"SM query");
        check(device->CheckFeatureSupport1(D3D12_FEATURE_PARTIAL_GRAPHICS_PROGRAMS,&tier,sizeof(tier),D3D12_SDK_VERSION),
              "PGP query");
        if (validation) std::printf("PGP_DEVICE warp=1.0.23 tier=%u sm68=%u hardware=0\n",
                            UINT(tier.PartialGraphicsProgramsTier),sm.HighestShaderModel>=D3D_SHADER_MODEL_6_8);
        require(tier.PartialGraphicsProgramsTier>=D3D12_PARTIAL_GRAPHICS_PROGRAMS_TIER_1_0 &&
                sm.HighestShaderModel>=D3D_SHADER_MODEL_6_8,"insufficient generic or partial support");
        for (unsigned i=0;i<rows.size();++i) rows[i].load(i,signature);
        check(device->CreateRootSignature(0,signature.data(),signature.size(),IID_PPV_ARGS(&root)),
              "root signature");
        vs=load_shader_blob("vs");
        packed=load_shader_blob("packed");
        ps=load_shader_blob("ps");
        for (unsigned i=0;i<rows.size();++i) {
            Row& r=rows[i];
            r.sm5.pRootSignature=root.Get();
            r.sm6=r.sm5;
            r.sm6.VS=code((i==3 || i==6) ? packed : vs);
            r.sm6.PS=code(ps);
            states[i]=r.sm6;
        }
        // Stress-only states, all with distinct nonempty color write masks
        // and active blend factors. First seven states remain the real profile.
        for (unsigned i=7;i<states.size();++i) {
            auto& g=states[i];
            g=states[1];
            auto& rt=g.BlendState.RenderTarget[0];
            rt.RenderTargetWriteMask=UINT8(1+(i-7)%14+((i-7)%14>=7));
            // ZERO would make the coverage oracle see an all-black image
            // over our black clear, even with a perfectly valid draw.
            constexpr D3D12_BLEND factors[]={D3D12_BLEND_ONE,D3D12_BLEND_SRC_COLOR,
                D3D12_BLEND_INV_SRC_COLOR,D3D12_BLEND_INV_SRC_ALPHA,D3D12_BLEND_SRC_ALPHA};
            rt.SrcBlend=factors[(i-7)/14];
        }
    }
};
} // namespace pgp
