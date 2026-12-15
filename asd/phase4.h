#pragma once
// Independent WARP reference: consumes only an index list, never a cache,
// a PSO record or the decoder output. The two depth policies are intentional.
enum class OMode { off, capture, scan, rt10, bgra, srgb, back, reversedDepth, combination };
int d_reference(const fs::path& plan, bool rootless=false, bool independentPS=false,
                OMode mode=OMode::off) {
    const bool mixed = mode != OMode::off;
    const bool scan = mode == OMode::scan;
    if (mixed && (rootless || !independentPS))
        throw std::runtime_error("O incompatible reference options");
    ComPtr<ID3D12Debug> debug;
    if (scan) {
        const auto hr = D3D12GetDebugInterface(IID_PPV_ARGS(&debug));
        if (SUCCEEDED(hr)) debug->EnableDebugLayer();
        std::printf("O DEBUG enabled=%d hr=0x%08lX\n",int(SUCCEEDED(hr)),static_cast<unsigned long>(hr));
    }
    auto app = c_desc();
    ComPtr<ID3D12ApplicationIdentity> identity;
    require_ok("ApplicationIdentity", D3D12GetInterface(CLSID_D3D12ApplicationIdentity, IID_PPV_ARGS(&identity)));
    require_ok("SetApplicationIdentity", identity->SetApplicationIdentity(&app, c_id));
    auto device = warp();
    std::ifstream input(plan);
    std::ofstream witness(plan.string()+".raw",std::ios::binary);
    int size = -1, depthBits = -1;
    if (!(input >> size >> depthBits) || size < 0 || size > 128 || (depthBits != 24 && depthBits != 32))
        throw std::runtime_error("D reference header");
    const D3D12_INPUT_ELEMENT_DESC elements[]{
        {"ATTRIBUTE",0,DXGI_FORMAT_R32G32B32_FLOAT,0,0,D3D12_INPUT_CLASSIFICATION_PER_VERTEX_DATA,0},
        {"ATTRIBUTE",1,DXGI_FORMAT_R32G32_FLOAT,0,12,D3D12_INPUT_CLASSIFICATION_PER_VERTEX_DATA,0},
        {"ATTRIBUTE",2,DXGI_FORMAT_R8G8B8A8_UNORM,1,0,D3D12_INPUT_CLASSIFICATION_PER_INSTANCE_DATA,1},
        {"ATTRIBUTE",3,DXGI_FORMAT_R32G32_FLOAT,1,4,D3D12_INPUT_CLASSIFICATION_PER_INSTANCE_DATA,1}
    };
    for (int j=0; j<size; ++j) {
        int i, variant;
        if (!(input >> i >> variant) || i<0 || i>(rootless?15:7) || variant<0 || variant>15)
            throw std::runtime_error("D reference row");
        int pixel=i;
        if (independentPS && (!(input >> pixel) || pixel<0 || pixel>7 || rootless))
            throw std::runtime_error("F independent stage index");
        auto s = std::to_string(i);
        std::string prefix=mixed?"o-":(rootless?"e-":"d-");
        auto vs = load_shader_blob(prefix+"vs"+s+".bin"), ps = load_shader_blob(prefix+"ps"+std::to_string(pixel)+".bin");
        auto root = load_shader_blob((mixed?"o":(rootless?"e-ref":"d"))+s+".rs");
        ComPtr<ID3D12RootSignature> signature;
        require_ok("D root", device->CreateRootSignature(0,root.data(),root.size(),IID_PPV_ARGS(&signature)));
        D3D12_GRAPHICS_PIPELINE_STATE_DESC g{};
        g.pRootSignature = signature.Get();
        g.VS = {vs.data(),vs.size()};
        g.PS = {ps.data(),ps.size()};
        g.InputLayout = {elements,4};
        g.SampleMask = UINT_MAX;
        g.PrimitiveTopologyType = D3D12_PRIMITIVE_TOPOLOGY_TYPE_TRIANGLE;
        g.NumRenderTargets = 1;
        g.RTVFormats[0] = (variant & 1) ? DXGI_FORMAT_R16G16B16A16_FLOAT : DXGI_FORMAT_R8G8B8A8_UNORM;
        if (mode == OMode::rt10) g.RTVFormats[0] = DXGI_FORMAT_R10G10B10A2_UNORM;
        if (mode == OMode::bgra) g.RTVFormats[0] = DXGI_FORMAT_B8G8R8A8_UNORM;
        if (mode == OMode::srgb) g.RTVFormats[0] = DXGI_FORMAT_R8G8B8A8_UNORM_SRGB;
        g.SampleDesc = {(variant & 2) ? 4u : 1u, 0};
        for (auto& target : g.BlendState.RenderTarget) target = extended_blend(0);
        g.BlendState.RenderTarget[0] = extended_blend((variant & 4) ? 1 : 0);
        auto& r = g.RasterizerState;
        r.FillMode = D3D12_FILL_MODE_SOLID;
        r.CullMode = mode==OMode::back ? D3D12_CULL_MODE_BACK : D3D12_CULL_MODE_NONE;
        r.DepthClipEnable = TRUE;
        r.MultisampleEnable = g.SampleDesc.Count>1;
        auto& ds = g.DepthStencilState;
        ds.DepthFunc = D3D12_COMPARISON_FUNC_ALWAYS;
        ds.StencilReadMask = ds.StencilWriteMask = 255;
        ds.FrontFace = {D3D12_STENCIL_OP_KEEP,D3D12_STENCIL_OP_KEEP,
                        D3D12_STENCIL_OP_KEEP,D3D12_COMPARISON_FUNC_ALWAYS};
        ds.BackFace = ds.FrontFace;
        if (variant & 8) {
            ds.DepthEnable = TRUE;
            ds.DepthWriteMask = D3D12_DEPTH_WRITE_MASK_ALL;
            ds.DepthFunc = mode==OMode::reversedDepth ? D3D12_COMPARISON_FUNC_GREATER_EQUAL :
                                                       D3D12_COMPARISON_FUNC_LESS_EQUAL;
            g.DSVFormat = depthBits == 24 ? DXGI_FORMAT_D24_UNORM_S8_UINT : DXGI_FORMAT_D32_FLOAT_S8X24_UINT;
        }
        if (mode==OMode::combination) {
            int fmt, cull, reverse;
            if (!(input >> fmt >> cull >> reverse) || (variant&1) ||
                (fmt!=28 && fmt!=10 && fmt!=24 && fmt!=87 && fmt!=29) ||
                cull<1 || cull>3 || reverse<0 || reverse>1 || (reverse && !ds.DepthEnable))
                throw std::runtime_error("T request outside reference domain");
            g.RTVFormats[0]=static_cast<DXGI_FORMAT>(fmt);
            r.CullMode=static_cast<D3D12_CULL_MODE>(cull);
            if (reverse) ds.DepthFunc=D3D12_COMPARISON_FUNC_GREATER_EQUAL;
        }
        ComPtr<ID3D12PipelineState> pso;
        const auto hr=device->CreateGraphicsPipelineState(&g,IID_PPV_ARGS(&pso));
        if (scan) {
            std::printf("O TRY vs=%d ps=%d hr=0x%08lX\n",i,pixel,static_cast<unsigned long>(hr));
            if (SUCCEEDED(hr) && !pso) throw std::runtime_error("O null pipeline");
            continue;
        }
        require_ok("D CreateGraphicsPipelineState",hr);
        // Save an independent byte-level witness in disposable CI storage.
        asd_gc::Encoder oracle;
        oracle.encode(g,root);
        auto& data=oracle.body.data;
        witness.write(reinterpret_cast<const char*>(data.data()),data.size());
        if (!witness) throw std::runtime_error("D reference audit write");
    }
    std::string extra;
    if (input >> extra) throw std::runtime_error("D extra row");
    std::printf("%s count=%d depthBits=%d\n",scan?"O SCAN":"D REFERENCE",size,depthBits);
    return 0;
}

