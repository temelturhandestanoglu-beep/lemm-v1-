// Offline D3D12 producer and reader. One process per reference session.
// Public Windows C ABI headers supplied externally, no product hooks or game dependencies.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <dxgi1_2.h>
#include <d3d12.h>
#include <wchar.h>
#include <string.h>
#include "MochizukiNrApi.h"
#include "MochizukiNrControls.h"

#define REQUIRE(x) do { if (!(x)) return __LINE__; } while (false)
#define HRESULT_OK(x) REQUIRE(SUCCEEDED(x))
#define ABI_OK(x) REQUIRE((x)==MZ_NR_OK)
#define ENTRY extern "C" __declspec(dllexport) int
static_assert(sizeof(void*)==8 && sizeof(MochizukiNrControls)==624);
static_assert(offsetof(MochizukiNrInfo,frame_calls)==372);
static ID3D12Device *dev;
static ID3D12CommandQueue *queue;
static ID3D12CommandAllocator *allocator;
static ID3D12GraphicsCommandList *commands;
static ID3D12Fence *fence;
static HANDLE completed;
static HMODULE module;
static UINT64 counter;
static UINT width,height;
static void *session;
static MochizukiNrApi api;
static PFN_MochizukiNrGetInfo query;
static PFN_MochizukiNrGetFrameOrigin origin;
static PFN_MochizukiNrSetExposure exposure;
static MochizukiNrControls settings;
static ID3D12Resource *readback;
static const auto readable=D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;

struct Transfer {
    ID3D12Resource *texture,*upload;
    D3D12_PLACED_SUBRESOURCE_FOOTPRINT fp;
    UINT64 bytes;
    UINT row;
};
static Transfer color,flow;

static int buffer(ID3D12Resource **result,UINT64 size,bool cpuReads) {
    D3D12_HEAP_PROPERTIES hp={};
    hp.Type=cpuReads?D3D12_HEAP_TYPE_READBACK:D3D12_HEAP_TYPE_UPLOAD;
    D3D12_RESOURCE_DESC d={};
    d.Dimension=D3D12_RESOURCE_DIMENSION_BUFFER;
    d.Width=size;
    d.Height=d.DepthOrArraySize=d.MipLevels=d.SampleDesc.Count=1;
    d.Layout=D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
    auto state=cpuReads?D3D12_RESOURCE_STATE_COPY_DEST:D3D12_RESOURCE_STATE_GENERIC_READ;
    HRESULT_OK(dev->CreateCommittedResource(&hp,D3D12_HEAP_FLAG_NONE,&d,state,nullptr,
                                          IID_PPV_ARGS(result)));
    return 0;
}

static int surface(Transfer &s,DXGI_FORMAT format) {
    D3D12_HEAP_PROPERTIES hp={};
    hp.Type=D3D12_HEAP_TYPE_DEFAULT;
    D3D12_RESOURCE_DESC d={};
    d.Dimension=D3D12_RESOURCE_DIMENSION_TEXTURE2D;
    d.Width=width;
    d.Height=height;
    d.DepthOrArraySize=d.MipLevels=d.SampleDesc.Count=1;
    d.Format=format;
    HRESULT_OK(dev->CreateCommittedResource(&hp,D3D12_HEAP_FLAG_NONE,&d,readable,nullptr,
                                          IID_PPV_ARGS(&s.texture)));
    UINT64 row=0;
    dev->GetCopyableFootprints(&d,0,1,0,&s.fp,nullptr,&row,&s.bytes);
    REQUIRE(row==width*(format==DXGI_FORMAT_R32G32_FLOAT?8u:16u));
    s.row=(UINT)row;
    return buffer(&s.upload,s.bytes,false);
}

static void transition(ID3D12Resource *target,D3D12_RESOURCE_STATES a,D3D12_RESOURCE_STATES b) {
    D3D12_RESOURCE_BARRIER barrier={};
    barrier.Transition.pResource=target;
    barrier.Transition.StateBefore=a;
    barrier.Transition.StateAfter=b;
    commands->ResourceBarrier(1,&barrier);
}

