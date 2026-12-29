"""Probe actual installation, activation and mask guards. Windows also runs the IPC peer fixture."""
from pathlib import Path
import os
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
inc = root / 'OptiScaler/dlssnr/person'
source = r'''
#include "PersonSummary.h"
#include <cassert>
#include <fstream>
#include <iostream>
#include <cstdio>
#include <vector>
#include <thread>
using namespace DlssNr::Person;
using namespace DlssNr::Status222;
template<class T> struct Field {
    T value;
    T value_or_default() const { return value; }
    void operator=(T v){value=v;}
};
struct Profile {
    Field<bool> NrPersonPartition{false}, DlssNrEnabled{true}, NrPersonDebugMask{false}, MochizukiRenoUnlockPasses{false};
    Field<float> NrPersonStrength{1.f}, NrPersonDetailGain{1.f};
    Field<int> NrPersonModel{0}, NrFaceInputSize{320};
    Field<unsigned> MochizukiRenoPassesMode{1}, MochizukiRenoPasses{3};
};
struct Mask {
    uint64_t tick=100, frame=2, epoch=3;
    unsigned width=1920, height=1080;
    std::vector<float> values{1,1,1,1};
};
int main(){
    Installation files;
    int probes=0;
    auto check=[&](int index=0,bool refresh=false){
        return files.Check(index,refresh,[&]{
            ++probes;
            return InspectFiles(".",ModelFileName(index));
        });
    };
    assert(ModelFileName(0)==L"pphumanseg.onnx" && ModelFileName(1)==L"yolo11n-seg.onnx" && ModelFileName(2)==L"yunet.onnx");
    for(int i=0;i<100000;++i) assert(check()==Availability::MissingWorker);
    assert(probes==1 && !files.restart.load());
    const auto missing=files.Read(0);
    assert(missing.worker==File::Missing && missing.runtime==File::Missing && missing.model==File::Missing);
    std::ofstream("person-worker.exe")<<"test";
    assert(check(0,true)==Availability::MissingRuntime);
    std::ofstream("onnxruntime.dll")<<"test";
    assert(check(0,true)==Availability::MissingModel);
    std::ofstream("pphumanseg.onnx")<<"test";
    assert(check(0,true)==Availability::Installed && files.restart.exchange(false));
    assert(check(1)==Availability::MissingModel && check()==Availability::Installed);
    assert(files.Check(2,true,[]()->Inspection {throw 1;})==Availability::ReadError);
    std::ofstream("person-worker.exe");
    const auto empty=check(0,true);
    std::cout<<"Empty worker distinct from missing: "<<(empty!=Availability::MissingWorker)<<std::endl;
    assert(empty==Availability::Empty && files.Read(0).worker==File::Empty);
    std::remove("person-worker.exe");
    assert(check(0,true)==Availability::MissingWorker);
    for(const char* file:{"person-worker.exe","onnxruntime.dll","pphumanseg.onnx"}){
        std::ofstream(file,std::ios::trunc).close();
        assert(check(0,true)==Availability::Empty);
        std::remove(file);
        std::filesystem::create_directory(file);
        assert(check(0,true)==Availability::ReadError);
        std::filesystem::remove(file);
#ifndef _WIN32
        // A symlink loop exercises the inaccessible path without relying on the test user's ACLs.
        std::filesystem::create_symlink(file,file);
        assert(check(0,true)==Availability::ReadError);
        std::filesystem::remove(file);
#endif
        std::ofstream(file)<<"repaired";
        assert(check(0,true)==Availability::Installed);
    }
    assert(files.restart.exchange(false));
    assert(check(2,true)==Availability::MissingModel);
    std::ofstream("yunet.onnx")<<"test";
    assert(check(2,true)==Availability::Installed);
    std::atomic<bool> inside{},resume{};
    std::thread probe([&]{
        files.Check(2,true,[&]{inside=true;while(!resume)std::this_thread::yield();return Inspection{Availability::Installed};});
    });
    while(!inside)std::this_thread::yield();
    assert(check(2)==Availability::Loading && check()==Availability::Installed);
    resume=true;probe.join();

    Profile cfg;
    View v{};
    int calls=0;
    auto inspect=[&](Availability state, bool before=true){
        return Summary(cfg,v,before,200,[&](int model,int input){
            ++calls;assert(model==cfg.NrPersonModel.value && input==320);return state;
        });
    };
    for(int i=0;i<100000;++i) assert(inspect(Availability::ReadError)==Availability::Off);
    cfg.NrPersonPartition.value=true;
    assert(PassCount(cfg)==1 && !Wanted(true,false,PassCount(cfg),{}));
    assert(inspect(Availability::MissingWorker)==Availability::Ineffective && calls==0);
    cfg.NrPersonStrength.value=.8f;
    const Settings control{.8f,1.f,false};
    assert(Wanted(true,false,PassCount(cfg),control) && !Wanted(true,true,PassCount(cfg),control));
    assert(!Wanted(false,false,2,control) && Wanted(true,false,2,{}));
    assert(inspect(Availability::MissingWorker,false)==Availability::Unsupported && calls==0);
    assert(inspect(Availability::MissingWorker)==Availability::MissingWorker);
    cfg.NrPersonStrength.value=1.f;
    cfg.NrPersonDebugMask.value=true;
    assert(inspect(Availability::Installed)==Availability::Installed);
    cfg.NrPersonDebugMask.value=false;
    cfg.MochizukiRenoPassesMode.value=0;
    assert(PassCount(cfg)==3 && inspect(Availability::Loading)==Availability::Loading);
    v.valid=true;v.frame.path=Path::After;
    assert(inspect(Availability::Ready)==Availability::Unsupported);
    v.frame.path=Path::Present;
    assert(inspect(Availability::Failed)==Availability::Unsupported);
    v.frame.path=Path::Before;v.frame.result=true;
    assert(inspect(Availability::Ready)==Availability::Ready);
    v.frame.personModel=0;v.frame.personMaskUntil=201;
    v.frame.Confirm(Result(true,true,false,2,2,2,0));
    assert(inspect(Availability::Ready)==Availability::Ready);
    v.frame.motion=true;
    assert(inspect(Availability::Ready)==Availability::Ready);
    v.frame.realDepth=true;
    v.frame.Confirm(Result(true,true,false,2,2,1,1));
    assert(inspect(Availability::Ready)==Availability::Ready);
    v.frame.Confirm(Result(true,true,false,2,2,2,0));
    assert(inspect(Availability::Ready)==Availability::Applied);
    assert(inspect(Availability::Failed)==Availability::Failed);
    assert(inspect(Availability::Loading)==Availability::Loading);
    cfg.NrPersonModel.value=2;
    assert(inspect(Availability::Ready)==Availability::Ready);
    v.frame.personModel=2;v.frame.personMaskUntil=200;
    assert(inspect(Availability::Ready)==Availability::Ready);
    v.frame.personMaskUntil=201;v.frame.result=false;
    assert(inspect(Availability::Ready)==Availability::Ready);
    v.valid=false;v.frame.result=true;
    assert(inspect(Availability::Ready)==Availability::Ready);
    const Mask mask;
    auto accepted=[&](uint64_t now, uint64_t frame, uint64_t gap=0, uint64_t epoch=3, unsigned width=1920){
        return AcceptMask(&mask,4,epoch,width,1080,now,frame,24,[=](uint64_t f){return gap!=f;});
    };
    assert(accepted(349,25) && accepted(350,26));
    assert(!accepted(351,25) && !accepted(200,27) && !accepted(99,3) && !accepted(100,1));
    assert(!accepted(120,4,3) && !accepted(120,4,0,4) && !accepted(120,4,0,3,1919));
    for(unsigned age=0;age<=24;++age)for(unsigned ms=0;ms<=250;++ms){
        float baseline=(std::min)(MaskFreshness(ms),age<=20?1.f:float(24-age)/4.f);
        assert(MaskWeight(ms,age)==baseline);
    }
    assert(MaskWeight(249,23)>0.f && MaskWeight(250,2)==0.f && MaskWeight(100,24)==0.f);
    std::puts("PASS person: 100000 cached probes, 100000 off, missing/empty/unreadable, repair, activation, model and 6275 mask weights");
}
'''
# Render the actual panel and compose the actual diagnostic text with deterministic UI and worker responses.
def extract(path, start, end):
    text=path.read_text(encoding='utf-8-sig')
    begin=text.index(start)
    return text[begin:text.index(end,begin)]

