// WARP comparison of the old and new post-NR filters and a test-only joint pass.
// Inputs stand in for model output. GPU timestamps below are diagnostics on the test adapter only.
#include "warp_history.h"
#include <d3d12shader.h>
#include <DirectXPackedVector.h>
#include <array>
#include <atomic>
#include <bit>
#include <chrono>
#include <fstream>
#include <filesystem>
#include <limits>
#include <stdexcept>
#include <utility>
#include "AmdPreSr.h"
#include "joint_source.h"
#ifdef LEMMY_GUARD_DXBC
#include "LemmyGuardDxbc.h"
#include "reference_dxbc.h"
#endif
#include "before.hpp"
#include "reviewed.hpp"
#include "current.hpp"
#include "joined.hpp"

namespace
{
using namespace Warp214;
using namespace DirectX::PackedVector;
using Bytes = std::vector<unsigned char>;
using Clock = std::chrono::steady_clock;
constexpr auto readState = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
constexpr UINT width=144, height=56;

// Leave the normal unhandled status intact. Log the actual Windows fault site, even for a worker thread.
LONG WINAPI ReplayFault(EXCEPTION_POINTERS* fault)
{
    auto& record=*fault->ExceptionRecord;
    HMODULE image=nullptr;
    char path[MAX_PATH+1]{};
    if(GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS|GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                           static_cast<LPCSTR>(record.ExceptionAddress),&image))
        GetModuleFileNameA(image,path,MAX_PATH);
    std::fprintf(stderr,"WARP replay exception=0x%08lx thread=%lu image=%s offset=0x%llx\n",
        record.ExceptionCode,GetCurrentThreadId(),path,
        static_cast<unsigned long long>(reinterpret_cast<uintptr_t>(record.ExceptionAddress)-reinterpret_cast<uintptr_t>(image)));
    std::fflush(stderr);
    return EXCEPTION_CONTINUE_SEARCH;
}