static int upload(Transfer &s,const void *pixels) {
    BYTE *dst=nullptr;
    D3D12_RANGE none={};
    HRESULT_OK(s.upload->Map(0,&none,(void **)&dst));
    for (UINT y=0;y<height;++y)
        memcpy(dst+s.fp.Offset+y*s.fp.Footprint.RowPitch,(const BYTE*)pixels+y*s.row,s.row);
    s.upload->Unmap(0,nullptr);
    D3D12_TEXTURE_COPY_LOCATION a={},b={};
    a.pResource=s.upload;
    a.Type=D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
    a.PlacedFootprint=s.fp;
    b.pResource=s.texture;
    transition(s.texture,readable,D3D12_RESOURCE_STATE_COPY_DEST);
    commands->CopyTextureRegion(&b,0,0,0,&a,nullptr);
    transition(s.texture,D3D12_RESOURCE_STATE_COPY_DEST,readable);
    return 0;
}

// This is an offline recorder, never part of the interactive renderer.
static int submit() {
    HRESULT_OK(commands->Close());
    ID3D12CommandList *lists[]={commands};
    queue->ExecuteCommandLists(1,lists);
    HRESULT_OK(queue->Signal(fence,++counter));
    HRESULT_OK(fence->SetEventOnCompletion(counter,completed));
    REQUIRE(WaitForSingleObject(completed,120000)==WAIT_OBJECT_0);
    HRESULT_OK(dev->GetDeviceRemovedReason());
    HRESULT_OK(allocator->Reset());
    HRESULT_OK(commands->Reset(allocator,nullptr));
    return 0;
}

static int select_profile(PFN_MochizukiNrGetControlDefaults defaults) {
    REQUIRE(defaults);
    settings.struct_size=sizeof settings;
    ABI_OK(defaults(&settings));
    REQUIRE(settings.struct_size==sizeof settings);
    settings.renodx=settings.reno_nr_enabled=settings.apply_model=settings.linear_input=1;
    settings.optimized_layers=0;
    settings.reno_passes_mode=1;
    settings.reno_fast_method=4;
    settings.reno_fast_interleaved_passes=2;
    settings.reno_fast_interleaved_preset=2;
    settings.reno_fast_interleaved_depth=1;
    settings.reno_fast_sade=3;
    settings.reno_fast_strength=2.f;
    settings.reno_frame_reuse=0;
    return 0;
}

ENTRY gm_profile(const wchar_t *dll,void *controls) {
    REQUIRE(!module);
    HMODULE m=LoadLibraryExW(dll,nullptr,LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_SYSTEM32);
    REQUIRE(m);
    auto defaults=(PFN_MochizukiNrGetControlDefaults)GetProcAddress(m,"MochizukiNrGetControlDefaults");
    REQUIRE(!select_profile(defaults));
    memcpy(controls,&settings,sizeof settings);
    FreeLibrary(m);
    return 0;
}

