// Execute the shipped HUD shaders with the repository's WARP device and transfer helpers.
#define main guide_test_entry
#include "../../tests/fg_surface_warp157/warp.cpp"
#undef main
#include "../../external/xess/samples/basic_sample_frame_generation/d3dx12.h"
using Pixel = std::array<uint8_t, 4>;
constexpr UINT width = 256;
constexpr auto format = DXGI_FORMAT_R8G8B8A8_UNORM;

unsigned draw(Warp& gpu, bool premult, bool fixed, bool embedded) {
    auto dev = gpu.device.Get();
    const std::string root = "OptiScaler/shaders/render_ui/precompile/";
    const bool sourceIsPremult = fixed ? premult : !premult;
    const std::string stem = root + (sourceIsPremult ? "render_ui" : "render_ui_pm");
    auto vs = Read((stem + "_VShader.cso").c_str());
    auto ps = Read((stem + "_PShader.cso").c_str());
    if (!embedded) {
        const auto source = Read((stem + ".hlsl").c_str());
        auto compile = [&](const char* entry, const char* profile) {
            ComPtr<ID3DBlob> code, errors;
            Check(D3DCompile(source.data(), source.size(), nullptr, nullptr, nullptr, entry, profile, 0, 0, &code, &errors), "compile HUD HLSL");
            return std::string(static_cast<const char*>(code->GetBufferPointer()), code->GetBufferSize());
        };
        vs = compile("VSMain","vs_5_1");
        ps = compile("PSMain","ps_5_1");
    }
    D3D12_DESCRIPTOR_RANGE range{D3D12_DESCRIPTOR_RANGE_TYPE_SRV,2,0,0,0};
    D3D12_ROOT_PARAMETER parameter{}; parameter.ParameterType=D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
    parameter.DescriptorTable={1,&range};
    CD3DX12_STATIC_SAMPLER_DESC sampler(0,D3D12_FILTER_MIN_MAG_MIP_POINT,D3D12_TEXTURE_ADDRESS_MODE_CLAMP,D3D12_TEXTURE_ADDRESS_MODE_CLAMP,D3D12_TEXTURE_ADDRESS_MODE_CLAMP);
    D3D12_ROOT_SIGNATURE_DESC desc{1,&parameter,1,&sampler,D3D12_ROOT_SIGNATURE_FLAG_ALLOW_INPUT_ASSEMBLER_INPUT_LAYOUT};
    ComPtr<ID3DBlob> signature, errors;
    Check(D3D12SerializeRootSignature(&desc,D3D_ROOT_SIGNATURE_VERSION_1,&signature,&errors),"serialize HUD signature");
    ComPtr<ID3D12RootSignature> rs;
    Check(dev->CreateRootSignature(0,signature->GetBufferPointer(),signature->GetBufferSize(),IID_PPV_ARGS(&rs)),"HUD root");
    D3D12_GRAPHICS_PIPELINE_STATE_DESC pipeline{};
    pipeline.pRootSignature=rs.Get();pipeline.VS={vs.data(),vs.size()};pipeline.PS={ps.data(),ps.size()};
    pipeline.BlendState=CD3DX12_BLEND_DESC(D3D12_DEFAULT);pipeline.RasterizerState=CD3DX12_RASTERIZER_DESC(D3D12_DEFAULT);
    pipeline.DepthStencilState=CD3DX12_DEPTH_STENCIL_DESC(D3D12_DEFAULT);pipeline.DepthStencilState.DepthEnable=FALSE;
    pipeline.SampleMask=UINT_MAX;pipeline.PrimitiveTopologyType=D3D12_PRIMITIVE_TOPOLOGY_TYPE_TRIANGLE;
    pipeline.NumRenderTargets=1;pipeline.RTVFormats[0]=format;pipeline.SampleDesc={1,0};
    ComPtr<ID3D12PipelineState> pso;Check(dev->CreateGraphicsPipelineState(&pipeline,IID_PPV_ARGS(&pso)),"HUD pipeline");
    auto ui=gpu.Texture(width,1,format,false),bg=gpu.Texture(width,1,format,false);
    auto rtDesc=ui->GetDesc();rtDesc.Flags=D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET;
    CD3DX12_HEAP_PROPERTIES hp(D3D12_HEAP_TYPE_DEFAULT);
    ComPtr<ID3D12Resource> rt;
    Check(dev->CreateCommittedResource(&hp,D3D12_HEAP_FLAG_NONE,&rtDesc,D3D12_RESOURCE_STATE_RENDER_TARGET,nullptr,IID_PPV_ARGS(&rt)),"HUD render target");
    auto up0=gpu.Staging(ui.Get(),true),up1=gpu.Staging(bg.Get(),true),output=gpu.Staging(rt.Get(),false);
    ComPtr<ID3D12CommandAllocator> allocator;
    Check(dev->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT,IID_PPV_ARGS(&allocator)),"HUD allocator");
    ComPtr<ID3D12GraphicsCommandList> list;
    Check(dev->CreateCommandList(0,D3D12_COMMAND_LIST_TYPE_DIRECT,allocator.Get(),pso.Get(),IID_PPV_ARGS(&list)),"HUD commands");
    std::array<Pixel,width> foreground{}, background{}, expected{};
    for(UINT i=0;i<width;++i) {
        foreground[i][3]=uint8_t(i);background[i][3]=expected[i][3]=255;
        for(int c=0;c<3;++c){
            const auto value=(31*i+59*c+77)%256;
            background[i][c]=uint8_t((7*i+23*c+105)%256);
            foreground[i][c]=uint8_t(premult ? std::lround(value*i/255.) : value);
            const double src=premult ? foreground[i][c] : value*i/255.;
            expected[i][c]=uint8_t(std::clamp(std::lround(src+background[i][c]*(1.-i/255.)),0L,255L));
        }
    }
    gpu.Upload(list.Get(),ui.Get(),up0,foreground.data(),width,1);
    gpu.Upload(list.Get(),bg.Get(),up1,background.data(),width,1);
    for(auto r:{ui.Get(),bg.Get()}) gpu.Barrier(list.Get(),r,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE);
    D3D12_DESCRIPTOR_HEAP_DESC srvDesc{D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV,2,D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE,0};
    D3D12_DESCRIPTOR_HEAP_DESC rtvDesc{D3D12_DESCRIPTOR_HEAP_TYPE_RTV,1,D3D12_DESCRIPTOR_HEAP_FLAG_NONE,0};
    ComPtr<ID3D12DescriptorHeap> srv,rtv;Check(dev->CreateDescriptorHeap(&srvDesc,IID_PPV_ARGS(&srv)),"SRV heap");Check(dev->CreateDescriptorHeap(&rtvDesc,IID_PPV_ARGS(&rtv)),"RTV heap");
    auto cpu=srv->GetCPUDescriptorHandleForHeapStart();
    for(auto r:{ui.Get(),bg.Get()}){dev->CreateShaderResourceView(r,nullptr,cpu);cpu.ptr+=dev->GetDescriptorHandleIncrementSize(srvDesc.Type);}
    auto target=rtv->GetCPUDescriptorHandleForHeapStart();dev->CreateRenderTargetView(rt.Get(),nullptr,target);
    auto rawHeap=srv.Get();list->SetDescriptorHeaps(1,&rawHeap);list->SetGraphicsRootSignature(rs.Get());list->SetGraphicsRootDescriptorTable(0,srv->GetGPUDescriptorHandleForHeapStart());list->OMSetRenderTargets(1,&target,FALSE,nullptr);
    D3D12_VIEWPORT viewport{0,0,float(width),1,0,1};D3D12_RECT scissor{0,0,LONG(width),1};
    list->RSSetViewports(1,&viewport);list->RSSetScissorRects(1,&scissor);list->IASetPrimitiveTopology(D3D_PRIMITIVE_TOPOLOGY_TRIANGLELIST);list->DrawInstanced(3,1,0,0);
    gpu.Barrier(list.Get(),rt.Get(),D3D12_RESOURCE_STATE_RENDER_TARGET,D3D12_RESOURCE_STATE_COPY_SOURCE);
    CD3DX12_TEXTURE_COPY_LOCATION dest(output.resource.Get(),output.foot),source(rt.Get(),0u);
    list->CopyTextureRegion(&dest,0,0,0,&source,nullptr);Check(list->Close(),"close");
    ID3D12CommandList* lists[]={list.Get()};gpu.queue->ExecuteCommandLists(1,lists);
    Check(gpu.queue->Signal(gpu.fence.Get(),++gpu.serial),"signal");Check(gpu.fence->SetEventOnCompletion(gpu.serial,gpu.event),"event");
    if(WaitForSingleObject(gpu.event,30000)!=WAIT_OBJECT_0)throw std::runtime_error("HUD fence timeout");
    Check(dev->GetDeviceRemovedReason(),"device lost");
    uint8_t* data=nullptr;Check(output.resource->Map(0,nullptr,reinterpret_cast<void**>(&data)),"map HUD readback");
    unsigned failed=0;
    for(UINT i=0;i<width;++i)for(unsigned c=0;c<4;++c)if(std::abs(int(data[output.foot.Offset+4*i+c])-int(expected[i][c]))>1)++failed;
    D3D12_RANGE readOnly{};output.resource->Unmap(0,&readOnly);
    return failed;
}
int main(){
    try {
        Warp gpu;gpu.Init();unsigned baseline=0,candidate=0;
        for(bool pm:{false,true})for(bool embedded:{false,true})for(bool fixed:{false,true}){
            const unsigned failed=draw(gpu,pm,fixed,embedded);
            std::cout<<"premult="<<pm<<" embedded="<<embedded<<" fixed="<<fixed<<" channel_checks=1024 failed="<<failed<<"\n";
            (fixed?candidate:baseline)+=failed;
        }
        std::cout<<"device="<<gpu.description<<" baseline_failures="<<baseline<<" candidate_failures="<<candidate<<"\n";
        return baseline && !candidate ? 0 : 1;
    } catch(const std::exception& error){std::cerr<<error.what()<<"\n";return 2;}
}
