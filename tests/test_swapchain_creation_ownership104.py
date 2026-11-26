#!/usr/bin/env python3
"""Execute production swapchain construction expressions and ownership transfer.

The actual constructor call expressions are extracted from every native/proxy
hook path; COM objects and the wrapper constructor are native-boundary doubles.
The wrapper consumes its base creation reference, matching its production
constructor/Release contract. No GPU or full hook execution is claimed.
"""
from pathlib import Path
import argparse
import hashlib
import json
import re
import subprocess

from test_com_init104 import function

ROOT = Path(__file__).resolve().parents[1]


def run(source, out):
    out.mkdir(parents=True, exist_ok=True)
    manifest, statements = [], []
    for path in ("OptiScaler/hooks/DxgiFactory_Hooks.cpp",
                 "OptiScaler/hooks/DxgiFactory_WrappedCalls.cpp",
                 "OptiScaler/hooks/D3D11_Hooks.cpp"):
        text = (source / path).read_text(encoding="utf-8-sig")
        for match in re.finditer(r"\*ppSwapChain\s*=\s*(?:new WrappedIDXGISwapChain4|WrappedIDXGISwapChain4::WrapCreationReference)\(", text):
            end, depth = match.end(), 1
            while depth:
                depth += (text[end] == "(") - (text[end] == ")")
                end += 1
            end = text.index(";", end) + 1
            statement = text[match.start():end]
            statements.append(statement)
            manifest.append({"path": path, "line": text.count("\n", 0, match.start()) + 1,
                "sha256": hashlib.sha256(statement.encode()).hexdigest()})
    header_path = "OptiScaler/wrapped/wrapped_swapchain.h"
    header = (source / header_path).read_text(encoding="utf-8-sig")
    helper = ""
    signature = ("static WrappedIDXGISwapChain4* WrapCreationReference(" if "static WrappedIDXGISwapChain4* WrapCreationReference(" in header
                 else "static IDXGISwapChain* TransferCreationReference(")
    if signature in header:
        helper = function(header, signature)
        manifest.append({"path": header_path, "signature": signature,
            "sha256": hashlib.sha256(helper.encode()).hexdigest()})
    wrappers = []
    for index, statement in enumerate(statements):
        wrappers.append(f"void wrap{index}(IDXGISwapChain** ppSwapChain, IDXGISwapChain* realSC, IUnknown* realDevice){{\n"
            "    IUnknown* readDevice=realDevice;\n"
            "    struct Desc{HWND OutputWindow=nullptr;UINT Flags=0;} localDesc;\n"
            "    auto* pSwapChainDesc=&localDesc;HWND hWnd=nullptr;void* pWindow=nullptr;\n"
            + statement + "\n}")
    fixture = r'''
#include <iostream>
#include <new>
#include <stdexcept>
#include <string>
using HWND=void*;using UINT=unsigned;
void check(bool ok,const char* message){if(!ok)throw std::runtime_error(message);}
struct IUnknown {
    unsigned refs=1;bool alive=true;IUnknown* real=nullptr;
    virtual ~IUnknown()=default;
    void AddRef(){check(alive,"AddRef after final Release");++refs;}
    virtual unsigned Release(){
        check(alive&&refs,"unowned/double Release");
        if(!--refs){alive=false;if(real&&real!=this)real->Release();}
        return refs;
    }
};
using IDXGISwapChain=IUnknown;using IDXGISwapChain1=IUnknown;
bool failAllocation=false,failConstructor=false;
struct WrappedIDXGISwapChain4: IUnknown {
    IUnknown* device;
    static void* operator new(std::size_t bytes){if(failAllocation)throw std::bad_alloc();return ::operator new(bytes);}
    static void operator delete(void* p){::operator delete(p);}
    WrappedIDXGISwapChain4(IDXGISwapChain* owned,IUnknown* d,HWND,UINT,bool,bool=false):device(d){
        if(failConstructor)throw std::runtime_error("controlled constructor failure");
        check(owned&&owned->alive,"constructor received dead native object");real=owned;
        if(device)device->AddRef();
    }
    unsigned Release()override{
        const auto remaining=IUnknown::Release();if(!remaining&&device){device->Release();device=nullptr;}
        return remaining;
    }
@HELPER@
};
@WRAPPERS@
using Wrap=void(*)(IDXGISwapChain**,IDXGISwapChain*,IUnknown*);
Wrap wraps[]={@TABLE@};
int main(int argc,char** argv){
    if(argc!=3)return 2;
    try {
        const unsigned entry=std::stoul(argv[1]);const std::string mode=argv[2];
        if(entry>=sizeof(wraps)/sizeof(wraps[0]))return 2;
        IUnknown native,proxy,outer,device;proxy.real=&native;outer.real=&proxy;
        const bool direct=mode=="native"||mode=="constructor-native",nested=mode=="nested-proxy",held=mode=="held-native";
        if(held)native.AddRef();
        IDXGISwapChain* output=direct?&native:nested?&outer:&proxy;
        if(mode=="constructor-failure"||mode=="allocation-failure"||mode=="constructor-native"){
            auto* original=output;failAllocation=mode=="allocation-failure";failConstructor=!failAllocation;
            bool rejected=false;try{wraps[entry](&output,&native,&device);}catch(const std::exception&){rejected=true;}
            check(rejected&&output==original&&output->alive&&output->refs==1,
                  "failed wrapper creation left caller with dead original owner");
            check(native.alive&&native.refs==1&&device.refs==1,"failed wrapper creation leaked temporary ownership");
            output->Release();check(!native.alive,"failed wrapper caller release leaked native");
            std::cout<<"PASS callsite="<<entry<<" mode="<<mode<<"\n";return 0;
        }
        wraps[entry](&output,&native,&device);
        check(output&&output->alive&&output->real==&native,"wrapper did not retain native identity");
        check(native.alive&&native.refs==(held?2u:1u),"native creation reference lost or duplicated");
        if(!direct)check(!proxy.alive&&proxy.refs==0,"owned creation proxy leaked");
        if(nested)check(!outer.alive&&outer.refs==0,"outer creation proxy leaked");
        check(device.refs==2,"wrapper did not retain borrowed device");
        output->Release();delete output;
        check(device.refs==1,"wrapper device reference leaked");
        if(held){check(native.alive&&native.refs==1,"wrapper stole external native ownership");native.Release();}
        check(!native.alive&&native.refs==0,"native reference leaked at final wrapper release");
        device.Release();
        std::cout<<"PASS callsite="<<entry<<" mode="<<mode<<"\n";return 0;
    }catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
}
'''.replace("@HELPER@", helper).replace("@WRAPPERS@", "\n".join(wrappers)).replace(
        "@TABLE@", ",".join(f"&wrap{index}" for index in range(len(statements))))
    unit, binary = out / "swapchain.cpp", out / "swapchain"
    unit.write_text(fixture)
    command = ["c++", "-std=c++20", "-O1", "-g", "-fsanitize=undefined",
               "-fno-sanitize-recover=all", str(unit), "-o", str(binary)]
    compiled = subprocess.run(command, capture_output=True, text=True)
    (out / "compile.log").write_text(compiled.stdout + compiled.stderr)
    results = [{"case": "compile", "exit_code": compiled.returncode}]
    if compiled.returncode:
        print(compiled.stderr)
    else:
        for index in range(len(statements)):
            for mode in ("proxy", "native", "nested-proxy", "held-native", "constructor-failure", "allocation-failure", "constructor-native"):
                result = subprocess.run([str(binary), str(index), mode], capture_output=True, text=True, timeout=20)
                name = f"callsite{index}-{mode}"
                (out / (name + ".log")).write_text(result.stdout + result.stderr)
                results.append({"case": name, "exit_code": result.returncode})
                print(("PASS " if result.returncode == 0 else "FAIL ") + name)
    (out / "results.json").write_text(json.dumps({"production": manifest, "cases": results,
        "callsites": len(statements), "scope": "production constructor call expressions and transfer helper; boundary doubles",
        "gpu_tested": False}, indent=2) + "\n")
    return int(any(result["exit_code"] for result in results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=ROOT)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(run(args.source.resolve(), args.out.resolve()))