menu=extract(inc.parent/'DlssNr_Menu.cpp', 'static void PersonProtectionControls(', "// mochizuki's RenoDX stage")
report=extract(inc.parent/'amd/AmdBridge.cpp','std::string PersonStatus()', 'void TraceContextRelease(')
probe=r'''
#include "FaceModel.h"
#include <cstring>
#include <utility>
using UINT=unsigned;
struct Config : Profile { Field<bool> DlssNrPresent{false}; };
struct State {
    bool currentFeature=true;
    static State& Instance(){static State state;return state;}
};
uint64_t GetTickCount64(){return 100;}
namespace MenuLocale { const char* ActiveCode(){return "en";} }
namespace DlssNr::Backend {
enum class MochizukiPlace {BeforeSr,AfterSr};
MochizukiPlace MochizukiPlacementNow(){return MochizukiPlace::BeforeSr;}
}
namespace DlssNr::Person {
struct WorkerMessage { bool Off(){return true;} std::string Status(){return "person worker exited (7)";} };
WorkerMessage Worker(){return {};}
}
namespace DlssNr::AmdBridge {
int refreshes=0;
Person::Inspection PersonFiles(int,bool refresh){
    refreshes+=int(refresh);
    return {Availability::MissingWorker,File::Missing,File::Missing,File::Missing};
}
Person::Availability PersonAvailability(int,unsigned){return Availability::Failed;}
bool PersonRunning(){return false;}
void InvalidateHistory(){std::abort();}
struct Component { std::string Status(){return "Person protection active";} } component;
auto* person=&component;
struct Backend { bool load(){return true;} } backend;
''' + report + r'''
}
namespace DlssNr {
namespace ImGui {
bool click=false;
int fileRows=0;
bool Checkbox(const char*,bool*){return false;}
bool SliderFloat(const char*,float*,float,float,const char*){return false;}
template<class... T> bool Combo(const char*,int*,T...){return false;}
bool Button(const char*){return std::exchange(click,false);}
template<class... T> void TextWrapped(const char* fmt,T...){fileRows+=!!std::strstr(fmt,"person-worker.exe");}
}
void HelpMarker(const char*){}
''' + menu + r'''
void PanelCheck() {
    Config c;
    for(int i=0;i<100;++i)PersonProtectionControls(&c,1);
    assert(!ImGui::fileRows && !AmdBridge::refreshes);
    ImGui::click=true;
    for(int i=0;i<8;++i)PersonProtectionControls(&c,1);
    const auto message=AmdBridge::PersonStatus();
    std::cout<<"File rows after manual check "<<ImGui::fileRows<<"/8, failure: "<<message<<std::endl;
    assert(ImGui::fileRows==8 && AmdBridge::refreshes==1);
    assert(message=="person worker exited (7)");
}
}
'''
source=source.replace('int main(){',probe+'\nint main(){ DlssNr::PanelCheck();')

