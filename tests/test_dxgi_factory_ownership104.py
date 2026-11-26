#!/usr/bin/env python3
"""Execute all three production DXGI factory hooks with modeled COM ownership.

The native DXGI entry points, wrapping boundary and OS/module lookup are doubles;
the hook bodies and borrowed Streamline probe are extracted unchanged.
"""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess

from test_com_init104 import function

ROOT = Path(__file__).resolve().parents[1]


def run(source, out):
    out.mkdir(parents=True, exist_ok=True)
    manifest = []

    def take(path, signature):
        body = function((source / path).read_text(encoding="utf-8-sig"), signature)
        manifest.append({"path": path, "signature": signature,
                         "sha256": hashlib.sha256(body.encode()).hexdigest()})
        return body

    hooks = "\n".join(take("OptiScaler/hooks/Dxgi_Hooks.cpp",
                           "inline static HRESULT " + name + "(")
                       for name in ("hkCreateDXGIFactory", "hkCreateDXGIFactory1", "hkCreateDXGIFactory2"))
    probe = take("OptiScaler/Util.cpp", "bool Util::CheckForRealObject(")
    fixture = r'''
#include <chrono>
#include <iostream>
#include <stdexcept>
#include <string>
#include <thread>
#define LOG_INFO(...)
#define LOG_DEBUG(...)
using HRESULT=int;using UINT=unsigned;
constexpr HRESULT S_OK=0;
struct IID { unsigned Data1=0; };using REFIID=const IID&;
int IIDFromString(const wchar_t*,IID* iid){iid->Data1=1;return S_OK;}
void check(bool ok,const char* message){if(!ok)throw std::runtime_error(message);}
struct IUnknown {
    unsigned refs=1,queries=0;
    bool alive=true,answers=false;
    IUnknown* real=nullptr;
    virtual ~IUnknown()=default;
    void AddRef(){check(alive,"AddRef after final Release");++refs;}
    unsigned Release(){
        check(alive&&refs,"unowned/double Release");
        if(!--refs){alive=false;if(real&&real!=this)real->Release();}
        return refs;
    }
    HRESULT QueryInterface(const IID&,void** out){
        check(alive,"QI after final Release");++queries;*out=nullptr;
        if(!answers)return -1;
        auto* target=real?real:this;target->AddRef();*out=target;return S_OK;
    }
};
using IDXGIFactory=IUnknown;using IDXGIFactory1=IUnknown;using IDXGIFactory2=IUnknown;
struct WrappedIDXGIFactory7: IUnknown {
    explicit WrappedIDXGIFactory7(IUnknown* owned){check(owned&&owned->alive,"wrap dead object");real=owned;}
};
struct Setting{bool value=false;bool value_or_default()const{return value;}};
struct Config {
    Setting DxgiFactoryWrapping;
    static Config* Instance(){static Config c;return &c;}
};
enum class FGOutput {None,DLSSG};
struct State {
    FGOutput activeFgOutput=FGOutput::None;
    static State& Instance(){static State s;return s;}
    static int GetOwner(){return 0;}
    static void DisableChecks(int,const char*){}
    static void EnableChecks(int){}
};
bool hostCaller=false,creatingD3D12DeviceForLuma=false;
void* _ReturnAddress(){return nullptr;}
namespace DanielRuntime{bool IsHostCaller(void*){return hostCaller;}}
namespace Util {
    IID streamlineRiid{};
    bool CheckForRealObject(std::string,IUnknown*,IUnknown**);
    std::string WhoIsTheCaller(void*){return "game.exe";}
    void* GetCallerModule(void*){return nullptr;}
}
bool CheckDllName(std::string*,int*){return false;}
int skipDxgiWrappingNames=0;
void* slInterposerModule=reinterpret_cast<void*>(1);
struct ScopedCreatingD3DDevice{};
IUnknown* candidate=nullptr;HRESULT nativeResult=S_OK;int nativeCalls=0,hookCalls=0;
HRESULT nativeCreate(REFIID,IUnknown** out){++nativeCalls;*out=nativeResult==S_OK?candidate:nullptr;return nativeResult;}
HRESULT nativeCreate2(UINT,REFIID iid,IUnknown** out){return nativeCreate(iid,out);}
auto o_CreateDXGIFactory=&nativeCreate;
auto o_CreateDXGIFactory1=&nativeCreate;
auto o_CreateDXGIFactory2=&nativeCreate2;
namespace DxgiFactoryHooks{void HookToFactory(IUnknown* f){check(f&&f->alive,"hook dead factory");++hookCalls;}}
void CheckLumaAndReShade(IUnknown* f){check(f&&f->alive,"post-create dead factory");}
@PROBE@
@HOOKS@
int main(int argc,char** argv){
    if(argc!=3)return 2;
    try {
        const int entry=std::stoi(argv[1]);const std::string mode=argv[2];
        IUnknown native,proxy;
        const bool wrapped=mode=="proxy-wrapped";
        const bool identity=mode=="identity";
        const bool noProxy=mode=="native"||identity;
        proxy.answers=true;proxy.real=&native;
        native.answers=identity;
        candidate=noProxy?&native:&proxy;
        Config::Instance()->DxgiFactoryWrapping.value=wrapped;
        if(mode=="dlssg")State::Instance().activeFgOutput=FGOutput::DLSSG;
        if(mode=="host")hostCaller=true;
        if(mode=="luma")creatingD3D12DeviceForLuma=true;
        if(mode=="native-failure")nativeResult=-7;
        IID iid;IUnknown* output=nullptr;HRESULT result;
        if(entry==0)result=hkCreateDXGIFactory(iid,&output);
        else if(entry==1)result=hkCreateDXGIFactory1(iid,&output);
        else if(entry==2)result=hkCreateDXGIFactory2(0,iid,&output);
        else return 2;
        check(nativeCalls==1,"native create called more than once");
        if(mode=="native-failure"){
            check(result==-7&&output==nullptr&&proxy.queries==0&&hookCalls==0,
                  "native failure changed ownership or continued hooks");
        }else{
            check(result==S_OK&&output&&output->alive,"successful output not live");
            const bool preserved=mode=="dlssg"||mode=="host"||mode=="luma";
            if(preserved){
                check(output==&proxy&&proxy.refs==1&&proxy.queries==0,"bypass altered proxy ownership");
            }else if(noProxy){
                check(output==&native&&native.refs==1,"native/identity lost creation ownership");
            }else{
                check(!proxy.alive&&native.alive&&native.refs==1,
                      "owned factory replacement leaked proxy or lost native reference");
                check(wrapped?output->real==&native:output==&native,"incorrect output identity");
            }
            output->Release();
            check(!native.alive&&native.refs==0,"factory final Release leaked native object");
            if(wrapped)delete output;
        }
        std::cout<<"PASS factory="<<entry<<" mode="<<mode<<"\n";return 0;
    }catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
}
'''.replace("@PROBE@", probe).replace("@HOOKS@", hooks)
    unit, binary = out / "factory.cpp", out / "factory"
    unit.write_text(fixture)
    command = ["c++", "-std=c++20", "-O1", "-g", "-fsanitize=undefined",
               "-fno-sanitize-recover=all", str(unit), "-o", str(binary)]
    compiled = subprocess.run(command, capture_output=True, text=True)
    (out / "compile.log").write_text(compiled.stdout + compiled.stderr)
    results = [{"case": "compile", "exit_code": compiled.returncode}]
    if compiled.returncode:
        print(compiled.stderr)
    else:
        for entry in range(3):
            for mode in ("proxy", "proxy-wrapped", "native", "identity", "dlssg", "host", "luma", "native-failure"):
                result = subprocess.run([str(binary), str(entry), mode], capture_output=True, text=True, timeout=20)
                name = f"factory{entry}-{mode}"
                (out / (name + ".log")).write_text(result.stdout + result.stderr)
                results.append({"case": name, "exit_code": result.returncode})
                print(("PASS " if result.returncode == 0 else "FAIL ") + name)
    (out / "results.json").write_text(json.dumps({"production": manifest, "cases": results,
        "scope": "production factory hooks and probe; modeled COM, DXGI and wrapper boundaries",
        "gpu_tested": False}, indent=2) + "\n")
    return int(any(result["exit_code"] for result in results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=ROOT)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(run(args.source.resolve(), args.out.resolve()))
