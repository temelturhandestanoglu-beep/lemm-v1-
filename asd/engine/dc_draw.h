#pragma once
// Single WARP comparison frame for the DirectCraft source profile. Geometry,
// camera, 4x2 texture and output are generated locally. No game assets or files.
#include <windows.h>
#include <d3d12.h>
#include <wrl/client.h>
#include <cstring>
#include <cstdio>
#include <stdexcept>
#include <vector>

namespace dc_draw {
using Microsoft::WRL::ComPtr;
constexpr UINT Side=64, Pitch=4*Side, Bytes=Pitch*Side;
constexpr DXGI_FORMAT Color=DXGI_FORMAT_R8G8B8A8_UNORM;
static_assert(Pitch==D3D12_TEXTURE_DATA_PITCH_ALIGNMENT);

inline void ok(HRESULT hr,const char* operation) {
    if(FAILED(hr)) {
        std::fprintf(stderr,"DRAW_FAIL %s hr=%08lx\n",operation,static_cast<unsigned long>(hr));
        throw std::runtime_error(operation);
    }
}

// Both APIs draw into the same fixture. A generic program needs SetProgram
// on the list, whereas a legacy PSO can be supplied at list creation.
template<class Bind>
inline std::vector<unsigned char> render(ID3D12Device* device,ID3D12RootSignature* root,
                                         ID3D12PipelineState* pso,unsigned index,Bind bind,bool swapRootSlots=false) {
    if(!device || !root || index>=8) throw std::runtime_error("draw arguments");
    const UINT kind=index%4;
    const bool line=kind==0, overlay=kind==1, packed=kind==3;
    auto resource=[&](UINT width,UINT height,DXGI_FORMAT format,D3D12_HEAP_TYPE type,
                      D3D12_RESOURCE_FLAGS flags,D3D12_RESOURCE_STATES initial) {
        D3D12_HEAP_PROPERTIES heap{};
        heap.Type=type;
        heap.CreationNodeMask=heap.VisibleNodeMask=1;
        D3D12_RESOURCE_DESC desc{};
        const bool buffer=format==DXGI_FORMAT_UNKNOWN;
        desc.Dimension=buffer?D3D12_RESOURCE_DIMENSION_BUFFER:D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        desc.Layout=buffer?D3D12_TEXTURE_LAYOUT_ROW_MAJOR:D3D12_TEXTURE_LAYOUT_UNKNOWN;
        desc.Width=width;
        desc.Height=height;
        desc.MipLevels=desc.DepthOrArraySize=1;
        desc.SampleDesc.Count=1;
        desc.Format=format;
        desc.Flags=flags;
        D3D12_CLEAR_VALUE clear{};
        clear.Format=format;
        if (flags&D3D12_RESOURCE_FLAG_ALLOW_DEPTH_STENCIL) clear.DepthStencil.Depth=1.0f;
        const auto* optimized=(flags&(D3D12_RESOURCE_FLAG_ALLOW_DEPTH_STENCIL |
                                      D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET)) ? &clear : nullptr;
        ComPtr<ID3D12Resource> object;
        ok(device->CreateCommittedResource(&heap,D3D12_HEAP_FLAG_NONE,&desc,initial,optimized,
                                            IID_PPV_ARGS(&object)),"draw resource");
        return object;
    };
    auto target=resource(Side,Side,Color,D3D12_HEAP_TYPE_DEFAULT,
                         D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET,D3D12_RESOURCE_STATE_RENDER_TARGET);
    auto depth=resource(Side,Side,DXGI_FORMAT_D32_FLOAT,D3D12_HEAP_TYPE_DEFAULT,
                        D3D12_RESOURCE_FLAG_ALLOW_DEPTH_STENCIL,D3D12_RESOURCE_STATE_DEPTH_WRITE);
    auto atlas=resource(4,2,Color,D3D12_HEAP_TYPE_DEFAULT,
                        D3D12_RESOURCE_FLAG_NONE,D3D12_RESOURCE_STATE_COPY_DEST);
    auto input=resource(1024,1,DXGI_FORMAT_UNKNOWN,D3D12_HEAP_TYPE_UPLOAD,
                        D3D12_RESOURCE_FLAG_NONE,D3D12_RESOURCE_STATE_GENERIC_READ);
    auto output=resource(Bytes,1,DXGI_FORMAT_UNKNOWN,D3D12_HEAP_TYPE_READBACK,
                         D3D12_RESOURCE_FLAG_NONE,D3D12_RESOURCE_STATE_COPY_DEST);
    // Keep the readback mapping stable across submission. The CPU must not
    // dereference it until the queue's completion and device checks below.
    const D3D12_RANGE range{0,Bytes};
    void* readback=nullptr;
    ok(output->Map(0,&range,&readback),"map before draw");

    // CBV at 0, vertices at 256, texture rows at 512 and 768.
    struct Vertex { float xyz[3],normal[3],uv[2],color[4],ao; UINT material; };
    struct Packed { UINT pos,attrs; };
    static_assert(sizeof(Vertex)==56 && sizeof(Packed)==8);
    const int xy[3][2]={{-1,-1},{0,1},{1,-1}};
    const UINT pixels[8]={0xff2040ef,0xff40e020,0xffe03020,0xff20d0f0,
                          0xffd020f0,0xffe0e010,0xff404090,0xffb0a070};
    const float identity[16]={1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1};
    unsigned char upload[1024]{};
    std::memcpy(upload,identity,sizeof(identity));
    std::memcpy(upload+512,pixels,16);
    std::memcpy(upload+768,pixels+4,16);
    for(UINT i=0;i<3;++i) {
        if(packed) {
            // Each ten-bit position component has a bias of 512. Normal -Z,
            // no occlusion, fixed atlas tile and per-vertex UV corner.
            const Packed v{UINT(512+xy[i][0])|(UINT(512+xy[i][1])<<10)|(512u<<20),
                           (kind<<5)|(i<<8)};
            std::memcpy(upload+256+i*sizeof(v),&v,sizeof(v));
        } else {
            const float x=line?(i?0.75f:-0.75f):float(xy[i][0]);
            const float y=line?(1.0f/Side):float(xy[i][1]);
            const Vertex v{{x,y,0.5f},{0,0,-1},{0.5f,0.5f},{1,1,1,overlay?0.5f:1.0f},1,kind};
            std::memcpy(upload+256+i*sizeof(v),&v,sizeof(v));
        }
    }
    void* memory=nullptr;
    const D3D12_RANGE none{0,0};
    ok(input->Map(0,&none,&memory),"upload map");
    std::memcpy(memory,upload,sizeof(upload));
    input->Unmap(0,nullptr);

    auto view=[&](D3D12_DESCRIPTOR_HEAP_TYPE type) {
        D3D12_DESCRIPTOR_HEAP_DESC desc{};
        desc.Type=type;
        desc.NumDescriptors=1;
        if(type==D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV)
            desc.Flags=D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
        ComPtr<ID3D12DescriptorHeap> heap;
        ok(device->CreateDescriptorHeap(&desc,IID_PPV_ARGS(&heap)),"draw heap");
        return heap;
    };
    auto rt=view(D3D12_DESCRIPTOR_HEAP_TYPE_RTV);
    auto ds=view(D3D12_DESCRIPTOR_HEAP_TYPE_DSV);
    auto tex=view(D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV);
    const auto rtv=rt->GetCPUDescriptorHandleForHeapStart();
    const auto dsv=ds->GetCPUDescriptorHandleForHeapStart();
    device->CreateRenderTargetView(target.Get(),nullptr,rtv);
    device->CreateDepthStencilView(depth.Get(),nullptr,dsv);
    device->CreateShaderResourceView(atlas.Get(),nullptr,tex->GetCPUDescriptorHandleForHeapStart());

    ComPtr<ID3D12CommandQueue> queue;
    ComPtr<ID3D12CommandAllocator> allocator;
    ComPtr<ID3D12GraphicsCommandList> cmd;
    ComPtr<ID3D12Fence> fence;
    D3D12_COMMAND_QUEUE_DESC q{};
    ok(device->CreateCommandQueue(&q,IID_PPV_ARGS(&queue)),"draw queue");
    ok(device->CreateCommandAllocator(q.Type,IID_PPV_ARGS(&allocator)),"draw allocator");
    ok(device->CreateCommandList(0,q.Type,allocator.Get(),pso,IID_PPV_ARGS(&cmd)),"draw list");
    bind(cmd.Get());
    ok(device->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&fence)),"draw fence");
    auto barrier=[&](ID3D12Resource* obj,D3D12_RESOURCE_STATES before,D3D12_RESOURCE_STATES after) {
        D3D12_RESOURCE_BARRIER b{};
        b.Type=D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        b.Transition={obj,0,before,after};
        cmd->ResourceBarrier(1,&b);
    };
    D3D12_TEXTURE_COPY_LOCATION src{},dst{};
    src.pResource=input.Get();
    src.Type=D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
    src.PlacedFootprint={512,{Color,4,2,1,Pitch}};
    dst.pResource=atlas.Get();
    dst.Type=D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
    dst.SubresourceIndex=0;
    cmd->CopyTextureRegion(&dst,0,0,0,&src,nullptr);
    barrier(atlas.Get(),D3D12_RESOURCE_STATE_COPY_DEST,D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE);
    const float clear[4]{};
    cmd->ClearRenderTargetView(rtv,clear,0,nullptr);
    cmd->ClearDepthStencilView(dsv,D3D12_CLEAR_FLAG_DEPTH,1,0,0,nullptr);
    cmd->OMSetRenderTargets(1,&rtv,FALSE,&dsv);
    const D3D12_VIEWPORT viewport{0,0,Side,Side,0,1};
    const D3D12_RECT scissor{0,0,Side,Side};
    cmd->RSSetViewports(1,&viewport);
    cmd->RSSetScissorRects(1,&scissor);
    ID3D12DescriptorHeap* heaps[]={tex.Get()};
    cmd->SetDescriptorHeaps(1,heaps);
    cmd->SetGraphicsRootSignature(root);
    const auto base=input->GetGPUVirtualAddress();
    cmd->SetGraphicsRootConstantBufferView(swapRootSlots?1:0,base);
    cmd->SetGraphicsRootDescriptorTable(swapRootSlots?0:1,tex->GetGPUDescriptorHandleForHeapStart());
    const UINT stride=packed?sizeof(Packed):sizeof(Vertex);
    const D3D12_VERTEX_BUFFER_VIEW vb{base+256,3*stride,stride};
    cmd->IASetVertexBuffers(0,1,&vb);
    cmd->IASetPrimitiveTopology(line?D3D_PRIMITIVE_TOPOLOGY_LINELIST:D3D_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
    cmd->DrawInstanced(line?2:3,1,0,0);
    barrier(target.Get(),D3D12_RESOURCE_STATE_RENDER_TARGET,D3D12_RESOURCE_STATE_COPY_SOURCE);
    src.pResource=target.Get();
    src.Type=D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
    src.SubresourceIndex=0;
    dst.pResource=output.Get();
    dst.Type=D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
    dst.PlacedFootprint={0,{Color,Side,Side,1,Pitch}};
    cmd->CopyTextureRegion(&dst,0,0,0,&src,nullptr);
    ok(cmd->Close(),"draw close");
    ID3D12CommandList* lists[]={cmd.Get()};
    queue->ExecuteCommandLists(1,lists);
    // Synchronous readback only in this isolated test. No production frame loop.
    ok(queue->Signal(fence.Get(),1),"draw signal");
    const HANDLE event=CreateEventW(nullptr,FALSE,FALSE,nullptr);
    if(!event) throw std::runtime_error("draw event");
    const auto signal=fence->SetEventOnCompletion(1,event);
    if(FAILED(signal)) {
        CloseHandle(event);
        ok(signal,"draw signal event");
    }
    const auto status=WaitForSingleObject(event,15000);
    CloseHandle(event);
    if(status!=WAIT_OBJECT_0) throw std::runtime_error("draw wait");
    ok(device->GetDeviceRemovedReason(),"draw device removed");
    if(fence->GetCompletedValue()!=1) throw std::runtime_error("incomplete draw");
    std::vector<unsigned char> rgba(Bytes);
    std::memcpy(rgba.data(),readback,Bytes);
    output->Unmap(0,&none);
    ok(device->GetDeviceRemovedReason(),"draw completion");
    UINT covered=0;
    for(UINT i=0;i<Bytes;i+=4) {
        if(rgba[i] || rgba[i+1] || rgba[i+2]) ++covered;
    }
    if(covered<16 || ((line || index>=4) ? covered>512 : (covered<1024 || covered>3072))) {
        std::fprintf(stderr,"DRAW_COVERAGE index=%u rgb=%u alpha=%u first=%u\n",
                     index,covered,UINT(rgba[3]),UINT(rgba[0]));
        throw std::runtime_error("unexpected primitive coverage");
    }
    return rgba;
}

inline std::vector<unsigned char> draw(ID3D12Device* device,ID3D12RootSignature* root,
                                      ID3D12PipelineState* pso,unsigned index) {
    if(!pso) throw std::runtime_error("missing draw PSO");
    return render(device,root,pso,index,[](ID3D12GraphicsCommandList*){});
}
} // namespace dc_draw