void Programs()
{
    // Produce the baseline and experimental DXBC in a temporary directory only.
#ifndef LEMMY_GUARD_DXBC
    std::ofstream generated("reference_dxbc.h");
    generated << "namespace ReferenceDxbc {\n";
#endif
    auto compile = [&](const char* symbol, const char* src, SIZE_T length, const char* title, const char* entry)
    {
        ComPtr<ID3DBlob> code, errors;
        const HRESULT hr=D3DCompile(src,length,title,nullptr,nullptr,entry,"cs_5_0",0,0,&code,&errors);
        if (FAILED(hr) && errors)
            std::fprintf(stderr,"%s\n",static_cast<const char*>(errors->GetBufferPointer()));
        Check(hr,title);
        ComPtr<ID3D12ShaderReflection> reflection;
        Check(D3DReflect(code->GetBufferPointer(),code->GetBufferSize(),IID_PPV_ARGS(&reflection)),"reflection");
        D3D12_SHADER_DESC desc {};
        Check(reflection->GetDesc(&desc),"program metadata");
        std::printf("%s DXBC instructions=%u temp registers=%u (compiler metadata, not physical occupancy)\n",
                    symbol,desc.InstructionCount,desc.TempRegisterCount);
#ifndef LEMMY_GUARD_DXBC
        auto data=static_cast<const unsigned char*>(code->GetBufferPointer());
        generated << "inline constexpr unsigned char " << symbol << "[] = {";
        for(size_t i=0;i<code->GetBufferSize();++i)
            generated << (i%32?"":"\n") << unsigned(data[i]) << ",";
        generated << "};\n";
#endif
        return code;
    };
    compile("GhostReduce503",Before::GhostShader503,sizeof(Before::GhostShader503)-1,"Silver #503","ReduceGhost503");
    compile("BoilPrepare",Before::BoilFilterShader,sizeof(Before::BoilFilterShader),"NR boiling filter","Prepare");
    compile("BoilFilter",Before::BoilFilterShader,sizeof(Before::BoilFilterShader),"NR boiling filter","Filter");
    compile("CurrentGhost",Current::GhostShader503,sizeof(Current::GhostShader503)-1,"Silver #503","ReduceGhost503");
    auto activePrepare=compile("ActivePrepare",Current::BoilFilterShader,sizeof(Current::BoilFilterShader),
                               "NR boiling filter","Prepare");
    auto activeFilter=compile("ActiveFilter",Current::BoilFilterShader,sizeof(Current::BoilFilterShader),
                              "NR boiling filter","Filter");
#ifdef LEMMY_GUARD_DXBC
#ifdef LEMMY_REPLAY_CONTROL
    namespace active = ReferenceDxbc;
#else
    namespace active = LemmyGuardDxbc;
#endif
    if(activePrepare->GetBufferSize()!=sizeof(active::BoilPrepare) ||
       std::memcmp(activePrepare->GetBufferPointer(),active::BoilPrepare,sizeof(active::BoilPrepare)) ||
       activeFilter->GetBufferSize()!=sizeof(active::BoilFilter) ||
       std::memcmp(activeFilter->GetBufferPointer(),active::BoilFilter,sizeof(active::BoilFilter)))
        Fail("Boiling bytecode does not match its source");
    std::puts("PASS Boiling HLSL/embedded DXBC for Prepare and Filter");
#else
    (void)activePrepare;
    (void)activeFilter;
#endif
    auto preparation=compile("JoinedPrepare",JointShader,sizeof(JointShader)-1,"joint test","Prepare");
    auto combined=compile("JoinedFilter",JointShader,sizeof(JointShader)-1,"joint test","Filter");
    // Prove the work split on the compiled shader too. Reject the old monolithic
    // experiment even when a particular first-use run happens to finish.
    auto binding=[](ID3DBlob* code, const char* name, D3D_SHADER_INPUT_TYPE type, UINT slot) {
        ComPtr<ID3D12ShaderReflection> reflect;
        Check(D3DReflect(code->GetBufferPointer(),code->GetBufferSize(),IID_PPV_ARGS(&reflect)),"joint reflection");
        D3D12_SHADER_INPUT_BIND_DESC v {};
        Check(reflect->GetResourceBindingDescByName(name,&v),name);
        if(v.Type!=type || v.BindPoint!=slot || v.BindCount!=1)Fail("joint resource layout");
    };
    binding(preparation.Get(),"NextGuide",D3D_SIT_UAV_RWTYPED,4);
    binding(combined.Get(),"PreparedGuide",D3D_SIT_TEXTURE,9);
#ifdef LEMMY_GUARD_DXBC
    if(preparation->GetBufferSize()!=sizeof(ReferenceDxbc::JoinedPrepare) ||
       std::memcmp(preparation->GetBufferPointer(),ReferenceDxbc::JoinedPrepare,sizeof(ReferenceDxbc::JoinedPrepare)))
        Fail("joint embedded preparation");
    if(combined->GetBufferSize()!=sizeof(ReferenceDxbc::JoinedFilter) ||
       std::memcmp(combined->GetBufferPointer(),ReferenceDxbc::JoinedFilter,sizeof(ReferenceDxbc::JoinedFilter)))
        Fail("joint embedded program");
#else
    generated << "}\n";
    generated.close();
    if(!generated)Fail("write reference bytecode");
#endif
}

struct Timing
{
    ComPtr<ID3D12QueryHeap> stamps;
    ComPtr<ID3D12Resource> buffer;
    UINT64 frequency=0, *ticks=nullptr, serial=0;
    double gpuMs[3]{}, cpuMs[3]{};
    unsigned samples=0;
    void Init(Gpu& g)
    {
        D3D12_QUERY_HEAP_DESC d {};
        d.Type=D3D12_QUERY_HEAP_TYPE_TIMESTAMP;
        d.Count=6;
        if(FAILED(g.queue->GetTimestampFrequency(&frequency)) || !frequency)return;
        Check(g.device->CreateQueryHeap(&d,IID_PPV_ARGS(&stamps)),"timestamps");
        buffer=g.Buffer(6*sizeof(UINT64),D3D12_HEAP_TYPE_READBACK,D3D12_RESOURCE_STATE_COPY_DEST);
        Check(buffer->Map(0,nullptr,reinterpret_cast<void**>(&ticks)),"timestamp map");
    }
    void Mark(Gpu& g,UINT index) { if(stamps)g.cmd->EndQuery(stamps.Get(),D3D12_QUERY_TYPE_TIMESTAMP,index); }
    void Resolve(Gpu& g)
    {
        if(!stamps)return;
        g.cmd->ResolveQueryData(stamps.Get(),D3D12_QUERY_TYPE_TIMESTAMP,0,6,buffer.Get(),0);
        serial=g.value+1;
    }
    void Collect(Gpu& g)
    {
        // Check the existing validation ticket once. No extra wait, signal, flush or per-frame map.
        const auto done=g.fence->GetCompletedValue();
        if(!serial || done==UINT64_MAX || done<serial)return;
        for(int i=0;i<3;++i)if(ticks[2*i+1]<ticks[2*i])return;
        for(int i=0;i<3;++i)gpuMs[i]+=1000.*double(ticks[2*i+1]-ticks[2*i])/frequency;
        ++samples;
        serial=0;
    }
    ~Timing() { if(ticks) { D3D12_RANGE none{}; buffer->Unmap(0,&none); } }
};

