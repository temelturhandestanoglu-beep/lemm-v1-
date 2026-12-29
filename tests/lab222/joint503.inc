// Test-only paired dispatches. Both PSOs must exist before the first command.
// Production filters and the separate fallback keep their original programs.
bool joined=false, jointHistory=false, forceSeparate=false, injectFailure=false, jointFailed=false;
Microsoft::WRL::ComPtr<ID3D12RootSignature> jointRoot;
Microsoft::WRL::ComPtr<ID3D12DescriptorHeap> jointHeap;
Microsoft::WRL::ComPtr<ID3D12PipelineState> jointPipeline, jointPrepare;
// Disjoint tables for Prepare and Filter in every in-flight slot.
static constexpr UINT jointInputs=10, jointOutputs=5, jointViews=jointInputs+jointOutputs;

bool PrepareJoint()
{
    if (jointFailed) return false;
    if (jointPipeline && jointPrepare) return true;
    try
    {
        D3D12_DESCRIPTOR_RANGE ranges[] = {
            { D3D12_DESCRIPTOR_RANGE_TYPE_SRV, jointInputs, 0, 0, 0 },
            { D3D12_DESCRIPTOR_RANGE_TYPE_UAV, jointOutputs, 0, 0, jointInputs } };
        D3D12_ROOT_PARAMETER params[2] {};
        params[0].ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        params[0].DescriptorTable = { 2, ranges };
        params[1].ParameterType = D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        params[1].Constants = { 0, 0, 16 };
        D3D12_STATIC_SAMPLER_DESC sampler {};
        sampler.Filter = D3D12_FILTER_MIN_MAG_LINEAR_MIP_POINT;
        sampler.AddressU = sampler.AddressV = sampler.AddressW = D3D12_TEXTURE_ADDRESS_MODE_CLAMP;
        sampler.MaxLOD = D3D12_FLOAT32_MAX;
        D3D12_ROOT_SIGNATURE_DESC rd {};
        rd.NumParameters=2;
        rd.pParameters=params;
        rd.NumStaticSamplers=1;
        rd.pStaticSamplers=&sampler;
        Microsoft::WRL::ComPtr<ID3DBlob> b, errors;
        Check(D3D12SerializeRootSignature(&rd,D3D_ROOT_SIGNATURE_VERSION_1,&b,&errors));
        Check(device->CreateRootSignature(0,b->GetBufferPointer(),b->GetBufferSize(),IID_PPV_ARGS(&jointRoot)));
        D3D12_DESCRIPTOR_HEAP_DESC hd {};
        hd.Type=D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
        hd.NumDescriptors=kSets*2*jointViews;
        hd.Flags=D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
        Check(device->CreateDescriptorHeap(&hd,IID_PPV_ARGS(&jointHeap)));
        if (injectFailure) throw std::bad_alloc();
        D3D12_COMPUTE_PIPELINE_STATE_DESC pd {};
        pd.pRootSignature=jointRoot.Get();
#ifdef LEMMY_GUARD_DXBC
        pd.CS={ReferenceDxbc::JoinedPrepare,sizeof(ReferenceDxbc::JoinedPrepare)};
#else
        Check(D3DCompile(JointShader,sizeof(JointShader)-1,"joint test",nullptr,nullptr,"Prepare","cs_5_0",0,0,&b,&errors));
        pd.CS={b->GetBufferPointer(),b->GetBufferSize()};
#endif
        Check(device->CreateComputePipelineState(&pd,IID_PPV_ARGS(&jointPrepare)));
#ifdef LEMMY_GUARD_DXBC
        pd.CS={ReferenceDxbc::JoinedFilter,sizeof(ReferenceDxbc::JoinedFilter)};
#else
        Check(D3DCompile(JointShader,sizeof(JointShader)-1,"joint test",nullptr,nullptr,"Filter","cs_5_0",0,0,&b,&errors));
        pd.CS={b->GetBufferPointer(),b->GetBufferSize()};
#endif
        Check(device->CreateComputePipelineState(&pd,IID_PPV_ARGS(&jointPipeline)));
        return true;
    }
    catch(const std::exception&)
    {
        jointFailed=true;
        return false; // No command recorded yet. The two original passes can still run.
    }
}

template<class Params>
void RecordJoint(ID3D12GraphicsCommandList* c, const Frame& f, ID3D12Resource* result, const Params& k, bool first)
{
    const auto read=D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE, write=D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
    const UINT stride=device->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
    auto cpu=jointHeap->GetCPUDescriptorHandleForHeapStart();
    auto gpu=jointHeap->GetGPUDescriptorHandleForHeapStart();
    const UINT base=(2*set+UINT(!first))*jointViews;
    cpu.ptr+=SIZE_T(base)*stride;
    gpu.ptr+=UINT64(base)*stride;
    UINT index=0;
    for(auto* r : { f.colour, result, f.motion, textures[LastIn].Get(), textures[LastEdit].Get(),
                    textures[NextIn].Get(), textures[Change].Get(), f.depth, ghost.last.Get(), ghost.next.Get() })
    {
        D3D12_SHADER_RESOURCE_VIEW_DESC v {};
        v.Format=r==f.depth?ghost.depthFormat:ReadFormat(r->GetDesc().Format);
        v.ViewDimension=D3D12_SRV_DIMENSION_TEXTURE2D;
        v.Shader4ComponentMapping=D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
        v.Texture2D.MipLevels=1;
        const bool used=first ? (index<4 || index==7 || index==8) : (index<7 || index==9);
        device->CreateShaderResourceView(used?r:nullptr,&v,cpu);
        cpu.ptr+=stride;
        ++index;
    }
    index=0;
    for(auto* r : { textures[Output].Get(), textures[NextEdit].Get(), textures[NextIn].Get(),
                    textures[Change].Get(), ghost.next.Get() })
    {
        D3D12_UNORDERED_ACCESS_VIEW_DESC v {};
        v.Format=r->GetDesc().Format;
        v.ViewDimension=D3D12_UAV_DIMENSION_TEXTURE2D;
        device->CreateUnorderedAccessView((first==(index>=2))?r:nullptr,nullptr,&v,cpu);
        cpu.ptr+=stride;
        ++index;
    }
    static_assert(sizeof(k)==12*sizeof(UINT));
    UINT data[16] {};
    std::memcpy(data,&k,sizeof(k));
    data[12]=ghost.dw;
    data[13]=ghost.dh;
    const bool direct=ghost.dw==k.w && ghost.dh==k.h && k.mvW==k.w && k.mvH==k.h;
    data[14]=UINT(jointHistory)|(UINT(direct)<<1);
    data[15]=UINT(ghost.reverse);
    if(first)
    {
        Barrier(c,f.depth,f.depthState,read);
        Barrier(c,ghost.next.Get(),read,write);
    }
    auto hh=jointHeap.Get();
    c->SetDescriptorHeaps(1,&hh);
    c->SetComputeRootSignature(jointRoot.Get());
    c->SetComputeRootDescriptorTable(0,gpu);
    c->SetComputeRoot32BitConstants(1,16,data,0);
    c->SetPipelineState(first?jointPrepare.Get():jointPipeline.Get());
    ++dispatches;
    const UINT width=first?k.w:ghost.outputW, height=first?k.h:ghost.outputH;
    c->Dispatch((width+7)/8,(height+7)/8,1);
    if(first)
    {
        Barrier(c,ghost.next.Get(),write,read);
        Barrier(c,f.depth,read,f.depthState);
    }
}
