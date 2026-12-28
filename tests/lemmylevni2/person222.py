"""Probe the installed optional component by model, with no worker or GPU dependency."""
from pathlib import Path
import subprocess, tempfile
source = r'''
#include "PersonFiles.h"
#include <cassert>
#include <fstream>
#include <cstdio>
using namespace DlssNr::Person;
int main(){
    Installation files;
    int probes=0;
    auto check=[&](int index=0,bool refresh=false){
        return files.Check(index,refresh,[&]{
            ++probes;
            return InspectFiles(".",index==0?L"pphumanseg.onnx":L"yunet.onnx");
        });
    };
    for(int i=0;i<100000;++i) assert(check()==Availability::MissingWorker);
    assert(probes==1 && !files.restart.load());
    std::ofstream("person-worker.exe")<<"test";
    assert(check(0,true)==Availability::MissingRuntime);
    std::ofstream("onnxruntime.dll")<<"test";
    assert(check(0,true)==Availability::MissingModel);
    std::ofstream("pphumanseg.onnx")<<"test";
    assert(check(0,true)==Availability::Installed && files.restart.exchange(false));
    assert(check(1)==Availability::MissingModel && check()==Availability::Installed);
    assert(files.Check(2,true,[]()->Availability {throw 1;})==Availability::ReadError);
    std::remove("person-worker.exe");
    assert(check(0,true)==Availability::MissingWorker);
    std::puts("PASS person: 100000 cached probes, missing files, model, transient exception, repair and uninstall");
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe=Path(tmp)/'person'
    inc=Path(__file__).resolve().parents[2]/'OptiScaler/dlssnr/person'
    subprocess.run(['g++','-std=c++20','-Wall','-Werror','-I',inc,'-x','c++','-','-o',exe],input=source,text=True,check=True)
    subprocess.run([exe],cwd=tmp,check=True)