struct Snapshot
{
    Readback rb[5];
    std::array<Bytes,5> bytes;
    bool used[5]{};
    void Add(Gpu& g, UINT i, ID3D12Resource* r)
    {
        used[i]=r!=nullptr;
        if(r)g.Record(g.cmd.Get(),r,readState,rb[i]);
    }
    template<class Filter>
    void Capture(Gpu& g,Filter& pass,ID3D12Resource* out,bool boil)
    {
        Add(g,0,out);
        Add(g,1,boil?pass.textures[Filter::LastIn].Get():nullptr);
        Add(g,2,boil?pass.textures[Filter::LastEdit].Get():nullptr);
        Add(g,3,boil?pass.textures[Filter::Change].Get():nullptr);
        Add(g,4,pass.GhostActive()?pass.ghost.last.Get():nullptr);
    }
    void Read(Gpu& g, UINT guideWidth, UINT guideHeight, bool expectedGuide)
    {
        for(UINT i=0;i<5;++i)bytes[i]=used[i]?g.Bytes(rb[i]):Bytes{};
        if(bytes[0].size()!=8ull*width*height || rb[0].width!=width || rb[0].height!=height ||
           bytes[4].size()!=(expectedGuide?8ull*guideWidth*guideHeight:0ull) ||
           (expectedGuide && (rb[4].width!=guideWidth || rb[4].height!=guideHeight)))
            Fail("unexpected output or packed guide dimensions");
    }
    bool Equal(const Snapshot& rhs,UINT frame,const char* path) const
    {
        constexpr const char* names[]={"output","Boiling input history","Boiling edit history","change","guide"};
        for(UINT stage=0;stage<5;++stage)
        {
            const auto& a=bytes[stage];
            const auto& b=rhs.bytes[stage];
            if(a==b)continue;
            if(a.size()!=b.size())Fail("stage sizes differ");
            UINT first=0, maxByte=0;
            double maxValue=0;
            while(a[first]==b[first])++first;
            for(size_t j=0;j<a.size();++j)maxByte=std::max(maxByte,UINT(std::abs(int(a[j])-int(b[j]))));
            if(stage!=4)
                for(size_t j=0;j<a.size();j+=2)
                {
                    HALF x,y;
                    std::memcpy(&x,&a[j],2);
                    std::memcpy(&y,&b[j],2);
                    maxValue=std::max(maxValue,std::abs(double(XMConvertHalfToFloat(x))-XMConvertHalfToFloat(y)));
                }
            const UINT p=first/rb[stage].texel;
            if(path)std::printf("DIFF %s frame=%u stage=%s x=%u y=%u byte=%u maxByte=%u maxFP16=%g\n",
                                path,frame,names[stage],p%rb[stage].width,p/rb[stage].width,first%rb[stage].texel,
                                maxByte,maxValue);
            return false;
        }
        return true;
    }
};

// Joint results are experimental. A fallback mismatch is always a failure, including
// after a previous joint result has already differed in this sequence.
bool FallbackMatches(const Snapshot& actual,const Snapshot& reference,UINT frame,bool joint,
                     unsigned& differences,bool report)
{
    const char* label=joint ? (differences?nullptr:"joint") : "fallback";
    if(reference.Equal(actual,frame,report?label:nullptr))return true;
    if(!joint)return false;
    ++differences;
    return true;
}

