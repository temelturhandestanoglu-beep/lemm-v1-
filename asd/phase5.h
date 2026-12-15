#pragma once
// Independent, narrow reconstruction for the synthetic tier-3 test.
// The input is reflection from space0-only dense shaders, with no packaged
// binding metadata or hidden flags. No real application configuration is read.
struct EStage {
    D3D12_SHADER_VISIBILITY vis;
    ECounts counts;
};

asd_gc::Buffer e_serialize(bool compute, bool meshTier, const std::vector<EStage>& stages) {
    std::vector<D3D12_ROOT_PARAMETER1> params;
    std::array<D3D12_DESCRIPTOR_RANGE1,6> ranges{};
    size_t used=0;
    UINT flags = meshTier ? 0x300u : 0u;
    flags |= D3D12_ROOT_SIGNATURE_FLAG_DENY_GEOMETRY_SHADER_ROOT_ACCESS;
    flags |= compute ? 0x22u : D3D12_ROOT_SIGNATURE_FLAG_ALLOW_INPUT_ASSEMBLER_INPUT_LAYOUT;
    for (auto [vis,c] : stages) {
        if (!compute && !c.srv && !c.sampler && !c.uav && !c.cb)
            flags |= vis==D3D12_SHADER_VISIBILITY_PIXEL ? 0x20u : 0x2u;
        auto table = [&](D3D12_DESCRIPTOR_RANGE_TYPE type, UINT capacity, UINT volatility) {
            auto& range = ranges.at(used++);
            range = {type,capacity,0,0,static_cast<D3D12_DESCRIPTOR_RANGE_FLAGS>(volatility),
                     D3D12_DESCRIPTOR_RANGE_OFFSET_APPEND};
            D3D12_ROOT_PARAMETER1 p{};
            p.ParameterType=D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
            p.ShaderVisibility=vis;
            p.DescriptorTable={1,&range};
            params.push_back(p);
        };
        if (c.srv) table(D3D12_DESCRIPTOR_RANGE_TYPE_SRV,64,5);
        if (c.sampler) table(D3D12_DESCRIPTOR_RANGE_TYPE_SAMPLER,32,1);
        if (c.uav) table(D3D12_DESCRIPTOR_RANGE_TYPE_UAV,16,3);
    }
    for (auto [vis,c] : stages) {
        for (unsigned i=0;i<c.cb;++i) {
            D3D12_ROOT_PARAMETER1 p{};
            p.ParameterType=D3D12_ROOT_PARAMETER_TYPE_CBV;
            p.ShaderVisibility=vis;
            p.Descriptor={i,0,D3D12_ROOT_DESCRIPTOR_FLAG_DATA_STATIC};
            params.push_back(p);
        }
    }
    D3D12_STATIC_SAMPLER_DESC samplers[6]{};
    UINT index=0;
    for (auto filter : {D3D12_FILTER_MIN_MAG_MIP_POINT,D3D12_FILTER_MIN_MAG_LINEAR_MIP_POINT,
                        D3D12_FILTER_MIN_MAG_MIP_LINEAR}) {
        for (auto address : {D3D12_TEXTURE_ADDRESS_MODE_WRAP,D3D12_TEXTURE_ADDRESS_MODE_CLAMP}) {
            auto& s=samplers[index];
            s.Filter=filter;
            s.AddressU=s.AddressV=s.AddressW=address;
            s.MaxAnisotropy=1;
            s.ComparisonFunc=D3D12_COMPARISON_FUNC_NEVER;
            s.MaxLOD=D3D12_FLOAT32_MAX;
            s.ShaderRegister=index++;
            s.RegisterSpace=1000;
        }
    }
    D3D12_VERSIONED_ROOT_SIGNATURE_DESC desc{};
    desc.Version=D3D_ROOT_SIGNATURE_VERSION_1_1;
    desc.Desc_1_1={static_cast<UINT>(params.size()),params.data(),6,samplers,
                   static_cast<D3D12_ROOT_SIGNATURE_FLAGS>(flags)};
    ComPtr<ID3DBlob> result, errors;
    auto hr=D3D12SerializeVersionedRootSignature(&desc,&result,&errors);
    if (FAILED(hr) && errors)
        std::printf("E serialize %.*s\n",int(errors->GetBufferSize()),(const char*)errors->GetBufferPointer());
    require_ok("E serialize",hr);
    const auto* first=static_cast<const unsigned char*>(result->GetBufferPointer());
    return {first,first+result->GetBufferSize()};
}

