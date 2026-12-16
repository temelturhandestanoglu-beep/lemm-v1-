// Owned WARP process only. Check the three API calls before, during and
// after instrumentation. The event threshold is not a pass condition.
#define NOMINMAX
#define SPAN_WARP_TEST
#include <windows.h>
#include <detours/detours.h>
#include <dxgi1_4.h>
#include <d3dcompiler.h>
#include <wrl/client.h>
#include <misc/span_device.h>
#include <cstdio>
#include <cstring>
#include <stdexcept>
#include <thread>

using Microsoft::WRL::ComPtr;
namespace S=LemmyHitch::Spans;
static void ok(HRESULT hr) {
    if(FAILED(hr)) {
        std::printf("SPAN_WARP HRESULT=%08x\n",unsigned(hr));
        throw std::runtime_error("DX12");
    }
}
static ComPtr<ID3DBlob> shader(const char* src,const char* profile) {
    ComPtr<ID3DBlob> code;
    ok(D3DCompile(src,std::strlen(src),nullptr,nullptr,nullptr,"main",profile,0,0,&code,nullptr));
    return code;
}
static D3D12_SHADER_BYTECODE code(ID3DBlob* b) {return {b->GetBufferPointer(),b->GetBufferSize()};}
template<class T> struct alignas(void*) Part {D3D12_PIPELINE_STATE_SUBOBJECT_TYPE kind;T value;};

int main() try {
    ComPtr<IDXGIFactory4> f;
    ComPtr<IDXGIAdapter> a;
    ComPtr<ID3D12Device2> d;
    ok(CreateDXGIFactory1(IID_PPV_ARGS(&f)));
    ok(f->EnumWarpAdapter(IID_PPV_ARGS(&a)));
    ok(D3D12CreateDevice(a.Get(),D3D_FEATURE_LEVEL_11_0,IID_PPV_ARGS(&d)));
    D3D12_ROOT_SIGNATURE_DESC desc{};
    ComPtr<ID3DBlob> bytes;
    ok(D3D12SerializeRootSignature(&desc,D3D_ROOT_SIGNATURE_VERSION_1,&bytes,nullptr));
    ComPtr<ID3D12RootSignature> root;
    ok(d->CreateRootSignature(0,bytes->GetBufferPointer(),bytes->GetBufferSize(),IID_PPV_ARGS(&root)));
    auto cs=shader("[numthreads(1,1,1)] void main(){}","cs_5_0");
    auto vs=shader("float4 main(uint i:SV_VertexID):SV_Position{return float4(i,0,0,1);}","vs_5_0");
    auto ps=shader("float4 main():SV_Target{return float4(1,0,0,1);}","ps_5_0");
    D3D12_COMPUTE_PIPELINE_STATE_DESC c{};
    c.pRootSignature=root.Get();
    c.CS=code(cs.Get());
    D3D12_GRAPHICS_PIPELINE_STATE_DESC g{};
    g.pRootSignature=root.Get();
    g.VS=code(vs.Get());
    g.PS=code(ps.Get());
    g.SampleDesc.Count=1;
    g.SampleMask=0xffffffff;
    g.NumRenderTargets=1;
    g.RTVFormats[0]=DXGI_FORMAT_R8G8B8A8_UNORM;
    g.BlendState.RenderTarget[0].RenderTargetWriteMask=D3D12_COLOR_WRITE_ENABLE_ALL;
    g.RasterizerState.FillMode=D3D12_FILL_MODE_SOLID;
    g.RasterizerState.CullMode=D3D12_CULL_MODE_NONE;
    g.RasterizerState.DepthClipEnable=TRUE;
    g.PrimitiveTopologyType=D3D12_PRIMITIVE_TOPOLOGY_TYPE_TRIANGLE;
    struct Pipeline {
        Part<ID3D12RootSignature*> root;
        Part<D3D12_SHADER_BYTECODE> shader;
    } state{{D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_ROOT_SIGNATURE,root.Get()},
            {D3D12_PIPELINE_STATE_SUBOBJECT_TYPE_CS,c.CS}};
    D3D12_PIPELINE_STATE_STREAM_DESC stream{sizeof(state),&state};
    auto run=[&]{
        ComPtr<ID3D12PipelineState> first,second,third;
        ok(d->CreateGraphicsPipelineState(&g,IID_PPV_ARGS(&first)));
        HRESULT result=E_FAIL;
        std::thread worker([&]{result=d->CreateComputePipelineState(&c,IID_PPV_ARGS(&second));});
        worker.join();
        ok(result);
        ok(d->CreatePipelineState(&stream,IID_PPV_ARGS(&third)));
        if(!first || !second || !third) throw std::runtime_error("missing PSO");
    };
    run();
    for(unsigned trial=1;trial<=2;++trial) {
        if(!S::connect(d.Get())) throw std::runtime_error("connect");
        run();
        if(!S::connect(nullptr)) throw std::runtime_error("disconnect");
        const auto g0=S::GraphicsCall::calls.load(),c0=S::ComputeCall::calls.load(),s0=S::StreamCall::calls.load();
        if(g0<trial || c0<trial || s0<trial) throw std::runtime_error("missing call");
        run();
        if(S::GraphicsCall::calls!=g0 || S::ComputeCall::calls!=c0 || S::StreamCall::calls!=s0)
            throw std::runtime_error("callback after disconnect");
        std::printf("SPAN_WARP round=%u gfx=%u compute=%u stream=%u detached=1\n",trial,g0,c0,s0);
    }
    ok(d->GetDeviceRemovedReason());
    std::puts("SPAN_WARP PASS sessions=2 hardware=0 game=0");
    return 0;
} catch(const std::exception& e) {
    std::fprintf(stderr,"SPAN_WARP FAIL %s\n",e.what());
    return 1;
}