struct GhostReplayScene
{
    ComPtr<ID3D12Resource> colour,answer,motion,depth;
    std::vector<HALF> rgb, nr, mv;
    std::vector<float> z;
    void Init(Gpu& g)
    {
        auto make=[&](DXGI_FORMAT fmt){return g.Texture(width,height,fmt,D3D12_RESOURCE_FLAG_NONE,readState);};
        colour=make(DXGI_FORMAT_R16G16B16A16_FLOAT);
        answer=make(DXGI_FORMAT_R16G16B16A16_FLOAT);
        motion=make(DXGI_FORMAT_R16G16_FLOAT);
        depth=make(DXGI_FORMAT_R32_FLOAT);
        rgb.resize(width*height*4); nr.resize(rgb.size()); mv.resize(width*height*2); z.resize(width*height);
    }
    AmdPreSr::Frame Load(Gpu& g,UINT frame)
    {
        AmdPreSr::Frame f {};
        f.colour=colour.Get();
        f.depth=frame==20?nullptr:depth.Get();
        f.motion=frame==21?nullptr:motion.Get();
        f.width=frame>=10 && frame<=15?119:131;
        f.height=frame>=10 && frame<=15?43:47;
        const bool scaled=frame>=10 && frame<=15;
        f.afterUpscale=scaled;
        f.guideWidth=f.motionWidth=scaled?60:f.width;
        f.guideHeight=f.motionHeight=scaled?22:f.height;
        f.motionScaleX=scaled?-.5f:1.f;
        f.motionScaleY=scaled?.25f:1.f;
        f.depthInverted=frame>=8;
        f.jitterX=frame==18?.25f:0.f;
        f.jitterY=-f.jitterX;
        f.reset=frame==7 || frame==16;
        for(UINT i=0;i<width*height;++i)
        {
            const UINT x=i%width,y=i/width;
            const UINT sx=scaled?x*2:x;
            const bool box=sx>=32 && sx<64;
            const float ground=.1f*float(1+(y%3));
            const float nearZ=box?.2f:ground;
            z[i]=f.depthInverted?nearZ:1.f-nearZ;
            if(frame==9 && sx==56)z[i]=std::numeric_limits<float>::quiet_NaN();
            const float step=frame<8?4.f:16.f;
            mv[2*i]=XMConvertFloatToHalf(box || frame==19?0.f:-step/f.motionScaleX*f.motionWidth/f.width);
            mv[2*i+1]=XMConvertFloatToHalf(frame==18?1.5f:0.f);
            if(frame==17 && x==89)mv[2*i]=0x7c00;
            for(UINT c=0;c<3;++c)
            {
                const float light=frame==6?2.f:1.f;
                const float value=light*(y<4?.025f:x==93 || y==19?.93f:x>=32 && x<64?.6f:.2f);
                const int noise=int((7*i+11*frame+c)%5)-2;
                rgb[4*i+c]=XMConvertFloatToHalf(value);
                nr[4*i+c]=XMConvertFloatToHalf(value+.2f+noise*.003f);
            }
            rgb[4*i+3]=0x3c00;
            nr[4*i+3]=HALF(0x3800+(i%256));
        }
        auto cmd=g.cmd.Get();
        g.Upload(cmd,colour.Get(),readState,rgb.data());
        g.Upload(cmd,answer.Get(),readState,nr.data());
        g.Upload(cmd,motion.Get(),readState,mv.data());
        g.Upload(cmd,depth.Get(),readState,z.data());
        // Exercise zero, one and two input transitions. Every route must put
        // the game resources back, including when only one filter runs.
        if(frame&1)f.colourState=D3D12_RESOURCE_STATE_COPY_SOURCE;
        if(frame&2)f.motionState=D3D12_RESOURCE_STATE_COPY_DEST;
        Barrier(cmd,f.colour,readState,f.colourState);
        Barrier(cmd,f.motion,readState,f.motionState);
        return f;
    }
};