# Use the actual AmdBridge admission and Partition::Record refusal, with non-GPU resource descriptors.
bridge=inc.parent/'amd/AmdBridge.cpp'
guides=extract(bridge,'    const auto independentDepth =','    };')+'    };'
ready=extract(bridge,'    const bool personReady =','    s.firstPass =')
admission=extract(inc/'PersonPartition.h','        const auto depthDesc =','        try\n')
guard=r"""
#include <limits>
namespace DlssNr::Person {
bool Prepare(bool installed,int,int,unsigned){return installed;}
}
namespace PersonTest {
using UINT=unsigned;
constexpr int DXGI_FORMAT_UNKNOWN=0, DXGI_FORMAT_R16G16_FLOAT=34, DXGI_FORMAT_R32G32_FLOAT=16,
 DXGI_FORMAT_R16G16_SNORM=37, DXGI_FORMAT_R16G16B16A16_FLOAT=10, DXGI_FORMAT_R32G32B32A32_FLOAT=2;
constexpr int D3D12_COMMAND_LIST_TYPE_DIRECT=0,D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE=8,
 D3D12_RESOURCE_DIMENSION_TEXTURE2D=3,NVSDK_NGX_DLSS_Feature_Flags_MVLowRes=1;
struct D3D12_RESOURCE_DESC {
    unsigned Width=1920, Height=1080, DepthOrArraySize=1;
    struct {unsigned Count=1;} SampleDesc;
    int Dimension=D3D12_RESOURCE_DIMENSION_TEXTURE2D,Flags=0,Format=DXGI_FORMAT_R16G16_FLOAT;
};
struct Texture { D3D12_RESOURCE_DESC descriptor; auto GetDesc(){return descriptor;} };
namespace AmdPreSr {
int DepthReadFormat(int fmt){return fmt==41?41:DXGI_FORMAT_UNKNOWN;}
[[maybe_unused]] int ReadFormat(int fmt){return fmt;}
}
int Directory(){return 0;}
struct Trial {
    Texture colour,motion,depth,one,out;
    struct Frame {
        Texture *colour,*motion,*depth;
        unsigned width=1920,height=1080,motionWidth=0,motionHeight=0;
        float motionScaleX=1.f,motionScaleY=1.f,jitterX=0.f,jitterY=0.f;
        bool afterUpscale=false, fastMotionAvailable=true,postMotionConfirmed=false;
    } f{&colour,&motion,&depth};
    Trial(){depth.descriptor.Format=41;}
    unsigned flags=1, renderWidth=1920,renderHeight=1080,personModel=0,faceSize=320;
    bool installed=true,haveFlags=true,scaleXKnown=true,scaleYKnown=true,displayMotionDeclared=false,
         jitteredMotion=false,afterUpscale=false;
    struct {bool keep=false;} continuity;
    int GetType(){return D3D12_COMMAND_LIST_TYPE_DIRECT;}
    enum class ResetReason {Guides};
    void Restart(ResetReason){}
    void SetStatus(const char*){}
    Texture* record(){
        auto *first=&one,*final=&out;
        auto* c=this;
""" + admission + r"""
        return first;
    }
    bool active() {
        using namespace DlssNr;
""" + guides + r"""
        (void)currentMotion; (void)independentDepth;
""" + ready + r"""
        return personReady && record()!=&out;
    }
};
void test(){
    int errors=0,checks=0;
    const auto probe=[&](auto edit,bool expected){
        Trial t;edit(t);++checks;
        const bool active=t.active();
        errors+=active!=expected;
        if(checks<=2)std::cout<<"1920x1080 motion scale X="<<t.f.motionScaleX<<" person gate="<<active<<std::endl;
    };
    probe([](Trial& t){t.f.motionScaleX=0.f;},false);
    probe([](Trial&){},true);
    for(float scale:{-0.f,0.f,std::numeric_limits<float>::infinity(),-std::numeric_limits<float>::infinity(),
                     std::numeric_limits<float>::quiet_NaN(),-2.f,1.f}) {
        bool valid=scale==-2.f || scale==1.f;
        probe([=](Trial& t){t.f.motionScaleX=scale;},valid);
        probe([=](Trial& t){t.f.motionScaleY=scale;},valid);
    }
    probe([](Trial& t){t.f.depth=t.f.colour;},false);
    probe([](Trial& t){t.f.depth=t.f.motion;t.motion.descriptor.Format=41;},false);
    probe([](Trial& t){t.f.motion=t.f.colour;},false);
    probe([](Trial& t){t.f.depth=nullptr;},false);
    probe([](Trial& t){t.haveFlags=false;},false);
    probe([](Trial& t){t.scaleXKnown=false;},false);
    probe([](Trial& t){t.scaleYKnown=false;},false);
    probe([](Trial& t){t.renderWidth=0;},false);
    probe([](Trial& t){t.f.fastMotionAvailable=false;},false);
    probe([](Trial& t){t.f.motionWidth=1920;},false);
    probe([](Trial& t){t.jitteredMotion=true;},false);
    probe([](Trial& t){t.flags=0;},false);
    probe([](Trial& t){t.continuity.keep=true;},false);
    probe([](Trial& t){t.motion.descriptor.Width=1919;},false);
    probe([](Trial& t){t.motion.descriptor.Format=41;},false);
    probe([](Trial& t){t.depth.descriptor.Height=1079;},false);
    probe([](Trial& t){t.depth.descriptor.DepthOrArraySize=2;},false);
    probe([](Trial& t){t.motion.descriptor.Flags=D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE;},false);
    probe([](Trial& t){t.motion.descriptor.SampleDesc.Count=2;},false);
    probe([](Trial& t){t.flags=0;t.displayMotionDeclared=true;t.f.motionWidth=2560;t.f.motionHeight=1440;},false);
    probe([](Trial& t){t.flags=0;t.displayMotionDeclared=true;t.f.motionWidth=2560;t.f.motionHeight=1440;
                       t.motion.descriptor.Width=2560;t.motion.descriptor.Height=1440;},true);
    std::cout<<"Person guide admission "<<checks-errors<<"/"<<checks<<std::endl;
    assert(!errors);
}
}
"""
source=source.replace('int main(){',guard+'\nint main(){ PersonTest::test();')

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    if os.name == 'nt':
        src = tmp/'probe.cpp'
        src.write_text(source, encoding='utf-8')
        def build(path, output, *libs):
            exe = tmp/(output+'.exe')
            subprocess.run(['cl','/nologo','/std:c++20','/EHsc','/MT','/O2','/utf-8','/I'+str(inc),
                            str(path), '/Fe'+str(exe), *libs], cwd=tmp, check=True)
            return exe
        subprocess.run([build(src,'probe')],cwd=tmp,check=True,timeout=30)
        fixture=tmp/'fixture'
        fixture.mkdir()
        build(root/'tests/person_worker_fixture.cpp','fixture/person-worker')
        ipc=build(root/'tests/person_worker_ipc.cpp','peer')
        subprocess.run([ipc,fixture],cwd=tmp,check=True,timeout=100)
        warp=build(root/'tests/person_partition.cpp','partition','/link','d3d12.lib','dxgi.lib','d3dcompiler.lib')
        subprocess.run([warp,'--warp'],cwd=tmp,check=True,timeout=120)
    else:
        exe=tmp/'person'
        subprocess.run(['g++','-std=c++20','-Wall','-Werror','-pthread','-O1','-no-pie','-fsanitize=address,undefined',
                        '-fno-sanitize-recover=all','-I',inc,'-x','c++','-','-o',exe],input=source,text=True,check=True)
        subprocess.run([exe],cwd=tmp,check=True,timeout=30)
