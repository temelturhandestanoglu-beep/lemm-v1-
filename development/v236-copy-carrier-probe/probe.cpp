#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d12.h>
#include <dxgi1_6.h>
#include <wrl/client.h>
#include <tlhelp32.h>
#include <array>
#include <vector>
#include <filesystem>
#include <fstream>
#include <string>
#include <stdexcept>
#include <cstdio>
#include <cstring>
#include "carrier_api.h"
#include "host_contract.h"
#include "host_import_scope.h"
#include "sdk/nvngx/nvsdk_ngx.h"
#include "sdk/upscalers/include/ffx_upscale.h"
#include "sdk/api/include/dx12/ffx_api_dx12.h"
using Microsoft::WRL::ComPtr;
namespace fs=std::filesystem;
constexpr unsigned W=32,H=24;
const char* stage="entry";
void Require(bool v,const char* message) {if(!v)throw std::runtime_error(message);}
void Check(HRESULT h,const char* op) {if(FAILED(h)){std::printf("LEMMY_COPY_PROBE {\"event\":\"hresult\",\"op\":\"%s\",\"value\":%ld}\n",op,h);throw std::runtime_error(op);}}
void Stage(const char* name) {stage=name;std::printf("LEMMY_COPY_PROBE {\"event\":\"stage\",\"name\":\"%s\"}\n",name);std::fflush(stdout);}
template<class T>T Proc(HMODULE m,const char* name) {auto p=GetProcAddress(m,name);Require(p!=nullptr,name);return reinterpret_cast<T>(p);}
void Barrier(ID3D12GraphicsCommandList* l,ID3D12Resource* r,D3D12_RESOURCE_STATES a,D3D12_RESOURCE_STATES b) {
    if(a==b)return;D3D12_RESOURCE_BARRIER v{};v.Type=D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
    v.Transition={r,D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES,a,b};l->ResourceBarrier(1,&v);
}
std::vector<unsigned char> Pattern(unsigned seed) {
    // Literal finite half-float words, no shader/float conversion in the oracle.
    constexpr unsigned short v[]={0x0000,0x3400,0x3800,0x3a00,0x3c00,0x3bff};
    std::vector<unsigned char> out(W*H*8);
    for(unsigned y=0;y<H;++y)for(unsigned x=0;x<W;++x)for(unsigned c=0;c<4;++c) {
        const auto half=v[(x+3*y+2*c+seed)%6];const auto i=((y*W+x)*4+c)*2;
        out[i]=static_cast<unsigned char>(half);out[i+1]=static_cast<unsigned char>(half>>8);
    }return out;
}
struct Gpu {
    ComPtr<IDXGIFactory4> factory;ComPtr<ID3D12Device> device;
    ComPtr<ID3D12CommandQueue> queue;ComPtr<ID3D12CommandAllocator> allocator;
    ComPtr<ID3D12GraphicsCommandList> list;ComPtr<ID3D12Fence> fence;
    HANDLE event=nullptr;UINT64 serial=0;
    void Init() {
        Check(CreateDXGIFactory2(0,IID_PPV_ARGS(&factory)),"CreateDXGIFactory2");
        ComPtr<IDXGIAdapter> warp;Check(factory->EnumWarpAdapter(IID_PPV_ARGS(&warp)),"EnumWarpAdapter");
        Check(D3D12CreateDevice(warp.Get(),D3D_FEATURE_LEVEL_11_0,IID_PPV_ARGS(&device)),"D3D12CreateDevice(WARP)");
        D3D12_COMMAND_QUEUE_DESC q{};q.Type=D3D12_COMMAND_LIST_TYPE_DIRECT;
        Check(device->CreateCommandQueue(&q,IID_PPV_ARGS(&queue)),"CreateCommandQueue");
        Check(device->CreateCommandAllocator(q.Type,IID_PPV_ARGS(&allocator)),"CreateCommandAllocator");
        Check(device->CreateCommandList(0,q.Type,allocator.Get(),nullptr,IID_PPV_ARGS(&list)),"CreateCommandList");
        Check(list->Close(),"initial close");Check(device->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&fence)),"CreateFence");
        event=CreateEventW(nullptr,FALSE,FALSE,nullptr);Require(event!=nullptr,"CreateEvent");
    }
    void Begin() {Check(allocator->Reset(),"allocator reset");Check(list->Reset(allocator.Get(),nullptr),"list reset");}
    void Submit() {
        Check(list->Close(),"list close");ID3D12CommandList* ls[]={list.Get()};queue->ExecuteCommandLists(1,ls);
        Check(queue->Signal(fence.Get(),++serial),"queue signal");Check(fence->SetEventOnCompletion(serial,event),"fence event");
        Require(WaitForSingleObject(event,10000)==WAIT_OBJECT_0,"fence timeout");
        Require(fence->GetCompletedValue()!=UINT64_MAX&&fence->GetCompletedValue()>=serial,"fence not completed");
    }
    ComPtr<ID3D12Resource> Buffer(UINT64 bytes,D3D12_HEAP_TYPE heap,D3D12_RESOURCE_STATES state) {
        D3D12_HEAP_PROPERTIES p{};p.Type=heap;
        D3D12_RESOURCE_DESC d{};d.Dimension=D3D12_RESOURCE_DIMENSION_BUFFER;d.Width=bytes;d.Height=1;d.DepthOrArraySize=1;d.MipLevels=1;
        d.SampleDesc.Count=1;d.Layout=D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        ComPtr<ID3D12Resource> r;Check(device->CreateCommittedResource(&p,D3D12_HEAP_FLAG_NONE,&d,state,nullptr,IID_PPV_ARGS(&r)),"buffer create");return r;
    }
    ComPtr<ID3D12Resource> Texture(unsigned w,unsigned h,DXGI_FORMAT fmt,unsigned pixelBytes,const std::vector<unsigned char>& data,D3D12_RESOURCE_STATES state) {
        Require(data.size()==static_cast<size_t>(w)*h*pixelBytes,"texture fixture size");
        D3D12_HEAP_PROPERTIES p{};p.Type=D3D12_HEAP_TYPE_DEFAULT;
        D3D12_RESOURCE_DESC d{};d.Dimension=D3D12_RESOURCE_DIMENSION_TEXTURE2D;d.Width=w;d.Height=h;d.DepthOrArraySize=1;d.MipLevels=1;
        d.Format=fmt;d.SampleDesc.Count=1;d.Flags=D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
        ComPtr<ID3D12Resource> r;Check(device->CreateCommittedResource(&p,D3D12_HEAP_FLAG_NONE,&d,D3D12_RESOURCE_STATE_COPY_DEST,nullptr,IID_PPV_ARGS(&r)),"texture create");
        D3D12_PLACED_SUBRESOURCE_FOOTPRINT footprint{};UINT rows=0;UINT64 rowBytes=0,total=0;
        device->GetCopyableFootprints(&d,0,1,0,&footprint,&rows,&rowBytes,&total);
        auto upload=Buffer(total,D3D12_HEAP_TYPE_UPLOAD,D3D12_RESOURCE_STATE_GENERIC_READ);
        unsigned char* map=nullptr;D3D12_RANGE empty{};Check(upload->Map(0,&empty,reinterpret_cast<void**>(&map)),"upload map");
        for(unsigned y=0;y<h;++y)std::memcpy(map+footprint.Offset+y*footprint.Footprint.RowPitch,data.data()+size_t(y)*w*pixelBytes,size_t(w)*pixelBytes);
        upload->Unmap(0,nullptr);Begin();
        D3D12_TEXTURE_COPY_LOCATION from{},to{};from.pResource=upload.Get();from.Type=D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;from.PlacedFootprint=footprint;
        to.pResource=r.Get();to.Type=D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;list->CopyTextureRegion(&to,0,0,0,&from,nullptr);
        Barrier(list.Get(),r.Get(),D3D12_RESOURCE_STATE_COPY_DEST,state);Submit();return r;
    }
    void VerifyOutput(ID3D12Resource* target,const std::vector<unsigned char>& expected,const char* name) {
        const auto d=target->GetDesc();D3D12_PLACED_SUBRESOURCE_FOOTPRINT fp{};UINT rows=0;UINT64 rowBytes=0,total=0;
        device->GetCopyableFootprints(&d,0,1,0,&fp,&rows,&rowBytes,&total);
        auto read=Buffer(total,D3D12_HEAP_TYPE_READBACK,D3D12_RESOURCE_STATE_COPY_DEST);
        Barrier(list.Get(),target,D3D12_RESOURCE_STATE_UNORDERED_ACCESS,D3D12_RESOURCE_STATE_COPY_SOURCE);
        D3D12_TEXTURE_COPY_LOCATION from{},to{};from.pResource=target;from.Type=D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        to.pResource=read.Get();to.Type=D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;to.PlacedFootprint=fp;
        list->CopyTextureRegion(&to,0,0,0,&from,nullptr);
        Barrier(list.Get(),target,D3D12_RESOURCE_STATE_COPY_SOURCE,D3D12_RESOURCE_STATE_UNORDERED_ACCESS);Submit();
        unsigned char* p=nullptr;D3D12_RANGE range{0,static_cast<SIZE_T>(total)};Check(read->Map(0,&range,reinterpret_cast<void**>(&p)),"readback map");
        bool equal=true;for(unsigned y=0;y<H;++y)if(std::memcmp(p+fp.Offset+y*fp.Footprint.RowPitch,expected.data()+size_t(y)*W*8,W*8))equal=false;
        D3D12_RANGE none{};read->Unmap(0,&none);
        std::printf("LEMMY_COPY_PROBE {\"event\":\"gpu_copy\",\"case\":\"%s\",\"byte_equal\":%s,\"fence_complete\":true,\"fence\":%llu}\n",name,equal?"true":"false",serial);
        Require(equal,"GPU output differs from exact source bytes");
    }
    void FirstPresent() {
        WNDCLASSW wc{};wc.lpfnWndProc=DefWindowProcW;wc.hInstance=GetModuleHandleW(nullptr);wc.lpszClassName=L"LemmyFfxCopyProbe";
        Require(RegisterClassW(&wc)!=0,"RegisterClass");
        HWND window=CreateWindowExW(0,wc.lpszClassName,L"Lemmylevni copy probe",WS_OVERLAPPEDWINDOW,0,0,64,64,nullptr,nullptr,wc.hInstance,nullptr);
        Require(window!=nullptr,"CreateWindow");
        DXGI_SWAP_CHAIN_DESC1 desc{};desc.Width=64;desc.Height=64;desc.Format=DXGI_FORMAT_R8G8B8A8_UNORM;desc.SampleDesc.Count=1;
        desc.BufferUsage=DXGI_USAGE_RENDER_TARGET_OUTPUT;desc.BufferCount=2;desc.SwapEffect=DXGI_SWAP_EFFECT_FLIP_DISCARD;
        ComPtr<IDXGISwapChain1> chain;Check(factory->CreateSwapChainForHwnd(queue.Get(),window,&desc,nullptr,nullptr,&chain),"CreateSwapChainForHwnd");
        const auto result=chain->Present(0,0);Check(result,"first Present");
        std::printf("LEMMY_COPY_PROBE {\"event\":\"first_present\",\"hresult\":%ld,\"software_adapter\":true}\n",result);
        // The host may keep the observed swapchain/window alive; retain it for this short process.
        chain.Detach();
    }
};
struct Module {
    HMODULE module=nullptr;std::array<unsigned char,24> createBefore{},dispatchBefore{};FARPROC rawCreate=nullptr,rawDispatch=nullptr;
    PfnFfxCreateContext create=nullptr;PfnFfxDestroyContext destroy=nullptr;PfnFfxDispatch dispatch=nullptr;PfnFfxQuery query=nullptr;
    LemmyFfxCopyBindFn bind=nullptr;LemmyFfxCopyObserveFn observe=nullptr;
    void Resolve() {
        create=Proc<PfnFfxCreateContext>(module,"ffxCreateContext");destroy=Proc<PfnFfxDestroyContext>(module,"ffxDestroyContext");
        dispatch=Proc<PfnFfxDispatch>(module,"ffxDispatch");query=Proc<PfnFfxQuery>(module,"ffxQuery");
        bind=Proc<LemmyFfxCopyBindFn>(module,"LemmylevniFfxCopyBind");observe=Proc<LemmyFfxCopyObserveFn>(module,"LemmylevniFfxCopyObserve");
    }
    void Load(const fs::path& file) {
        module=LoadLibraryExW(file.c_str(),nullptr,LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);Require(module!=nullptr,"load copy carrier");
        wchar_t actual[32768]{};Require(GetModuleFileNameW(module,actual,32768)>0,"carrier module filename");
        Require(fs::equivalent(file,fs::path(actual)),"loaded carrier identity mismatch");Resolve();
        const auto identity=Proc<LemmyFfxCopyIdentityFn>(module,"LemmylevniFfxCopyIdentity")();
        Require(identity&&std::strstr(identity,"Lemmylevni public FFX identity copy adapter")!=nullptr,"carrier product identity");
        rawCreate=reinterpret_cast<FARPROC>(create);rawDispatch=reinterpret_cast<FARPROC>(dispatch);
        std::memcpy(createBefore.data(),reinterpret_cast<const void*>(rawCreate),createBefore.size());
        std::memcpy(dispatchBefore.data(),reinterpret_cast<const void*>(rawDispatch),dispatchBefore.size());
    }
    bool Hooked(HMODULE host) {
        Resolve();auto hooked=[&](FARPROC current,FARPROC raw,const auto& before){HMODULE owner=nullptr;
            GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS|GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,reinterpret_cast<LPCWSTR>(current),&owner);
            return owner==host||std::memcmp(reinterpret_cast<const void*>(raw),before.data(),before.size())!=0;};
        return hooked(reinterpret_cast<FARPROC>(create),rawCreate,createBefore)&&hooked(reinterpret_cast<FARPROC>(dispatch),rawDispatch,dispatchBefore);
    }
};
struct ExportEntries {
    struct Entry {HMODULE module;const char* name;FARPROC address;std::array<unsigned char,24> bytes;};
    std::vector<Entry> entries;
    void Capture(HMODULE module,std::initializer_list<const char*> names) {
        for(const char* name:names) {
            auto address=GetProcAddress(module,name);if(!address)continue;
            Entry entry{module,name,address,{}};
            std::memcpy(entry.bytes.data(),reinterpret_cast<const void*>(address),entry.bytes.size());entries.push_back(entry);
        }
    }
    bool Unchanged() const {
        for(const auto& e:entries)if(GetProcAddress(e.module,e.name)!=e.address||
            std::memcmp(reinterpret_cast<const void*>(e.address),e.bytes.data(),e.bytes.size()))return false;
        return true;
    }
};
void NgxParameterRoundTrip(HMODULE host) {
    const char* fgExports[]={"NVSDK_NGX_D3D12_Init","NVSDK_NGX_D3D12_CreateFeature","NVSDK_NGX_D3D12_EvaluateFeature",
        "NVSDK_NGX_D3D12_ReleaseFeature","NVSDK_NGX_D3D12_GetCapabilityParameters"};
    for(auto name:fgExports)Require(GetProcAddress(host,name)!=nullptr,"direct host NGX/FG export unavailable");
    NVSDK_NGX_Parameter* parameters=nullptr;
    auto allocate=Proc<decltype(&NVSDK_NGX_D3D12_AllocateParameters)>(host,"NVSDK_NGX_D3D12_AllocateParameters");
    auto destroy=Proc<decltype(&NVSDK_NGX_D3D12_DestroyParameters)>(host,"NVSDK_NGX_D3D12_DestroyParameters");
    const auto allocation=allocate(&parameters);Require(allocation==NVSDK_NGX_Result_Success&&parameters,"direct host NGX parameter allocation");
    const auto destruction=destroy(parameters);Require(destruction==NVSDK_NGX_Result_Success,"direct host NGX parameter destruction");
    std::printf("LEMMY_COPY_PROBE {\"event\":\"ngx_public_parameters\",\"direct_fg_exports_resolved\":true,\"allocate_destroy_pass\":true,\"actual_fg_pass_verified\":false}\n");
}
void Write(const fs::path& p,const std::string& s) {std::ofstream f(p,std::ios::binary);f<<s;Require(bool(f),"write probe settings");}
HMODULE StartHost(const fs::path& hostPath,const fs::path& work,bool missing,HMODULE owned,HMODULE foreign) {
    fs::create_directories(work/L"store");fs::create_directories(work/L"data");
    Write(work/L"store/settings.ini","[Overlay]\nToggleKey=255\n");Write(work/L"data/index.ini","");
    Write(work/L"neuralhub.ini",std::string("[Enhancement]\nProvider=")+(missing?"DLSS-NR":"Off")+
          "\nPosition=Pre-upscale\n[Upscaling]\nProvider=Passthrough\n[RayReconstruction]\nProvider=Passthrough\n[FrameGeneration]\nProvider=Passthrough\n[Compatibility]\nGpuSpoof=Off\n[DLSS-NR]\nModel=Auto\nQuality=Fast\nPasses=1\nStructureIntensity=1\nToneIntensity=0\n");
    HMODULE host=LoadLibraryExW(hostPath.c_str(),nullptr,LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);Require(host!=nullptr,"load exact NeuralHub host");
    auto abi=Proc<NeuralHubHostAbiFn>(host,"NeuralHub_HostAbi");auto version=Proc<NeuralHubHostVersionFn>(host,"NeuralHub_HostVersion");
    Require(abi()==1,"Host ABI mismatch");Require(version()&&std::strcmp(version(),"v0.10.0-pre.1")==0,"HostVersion mismatch");
#ifndef LEMMY_SCOPE_MUTANT_UNSCOPED
    LemmyHostScope::Install(host,owned);LemmyHostScope::SelfCheck(foreign);
#else
    (void)owned;(void)foreign;
    std::printf("LEMMY_COPY_PROBE {\"event\":\"host_named_iat_scope\",\"installed\":false,\"intentional_mutant\":true}\n");
#endif
    // Retained paths and args deliberately live through ExitProcess, matching HostStart's lifetime.
    static std::array<std::wstring,7> paths;
    paths={(work/L"store").wstring()+L"\\",hostPath.parent_path().wstring()+L"\\",(work/L"data").wstring()+L"\\",
           (work/L"neuralhub.ini").wstring(),(work/L"neuralhub.log").wstring(),work.wstring()+L"\\",L"Lemmylevni-copy-carrier-probe"};
    static NeuralHubHostArgs args;args.storeDirectory=paths[0].c_str();args.runtimeDirectory=paths[1].c_str();args.dataDirectory=paths[2].c_str();
    args.iniPath=paths[3].c_str();args.logPath=paths[4].c_str();args.gameDirectory=paths[5].c_str();args.gameId=paths[6].c_str();
    const auto result=Proc<NeuralHubHostStartFn>(host,"NeuralHub_HostStart")(&args);
    std::printf("LEMMY_COPY_PROBE {\"event\":\"host_start\",\"result\":%d,\"model_present\":false,\"enhancement_enabled\":%s}\n",result,missing?"true":"false");
    Require(result!=0,"HostStart refused");return host;
}
struct Feature {
    ffxContext handle=nullptr;ffxCreateContextDescUpscale create{};ffxCreateBackendDX12Desc backend{};
    void Init(Module& m,ID3D12Device* d) {
        backend.header.type=FFX_API_CREATE_CONTEXT_DESC_TYPE_BACKEND_DX12;backend.device=d;
        create.header.type=FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE;create.header.pNext=&backend.header;
        create.maxRenderSize={W,H};create.maxUpscaleSize={W,H};
        Require(m.create(&handle,&create.header,nullptr)==FFX_API_RETURN_OK&&handle,"public create context");
    }
};
void Modules() {
    HANDLE snapshot=CreateToolhelp32Snapshot(TH32CS_SNAPMODULE,GetCurrentProcessId());if(snapshot==INVALID_HANDLE_VALUE)return;
    MODULEENTRY32W item{};item.dwSize=sizeof(item);
    if(Module32FirstW(snapshot,&item))do {
        if(wcsstr(item.szModule,L"fidelityfx")||wcsstr(item.szModule,L"neuralhub")) {
            char name[1024]{};WideCharToMultiByte(CP_UTF8,0,item.szModule,-1,name,sizeof(name),nullptr,nullptr);
            std::printf("LEMMY_COPY_PROBE {\"event\":\"loaded_module\",\"name\":\"%s\",\"size\":%lu}\n",name,item.modBaseSize);
        }
    }while(Module32NextW(snapshot,&item));CloseHandle(snapshot);
}
int Run(int argc,wchar_t** argv) {
    Require(argc==6,"usage: probe mode moduleA moduleB hostDll workDirectory");
    const std::wstring mode=argv[1];Require(mode==L"baseline"||mode==L"host-off"||mode==L"host-missing","mode");
    const bool withHost=mode!=L"baseline",missing=mode==L"host-missing";
    Stage("load two distinct public FFX identity modules");Module a,b;a.Load(fs::absolute(argv[2]));b.Load(fs::absolute(argv[3]));Require(a.module!=b.module,"two modules collapsed to one");
    ExportEntries foreignEntries,loaderEntries;
    foreignEntries.Capture(b.module,{"ffxCreateContext","ffxDispatch","ffxConfigure","ffxQuery","ffxDestroyContext"});
    loaderEntries.Capture(GetModuleHandleW(L"kernelbase.dll"),{"GetProcAddress","GetProcAddressForCaller","LoadLibraryExW","GetModuleHandleA","GetModuleHandleW"});
    Require(foreignEntries.entries.size()==5&&loaderEntries.entries.size()>=4,"export entry snapshot incomplete");
    HMODULE host=nullptr;if(withHost){Stage("public HostStart with host-only import scope");host=StartHost(fs::absolute(argv[4]),fs::absolute(argv[5]),missing,a.module,b.module);}
    Stage("WARP direct queue");Gpu gpu;gpu.Init();if(withHost)gpu.FirstPresent();
    if(withHost) {
        Stage("observe owned hook and foreign native exports");bool hookA=false,hookB=false;
        for(unsigned n=0;n<500;++n){hookA=a.Hooked(host);hookB=!foreignEntries.Unchanged();Sleep(10);}
        const bool loaderUnchanged=loaderEntries.Unchanged();
        std::printf("LEMMY_COPY_PROBE {\"event\":\"public_hooks\",\"module_a\":%s,\"module_b\":%s}\n",hookA?"true":"false",hookB?"true":"false");
        const bool isolated=!hookB&&loaderUnchanged&&(!missing||hookA);
        std::printf("LEMMY_COPY_PROBE {\"event\":\"scope_gate\",\"owned_hook_required\":%s,\"owned_hooked\":%s,\"foreign_hooked\":%s,\"global_loader_entries_unchanged\":%s,\"pass\":%s}\n",
            missing?"true":"false",hookA?"true":"false",hookB?"true":"false",loaderUnchanged?"true":"false",isolated?"true":"false");
        LemmyHostScope::Report();
        Require(isolated,"named IAT scope did not isolate carrier A from native B and global loader entries");
        NgxParameterRoundTrip(host);
    }
    Stage("create independent contexts");Feature fa,fb;fa.Init(a,gpu.device.Get());fb.Init(b,gpu.device.Get());Require(fa.handle!=fb.handle,"context identity collision");
    const auto pixelsA=Pattern(0),pixelsB=Pattern(1),poison=Pattern(3);
    auto inA=gpu.Texture(W,H,DXGI_FORMAT_R16G16B16A16_FLOAT,8,pixelsA,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
    auto inB=gpu.Texture(W,H,DXGI_FORMAT_R16G16B16A16_FLOAT,8,pixelsB,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
    auto outA=gpu.Texture(W,H,DXGI_FORMAT_R16G16B16A16_FLOAT,8,poison,D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
    auto outB=gpu.Texture(W,H,DXGI_FORMAT_R16G16B16A16_FLOAT,8,poison,D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
    std::vector<unsigned char> zero(W*H*4),ones(4);ones={0,0,0x80,0x3f};
    auto motion=gpu.Texture(W,H,DXGI_FORMAT_R16G16_FLOAT,4,zero,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
    auto depth=gpu.Texture(W,H,DXGI_FORMAT_R32_FLOAT,4,zero,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
    auto exposure=gpu.Texture(1,1,DXGI_FORMAT_R32_FLOAT,4,ones,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
    auto desc=[&](ID3D12Resource* src,ID3D12Resource* dst) {
        ffxDispatchDescUpscale d{};d.header.type=FFX_API_DISPATCH_DESC_TYPE_UPSCALE;d.commandList=gpu.list.Get();
        d.color=ffxApiGetResourceDX12(src);d.output=ffxApiGetResourceDX12(dst,FFX_API_RESOURCE_STATE_UNORDERED_ACCESS);
        d.motionVectors=ffxApiGetResourceDX12(motion.Get());d.depth=ffxApiGetResourceDX12(depth.Get());d.exposure=ffxApiGetResourceDX12(exposure.Get());
        d.renderSize={W,H};d.upscaleSize={W,H};d.motionVectorScale={1,1};d.frameTimeDelta=16.0f;d.preExposure=1.0f;d.reset=true;
        d.cameraNear=0.1f;d.cameraFar=1000.0f;d.cameraFovAngleVertical=1.0f;d.viewSpaceToMetersFactor=1.0f;return d;
    };
    std::uint64_t cookie=0;
    auto frame=[&](Module& m,Feature& f,unsigned id,ID3D12Resource* expectedSource,ID3D12Resource* delivered,ID3D12Resource* target,
                   const std::vector<unsigned char>& pixels,const char* name,bool replaced) {
        Stage(name);gpu.Begin();Require(m.bind(&f.handle,++cookie,expectedSource,target,gpu.list.Get())==FFX_API_RETURN_OK,"bind own expected pointers");
        auto d=desc(delivered,target);Require(m.dispatch(&f.handle,&d.header)==FFX_API_RETURN_OK,"public ffxDispatch");
        gpu.VerifyOutput(target,pixels,name);LemmyFfxCopyObservation o;Require(m.observe(&f.handle,&o)==FFX_API_RETURN_OK,"own observation");
        Require(o.moduleId==id&&o.frameCookie==cookie&&o.copyRecorded==1,"dispatch delivered to wrong module/context");
        Require(o.sourceSubstituted==static_cast<unsigned>(replaced),"unexpected source substitution");
        std::printf("LEMMY_COPY_PROBE {\"event\":\"copy_observation\",\"module_id\":%u,\"context_id\":%llu,\"dispatches\":%llu,\"source_substituted\":%s,\"nr_pass_verified\":false}\n",o.moduleId,o.contextId,o.dispatches,o.sourceSubstituted?"true":"false");
    };
    frame(a,fa,1,inA.Get(),inA.Get(),outA.Get(),pixelsA,"module A first identity copy",false);
    frame(b,fb,2,inB.Get(),inB.Get(),outB.Get(),pixelsB,"module B distinct context copy",false);
    frame(a,fa,1,inA.Get(),inA.Get(),outA.Get(),pixelsA,"module A after B remains isolated",false);
    // Our public descriptor intentionally supplies another owned input; this is
    // a transport oracle, explicitly not a real NeuralHub substitution claim.
    frame(a,fa,1,inA.Get(),inB.Get(),outA.Get(),pixelsB,"public substituted source is copied",true);
    Stage("negative foreign context and scaling");gpu.Begin();
    auto invalid=desc(inA.Get(),outA.Get());
    Require(b.dispatch(&fa.handle,&invalid.header)!=FFX_API_RETURN_OK,"foreign module context accepted");
    Require(a.bind(&fa.handle,++cookie,inA.Get(),outA.Get(),gpu.list.Get())==0,"bind negative");invalid.upscaleSize.width=W*2;
    Require(a.dispatch(&fa.handle,&invalid.header)!=FFX_API_RETURN_OK,"scaling request accepted");
    gpu.Submit();
    LemmyFfxCopyObservation oa,ob;Require(a.observe(&fa.handle,&oa)==0&&b.observe(&fb.handle,&ob)==0,"observe contexts after negative cases");
    Require(oa.copiesRecorded==3&&ob.copiesRecorded==1,"foreign context changed module copy counters");
    Stage("release after covering fence");Require(a.destroy(&fa.handle,nullptr)==0&&b.destroy(&fb.handle,nullptr)==0,"destroy contexts");
    if(withHost){Require(foreignEntries.Unchanged()&&loaderEntries.Unchanged(),"late foreign/global hook appeared");LemmyHostScope::Report();}
    Modules();
    std::printf("LEMMY_COPY_PROBE {\"event\":\"final\",\"pass\":true,\"software_adapter\":true,\"host_started\":%s,\"gpu_copy_verified\":true,\"two_modules_isolated\":true,\"foreign_provider_unhooked\":%s,\"global_loader_entries_unchanged\":%s,\"native_double_nr_verified\":false,\"actual_nr_pass_verified\":false}\n",withHost?"true":"false",withHost?"true":"false",withHost?"true":"false");return 0;
}
int wmain(int argc,wchar_t** argv) {
    int code=1;try{code=Run(argc,argv);}catch(const std::exception& e){std::printf("LEMMY_COPY_PROBE {\"event\":\"failure\",\"stage\":\"%s\",\"reason\":\"%s\",\"pass\":false}\n",stage,e.what());}
    std::fflush(stdout);std::fflush(stderr);ExitProcess(static_cast<UINT>(code));
}
