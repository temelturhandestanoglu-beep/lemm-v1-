// Synthetic control fields make each veto observable even if the engine under
// test never produces an invalid patch. CPU copies and waits are test-only.
static int EdgeFixture(Gpu& g, const std::string& dir, UINT w, UINT h, UINT count)
{
    auto image=g.Texture(w,h,DXGI_FORMAT_B8G8R8A8_UNORM);
    auto field=g.Texture(w,h,DXGI_FORMAT_R16G16_FLOAT);
    auto age=g.Texture(w/2,h/2,DXGI_FORMAT_R8_UINT);
    auto hud=g.Texture(w,h,DXGI_FORMAT_R8_UNORM);
    auto cut=g.Texture(2,1,DXGI_FORMAT_R32_UINT);
    const auto read=D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    const auto dst=D3D12_RESOURCE_STATE_COPY_DEST;
    const auto src=D3D12_RESOURCE_STATE_COPY_SOURCE;
    const auto common=D3D12_RESOURCE_STATE_COMMON;
    const auto uav=D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
    UINT64 bytes=UINT64(w)*h*4;
    auto upload=g.Buffer(bytes*4,D3D12_HEAP_TYPE_UPLOAD,D3D12_RESOURCE_STATE_GENERIC_READ);
    auto output=g.Buffer(bytes+256,D3D12_HEAP_TYPE_READBACK,dst);
    LemmyMotion::EdgeGuide guide;
    LemmyMotion::Request req {1,0,0,0,&g,true,true};
    std::ifstream inputs(dir+"/fixture.bin",std::ios::binary);
    std::ofstream results(dir+"/checked.bin",std::ios::binary);
    auto run=[&](){
        return guide.Record(g.device.Get(),g.cmd.Get(),image.Get(),field.Get(),w,h,req,g.queue.Get(),
                            true,cut.Get(),age.Get(),hud.Get());
    };
    if (run() || guide.Ready()) throw std::runtime_error("disabled allocation");
    req.epoch=1;
    if (run() || !guide.Ready()) throw std::runtime_error("initialization");
    for (UINT i=0;i<count;++i)
    {
        Check(g.allocator->Reset(),"reset fixture");
        Check(g.cmd->Reset(g.allocator.Get(),nullptr),"list fixture");
        char* mapped=nullptr;
        Check(upload->Map(0,nullptr,reinterpret_cast<void**>(&mapped)),"inputs");
        UINT64 offset=0;
        for (auto r:{image.Get(),field.Get(),age.Get(),hud.Get(),cut.Get()})
        {
            auto rd=r->GetDesc();
            D3D12_TEXTURE_COPY_LOCATION a {},b {};
            b.Type=D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
            b.pResource=upload.Get();
            a.pResource=r;
            UINT64 stride=0;
            g.device->GetCopyableFootprints(&rd,0,1,offset,&b.PlacedFootprint,nullptr,&stride,nullptr);
            for (UINT y=0;y<rd.Height;y++)
                if (!inputs.read(mapped+offset+y*b.PlacedFootprint.Footprint.RowPitch,stride))
                    throw std::runtime_error("short fixture");
            offset+=(UINT64(b.PlacedFootprint.Footprint.RowPitch)*rd.Height+511)&~511ull;
            if (i) Barrier(g.cmd.Get(),r,read,dst);
            g.cmd->CopyTextureRegion(&a,0,0,0,&b,nullptr);
            Barrier(g.cmd.Get(),r,dst,read);
        }
        upload->Unmap(0,nullptr);
        // Independent pairs. Reset the timing budget between cases, as the
        // WARP adapter is far slower than hardware. Keep real timestamps.
        req.epoch=LemmyMotion::NextSession(32ull*(i/2), LemmyMotion::Camera);
        req.number=i;
        req.ms=33*i;
        req.menu=false;
        bool active=run();
        if (active!=bool(i%2)) throw std::runtime_error("unexpected pair");
        if (active)
        {
            auto r=guide.output.Get();
            auto desc=r->GetDesc();
            Barrier(g.cmd.Get(),r,common,src);
            D3D12_TEXTURE_COPY_LOCATION a {},b {};
            b.Type=D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
            b.pResource=output.Get();
            a.pResource=r;
            g.device->GetCopyableFootprints(&desc,0,1,0,&b.PlacedFootprint,nullptr,nullptr,nullptr);
            if (b.PlacedFootprint.Footprint.RowPitch!=w*4) throw std::runtime_error("row padding");
            g.cmd->CopyTextureRegion(&b,0,0,0,&a,nullptr);
            Barrier(g.cmd.Get(),r,src,common);
            Barrier(g.cmd.Get(),guide.model.Get(),uav,src);
            g.cmd->CopyBufferRegion(output.Get(),bytes,guide.model.Get(),0,48);
            Barrier(g.cmd.Get(),guide.model.Get(),src,uav);
        }
        Check(g.cmd->Close(),"finish fixture");
        ID3D12CommandList* lists[]={g.cmd.Get()};
        g.queue->ExecuteCommandLists(1,lists);
        g.Wait();
        Check(g.device->GetDeviceRemovedReason(),"fixture device");
        if (!active) continue;
        if (!guide.Finished() || guide.frames!=1 || guide.maxMs<=0 || guide.maxMs!=guide.totalMs)
            throw std::runtime_error("telemetry mismatch");
        Check(output->Map(0,nullptr,reinterpret_cast<void**>(&mapped)),"read fixture");
        results.write(mapped,bytes+48);
        results.write(reinterpret_cast<const char*>(&guide.changed),8);
        output->Unmap(0,nullptr);
        if (!results) throw std::runtime_error("fixture export");
    }
    return 0;
}