// Feed the production shader exactly one known previous guide, including its
// packed low three bits. No test backdoor or extra resource in the product.
void VerifyDepthGuide503(Gpu& g,GhostReplayScene& scene)
{
    Current::BoilFilter pass(g.device.Get(),false);
    Snapshot captured;
    auto f=scene.Load(g,0);
    f.width=f.guideWidth=f.motionWidth=width;
    f.height=f.guideHeight=f.motionHeight=height;
    auto cmd=g.cmd.Get();
    std::fill(scene.mv.begin(),scene.mv.end(),HALF(0));
    g.Upload(cmd,scene.motion.Get(),readState,scene.mv.data());
    // Paired normal/reverse reveal, deliberately wrong convention, stationary
    // wall, direction change, DSV type change, cut, synthetic plane (no request).
    for(UINT mode=0;mode<8;++mode)
    {
        std::printf("guide trial %u\n",mode);
        const bool inverse=mode!=0 && mode!=2;
        f.depthInverted=inverse;
        f.depthSourceFormat=DXGI_FORMAT_D32_FLOAT;
        f.reset=false;
        const float previous=mode==2?.90f:.10f;
        auto raw=[](float z,bool inv){return inv?z:1.f-z;};
        std::fill(scene.z.begin(),scene.z.end(),raw(previous,inverse));
        g.Upload(cmd,scene.depth.Get(),readState,scene.z.data());
        pass.Record(cmd,f,scene.answer.Get(),false,0.f,true);
        g.Run();
        if(!pass.GhostActive() || pass.GhostHistory())Fail("direction test setup");
        std::vector<UINT> data(width*height*2,0);
        for(UINT p=0;p<width*height;++p)
            data[p*2]=(std::bit_cast<UINT>(previous)&~7u)|4u;
        g.Upload(cmd,pass.ghost.last.Get(),readState,data.data());
        if(mode==4)f.depthInverted=!inverse;
        if(mode==5)f.depthSourceFormat=DXGI_FORMAT_D24_UNORM_S8_UINT;
        if(mode==6)f.reset=true;
        const float z=mode==2?.88f:mode<2?.12f:.10f;
        std::fill(scene.z.begin(),scene.z.end(),mode==7?.5f:raw(z,f.depthInverted));
        g.Upload(cmd,scene.depth.Get(),readState,scene.z.data());
        auto out=pass.Record(cmd,f,scene.answer.Get(),true,0.f,mode!=7);
        captured.Capture(g,pass,out,false);
        g.Run();
        captured.Read(g,f.width,f.height,mode!=7);
        if(pass.GhostActive()!=(mode!=7) || pass.GhostHistory()!=(mode<4) || pass.GhostFailed())
            Fail("DX11 guide continuity");
        const UINT age=mode==2 || mode==3 ? 3u : 0u;
        for(UINT p=0;p<width*height;++p)
        {
            if(mode!=7)
            {
                UINT packed;
                std::memcpy(&packed,&captured.bytes[4][8*p],4);
                if((packed&7u)!=age || std::abs(std::bit_cast<float>(packed&~7u)-z)>1e-6f)
                    Fail("DX11 guide sign or packed age");
            }
            HALF actual[4];
            std::memcpy(actual,&captured.bytes[0][8*p],8);
            if(actual[3]!=scene.nr[4*p+3])Fail("DX11 alpha");
            for(UINT c=0;c<3;++c)
            {
                const HALF base=scene.nr[4*p+c];
                const float x=XMConvertHalfToFloat(base), y=XMConvertHalfToFloat(scene.rgb[4*p+c]);
                if(age ? std::abs(XMConvertHalfToFloat(actual[c])-(x+(y-x)*.46875f))>.001f : actual[c]!=base)
                    Fail("DX11 503 reveal or wall blend");
            }
        }
    }
    std::puts("DX11 503 packed guide, RGB, alpha, turns, DSV format, cut and synthetic bypass verified");
}

