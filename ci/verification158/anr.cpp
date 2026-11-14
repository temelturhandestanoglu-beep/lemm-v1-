#define main retained_warp_test_entry
#include "../../tests/fg_surface_warp157/warp.cpp"
#undef main
#include "nvsdk_ngx.h"
#include <filesystem>
#include <map>
#include <variant>

struct Params : NVSDK_NGX_Parameter {
    using Value=std::variant<unsigned long long,float,double,unsigned,int,void*>;
    std::map<std::string,Value> values;
    template<class T> NVSDK_NGX_Result read(const char* k,T* out)const{
        auto it=values.find(k);if(it==values.end() || !out)return NVSDK_NGX_Result_FAIL_InvalidParameter;
        return std::visit([&](auto v){
            using V=decltype(v);
            if constexpr (std::is_pointer_v<V> && std::is_pointer_v<T>){*out=static_cast<T>(v);}
            else if constexpr (!std::is_pointer_v<V> && !std::is_pointer_v<T>){*out=static_cast<T>(v);}
            else return NVSDK_NGX_Result_FAIL_InvalidParameter;
            return NVSDK_NGX_Result_Success;
        },it->second);
    }
#define ACCESS(T) void Set(const char* k,T v)override{values[k]=v;} NVSDK_NGX_Result Get(const char* k,T* v)const override{return read(k,v);}
    ACCESS(unsigned long long) ACCESS(float) ACCESS(double) ACCESS(unsigned) ACCESS(int) ACCESS(void*) ACCESS(ID3D12Resource*) ACCESS(ID3D11Resource*)
    void Reset()override{values.clear();}
};
static void result(const char* label,NVSDK_NGX_Result r){std::printf("ANR_%s=0x%08x\n",label,unsigned(r));fflush(stdout);}
int wmain(int argc,wchar_t** argv)try{
    if(argc!=2)return 2;
    auto path=std::filesystem::absolute(argv[1]);auto folder=path.parent_path();std::filesystem::current_path(folder);
    HMODULE lib=LoadLibraryExW(path.c_str(),nullptr,LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    if(!lib){printf("ANR_load_error=%lu\n",GetLastError());return 3;}
    using Init=NVSDK_NGX_Result(*)(unsigned long long,const wchar_t*,ID3D12Device*,NVSDK_NGX_Version,const NVSDK_NGX_FeatureCommonInfo*);
    auto init=reinterpret_cast<Init>(GetProcAddress(lib,"NVSDK_NGX_D3D12_Init_Ext"));
#define LOOKUP(name) auto name=reinterpret_cast<decltype(&NVSDK_NGX_D3D12_##name)>(GetProcAddress(lib,"NVSDK_NGX_D3D12_" #name));
    LOOKUP(GetFeatureRequirements) LOOKUP(CreateFeature) LOOKUP(EvaluateFeature) LOOKUP(ReleaseFeature) LOOKUP(Shutdown1)
    if(!init||!GetFeatureRequirements||!CreateFeature||!EvaluateFeature||!ReleaseFeature||!Shutdown1)return 4;
    Warp w;w.Init();printf("ANR_device=%s\n",w.description.c_str());
    NVSDK_NGX_FeatureCommonInfo common{};const wchar_t* dirs[]={folder.c_str()};common.PathListInfo.Path=dirs;common.PathListInfo.Length=1;
    NVSDK_NGX_FeatureDiscoveryInfo meta{};meta.SDKVersion=NVSDK_NGX_Version_API;meta.FeatureID=NVSDK_NGX_Feature_FrameGeneration;
    meta.ApplicationDataPath=folder.c_str();meta.FeatureInfo=&common;NVSDK_NGX_FeatureRequirement req{};
    auto support=GetFeatureRequirements(w.adapter.Get(),&meta,&req);result("requirements",support);
    if(support==NVSDK_NGX_Result_Success)printf("ANR_supportFlags=0x%x\n",unsigned(req.FeatureSupported));
    auto r=init(0,folder.c_str(),w.device.Get(),NVSDK_NGX_Version_API,&common);result("init",r);
    if(r!=NVSDK_NGX_Result_Success)return 0;
    ComPtr<ID3D12CommandAllocator> alloc;ComPtr<ID3D12GraphicsCommandList> list;
    Check(w.device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT,IID_PPV_ARGS(&alloc)),"allocator");
    Check(w.device->CreateCommandList(0,D3D12_COMMAND_LIST_TYPE_DIRECT,alloc.Get(),nullptr,IID_PPV_ARGS(&list)),"list");
    auto flush=[&](){
        Check(list->Close(),"close");ID3D12CommandList* lists[]={list.Get()};w.queue->ExecuteCommandLists(1,lists);
        Check(w.queue->Signal(w.fence.Get(),++w.serial),"signal");Check(w.fence->SetEventOnCompletion(w.serial,w.event),"wait");
        if(WaitForSingleObject(w.event,60000)!=WAIT_OBJECT_0 || w.fence->GetCompletedValue()==UINT64_MAX)throw std::runtime_error("ANR fence/device failure");
        Check(alloc->Reset(),"reset alloc");Check(list->Reset(alloc.Get(),nullptr),"reset list");
    };
    constexpr unsigned W=256,H=144; Params params;
    for(auto key:{"Width","OutWidth","DLSSG.Width","DLSSG.InternalWidth","DLSSG.DepthSubrectWidth","DLSSG.BackbufferSubrectWidth","DLSSG.MVecsSubrectWidth","DLSSG.OutputInterpolatedSubrectWidth","DLSSG.OutputRealSubrectWidth"})params.Set(key,W);
    for(auto key:{"Height","OutHeight","DLSSG.Height","DLSSG.InternalHeight","DLSSG.DepthSubrectHeight","DLSSG.BackbufferSubrectHeight","DLSSG.MVecsSubrectHeight","DLSSG.OutputInterpolatedSubrectHeight","DLSSG.OutputRealSubrectHeight"})params.Set(key,H);
    params.Set("DLSSG.BackbufferFormat",unsigned(DXGI_FORMAT_R8G8B8A8_UNORM));params.Set("DLSSG.MultiFrameCount",1u);params.Set("DLSSG.MultiFrameIndex",0u);
    params.Set("DLSSG.CameraMotionIncluded",1u);params.Set("DLSSG.MvecScaleX",1.f);params.Set("DLSSG.MvecScaleY",1.f);
    params.Set("CreationNodeMask",1u);params.Set("VisibilityNodeMask",1u);params.Set("DLSSG.CameraNear",0.1f);params.Set("DLSSG.CameraFar",1000.f);
    params.Set("DLSSG.CameraFOV",1.f);params.Set("DLSSG.CameraAspectRatio",float(W)/H);
    NVSDK_NGX_Handle* feature=nullptr;r=CreateFeature(list.Get(),NVSDK_NGX_Feature_FrameGeneration,&params,&feature);result("create",r);
    if(r!=NVSDK_NGX_Result_Success||!feature){Shutdown1(w.device.Get());return 0;}flush();
    auto input=w.Texture(W,H,DXGI_FORMAT_R8G8B8A8_UNORM,false),depth=w.Texture(W,H,DXGI_FORMAT_R32_FLOAT,false),motion=w.Texture(W,H,DXGI_FORMAT_R16G16_FLOAT,false);
    auto output=w.Texture(W,H,DXGI_FORMAT_R8G8B8A8_UNORM,true),real=w.Texture(W,H,DXGI_FORMAT_R8G8B8A8_UNORM,true);
    auto cu=w.Staging(input.Get(),true),du=w.Staging(depth.Get(),true),mu=w.Staging(motion.Get(),true),rb=w.Staging(output.Get(),false);
    params.Set("DLSSG.Backbuffer",input.Get());params.Set("DLSSG.Depth",depth.Get());params.Set("DLSSG.MVecs",motion.Get());params.Set("DLSSG.OutputInterpolated",output.Get());params.Set("DLSSG.OutputReal",real.Get());
    auto signal=[](int x,int y,int left){return x>=left&&x<left+36&&y>=50&&y<100?225:25;};
    for(int f=0;f<4;++f){
        int left=30+f*16;std::vector<unsigned> rgb(W*H),mv(W*H);std::vector<float> z(W*H);
        for(unsigned y=0;y<H;y++)for(unsigned x=0;x<W;x++){auto k=y*W+x;unsigned c=signal(x,y,left);rgb[k]=0xff000000|c<<16|c<<8|c;mv[k]=c==225?Half(-16.f):0;z[k]=c==225?0.4f:0.9f;}
        if(f){for(auto* t:{input.Get(),depth.Get(),motion.Get()})w.Barrier(list.Get(),t,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,D3D12_RESOURCE_STATE_COPY_DEST);}
        w.Upload(list.Get(),input.Get(),cu,rgb.data(),W,H);w.Upload(list.Get(),depth.Get(),du,z.data(),W,H);w.Upload(list.Get(),motion.Get(),mu,mv.data(),W,H);
        params.Set("DLSSG.Reset",unsigned(!f));params.Set("DLSSG.BackbufferFrameID",unsigned(f+1));params.Set("DLSSG.FrameTimeDeltaInMsec",50.f);
        r=EvaluateFeature(list.Get(),feature,&params,nullptr);result("evaluate",r);
        if(r!=NVSDK_NGX_Result_Success){flush();break;}
        w.CopyBack(list.Get(),output.Get(),rb);w.Barrier(list.Get(),output.Get(),D3D12_RESOURCE_STATE_COPY_SOURCE,D3D12_RESOURCE_STATE_UNORDERED_ACCESS);flush();
        void* ptr=nullptr;D3D12_RANGE rd{0,size_t(rb.bytes)};Check(rb.resource->Map(0,&rd,&ptr),"output map");
        unsigned nonzero=0;double sum=0,orig=0;for(unsigned y=0;y<H;y++)for(unsigned x=0;x<W;x++){
            unsigned char v=static_cast<unsigned char*>(ptr)[rb.foot.Offset+y*rb.foot.Footprint.RowPitch+x*4];
            nonzero+=v!=0;sum+=std::abs(int(v)-signal(x,y,left-8));orig+=std::abs(int(v)-signal(x,y,left));
        }
        rb.resource->Unmap(0,nullptr);printf("ANR_readback frame=%d nonzero=%u midpoint_MAE=%.6f current_MAE=%.6f\n",f,nonzero,sum/(W*H),orig/(W*H));fflush(stdout);
    }
    ReleaseFeature(feature);Shutdown1(w.device.Get());return 0;
}catch(const std::exception& e){fprintf(stderr,"ANR probe: %s\n",e.what());return 7;}