ENTRY gm_begin(const wchar_t *dll,const wchar_t *assets,UINT w,UINT h,void *controls,UINT32 *adapter) {
    REQUIRE(!session && !module && w && h && w<=16384 && h<=16384);
    width=w;
    height=h;
    IDXGIFactory1 *factory=nullptr;
    HRESULT_OK(CreateDXGIFactory1(IID_PPV_ARGS(&factory)));
    for (UINT i=0;i<128 && !dev;++i) {
        IDXGIAdapter1 *gpu=nullptr;
        if (FAILED(factory->EnumAdapters1(i,&gpu))) break;
        DXGI_ADAPTER_DESC1 desc={};
        HRESULT_OK(gpu->GetDesc1(&desc));
        if (!(desc.Flags&3) && desc.VendorId==0x1002 && wcsstr(desc.Description,L"RX 9070 XT")) {
            HRESULT_OK(D3D12CreateDevice(gpu,D3D_FEATURE_LEVEL_12_0,IID_PPV_ARGS(&dev)));
            adapter[0]=desc.VendorId;
            adapter[1]=desc.DeviceId;
            adapter[2]=desc.AdapterLuid.LowPart;
            adapter[3]=desc.AdapterLuid.HighPart;
        }
        gpu->Release();
    }
    factory->Release();
    REQUIRE(dev);
    D3D12_COMMAND_QUEUE_DESC q={};
    HRESULT_OK(dev->CreateCommandQueue(&q,IID_PPV_ARGS(&queue)));
    HRESULT_OK(dev->CreateCommandAllocator(q.Type,IID_PPV_ARGS(&allocator)));
    HRESULT_OK(dev->CreateCommandList(0,q.Type,allocator,nullptr,IID_PPV_ARGS(&commands)));
    HRESULT_OK(dev->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&fence)));
    completed=CreateEventW(nullptr,FALSE,FALSE,nullptr);
    REQUIRE(completed && !surface(color,DXGI_FORMAT_R32G32B32A32_FLOAT));
    REQUIRE(!surface(flow,DXGI_FORMAT_R32G32_FLOAT));
    REQUIRE(!buffer(&readback,color.bytes,true));
    module=LoadLibraryExW(dll,nullptr,LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_SYSTEM32);
    REQUIRE(module);
    auto init=(decltype(&MochizukiNrGetApi))GetProcAddress(module,"MochizukiNrGetApi");
    auto defaults=(PFN_MochizukiNrGetControlDefaults)GetProcAddress(module,"MochizukiNrGetControlDefaults");
    auto apply=(PFN_MochizukiNrSetControls)GetProcAddress(module,"MochizukiNrSetControls");
    auto features=(PFN_MochizukiNrGetFeatures)GetProcAddress(module,"MochizukiNrGetFeatures");
    query=(PFN_MochizukiNrGetInfo)GetProcAddress(module,"MochizukiNrGetInfo");
    exposure=(PFN_MochizukiNrSetExposure)GetProcAddress(module,"MochizukiNrSetExposure");
    origin=(PFN_MochizukiNrGetFrameOrigin)GetProcAddress(module,"MochizukiNrGetFrameOrigin");
    REQUIRE(init && defaults && apply && query && exposure && origin && features &&
            (features() & MOCHIZUKI_NR_FEATURE_CURRENT_SILVER));
    api.struct_size=sizeof api;
    ABI_OK(init(MZ_NR_ABI_VERSION,&api));
    REQUIRE(api.abi_version==MZ_NR_ABI_VERSION && api.struct_size>=sizeof api && api.GetLastError);
    MochizukiNrCreateInfo create={sizeof create,dev,queue,assets,MZ_NR_CREATE_FLAG_ACO};
    ABI_OK(api.Create(&create,&session));
    ABI_OK(api.PrepareSession(session));
    REQUIRE(!select_profile(defaults));
    ABI_OK(apply(session,&settings));
    memcpy(controls,&settings,sizeof settings);
    return 0;
}

