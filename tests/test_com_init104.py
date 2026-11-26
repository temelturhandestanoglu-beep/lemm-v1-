#!/usr/bin/env python3
"""Execute production COM replacement and XeLL loader readiness at native boundaries.

COM QueryInterface/refcount and DLL export lookup are CPU boundary doubles.
No Windows provider DLL, driver, GPU or game acceptance is claimed.
"""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def function(source, signature):
    start = source.index(signature)
    opening = source.index("{", start)
    end, depth = opening + 1, 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]


def run(source, out):
    out.mkdir(parents=True, exist_ok=True)
    manifest, results = [], []

    def take(path, signature):
        body = function((source / path).read_text(encoding="utf-8-sig"), signature)
        manifest.append({"path": path, "signature": signature,
                         "sha256": hashlib.sha256(body.encode()).hexdigest()})
        return body

    replacement = take("OptiScaler/framegen/IFGFeature.h",
                       "template <typename T> void ReplaceWithRealObject(")
    probe = take("OptiScaler/framegen/IFGFeature.cpp",
                 "bool IFGFeature::CheckForRealObject(")
    com = r'''
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>
#define LOG_INFO(...)
using HRESULT=int;
constexpr int S_OK=0;
struct IID { unsigned Data1=0; };
int IIDFromString(const wchar_t*,IID* iid){iid->Data1=1;return S_OK;}
void check(bool ok,const char* message){if(!ok)throw std::runtime_error(message);}
struct IUnknown {
    unsigned refs=1, adds=0, releases=0;
    bool alive=true, answers=false;
    IUnknown* real=nullptr;
    void AddRef(){check(alive,"AddRef after final Release");++refs;++adds;}
    unsigned Release(){
        check(alive&&refs,"unowned/double Release");++releases;
        if(!--refs){alive=false;if(real&&real!=this)real->Release();}
        return refs;
    }
    HRESULT QueryInterface(const IID&,void** out){
        check(alive,"QI after final Release");*out=nullptr;
        if(!answers)return -1;
        auto* target=real?real:this;target->AddRef();*out=target;return S_OK;
    }
};
class IFGFeature {public:
    IID streamlineRiid{};
    bool CheckForRealObject(std::string,IUnknown*,IUnknown**);
@REPLACE@
};
@PROBE@
int main(int argc,char** argv){
    if(argc!=2)return 2;
    try{
        const std::string mode=argv[1];IFGFeature feature;
        if(mode=="owned-proxy"){
            for(int i=0;i<1000;++i){
                IUnknown real,proxy;proxy.answers=true;proxy.real=&real;
                IUnknown* owned=&proxy;feature.ReplaceWithRealObject("test",owned);
                check(owned==&real&&!proxy.alive&&real.alive&&real.refs==1,
                      "owned replacement leaked proxy or lost native reference");
                owned->Release();check(!real.alive&&real.refs==0,"native reference leaked after owner release");
            }
        }else if(mode=="same-object"){
            IUnknown object;object.answers=true;IUnknown* owned=&object;
            feature.ReplaceWithRealObject("test",owned);
            check(owned==&object&&object.alive&&object.refs==1,"identity replacement prematurely released object");
            owned->Release();check(!object.alive,"identity replacement leaked reference");
        }else if(mode=="query-failed"){
            IUnknown object;IUnknown* owned=&object;feature.ReplaceWithRealObject("test",owned);
            check(owned==&object&&object.refs==1&&object.releases==0,"failed QI modified owned reference");
            owned->Release();
        }else if(mode=="borrowed-probe"){
            IUnknown real,proxy;proxy.answers=true;proxy.real=&real;IUnknown* borrowed=nullptr;
            check(feature.CheckForRealObject("test",&proxy,&borrowed),"borrowed probe failed");
            check(borrowed==&real&&real.refs==1&&proxy.refs==1,"probe changed reference ownership");
            proxy.Release();check(!proxy.alive&&!real.alive,"borrowed alias retained an extra ownership");
        }else return 2;
        std::cout<<"PASS production COM "<<mode<<"\n";return 0;
    }catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
}
'''.replace("@REPLACE@", replacement).replace("@PROBE@", probe)

    proxy_path = "OptiScaler/proxies/XeLL_Proxy.h"
    proxy_source = (source / proxy_path).read_text()
    signatures = ["static HMODULE Module()", "static bool InitXeLLProper()",
                  "static bool InitXeLL()", "static bool HookXeLL(HMODULE libxellModule)"]
    if "static bool HasRequiredExports()" in proxy_source:
        signatures.insert(0, "static bool HasRequiredExports()")
    proxy_bodies = "\n".join(take(proxy_path, signature) for signature in signatures)
    import re
    exports = re.findall(r"inline static (PFN_\w+) (_\w+)\s*=\s*nullptr;", proxy_source)
    proxy = r'''
#include <algorithm>
#include <filesystem>
#include <iostream>
#include <optional>
#include <string>
#include <vector>
#define LOG_INFO(...)
#define LOG_DEBUG(...)
using HMODULE=void*;using DWORD=unsigned;constexpr int MAX_PATH=260;
int loads=0,patchWrites=0;std::string missing;bool optionalMissing=false;
DWORD GetModuleFileNameW(HMODULE,wchar_t* dst,DWORD){
    const std::wstring path=L"C:/provider/libxell.dll";
    std::copy(path.begin(),path.end(),dst);dst[path.size()]=0;return path.size();
}
std::string wstring_to_string(const std::wstring& s){return {s.begin(),s.end()};}
struct Config{
    std::optional<std::wstring> MainDllPath{L"C:/opti"},XeLLLibrary{L"C:/provider/libxell.dll"};
    static Config* Instance(){static Config c;return &c;}
};
namespace Util{
    bool MfgUnlockerOwnsProvider(){return false;}
    void LoadProxyLibrary(const std::wstring&,const std::wstring&,const std::wstring&,HMODULE*,HMODULE* out){
        ++loads;*out=reinterpret_cast<void*>(1);
    }
}
namespace XeLLUnlock{void Apply(HMODULE){++patchWrites;}}
namespace spdlog{void info(const char*){}}
struct ScopedSkipDxgiLoadChecks{};
namespace KernelBaseProxy{
    void* Resolve(HMODULE,const char* name){
        const std::string n=name;
        if(n==missing)return nullptr;
        if(optionalMissing && (n=="xellD3D12SetAppQueue" || n=="xellSetDisplayInfo" ||
            n=="xellSetFgEnabled" || n=="xellSetGeneratedFramesCount" ||
            n=="xellGetLastPresentStartFrameId" || n=="xellQueryInterface" ||
            n=="xellGetContextParameterP" || n=="xellSetContextParameterP" ||
            n=="xellGetVersion"))return nullptr;
        return reinterpret_cast<void*>(2);
    }
    auto GetProcAddress_(){return &Resolve;}
}
using PVOID=void*;
@TYPES@
class XeLLProxy {public:
    inline static HMODULE _dll=nullptr,_memoryDll=nullptr;
    inline static std::wstring _dllPath;
    inline static PVOID _xellQueryInterface=nullptr,_xellGetContextParameterP=nullptr,_xellSetContextParameterP=nullptr;
@FIELDS@
    static bool InitXeLLInput(){return true;} // OS detour boundary is outside this readiness test.
@BODIES@
};
int main(int argc,char** argv){
    if(argc!=2)return 2;const std::string mode=argv[1];
    optionalMissing=mode=="optional-absent";
    if(mode!="complete"&&!optionalMissing)missing=mode;
    const bool want=mode=="complete"||optionalMissing;
    const bool first=XeLLProxy::InitXeLL(),second=XeLLProxy::InitXeLL();
    const bool hook=XeLLProxy::HookXeLL(reinterpret_cast<void*>(1));
    std::cout<<mode<<" first="<<first<<" second="<<second<<" hook="<<hook
             <<" usable="<<(XeLLProxy::Module()!=nullptr)<<" loads="<<loads<<" patches="<<patchWrites<<"\n";
    if(first!=want||second!=want||hook!=want||(XeLLProxy::Module()!=nullptr)!=want)return 1;
    if(loads!=1||patchWrites!=1)return 1;
    return 0;
}
'''
    proxy = proxy.replace("@TYPES@", "\n".join("using "+typ+"=void*;" for typ, _ in exports))
    fields = "\n".join("inline static "+typ+" "+name+"=nullptr;" for typ, name in exports)
    fields += "\n" + "\n".join("inline static bool "+name+"=false;"
                                for name in re.findall(r"inline static bool (\w+)\s*=", proxy_source))
    proxy = proxy.replace("@FIELDS@", fields).replace("@BODIES@", proxy_bodies)

    fixtures = [
        ("owned_com", com, ["owned-proxy", "same-object", "query-failed", "borrowed-probe"]),
        ("xell_proxy", proxy, ["complete", "optional-absent", "xellDestroyContext",
          "xellSetSleepMode", "xellGetSleepMode", "xellSleep", "xellAddMarkerData",
          "xellSetLoggingCallback", "xellGetFramesReports", "xellD3D12CreateContext"]),
    ]
    for name, text, cases in fixtures:
        unit, binary = out / (name+".cpp"), out / name
        unit.write_text(text)
        command = ["c++", "-std=c++20", "-O1", "-g", "-fsanitize=undefined",
                   "-fno-sanitize-recover=all", str(unit), "-o", str(binary)]
        compiled = subprocess.run(command, capture_output=True, text=True)
        (out / (name+"-compile.log")).write_text(compiled.stdout+compiled.stderr)
        if compiled.returncode:
            print(compiled.stderr)
            results.append({"fixture": name, "case": "compile", "exit_code": compiled.returncode})
            continue
        for case in cases:
            result = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=20)
            (out / (name+"-"+case+".log")).write_text(result.stdout+result.stderr)
            results.append({"fixture": name, "case": case, "exit_code": result.returncode})
            print(("PASS " if result.returncode == 0 else "FAIL ")+name+" "+case)
    report = {"production": manifest, "cases": results, "gpu_tested": False,
              "scope": "verbatim production bodies; modeled COM and Windows loader boundaries"}
    (out / "results.json").write_text(json.dumps(report, indent=2)+"\n")
    return int(any(result["exit_code"] != 0 for result in results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=ROOT)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(run(args.source.resolve(), args.out.resolve()))

