// R10 game-like texture upload scene, dynamic occlusion + stationary HUD; WARP fixture only.
// Lemmylevni R9: native WARP renders into the exact DXGI backbuffer it Presents.
// Isolated test; deliberately does NOT use NeuralHub, actual game, or physical AMD GPU.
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
static void RenderBackbuffer(Chain& chain,unsigned cycle,bool stale=false,bool ghost=false) {
    chain.cycle=cycle;
    ComPtr<ID3D12Resource> bb;
    Hr(chain.swap->GetBuffer(chain.swap->GetCurrentBackBufferIndex(),IID_PPV_ARGS(&bb)),"scene backbuffer");
    const auto desc=bb->GetDesc();
    Check(desc.Width==chain.w && desc.Height==chain.h && desc.Format==DXGI_FORMAT_R8G8B8A8_UNORM,"scene format/dimensions");
    D3D12_PLACED_SUBRESOURCE_FOOTPRINT fp{};
    UINT rows=0; UINT64 rowBytes=0,bytes=0;
    chain.d.device->GetCopyableFootprints(&desc,0,1,0,&fp,&rows,&rowBytes,&bytes);
    Check(rows==chain.h && rowBytes==chain.w*4ull && bytes>=rowBytes*rows &&
          bytes<50000000 && fp.Footprint.RowPitch>=rowBytes &&
          fp.Footprint.RowPitch%256u==0u,"scene copy footprint");
    D3D12_RESOURCE_DESC buf{};
    buf.Dimension=D3D12_RESOURCE_DIMENSION_BUFFER;buf.Width=bytes;buf.Height=1;
    buf.DepthOrArraySize=1;buf.MipLevels=1;buf.Format=DXGI_FORMAT_UNKNOWN;
    buf.SampleDesc.Count=1;buf.Layout=D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
    D3D12_HEAP_PROPERTIES hp{};hp.Type=D3D12_HEAP_TYPE_UPLOAD;
    ComPtr<ID3D12Resource> upload,readback;
    Hr(chain.d.device->CreateCommittedResource(&hp,D3D12_HEAP_FLAG_NONE,&buf,
          D3D12_RESOURCE_STATE_GENERIC_READ,nullptr,IID_PPV_ARGS(&upload)),"scene texture upload");
    hp.Type=D3D12_HEAP_TYPE_READBACK;
    Hr(chain.d.device->CreateCommittedResource(&hp,D3D12_HEAP_FLAG_NONE,&buf,
          D3D12_RESOURCE_STATE_COPY_DEST,nullptr,IID_PPV_ARGS(&readback)),"scene readback");
    BYTE* input=nullptr;
    const D3D12_RANGE noRead={0,0};
    Hr(upload->Map(0,&noRead,reinterpret_cast<void**>(&input)),"scene upload map");
    Check(input!=nullptr,"scene upload null");
    const unsigned writtenTick=stale?cycle-1u:cycle;
    for(UINT y=0;y<chain.h;++y){
        BYTE* row=input+static_cast<SIZE_T>(y)*fp.Footprint.RowPitch;
        for(UINT x=0;x<chain.w;++x){
            auto rgba=ScenePixel(x,y,chain.w,chain.h,writtenTick,chain.gen,chain.id);
            // A single old/ghosted overlay pixel. This must fail the full-scene oracle.
            if(ghost && x==chain.w/4u && y==chain.h/4u)rgba[0]^=0x7fu;
            std::memcpy(row+static_cast<SIZE_T>(x)*4u,rgba.data(),4u);
        }
    }
    const D3D12_RANGE wrote={0,static_cast<SIZE_T>(bytes)};
    upload->Unmap(0,&wrote);
    Hr(chain.allocator->Reset(),"scene allocator reset");
    Hr(chain.list->Reset(chain.allocator.Get(),nullptr),"scene list reset");
    D3D12_RESOURCE_BARRIER t{};
    t.Type=D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
    t.Transition.pResource=bb.Get();t.Transition.Subresource=D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES;
    t.Transition.StateBefore=D3D12_RESOURCE_STATE_PRESENT;
    t.Transition.StateAfter=D3D12_RESOURCE_STATE_COPY_DEST;
    chain.list->ResourceBarrier(1,&t);
    D3D12_TEXTURE_COPY_LOCATION src{},dst{},read{};
    src.pResource=upload.Get();src.Type=D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;src.PlacedFootprint=fp;
    dst.pResource=bb.Get();dst.Type=D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;dst.SubresourceIndex=0;
    read.pResource=readback.Get();read.Type=D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;read.PlacedFootprint=fp;
    chain.list->CopyTextureRegion(&dst,0,0,0,&src,nullptr);
    t.Transition.StateBefore=D3D12_RESOURCE_STATE_COPY_DEST;
    t.Transition.StateAfter=D3D12_RESOURCE_STATE_COPY_SOURCE;
    chain.list->ResourceBarrier(1,&t);
    chain.list->CopyTextureRegion(&read,0,0,0,&dst,nullptr);
    t.Transition.StateBefore=D3D12_RESOURCE_STATE_COPY_SOURCE;
    t.Transition.StateAfter=D3D12_RESOURCE_STATE_PRESENT;
    chain.list->ResourceBarrier(1,&t);
    Hr(chain.list->Close(),"scene list close");
    ID3D12CommandList* lists[]={chain.list.Get()};
    chain.queue->ExecuteCommandLists(1,lists);
    chain.Wait();
    BYTE* pixels=nullptr;
    const D3D12_RANGE access={0,static_cast<SIZE_T>(bytes)};
    Hr(readback->Map(0,&access,reinterpret_cast<void**>(&pixels)),"scene readback map");
    Check(pixels!=nullptr,"scene readback null");
    bool same=true;
    for(UINT y=0;y<chain.h && same;++y){
        const BYTE* row=pixels+static_cast<SIZE_T>(y)*fp.Footprint.RowPitch;
        for(UINT x=0;x<chain.w;++x){
            const auto expected=ScenePixel(x,y,chain.w,chain.h,cycle,chain.gen,chain.id);
            if(std::memcmp(row+static_cast<SIZE_T>(x)*4u,expected.data(),4u)!=0){
                same=false;break;
            }
        }
    }
    const D3D12_RANGE noWrite={0,0};readback->Unmap(0,&noWrite);
    Check(same,"SCENE_FRAME_MISMATCH in actual DXGI backbuffer");
    ++verifiedPixels;verifiedPixelCount+=static_cast<std::uint64_t>(chain.w)*chain.h;
    ++sceneFrames;sceneVerifiedPixels+=static_cast<std::uint64_t>(chain.w)*chain.h;
    chain.log.Log("backbuffer-pixel",chain.id,chain.gen,chain.ptr,cycle,chain.w,chain.h,
                  chain.signal,chain.fence->GetCompletedValue());
    bb.Reset();upload.Reset();readback.Reset();
}
int main(int argc,char** argv) {
    try {
        Check(argc==4 && std::string(argv[1])=="--mode","args");
        const std::string mode=argv[2];
        Check(mode=="smoke" || mode=="soak" || mode=="bad-age" || mode=="bad-ghost","mode");
        const auto begin=Clock::now();
        Report log(argv[3]);
        Native device;
        unsigned cycle=0,gen=0;
        auto a=std::make_unique<Chain>(device,log,'A',gen);
        auto b=std::make_unique<Chain>(device,log,'B',0);
        do {
            ++cycle;
            RenderBackbuffer(*a,cycle,mode=="bad-age",mode=="bad-ghost");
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
                (mode=="bad-age" || mode=="bad-ghost") ? false :
                std::chrono::duration_cast<std::chrono::seconds>(Clock::now()-begin).count()<300);
        a->Close(cycle);b->Close(cycle);a.reset();b.reset();
        const auto duration=std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now()-begin).count();
        Check(verifiedPixels==log.presentsA+log.presentsB,"not every Present backed by verified pixels");
        Check(log.opensA==log.retiresA&&log.opensB==log.retiresB,"chain leaked");
        log.events.flush();Check(log.events.good(),"trace flush");
        std::cout<<"{\"schema\":\"Lemmylevni.BackbufferR10.1\",\"mode\":\""<<mode
                 <<"\",\"cycles\":"<<cycle<<",\"durationMs\":"<<duration
                 <<",\"backbufferPixels\":"<<verifiedPixels
                 <<",\"verifiedPixels\":"<<verifiedPixelCount
                 <<",\"presents\":"<<(log.presentsA+log.presentsB)
                 <<",\"events\":"<<log.seq<<",\"resizes\":"<<(log.resizeA+log.resizeB)
                 <<",\"bAfterA\":"<<log.bAfterRetire<<",";
        device.CheckSerious();
        std::cout<<",\"realTextureUpload\":true,\"movingSpriteOcclusionHUD\":true,\"sceneFrames\":"<<sceneFrames
                 <<",\"uploadedVerifiedPixels\":"<<sceneVerifiedPixels
                 <<",\"actualSwapchainBackbuffer\":true,\"fullFrameReadback\":true,\"onScreenDisplayed\":false,"
                    "\"privateModel\":false,\"rx9070xt\":false,\"actualGame\":false,\"pass\":true}\n";
        return 0;
    } catch(const std::exception& e) {
        std::fprintf(stderr,"R10_FAIL %s\n",e.what());
        return 17;
    }
}
