// QA only. Each variant has private history and gets identical engine inputs.
// Readback happens after the lab's existing fence, never in the DLL.
struct Variant213
{
    LemmyMotion::EdgeGuide guide;
    LemmyMotion::Request request;
    ComPtr<ID3D12Resource> readback;
    std::ofstream stream;
    bool applied = false;

    Variant213(Gpu& g, const std::string& dir, UINT64 bytes, unsigned flags)
        : request { 1, 0, 0, LemmyMotion::NextSession(0, flags), this, true, true },
          readback(g.Buffer(bytes, D3D12_HEAP_TYPE_READBACK, D3D12_RESOURCE_STATE_COPY_DEST)),
          stream(dir + "/guide" + std::to_string(flags) + ".bin", std::ios::binary)
    {
    }

    void Record(Gpu& g, UINT i, UINT w, UINT h, const D3D12_PLACED_SUBRESOURCE_FOOTPRINT& layout,
                ID3D12Resource* colour, ID3D12Resource* field, bool cut, bool f5, ID3D12Resource* scene,
                ID3D12Resource* age, ID3D12Resource* sparse)
    {
        request.ms = 33 * i;
        request.number = i;
        auto dispatch = [&]() {
            return guide.Record(g.device.Get(), g.cmd.Get(), colour, field, w, h, request, nullptr, f5, scene,
                                age, nullptr, sparse);
        };
        if (i == 0)
        {
            if (dispatch() || !guide.Ready())
                throw std::runtime_error("quality setup failed");
            request.menu = false;
        }
        if (cut)
            guide.Invalidate();
        applied = !cut && dispatch();
        if (!applied)
            return;
        D3D12_TEXTURE_COPY_LOCATION src {}, dst {};
        src.pResource = guide.output.Get();
        src.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        dst.pResource = readback.Get();
        dst.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
        dst.PlacedFootprint = layout;
        Barrier(g.cmd.Get(), src.pResource, D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_COPY_SOURCE);
        g.cmd->CopyTextureRegion(&dst, 0, 0, 0, &src, nullptr);
        Barrier(g.cmd.Get(), src.pResource, D3D12_RESOURCE_STATE_COPY_SOURCE, D3D12_RESOURCE_STATE_COMMON);
    }

    void Export(UINT w, UINT h, UINT pitch, const unsigned char* raw)
    {
        unsigned char* mapped = nullptr;
        if (applied)
            Check(readback->Map(0, nullptr, reinterpret_cast<void**>(&mapped)), "variant readback");
        for (UINT y = 0; y < h; ++y)
            stream.write(reinterpret_cast<const char*>((applied ? mapped : raw) + size_t(y) * pitch), w * 4);
        if (applied)
            readback->Unmap(0, nullptr);
        if (!stream)
            throw std::runtime_error("variant output");
    }
};
