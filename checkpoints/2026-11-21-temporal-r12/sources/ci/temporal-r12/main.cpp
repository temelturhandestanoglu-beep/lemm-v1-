// R12 GPU temporal two-SRV source-pair scene, dynamic occlusion + HUD; WARP fixture only.
// Lemmylevni R9: native WARP renders into the exact DXGI backbuffer it Presents.
// Isolated test; deliberately does NOT use NeuralHub, actual game, or physical AMD GPU.
#include <d3dcompiler.h>
#define main R7_ReferenceMain
#include "../lifecycle-churn/lifecycle.cpp"
#undef main

static unsigned verifiedPixels=0;
static std::uint64_t verifiedPixelCount=0;
// R10: dynamic, game-like synthetic scene: moving sprite, foreground occluder,
// stationary HUD and changing background. Not an FG model or physical display.
static std::array<BYTE,4> ScenePixel(UINT x,UINT y,UINT w,UINT h,
                                      unsigned tick,unsigned gen,char id) {
    BYTE r=BYTE((x*3u+y*7u+tick*17u+gen*23u+(id=='B'?29u:0u))&255u);
    BYTE g=BYTE(((x^y)*5u+tick*13u+gen*11u)&255u);
    BYTE b=BYTE((x+y*2u+tick*31u+(id=='B'?47u:0u))&255u);
    const UINT sx=8u+((tick*7u+gen*13u+(id=='B'?19u:0u))%(w-44u));
    const UINT sy=8u+((tick*5u+gen*11u)%(h-44u));
    if(x>=sx && x<sx+24u && y>=sy && y<sy+20u){r=240;g=60;b=20;}
    // Deliberately foreground to exercise occlusion, not temporal interpolation.
    if(x>=w/2u-8u && x<w/2u+8u && y>=h/3u && y<2u*h/3u){r=30;g=80;b=190;}
    // HUD is screen-fixed while the scene moves underneath.
    if((x==w/2u && y+8u>=h/2u && y<=h/2u+8u) ||
       (y==h/2u && x+8u>=w/2u && x<=w/2u+8u)){r=255;g=255;b=255;}
    return {r,g,b,255};
}
static std::uint64_t sceneFrames=0,sceneVerifiedPixels=0;

