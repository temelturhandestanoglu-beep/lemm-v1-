// Offline, optional second guide. No readback, fence or queue operations inside this pass.
#pragma once

struct GpuCamera
{
    ComPtr<ID3D12RootSignature> root;
    ComPtr<ID3D12PipelineState> fit, select;
    ComPtr<ID3D12Resource> model, output, previous;
    ComPtr<ID3D12DescriptorHeap> heap;
    UINT w=0, h=0;
    bool havePrevious=false;

    void Setup(Extracted::Flow& ctx, const std::string& directory)
    {
        w=ctx.width; h=ctx.height;
        auto d=ctx.device.Get();
        previous=ctx.Texture(ctx.format,D3D12_RESOURCE_FLAG_NONE);
        output=ctx.Texture(DXGI_FORMAT_R16G16_FLOAT,D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS);
        D3D12_HEAP_PROPERTIES hp {};
        hp.Type=D3D12_HEAP_TYPE_DEFAULT;
        D3D12_RESOURCE_DESC desc {};
        desc.Dimension=D3D12_RESOURCE_DIMENSION_BUFFER;
        desc.Layout=D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        desc.Width=256;
        desc.Height=desc.DepthOrArraySize=desc.MipLevels=desc.SampleDesc.Count=1;
        desc.Flags=D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
        Check(d->CreateCommittedResource(&hp,D3D12_HEAP_FLAG_NONE,&desc,D3D12_RESOURCE_STATE_UNORDERED_ACCESS,
                                         nullptr,IID_PPV_ARGS(&model)),"model");
        D3D12_DESCRIPTOR_RANGE ranges[]={{D3D12_DESCRIPTOR_RANGE_TYPE_SRV,3,0,0,0},
                                         {D3D12_DESCRIPTOR_RANGE_TYPE_UAV,1,1,0,3}};
        D3D12_ROOT_PARAMETER args[3] {};
        args[0].ParameterType=D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
        args[0].DescriptorTable={2,ranges};
        args[1].ParameterType=D3D12_ROOT_PARAMETER_TYPE_UAV;
        args[1].Descriptor={0,0};
        args[2].ParameterType=D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS;
        args[2].Constants={0,0,4};
        D3D12_ROOT_SIGNATURE_DESC spec {};
        spec.NumParameters=3;
        spec.pParameters=args;
        ComPtr<ID3DBlob> sig;
        Check(D3D12SerializeRootSignature(&spec,D3D_ROOT_SIGNATURE_VERSION_1,&sig,nullptr),"serialize");
        Check(d->CreateRootSignature(0,sig->GetBufferPointer(),sig->GetBufferSize(),IID_PPV_ARGS(&root)),"camera root");
        auto compile=[&](const char* name, ComPtr<ID3D12PipelineState>& pso)
        {
            std::ifstream file(directory+"/"+name+".dxil",std::ios::binary);
            std::vector<char> code((std::istreambuf_iterator<char>(file)),std::istreambuf_iterator<char>());
            D3D12_COMPUTE_PIPELINE_STATE_DESC pd {};
            pd.pRootSignature=root.Get();
            pd.CS={code.data(),code.size()};
            Check(d->CreateComputePipelineState(&pd,IID_PPV_ARGS(&pso)),name);
        };
        compile("Fit",fit); compile("Select",select);
        D3D12_DESCRIPTOR_HEAP_DESC hd {D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV,4,
                                       D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE,0};
        Check(d->CreateDescriptorHeap(&hd,IID_PPV_ARGS(&heap)),"camera heap");
        auto slot=heap->GetCPUDescriptorHandleForHeapStart();
        for (auto src : {ctx.motion.Get(),ctx.input.Get(),previous.Get()})
        {
            d->CreateShaderResourceView(src,nullptr,slot);
            slot.ptr+=d->GetDescriptorHandleIncrementSize(hd.Type);
        }
        d->CreateUnorderedAccessView(output.Get(),nullptr,nullptr,slot);
    }

    bool Record(Extracted::Flow& ctx,bool enabled,bool reset)
    {
        if (!enabled) { havePrevious=false; return false; }
        auto cmd=ctx.cmd.Get();
        const auto read=D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
        const auto common=D3D12_RESOURCE_STATE_COMMON;
        bool active=havePrevious && !reset;
        if (active)
        {
            Barrier(cmd,previous.Get(),common,read);
            Barrier(cmd,output.Get(),common,D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
            ID3D12DescriptorHeap* heaps[]={heap.Get()};
            cmd->SetDescriptorHeaps(1,heaps);
            cmd->SetComputeRootSignature(root.Get());
            cmd->SetComputeRootDescriptorTable(0,heap->GetGPUDescriptorHandleForHeapStart());
            cmd->SetComputeRootUnorderedAccessView(1,model->GetGPUVirtualAddress());
            struct {UINT w,h,reset; float focal;} params {w,h,resetFit?1u:0u,float(w*.5/std::tan(35.*3.141592653589793/180.)*1.15)};
            cmd->SetComputeRoot32BitConstants(2,4,&params,0);
            cmd->SetPipelineState(fit.Get());
            cmd->Dispatch(1,1,1);
            D3D12_RESOURCE_BARRIER sync {};
            sync.Type=D3D12_RESOURCE_BARRIER_TYPE_UAV;
            sync.UAV.pResource=model.Get();
            cmd->ResourceBarrier(1,&sync);
            cmd->SetPipelineState(select.Get());
            cmd->Dispatch((w+7)/8,(h+7)/8,1);
            cmd->ResourceBarrier(1,&sync);
            Barrier(cmd,output.Get(),D3D12_RESOURCE_STATE_UNORDERED_ACCESS,common);
            Barrier(cmd,previous.Get(),read,common);
        }
        resetFit=!active;
        Barrier(cmd,ctx.input.Get(),read,D3D12_RESOURCE_STATE_COPY_SOURCE);
        Barrier(cmd,previous.Get(),common,D3D12_RESOURCE_STATE_COPY_DEST);
        cmd->CopyResource(previous.Get(),ctx.input.Get());
        Barrier(cmd,previous.Get(),D3D12_RESOURCE_STATE_COPY_DEST,common);
        Barrier(cmd,ctx.input.Get(),D3D12_RESOURCE_STATE_COPY_SOURCE,read);
        havePrevious=true;
        return active;
    }

    bool resetFit=true;
};