ENTRY gm_frame(UINT64 id,UINT32 reset,float ev,const float *rgba,const float *mv,float *pixels,UINT32 *metrics) {
    REQUIRE(session && id && ev>0);
    ABI_OK(exposure(session,ev));
    MochizukiNrFrameInfo f={};
    f.struct_size=sizeof f;
    f.session_id=GetCurrentProcessId();
    f.frame_id=id;
    f.list_generation=counter+1;
    f.command_list=commands;
    f.color_width=f.motion_width=width;
    f.color_height=f.motion_height=height;
    f.color=color.texture;
    f.motion=flow.texture;
    f.color_state=f.motion_state=readable;
    f.flags=MZ_NR_FRAME_FLAG_STRENGTH|MZ_NR_FRAME_FLAG_TEMPORAL|MZ_NR_FRAME_FLAG_INT4|
            MZ_NR_FRAME_FLAG_ORIGINAL_MODEL|MOCHIZUKI_NR_FRAME_FLAG_CHECK_SILVER;
    f.transfer_strength=f.color_strength=f.model_scale=1.f;
    f.motion_scale_x=f.motion_scale_y=1.f;
    f.passes=settings.reno_passes;
    f.reset=reset;
    MochizukiNrJob job={};
    const ULONGLONG start=GetTickCount64();
    for (;;) {
        job={};
        job.struct_size=sizeof job;
        int rc=api.PrepareFrame(session,&f,&job);
        if (rc==MZ_NR_OK) break;
        REQUIRE(rc==MZ_NR_UNAVAILABLE && counter==0 && !job.handle && GetTickCount64()-start<300000);
        Sleep(100);
    }
    REQUIRE(job.handle && job.private_output);
    REQUIRE(!upload(color,rgba) && !upload(flow,mv));
    ABI_OK(api.RecordInputs(session,job.handle,commands));
    REQUIRE(!submit());
    ABI_OK(api.EnqueueNetwork(session,job.handle,queue));
    char error[256]={};
    ABI_OK(api.GetLastError(error,sizeof error));
    REQUIRE(!error[0]);
    ABI_OK(api.RecordOutputs(session,job.handle,commands));
    auto *image=(ID3D12Resource*)job.private_output;
    D3D12_TEXTURE_COPY_LOCATION a={},b={};
    a.pResource=image;
    b.pResource=readback;
    b.Type=D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
    b.PlacedFootprint=color.fp;
    transition(image,readable,D3D12_RESOURCE_STATE_COPY_SOURCE);
    commands->CopyTextureRegion(&b,0,0,0,&a,nullptr);
    transition(image,D3D12_RESOURCE_STATE_COPY_SOURCE,readable);
    REQUIRE(!submit());
    MochizukiNrInfo info={};
    info.struct_size=sizeof info;
    ABI_OK(query(session,&info));
    MochizukiNrFrameOrigin src={};
    src.struct_size=sizeof src;
    ABI_OK(origin(session,job.handle,&src));
    REQUIRE(src.current_id==id && src.source_id==id && !src.age);
    REQUIRE(info.struct_size>=376 && !info.failed && !info.building && !info.experimental &&
            !info.motion_refused_dxgi && info.renodx_effective && info.network==0 &&
            info.optimized==1 && info.frame_calls && info.frame_w==width && info.frame_h==height);
    UINT32 values[]={info.struct_size,info.optimized,info.pass_path,info.depth_path,info.frame_calls,
                     info.model_w,info.model_h,info.history_consumed_pct,job.current_silver,
                     info.network_dispatches,info.network,info.experimental,info.renodx_effective};
    memcpy(metrics,values,sizeof values);
    BYTE *srcbytes=nullptr;
    HRESULT_OK(readback->Map(0,nullptr,(void**)&srcbytes));
    for (UINT y=0;y<height;++y)
        memcpy((BYTE*)pixels+y*color.row,srcbytes+color.fp.Offset+y*color.fp.Footprint.RowPitch,color.row);
    D3D12_RANGE empty={};
    readback->Unmap(0,&empty);
    ABI_OK(api.Retire(session,job.handle));
    return 0;
}

ENTRY gm_end() {
    REQUIRE(session);
    ABI_OK(api.Drain(session));
    ABI_OK(api.Destroy(session));
    session=nullptr;
    FreeLibrary(module);
    commands->Release();
    allocator->Release();
    color.upload->Release();
    color.texture->Release();
    flow.upload->Release();
    flow.texture->Release();
    readback->Release();
    fence->Release();
    queue->Release();
    dev->Release();
    CloseHandle(completed);
    return 0;
}
