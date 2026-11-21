// Lemmylevni R9: native WARP renders into the exact DXGI backbuffer it Presents.
// Isolated test; deliberately does NOT use NeuralHub, actual game, or physical AMD GPU.
#define main R7_ReferenceMain
#include "../lifecycle-churn/lifecycle.cpp"
#undef main

static unsigned verifiedPixels=0;
static std::uint64_t verifiedPixelCount=0;
static void RenderBackbuffer(Chain& chain, unsigned cycle, bool corruptInterior=false) {
    // Pair the rendering fence with the current cycle before it is logged.
    chain.cycle=cycle;
    ComPtr<ID3D12Resource> bb;
    Hr(chain.swap->GetBuffer(chain.swap->GetCurrentBackBufferIndex(),IID_PPV_ARGS(&bb)),"backbuffer");
    const auto desc=bb->GetDesc();
    Check(desc.Width==chain.w && desc.Height==chain.h,"backbuffer dimensions");
    D3D12_PLACED_SUBRESOURCE_FOOTPRINT fp{};
    UINT rows=0;UINT64 rowBytes=0,bytes=0;
    chain.d.device->GetCopyableFootprints(&desc,0,1,0,&fp,&rows,&rowBytes,&bytes);
    Check(rows==chain.h && rowBytes==chain.w*4ull && bytes>=rowBytes*rows && bytes<50000000,"copy footprint");
    D3D12_RESOURCE_DESC br{};
    br.Dimension=D3D12_RESOURCE_DIMENSION_BUFFER;br.Width=bytes;br.Height=1;
    br.DepthOrArraySize=1;br.MipLevels=1;br.Format=DXGI_FORMAT_UNKNOWN;
    br.SampleDesc.Count=1;br.Layout=D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
    D3D12_HEAP_PROPERTIES hp{};hp.Type=D3D12_HEAP_TYPE_READBACK;
    ComPtr<ID3D12Resource> out;
    Hr(chain.d.device->CreateCommittedResource(&hp,D3D12_HEAP_FLAG_NONE,&br,
         D3D12_RESOURCE_STATE_COPY_DEST,nullptr,IID_PPV_ARGS(&out)),"pixel readback resource");
    D3D12_DESCRIPTOR_HEAP_DESC dh{};dh.Type=D3D12_DESCRIPTOR_HEAP_TYPE_RTV;dh.NumDescriptors=1;
    ComPtr<ID3D12DescriptorHeap> heap;
    Hr(chain.d.device->CreateDescriptorHeap(&dh,IID_PPV_ARGS(&heap)),"RTV descriptor");
    auto view=heap->GetCPUDescriptorHandleForHeapStart();
    chain.d.device->CreateRenderTargetView(bb.Get(),nullptr,view);
    Hr(chain.allocator->Reset(),"render allocator reset");
    Hr(chain.list->Reset(chain.allocator.Get(),nullptr),"render list reset");
    D3D12_RESOURCE_BARRIER t{};
    t.Type=D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
    t.Transition.pResource=bb.Get();
    t.Transition.Subresource=D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES;
    t.Transition.StateBefore=D3D12_RESOURCE_STATE_PRESENT;
    t.Transition.StateAfter=D3D12_RESOURCE_STATE_RENDER_TARGET;
    chain.list->ResourceBarrier(1,&t);
    const unsigned channel=(cycle+chain.gen+(chain.id=='B'?1u:0u))%3u;
    float color[4]={channel==0?1.0f:0.0f,channel==1?1.0f:0.0f,channel==2?1.0f:0.0f,1.0f};
    chain.list->ClearRenderTargetView(view,color,0,nullptr);
    // Controlled 1x1 corruption away from R8's four inspected positions.
    // This negative test MUST be detected by the full-frame readback.
    if(corruptInterior) {
        const LONG x=static_cast<LONG>(chain.w/3u), y=static_cast<LONG>(chain.h/3u);
        const D3D12_RECT interior{x,y,x+1,y+1};
        const float wrong[4]={0.0f,0.0f,0.0f,1.0f};
        chain.list->ClearRenderTargetView(view,wrong,1,&interior);
    }
    t.Transition.StateBefore=D3D12_RESOURCE_STATE_RENDER_TARGET;
    t.Transition.StateAfter=D3D12_RESOURCE_STATE_COPY_SOURCE;
    chain.list->ResourceBarrier(1,&t);
    D3D12_TEXTURE_COPY_LOCATION src{},dst{};
    src.pResource=bb.Get();src.Type=D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;src.SubresourceIndex=0;
    dst.pResource=out.Get();dst.Type=D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;dst.PlacedFootprint=fp;
    chain.list->CopyTextureRegion(&dst,0,0,0,&src,nullptr);
    t.Transition.StateBefore=D3D12_RESOURCE_STATE_COPY_SOURCE;
    t.Transition.StateAfter=D3D12_RESOURCE_STATE_PRESENT;
    chain.list->ResourceBarrier(1,&t);
    Hr(chain.list->Close(),"render list close");
    ID3D12CommandList* lists[]={chain.list.Get()};
    chain.queue->ExecuteCommandLists(1,lists);
    chain.Wait();
    const D3D12_RANGE range={0,static_cast<SIZE_T>(bytes)};
    BYTE* pixels=nullptr;
    Hr(out->Map(0,&range,reinterpret_cast<void**>(&pixels)),"map actual backbuffer pixels");
    Check(pixels!=nullptr,"mapped backbuffer readback null");
    // Validate every real RGBA8 pixel, using the D3D12 row-pitch footprint.
    // Four corner samples can miss a single interior pixel corruption.
    Check(fp.Footprint.RowPitch>=rowBytes && (fp.Footprint.RowPitch%256u)==0u,"row pitch");
    BYTE expected[4]={0,0,0,255};
    expected[channel]=255;
    bool good=true;
    for(UINT y=0;y<chain.h && good;++y) {
       const BYTE* row=pixels+static_cast<SIZE_T>(y)*fp.Footprint.RowPitch;
       for(UINT x=0;x<chain.w;++x) {
          if(std::memcmp(row+static_cast<SIZE_T>(x)*4u,expected,4u)!=0) {
             good=false;break;
          }
       }
    }
    const D3D12_RANGE noWrite={0,0};out->Unmap(0,&noWrite);
    Check(good,"FULL_FRAME_MISMATCH in actual DXGI backbuffer");
    ++verifiedPixels;
    verifiedPixelCount+=static_cast<std::uint64_t>(chain.w)*chain.h;
    chain.log.Log("backbuffer-pixel",chain.id,chain.gen,chain.ptr,cycle,chain.w,chain.h,
                  chain.signal,chain.fence->GetCompletedValue());
    bb.Reset();out.Reset();heap.Reset();
}
int main(int argc,char** argv) {
    try {
        Check(argc==4 && std::string(argv[1])=="--mode","args");
        const std::string mode=argv[2];
        Check(mode=="smoke" || mode=="soak" || mode=="bad-interior","mode");
        const auto begin=Clock::now();
        Report log(argv[3]);
        Native device;
        unsigned cycle=0,gen=0;
        auto a=std::make_unique<Chain>(device,log,'A',gen);
        auto b=std::make_unique<Chain>(device,log,'B',0);
        do {
            ++cycle;
            RenderBackbuffer(*a,cycle,mode=="bad-interior");
            a->Frame(cycle);
            RenderBackbuffer(*b,cycle);
            b->Frame(cycle);
            a->Resize(cycle,320+64*(cycle%3),180+36*(cycle%3));
            if(cycle%3==0)b->Resize(cycle,320+32*(cycle%2),180+18*(cycle%2));
            if(cycle%4==0) {
                a->Close(cycle);a.reset();
                RenderBackbuffer(*b,cycle);
                b->Frame(cycle);++log.bAfterRetire;
                log.Log("b-after-a-retire",'B',0,b->ptr,cycle,b->w,b->h,b->signal,b->fence->GetCompletedValue());
                a=std::make_unique<Chain>(device,log,'A',++gen);
                RenderBackbuffer(*a,cycle);a->Frame(cycle);
            }
            Check(device.device->GetDeviceRemovedReason()==S_OK,"device removed");
        } while(mode=="smoke" ? cycle<12 :
                mode=="bad-interior" ? false :
                std::chrono::duration_cast<std::chrono::seconds>(Clock::now()-begin).count()<300);
        a->Close(cycle);b->Close(cycle);a.reset();b.reset();
        const auto duration=std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now()-begin).count();
        Check(verifiedPixels==log.presentsA+log.presentsB,"not every Present backed by verified pixels");
        Check(log.opensA==log.retiresA&&log.opensB==log.retiresB,"chain leaked");
        log.events.flush();Check(log.events.good(),"trace flush");
        std::cout<<"{\"schema\":\"Lemmylevni.BackbufferR9.1\",\"mode\":\""<<mode
                 <<"\",\"cycles\":"<<cycle<<",\"durationMs\":"<<duration
                 <<",\"backbufferPixels\":"<<verifiedPixels
                 <<",\"verifiedPixels\":"<<verifiedPixelCount
                 <<",\"presents\":"<<(log.presentsA+log.presentsB)
                 <<",\"events\":"<<log.seq<<",\"resizes\":"<<(log.resizeA+log.resizeB)
                 <<",\"bAfterA\":"<<log.bAfterRetire<<",";
        device.CheckSerious();
        std::cout<<",\"actualSwapchainBackbuffer\":true,\"fullFrameReadback\":true,\"onScreenDisplayed\":false,"
                    "\"privateModel\":false,\"rx9070xt\":false,\"actualGame\":false,\"pass\":true}\n";
        return 0;
    } catch(const std::exception& e) {
        std::fprintf(stderr,"R9_FAIL %s\n",e.what());
        return 17;
    }
}