int e_infer(const fs::path& dll) {
    EReflect reflect(dll);
    for (auto name: {"e-invalid.bin","e-hole.bin","e-ps0.bin"}) {
        auto bytes=load_shader_blob(name);
        try { (void)reflect.read(bytes,'c'); }
        catch (const std::exception& e) {
            std::printf("E REJECT %s %s\n",name,e.what());
            continue;
        }
        throw std::runtime_error("E accepted unsupported bindings/stage");
    }
    for (int id=0; id<32; ++id) {
        std::vector<EStage> stages;
        auto add=[&](char stage,D3D12_SHADER_VISIBILITY vis) {
            auto name=std::string("e-")+stage+"s"+std::to_string(id%16)+".bin";
            auto c=reflect.read(load_shader_blob(name),stage);
            std::printf("E REFLECT %d %c %u %u %u %u\n",id,stage,c.srv,c.sampler,c.uav,c.cb);
            stages.push_back({vis,c});
        };
        if (id<16) {
            add('p',D3D12_SHADER_VISIBILITY_PIXEL);
            add('v',D3D12_SHADER_VISIBILITY_VERTEX);
        } else add('c',D3D12_SHADER_VISIBILITY_ALL);
        for (bool mesh : {true,false}) {
            auto blob=e_serialize(id>=16,mesh,stages);
            auto path=std::string("shaders/e-")+(mesh?"guess":"alt")+std::to_string(id)+".rs";
            if (fs::exists(path)) throw std::runtime_error("stale root file");
            std::ofstream f(path,std::ios::binary);
            f.write(reinterpret_cast<const char*>(blob.data()),blob.size());
            f.close();
            if (!f) throw std::runtime_error("failed to save root");
        }
    }
    return 0;
}

int e_compute(const std::string& mode,const fs::path& path) {
    bool capture=mode=="ref";
    if (!capture && mode!="guess" && mode!="alt") throw std::runtime_error("invalid root choice");
    auto app=c_desc();
    ComPtr<ID3D12ApplicationIdentity> id;
    ComPtr<ID3D12Device2> device;
    ComPtr<ID3D12StateObjectDatabase> db;
    if (capture) {
        require_ok("E identity",D3D12GetInterface(CLSID_D3D12ApplicationIdentity,IID_PPV_ARGS(&id)));
        require_ok("E set",id->SetApplicationIdentity(&app,c_id));
        device=warp();
    } else {
        db=open_db(path,true);
        ComPtr<ID3D12StateObjectDatabase1> ext;
        require_ok("Database1",db.As(&ext));
        require_ok("E set",ext->SetApplicationDesc1(&app,c_id));
    }
    for (int i=0;i<16;++i) {
        Case item;
        item.compute=true;
        item.cs=load_shader_blob("e-cs"+std::to_string(i)+".bin");
        item.root=load_shader_blob("e-"+mode+std::to_string(i+16)+".rs");
        item.c.CS={item.cs.data(),item.cs.size()};
        if (capture) {
            require_ok("E root",device->CreateRootSignature(0,item.root.data(),item.root.size(),
                                                           IID_PPV_ARGS(&item.signature)));
            item.c.pRootSignature=item.signature.Get();
            ComPtr<ID3D12PipelineState> state;
            require_ok("E CreateComputePipelineState",device->CreateComputePipelineState(&item.c,IID_PPV_ARGS(&state)));
        } else {
            gc_roundtrip(item,nullptr,[&](const auto& c,Bytes root) {
                Stream stream(root);
                stream.fill(c);
                require_ok("E StorePipelineStateDesc",stream.store(db.Get(),"C"+std::to_string(i)));
            },[](const auto&,Bytes){throw std::runtime_error("E unexpected G");});
        }
    }
    std::printf("E COMPUTE %s count=16\n",mode.c_str());
    return 0;
}
