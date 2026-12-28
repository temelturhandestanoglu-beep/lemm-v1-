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
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    if os.name == 'nt':
        src = tmp/'probe.cpp'
        src.write_text(source, encoding='utf-8')
        def build(path, output):
            exe = tmp/(output+'.exe')
            subprocess.run(['cl','/nologo','/std:c++20','/EHsc','/MT','/O2','/utf-8','/I'+str(inc),
                            str(path), '/Fe'+str(exe)], cwd=tmp, check=True)
            return exe
        subprocess.run([build(src,'probe')],cwd=tmp,check=True,timeout=30)
        fixture=tmp/'fixture'
        fixture.mkdir()
        build(root/'tests/person_worker_fixture.cpp','fixture/person-worker')
        ipc=build(root/'tests/person_worker_ipc.cpp','peer')
        subprocess.run([ipc,fixture],cwd=tmp,check=True,timeout=100)
    else:
        exe=tmp/'person'
        subprocess.run(['g++','-std=c++20','-Wall','-Werror','-pthread','-O1','-no-pie','-fsanitize=address,undefined',
                        '-fno-sanitize-recover=all','-I',inc,'-x','c++','-','-o',exe],input=source,text=True,check=True)
        subprocess.run([exe],cwd=tmp,check=True,timeout=30)