static const char* const R11_HLSL = R"HLSL(
cbuffer FrameConstants : register(b0) { uint W; uint H; uint mutate; };
Texture2D<float4> PreviousFrame : register(t0);
Texture2D<float4> NextFrame : register(t1);
RWTexture2D<float4> SceneOutput : register(u0);
[numthreads(8,8,1)]
void main(uint3 tid:SV_DispatchThreadID) {
 uint x=tid.x,y=tid.y;if(x>=W||y>=H)return;
 float4 a=PreviousFrame.Load(int3(x,y,0));
 float4 b=NextFrame.Load(int3(x,y,0));
 float4 temporal=(a+b)*0.5f;
 if(mutate!=0u&&x==W/4u&&y==H/4u)temporal=float4(1.0f,0.0f,0.0f,1.0f);
 SceneOutput[uint2(x,y)]=temporal;
}
)HLSL";
struct ComputePipeline {
 ComPtr<ID3D12RootSignature> root;
 ComPtr<ID3D12PipelineState> pso;
 explicit ComputePipeline(ID3D12Device* device) {
  D3D12_FEATURE_DATA_FORMAT_SUPPORT fs{};fs.Format=DXGI_FORMAT_R8G8B8A8_UNORM;
  Hr(device->CheckFeatureSupport(D3D12_FEATURE_FORMAT_SUPPORT,&fs,sizeof(fs)),"R11 UAV format query");
  Check((fs.Support2&D3D12_FORMAT_SUPPORT2_UAV_TYPED_STORE)!=0,"R11 RGBA8 typed UAV store unavailable");
  ComPtr<ID3DBlob> shader,errors,signature;
  HRESULT compiled=D3DCompile(R11_HLSL,std::strlen(R11_HLSL),"R12-temporal-two-SRV",
      nullptr,nullptr,"main","cs_5_1",D3DCOMPILE_ENABLE_STRICTNESS|D3DCOMPILE_OPTIMIZATION_LEVEL3,
      0,&shader,&errors);
  if(FAILED(compiled) && errors)std::fprintf(stderr,"R11_HLSL %.*s\n",
      static_cast<int>(errors->GetBufferSize()),static_cast<const char*>(errors->GetBufferPointer()));
  Hr(compiled,"R11 HLSL compile");
  D3D12_DESCRIPTOR_RANGE ranges[2]{};
  ranges[0].RangeType=D3D12_DESCRIPTOR_RANGE_TYPE_SRV;
  ranges[0].NumDescriptors=2;ranges[0].BaseShaderRegister=0;
  ranges[0].OffsetInDescriptorsFromTableStart=D3D12_DESCRIPTOR_RANGE_OFFSET_APPEND;
  ranges[1].RangeType=D3D12_DESCRIPTOR_RANGE_TYPE_UAV;
  ranges[1].NumDescriptors=1;ranges[1].BaseShaderRegister=0;
  ranges[1].OffsetInDescriptorsFromTableStart=D3D12_DESCRIPTOR_RANGE_OFFSET_APPEND;
  D3D12_ROOT_PARAMETER parameters[2]{};
  parameters[0].ParameterType=D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
  parameters[0].Constants.ShaderRegister=0;parameters[0].Constants.Num32BitValues=3;
  parameters[0].ShaderVisibility=D3D12_SHADER_VISIBILITY_ALL;
  parameters[1].ParameterType=D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
  parameters[1].DescriptorTable.NumDescriptorRanges=2;
  parameters[1].DescriptorTable.pDescriptorRanges=ranges;
  parameters[1].ShaderVisibility=D3D12_SHADER_VISIBILITY_ALL;
  D3D12_ROOT_SIGNATURE_DESC rd{};rd.NumParameters=2;rd.pParameters=parameters;
  rd.Flags=D3D12_ROOT_SIGNATURE_FLAG_NONE;
  Hr(D3D12SerializeRootSignature(&rd,D3D_ROOT_SIGNATURE_VERSION_1,&signature,&errors),
     "R11 root signature serialize");
  Hr(device->CreateRootSignature(0,signature->GetBufferPointer(),
     signature->GetBufferSize(),IID_PPV_ARGS(&root)),"R11 create root signature");
  D3D12_COMPUTE_PIPELINE_STATE_DESC desc{};desc.pRootSignature=root.Get();
  desc.CS={shader->GetBufferPointer(),shader->GetBufferSize()};
  Hr(device->CreateComputePipelineState(&desc,IID_PPV_ARGS(&pso)),"R11 create compute PSO");
 }
};
static std::uint64_t r11Dispatches=0,r11GpuTexels=0;
static void RenderBackbuffer(Chain& chain,unsigned cycle,ComputePipeline& gpu,
                             bool stale=false,bool ghost=false) {
 chain.cycle=cycle;
 ComPtr<ID3D12Resource> backbuffer;
 Hr(chain.swap->GetBuffer(chain.swap->GetCurrentBackBufferIndex(),IID_PPV_ARGS(&backbuffer)),
    "R11 native swapchain backbuffer");
 const auto bdesc=backbuffer->GetDesc();
 Check(bdesc.Width==chain.w && bdesc.Height==chain.h &&
       bdesc.Format==DXGI_FORMAT_R8G8B8A8_UNORM,"R11 backbuffer format");
 D3D12_PLACED_SUBRESOURCE_FOOTPRINT fp{};
 UINT rows=0;UINT64 rowBytes=0,bytes=0;
 chain.d.device->GetCopyableFootprints(&bdesc,0,1,0,&fp,&rows,&rowBytes,&bytes);
 Check(rows==chain.h && rowBytes==chain.w*4ull && bytes>=rowBytes*rows &&
       bytes<50000000 && fp.Footprint.RowPitch>=rowBytes &&
       fp.Footprint.RowPitch%256u==0u,"R11 readback footprint");
 D3D12_RESOURCE_DESC texDesc{};texDesc.Dimension=D3D12_RESOURCE_DIMENSION_TEXTURE2D;
 texDesc.Width=chain.w;texDesc.Height=chain.h;texDesc.DepthOrArraySize=1;
 texDesc.MipLevels=1;texDesc.Format=DXGI_FORMAT_R8G8B8A8_UNORM;
 texDesc.SampleDesc.Count=1;texDesc.Layout=D3D12_TEXTURE_LAYOUT_UNKNOWN;
 texDesc.Flags=D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
 D3D12_HEAP_PROPERTIES heapProps{};heapProps.Type=D3D12_HEAP_TYPE_DEFAULT;
 ComPtr<ID3D12Resource> computed;
 Hr(chain.d.device->CreateCommittedResource(&heapProps,D3D12_HEAP_FLAG_NONE,&texDesc,
    D3D12_RESOURCE_STATE_UNORDERED_ACCESS,nullptr,IID_PPV_ARGS(&computed)),
    "R12 output texture");
 // Distinct uploaded previous/next frames become independent GPU SRV resources.
 D3D12_RESOURCE_DESC inputDesc=texDesc;inputDesc.Flags=D3D12_RESOURCE_FLAG_NONE;
 D3D12_RESOURCE_DESC uploadDesc{};uploadDesc.Dimension=D3D12_RESOURCE_DIMENSION_BUFFER;
 uploadDesc.Width=bytes;uploadDesc.Height=1;uploadDesc.DepthOrArraySize=1;
 uploadDesc.MipLevels=1;uploadDesc.Format=DXGI_FORMAT_UNKNOWN;
 uploadDesc.SampleDesc.Count=1;uploadDesc.Layout=D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
 ComPtr<ID3D12Resource> inputs[2],uploads[2];
 for(unsigned i=0;i<2;++i){
  Hr(chain.d.device->CreateCommittedResource(&heapProps,D3D12_HEAP_FLAG_NONE,&inputDesc,
       D3D12_RESOURCE_STATE_COPY_DEST,nullptr,IID_PPV_ARGS(&inputs[i])),"R12 input tex");
  D3D12_HEAP_PROPERTIES up{};up.Type=D3D12_HEAP_TYPE_UPLOAD;
  Hr(chain.d.device->CreateCommittedResource(&up,D3D12_HEAP_FLAG_NONE,&uploadDesc,
       D3D12_RESOURCE_STATE_GENERIC_READ,nullptr,IID_PPV_ARGS(&uploads[i])),"R12 input upload");
  BYTE* mapped=nullptr;const D3D12_RANGE noRead={0,0};
  Hr(uploads[i]->Map(0,&noRead,reinterpret_cast<void**>(&mapped)),"R12 upload map");
  Check(mapped!=nullptr,"R12 map null");
  const unsigned sourceTick=(stale&&i==1)?cycle-1u:(i==0?cycle-1u:cycle+1u);
  for(UINT y=0;y<chain.h;++y){
   BYTE* row=mapped+static_cast<SIZE_T>(y)*fp.Footprint.RowPitch;
   for(UINT x=0;x<chain.w;++x){
    auto color=ScenePixel(x,y,chain.w,chain.h,sourceTick,chain.gen,chain.id);
    for(unsigned k=0;k<3;++k)color[k]&=0xfe;
    std::memcpy(row+static_cast<SIZE_T>(x)*4u,color.data(),4u);
   }
  }
  const D3D12_RANGE written={0,static_cast<SIZE_T>(bytes)};
  uploads[i]->Unmap(0,&written);
 }
 D3D12_DESCRIPTOR_HEAP_DESC heapDesc{};heapDesc.Type=D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
 heapDesc.NumDescriptors=3;heapDesc.Flags=D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
 ComPtr<ID3D12DescriptorHeap> descriptor;
 Hr(chain.d.device->CreateDescriptorHeap(&heapDesc,IID_PPV_ARGS(&descriptor)),
    "R11 compute UAV descriptor heap");
 const UINT inc=chain.d.device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
 auto first=descriptor->GetCPUDescriptorHandleForHeapStart();
 D3D12_SHADER_RESOURCE_VIEW_DESC srv{};srv.Format=DXGI_FORMAT_R8G8B8A8_UNORM;
 srv.ViewDimension=D3D12_SRV_DIMENSION_TEXTURE2D;
 srv.Shader4ComponentMapping=D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
 srv.Texture2D.MipLevels=1;
 for(unsigned i=0;i<2;++i){
  D3D12_CPU_DESCRIPTOR_HANDLE h{first.ptr+static_cast<SIZE_T>(i)*inc};
  chain.d.device->CreateShaderResourceView(inputs[i].Get(),&srv,h);
 }
 D3D12_CPU_DESCRIPTOR_HANDLE uav{first.ptr+static_cast<SIZE_T>(2)*inc};
 chain.d.device->CreateUnorderedAccessView(computed.Get(),nullptr,nullptr,uav);
 D3D12_RESOURCE_DESC buf{};buf.Dimension=D3D12_RESOURCE_DIMENSION_BUFFER;
 buf.Width=bytes;buf.Height=1;buf.DepthOrArraySize=1;buf.MipLevels=1;
 buf.Format=DXGI_FORMAT_UNKNOWN;buf.SampleDesc.Count=1;
 buf.Layout=D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
 heapProps.Type=D3D12_HEAP_TYPE_READBACK;
 ComPtr<ID3D12Resource> readback;
 Hr(chain.d.device->CreateCommittedResource(&heapProps,D3D12_HEAP_FLAG_NONE,&buf,
    D3D12_RESOURCE_STATE_COPY_DEST,nullptr,IID_PPV_ARGS(&readback)),
    "R11 readback resource");
 Hr(chain.allocator->Reset(),"R11 allocator reset");
 Hr(chain.list->Reset(chain.allocator.Get(),nullptr),"R11 list reset");
 for(unsigned i=0;i<2;++i){
  D3D12_TEXTURE_COPY_LOCATION from{},to{};
  from.pResource=uploads[i].Get();from.Type=D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
  from.PlacedFootprint=fp;to.pResource=inputs[i].Get();
  to.Type=D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;to.SubresourceIndex=0;
  chain.list->CopyTextureRegion(&to,0,0,0,&from,nullptr);
  D3D12_RESOURCE_BARRIER t{};t.Type=D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
  t.Transition.pResource=inputs[i].Get();t.Transition.Subresource=D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES;
  t.Transition.StateBefore=D3D12_RESOURCE_STATE_COPY_DEST;
  t.Transition.StateAfter=D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
  chain.list->ResourceBarrier(1,&t);
 }
 ID3D12DescriptorHeap* heaps[]={descriptor.Get()};
 chain.list->SetDescriptorHeaps(1,heaps);
 chain.list->SetComputeRootSignature(gpu.root.Get());
 chain.list->SetPipelineState(gpu.pso.Get());
 const UINT args[3]={chain.w,chain.h,ghost?1u:0u};
 chain.list->SetComputeRoot32BitConstants(0,3,args,0);
 chain.list->SetComputeRootDescriptorTable(1,descriptor->GetGPUDescriptorHandleForHeapStart());
 chain.list->Dispatch((chain.w+7u)/8u,(chain.h+7u)/8u,1);
 D3D12_RESOURCE_BARRIER barrier{};barrier.Type=D3D12_RESOURCE_BARRIER_TYPE_UAV;
 barrier.UAV.pResource=computed.Get();chain.list->ResourceBarrier(1,&barrier);
 barrier={};barrier.Type=D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
 barrier.Transition.Subresource=D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES;
 barrier.Transition.pResource=computed.Get();
 barrier.Transition.StateBefore=D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
 barrier.Transition.StateAfter=D3D12_RESOURCE_STATE_COPY_SOURCE;
 chain.list->ResourceBarrier(1,&barrier);
 barrier.Transition.pResource=backbuffer.Get();
 barrier.Transition.StateBefore=D3D12_RESOURCE_STATE_PRESENT;
 barrier.Transition.StateAfter=D3D12_RESOURCE_STATE_COPY_DEST;
 chain.list->ResourceBarrier(1,&barrier);
 D3D12_TEXTURE_COPY_LOCATION src{},dst{},read{};
 src.pResource=computed.Get();src.Type=D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
 src.SubresourceIndex=0;
 dst.pResource=backbuffer.Get();dst.Type=D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
 dst.SubresourceIndex=0;
 read.pResource=readback.Get();read.Type=D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
 read.PlacedFootprint=fp;
 chain.list->CopyTextureRegion(&dst,0,0,0,&src,nullptr);
 barrier.Transition.StateBefore=D3D12_RESOURCE_STATE_COPY_DEST;
 barrier.Transition.StateAfter=D3D12_RESOURCE_STATE_COPY_SOURCE;
 chain.list->ResourceBarrier(1,&barrier);
 chain.list->CopyTextureRegion(&read,0,0,0,&dst,nullptr);
 barrier.Transition.StateBefore=D3D12_RESOURCE_STATE_COPY_SOURCE;
 barrier.Transition.StateAfter=D3D12_RESOURCE_STATE_PRESENT;
 chain.list->ResourceBarrier(1,&barrier);
 Hr(chain.list->Close(),"R11 list close");
 ID3D12CommandList* lists[]={chain.list.Get()};
 chain.queue->ExecuteCommandLists(1,lists);
 chain.Wait();
 ++r11Dispatches;r11GpuTexels+=static_cast<std::uint64_t>(chain.w)*chain.h;
 chain.log.Log("temporal-input-prev",chain.id,chain.gen,chain.ptr,cycle-1u,chain.w,chain.h,
               chain.signal,chain.fence->GetCompletedValue());
 chain.log.Log("temporal-input-next",chain.id,chain.gen,chain.ptr,cycle+1u,chain.w,chain.h,
               chain.signal,chain.fence->GetCompletedValue());
 chain.log.Log("compute-dispatch",chain.id,chain.gen,chain.ptr,cycle,chain.w,chain.h,
               chain.signal,chain.fence->GetCompletedValue());
 BYTE* pixels=nullptr;
 const D3D12_RANGE access={0,static_cast<SIZE_T>(bytes)};
 Hr(readback->Map(0,&access,reinterpret_cast<void**>(&pixels)),"R11 backbuffer map");
 Check(pixels!=nullptr,"R11 null readback");
 bool same=true;
 for(UINT y=0;y<chain.h && same;++y){
  const BYTE* row=pixels+static_cast<SIZE_T>(y)*fp.Footprint.RowPitch;
  for(UINT x=0;x<chain.w;++x){
   const auto before=ScenePixel(x,y,chain.w,chain.h,cycle-1u,chain.gen,chain.id);
   const auto after=ScenePixel(x,y,chain.w,chain.h,cycle+1u,chain.gen,chain.id);
   std::array<BYTE,4> expected{0,0,0,255};
   for(unsigned k=0;k<3;++k)
     expected[k]=BYTE(((unsigned(before[k])&254u)+(unsigned(after[k])&254u))/2u);
   if(std::memcmp(row+static_cast<SIZE_T>(x)*4u,expected.data(),4u)!=0){
    same=false;break;
   }
  }
 }
 const D3D12_RANGE noWrite={0,0};readback->Unmap(0,&noWrite);
 Check(same,"TEMPORAL_FRAME_MISMATCH in interpolated DXGI backbuffer");
 ++verifiedPixels;verifiedPixelCount+=static_cast<std::uint64_t>(chain.w)*chain.h;
 ++sceneFrames;sceneVerifiedPixels+=static_cast<std::uint64_t>(chain.w)*chain.h;
 chain.log.Log("backbuffer-pixel",chain.id,chain.gen,chain.ptr,cycle,chain.w,chain.h,
               chain.signal,chain.fence->GetCompletedValue());
}