// A private length-prefixed batch of synthetic B+B+B+G records. No reference
// indices or permutation IDs reach this path. Record validation in records.h.
enum class BatchKind { normal, matrix, merged, expanded, linked };
int d_import(const fs::path& file, const fs::path& output, BatchKind kind=BatchKind::normal) {
    std::ifstream f(file,std::ios::binary|std::ios::ate);
    const std::streamoff length = f.tellg();
    if (length<8 || length>16*1024*1024) throw std::runtime_error("D batch size");
    asd_gc::Buffer batch(static_cast<size_t>(length));
    f.seekg(0);
    if (!f.read(reinterpret_cast<char*>(batch.data()),length)) throw std::runtime_error("D batch short read");
    asd_gc::Cursor reader{batch};
    const auto n = reader.get<UINT>();
    // Isolated synthetic experiments. No change to the ordinary batch limit.
    const bool expanding=kind==BatchKind::expanded;
    if (expanding) asd_gc::require(n==960,"T source count");
    else if (kind==BatchKind::merged)
        asd_gc::require(n==384 || n==480 || n==576 || n==864 || n==960,"S merged count");
    else if (kind==BatchKind::matrix) asd_gc::require(n==352 || n==544 || n==1024,"I matrix count");
    else asd_gc::require(n>0 && n<=192,"D batch count");
    auto db = open_db(output,true);
    ComPtr<ID3D12StateObjectDatabase1> ext;
    require_ok("Database1", db.As(&ext));
    auto app = c_desc();
    require_ok("SetApplicationDesc1", ext->SetApplicationDesc1(&app,c_id));
    std::ofstream audit;
    if (expanding) audit.open(file.string()+".raw",std::ios::binary);
    UINT submitted=0;
    for (UINT i=0;i<n;++i) {
        auto bytes = reader.take(reader.get<UINT>());
        asd_gc::Buffer record(bytes.begin(),bytes.end());
        asd_gc::decode(record,nullptr,
            [&](const auto& c,Bytes root){
                asd_gc::require(kind==BatchKind::linked,"D graphics only");
                Stream stream(root);
                stream.fill(c);
                require_ok("U StorePipelineStateDesc",stream.store(db.Get(),"C"+std::to_string(submitted)));
                ++submitted;
            },
            [&](const auto& g,Bytes root){
                auto store=[&](const auto& desc) {
                    if (expanding) {
                        asd_gc::require(submitted<4800,"T expanded limit");
                        asd_gc::Encoder encoder;
                        encoder.encode(desc,root);
                        const auto& body=encoder.body.data;
                        asd_gc::require(body.size()==764,"T unexpected layout");
                        audit.write(reinterpret_cast<const char*>(body.data()),body.size());
                        if (!audit) throw std::runtime_error("T audit");
                    }
                    Stream stream(root);
                    stream.fill(desc);
                    require_ok("D StorePipelineStateDesc",stream.store(db.Get(),"P"+std::to_string(submitted)));
                    ++submitted;
                };
                if (!expanding) { store(g); return; }
                // Expand fixed states in memory without serializing shader blobs for each variant.
                asd_gc::require(g.RasterizerState.CullMode==D3D12_CULL_MODE_NONE &&
                    (!g.DepthStencilState.DepthEnable ||
                     (g.DSVFormat==DXGI_FORMAT_D24_UNORM_S8_UINT &&
                      g.DepthStencilState.DepthFunc==D3D12_COMPARISON_FUNC_LESS_EQUAL)),"T source state");
                for (auto cull : {D3D12_CULL_MODE_NONE,D3D12_CULL_MODE_BACK}) {
                    auto desc=g;
                    desc.RasterizerState.CullMode=cull;
                    if (!desc.DepthStencilState.DepthEnable) { store(desc); continue; }
                    for (auto depth : {DXGI_FORMAT_D24_UNORM_S8_UINT,DXGI_FORMAT_D32_FLOAT_S8X24_UINT}) {
                        desc.DSVFormat=depth;
                        for (auto cmp : {D3D12_COMPARISON_FUNC_LESS_EQUAL,D3D12_COMPARISON_FUNC_GREATER_EQUAL}) {
                            desc.DepthStencilState.DepthFunc=cmp;
                            store(desc);
                        }
                    }
                }
            },kind==BatchKind::normal || kind==BatchKind::linked);
    }
    asd_gc::require(reader.rest.empty(),"D batch trailing data");
    if (kind==BatchKind::linked) asd_gc::require(n==submitted,"U submissions");
    if (kind==BatchKind::matrix) std::printf("I validated raw roundtrips=%u\n",n);
    if (kind==BatchKind::merged) std::printf("S validated raw roundtrips=%u\n",n);
    if (expanding) asd_gc::require(submitted==4800,"T expanded count");
    std::printf("D IMPORT count=%u\n",submitted);
    return 0;
}