// Route probes are additional experiments. Only the complete, original order is acceptance evidence.
std::array<double,3> Replay(Gpu& g,GhostReplayScene& scene,UINT mode,const std::string& order)
{
    Before::BoilFilter a(g.device.Get(),true);
    Reviewed::BoilFilter reviewed(g.device.Get(),true);
    Current::BoilFilter b(g.device.Get(),true);
    Joined::BoilFilter e(g.device.Get(),true);
    Snapshot snapshots[4];
    UINT* counts[]={&Before::dispatches,&Current::dispatches,&Joined::dispatches,&Reviewed::dispatches};
    unsigned injected=0, differs=0, joinedFrames=0, measured=0, changed=0;
    unsigned ages[5]{};
    Timing time;
    time.Init(g);
    // 0..3: A..D, 4: injected allocation failure before joint PSO creation, 5: switches.
    e.injectFailure=mode==4;
    const bool partial=order.size()!=4;
    const UINT frames=mode<4?25:12;
    for(UINT t=0;t<frames;++t)
    {
        std::printf("replay mode %u frame %u recording\n",mode,t);
        // Command-list validation settings revert on Reset. Require the full
        // guarded shader checks for every replay, including separate paths.
        ComPtr<ID3D12DebugCommandList1> debug;
        Check(g.cmd.As(&debug),"W3 debug command list");
        constexpr auto param=D3D12_DEBUG_COMMAND_LIST_PARAMETER_GPU_BASED_VALIDATION_SETTINGS;
        D3D12_DEBUG_COMMAND_LIST_GPU_BASED_VALIDATION_SETTINGS want {}, actual {};
        want.ShaderPatchMode=D3D12_GPU_BASED_VALIDATION_SHADER_PATCH_MODE_GUARDED_VALIDATION;
        Check(debug->SetDebugParameter(param,&want,sizeof(want)),"W3 guarded GBV");
        Check(debug->GetDebugParameter(param,&actual,sizeof(actual)),"W3 query GBV");
        if(actual.ShaderPatchMode!=want.ShaderPatchMode)Fail("W3 GBV setting");
        if(!t)std::printf("W3 guarded GBV mode=%u\n",mode);
        const auto f=scene.Load(g,t);
        const UINT selection=mode==5?(t==2?0:t==4?1:t==6?2:3):std::min(mode,3u);
        const bool ghost=(selection&1)!=0, boil=(selection&2)!=0;
        const bool realMotion=f.motion!=nullptr;
        const bool runGhost=realMotion && f.depth && ghost;
        const bool runBoil=realMotion && boil;
        e.forceSeparate=mode==5 && (t==8 || t==9);
        const bool wantJoint=runBoil && runGhost && !e.forceSeparate && !e.injectFailure;
        auto cmd=g.cmd.Get();
        // Exclude initial allocation, cuts, new sizes, interruptions and switches from warm diagnostics.
        const bool warm=!partial && mode<4 && t>=2 && t<=5;
        auto record=[&](auto& pass,UINT i)
        {
            *counts[i]=0;
            if(warm && i<3)time.Mark(g,2*i);
            const auto start=Clock::now();
            auto* out=pass.Record(cmd,f,scene.answer.Get(),t!=0,boil?.2f:0.f,ghost);
            const auto elapsed=std::chrono::duration<double,std::milli>(Clock::now()-start).count();
            if(warm && i<3)
            {
                time.Mark(g,2*i+1);
                time.cpuMs[i]+=elapsed;
            }
            if(!t)std::printf("mode=%u route=%u first record including setup %.3f ms\n",mode,i,elapsed);
            const UINT expected=2*UINT(runBoil)+UINT(runGhost)-UINT(i==2 && wantJoint);
            if(*counts[i]!=expected || pass.GhostActive()!=runGhost || pass.GhostFailed() ||
               (out==scene.answer.Get())!=(expected==0))
                Fail("dispatch count, fallback or actual eligibility");
            snapshots[i].Capture(g,pass,out,runBoil);
        };
        for(char route:order)
        {
            switch(route)
            {
            case '0': record(a,0);break;
            case '1': record(b,1);break;
            case '2': record(e,2);break;
            case '3': record(reviewed,3);break;
            default: Fail("bad path");
            }
        }
        Barrier(cmd,f.motion,f.motionState,readState);
        Barrier(cmd,f.colour,f.colourState,readState);
        if(wantJoint)++joinedFrames;
        if(warm){ time.Resolve(g); ++measured; }
        std::printf("replay mode %u frame %u submitting\n",mode,t);
        auto trace=[&](const char* stage) {
            if(!t || mode==3)
                std::printf("W3 pid=%lu mode=%u frame=%u paths=%s list=%p queue=%p gen=%llu target=%llu done=%llu stage=%s\n",
                    GetCurrentProcessId(),mode,t,order.c_str(),static_cast<void*>(cmd),static_cast<void*>(g.queue.Get()),
                    g.validated,g.value+1,g.fence->GetCompletedValue(),stage);
        };
        trace("close");
        Check(cmd->Close(),"W3 Close");
        ID3D12CommandList* submittedList[]={cmd};
        trace("execute");
        g.queue->ExecuteCommandLists(1,submittedList);
        trace("signal-wait");
        g.Wait();
        trace("validated-fence");
        ++g.validated;
        g.Messages();
        g.uploads.clear();
        trace("reset");
        Check(g.allocator->Reset(),"W3 allocator reset");
        Check(cmd->Reset(g.allocator.Get(),nullptr),"W3 list reset");
        std::printf("replay mode %u frame %u readback\n",mode,t);
        if(warm)time.Collect(g);
        if(runBoil || runGhost)
        {
            ID3D12CommandList* lists[]={cmd};
            a.Submitted(g.queue.Get(),1,lists);
            b.Submitted(g.queue.Get(),1,lists);
            e.Submitted(g.queue.Get(),1,lists);
            reviewed.Submitted(g.queue.Get(),1,lists);
            g.Wait(); // Test fixture releases the list and its readbacks before reuse.
        }
        for(char route:order)snapshots[route-'0'].Read(g,f.width,f.height,runGhost);
        if(partial)
        {
            if(order=="013" && (!snapshots[0].Equal(snapshots[1],t,"legacy product") ||
                                !snapshots[3].Equal(snapshots[1],t,"legacy reviewed")))
                Fail("legacy system product paths differ");
            for(char route:order)
            {
                const auto& v=snapshots[route-'0'].bytes[0];
                for(UINT i=0;i<width*height;++i)
                    if(std::memcmp(v.data()+8*i+6,&scene.nr[4*i+3],2))Fail("probe alpha");
            }
            continue;
        }
        if(!snapshots[0].Equal(snapshots[1],t,"independent"))
            Fail("regression against d0cff78");
        if(!snapshots[3].Equal(snapshots[1],t,"reviewed"))
            Fail("regression against 61846f32");
        if(!FallbackMatches(snapshots[2],snapshots[1],t,wantJoint,differs,true))
            Fail("fallback differs");
        if(mode==5 && (t==0 || t==8))
        {
            // Inject one byte on the joint route and again after switching back to separate passes.
            auto& pixel=snapshots[2].bytes[0][123];
            const auto saved=pixel;
            pixel=snapshots[1].bytes[0][123]^1;
            const bool verdict=FallbackMatches(snapshots[2],snapshots[1],t,wantJoint,injected,false);
            pixel=saved;
            if(verdict!=(t==0) || injected!=1)Fail("missed fallback fault after a joint mismatch");
        }
        if(mode==0 && t==0)
        {
            snapshots[1].bytes[0][2]^=1;
            if(snapshots[0].Equal(snapshots[1],t,nullptr))Fail("undetected one-byte fault");
            snapshots[1].bytes[0][2]^=1;
        }
        const auto& output=snapshots[1].bytes[0];
        const auto& packed=snapshots[1].bytes[4];
        for(UINT y=0;y<height;++y)for(UINT x=0;x<width;++x)
        {
            const UINT pixel=y*width+x;
            if(std::memcmp(output.data()+8*pixel+6,&scene.nr[4*pixel+3],2))Fail("alpha");
            const bool different=std::memcmp(output.data()+8*pixel,&scene.nr[4*pixel],8)!=0;
            if(x>=f.width || y>=f.height)
            {
                if(different)Fail("padding changed");
                continue;
            }
            if(runGhost)
            {
                const auto age=packed[8*(y*f.width+x)]&7;
                if(age>4)Fail("age outside 0..4");
                ++ages[age];
                if(mode==1 && t<6 && bool(age)!=different)Fail("age/change mask");
            }
            changed+=different;
        }
    }
    if(partial)
    {
        std::printf("W3 probe mode=%u paths=%s frames=%u complete\n",mode,order.c_str(),frames);
        return {};
    }
    if(differs || (mode==3 && joinedFrames!=23) || (mode==5 && joinedFrames!=7))
        Fail("W3 joint output or coverage changed");
    if((mode==0 && changed) || (mode==4 && !e.jointFailed) || (mode==3 && !joinedFrames))
        Fail("incomplete replay");
    if(mode==1)for(auto n:ages)if(!n)Fail("missing timer phase");
    std::printf("mode=%u frames=%u d0cff78/61846f32/current bit exact, alpha and padding retained, changed=%u "
                "ages=%u/%u/%u/%u/%u joint=%u mismatched=%u %s\n",mode,frames,changed,
                ages[0],ages[1],ages[2],ages[3],ages[4],joinedFrames,differs,
                differs?"joint rejected":"comparison passed");
    std::array<double,3> means;
    means.fill(std::numeric_limits<double>::quiet_NaN());
    if(measured && time.samples)
        for(int i=0;i<3;++i)
        {
            means[i]=time.gpuMs[i]/time.samples;
            std::printf("WARP diagnostic only mode=%u route=%d warm CPU record %.4f ms GPU interval %.4f ms n=%u\n",
                        mode,i,time.cpuMs[i]/measured,means[i],time.samples);
        }
    return means;
}
} // namespace