int main(int argc,char** argv) {
    try {
        Check(argc==4 && std::string(argv[1])=="--mode","args");
        const std::string mode=argv[2];
        Check(mode=="smoke" || mode=="soak" || mode=="bad-age" || mode=="bad-ghost","mode");
        const auto begin=Clock::now();
        Report log(argv[3]);
        Native device;
        ComputePipeline gpu(device.device.Get());
        unsigned cycle=0,gen=0;
        auto a=std::make_unique<Chain>(device,log,'A',gen);
        auto b=std::make_unique<Chain>(device,log,'B',0);
        do {
            ++cycle;
            RenderBackbuffer(*a,cycle,gpu,mode=="bad-age",mode=="bad-ghost");
            a->Frame(cycle);
            RenderBackbuffer(*b,cycle,gpu);
            b->Frame(cycle);
            a->Resize(cycle,320+64*(cycle%3),180+36*(cycle%3));
            if(cycle%3==0)b->Resize(cycle,320+32*(cycle%2),180+18*(cycle%2));
            if(cycle%4==0) {
                a->Close(cycle);a.reset();
                RenderBackbuffer(*b,cycle,gpu);
                b->Frame(cycle);++log.bAfterRetire;
                log.Log("b-after-a-retire",'B',0,b->ptr,cycle,b->w,b->h,b->signal,b->fence->GetCompletedValue());
                a=std::make_unique<Chain>(device,log,'A',++gen);
                RenderBackbuffer(*a,cycle,gpu);a->Frame(cycle);
            }
            Check(device.device->GetDeviceRemovedReason()==S_OK,"device removed");
        } while(mode=="smoke" ? cycle<12 :
                (mode=="bad-age" || mode=="bad-ghost") ? false :
                std::chrono::duration_cast<std::chrono::seconds>(Clock::now()-begin).count()<300);
        a->Close(cycle);b->Close(cycle);a.reset();b.reset();
        const auto duration=std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now()-begin).count();
        Check(verifiedPixels==log.presentsA+log.presentsB,"not every Present backed by verified pixels");
        Check(log.opensA==log.retiresA&&log.opensB==log.retiresB,"chain leaked");
        log.events.flush();Check(log.events.good(),"trace flush");
        std::cout<<"{\"schema\":\"Lemmylevni.TemporalR12.1\",\"mode\":\""<<mode
                 <<"\",\"cycles\":"<<cycle<<",\"durationMs\":"<<duration
                 <<",\"backbufferPixels\":"<<verifiedPixels
                 <<",\"verifiedPixels\":"<<verifiedPixelCount
                 <<",\"presents\":"<<(log.presentsA+log.presentsB)
                 <<",\"events\":"<<log.seq<<",\"resizes\":"<<(log.resizeA+log.resizeB)
                 <<",\"bAfterA\":"<<log.bAfterRetire<<",";
        device.CheckSerious();
        std::cout<<",\"realTextureUpload\":false,\"d3d12ComputeGenerated\":true,\"gpuDispatches\":"<<r11Dispatches<<",\"gpuComputedPixels\":"<<r11GpuTexels<<",\"movingSpriteOcclusionHUD\":true,\"twoSourceSRV\":true,\"temporalHalfBlend\":true,\"sourcePairs\":"<<r11Dispatches<<",\"sceneFrames\":"<<sceneFrames
                 <<",\"uploadedVerifiedPixels\":"<<sceneVerifiedPixels
                 <<",\"actualSwapchainBackbuffer\":true,\"fullFrameReadback\":true,\"onScreenDisplayed\":false,"
                    "\"privateModel\":false,\"rx9070xt\":false,\"actualGame\":false,\"pass\":true}\n";
        return 0;
    } catch(const std::exception& e) {
        std::fprintf(stderr,"R12_FAIL %s\n",e.what());
        return 17;
    }
}