int main(int argc, char** argv)
{
    std::setvbuf(stdout,nullptr,_IONBF,0);
    SetUnhandledExceptionFilter(ReplayFault);
    std::puts("compiling reference shaders");
    Programs();
    if(argc==2 && std::string(argv[1])=="--programs")return 0;
    const std::string order=argc>1?argv[1]:"0123";
    const bool direct=argc>2 && std::string(argv[2])=="direct";
    if(order.empty() || order.size()>4 || order.find_first_not_of("0123")!=std::string::npos)
        Fail("invalid path request");
    for(char c:order)if(order.find(c)!=order.rfind(c))Fail("duplicate path");
    if(order.size()!=4 && !direct)Fail("partial sequence");
    const wchar_t* requested=_wgetenv(L"W3_SIGNED_WARP");
    HMODULE selected=nullptr;
    if(requested)
    {
        if(!std::filesystem::path(requested).is_absolute())Fail("WARP path must be absolute");
        selected=LoadLibraryExW(requested,nullptr,LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_SYSTEM32);
        if(!selected)Fail("cannot load test WARP");
    }
    std::puts("initializing WARP and GPU validation");
    Gpu g;
    g.Init(true,true);
    if(!g.gpuBased || !g.debugLayer || !g.info)Fail("GPU-based validation unavailable");
    wchar_t file[32768]{};
    auto loaded=GetModuleHandleW(L"d3d10warp.dll");
    if(!loaded || !GetModuleFileNameW(loaded,file,32768))Fail("identify WARP");
    if(requested && (loaded!=selected || !std::filesystem::equivalent(requested,file)))Fail("unexpected WARP");
    std::printf("W3 pid=%lu dll=%ls sdk=%u validation=%s paths=%s direct=%d\n",
        GetCurrentProcessId(),file,D3D12SDKVersion,g.Mode(),order.c_str(),int(direct));
    GhostReplayScene scene;
    scene.Init(g);
    VerifyDepthGuide503(g,scene);
    std::array<double,3> times[6];
    if(direct)Replay(g,scene,3,order);
    else for(UINT i=0;i<6;++i)times[i]=Replay(g,scene,i,order);
    if(!direct && std::isfinite(times[3][2]))
        std::printf("WARP diagnostic GPU intervals ms, no game or FPS inference. A change=%.5f B change=%.5f "
                    "B-A=%.5f D-C=%.5f E-D=%.5f\n",times[0][1]-times[0][0],times[1][1]-times[1][0],
                    times[1][1]-times[0][1],times[3][1]-times[2][1],times[3][2]-times[3][1]);
    g.Messages();
    if(g.warnings)Fail("D3D12 warning");
    if(direct)std::puts("PASS W3 route probe");
    else std::puts("PASS WARP independent chain and fallback. Joint results are experimental only.");
}
