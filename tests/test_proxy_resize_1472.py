#!/usr/bin/env python3
"""Execute production DXGI hook bodies against deterministic Windows/DXGI boundaries.

These CPU tests catch early size publication, incorrect zero-axis resolution,
FSR-disabled scaling and config misrouting. They make no Windows/GPU claim.
"""
import argparse
import hashlib
import json
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / "tools/dx9-x86/proxy_dxgi.cpp"


def function(source, signature):
    start = source.index(signature)
    brace = source.index("{", start)
    depth = 1
    end = brace + 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]


PRELUDE = r'''
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cwchar>
#include <cwctype>
#include <filesystem>
#include <iostream>
#include <map>
#include <mutex>
#include <string>
#include <tuple>
using UINT=unsigned; using BYTE=unsigned char; using LONG=long;
using HRESULT=std::int32_t; using DXGI_FORMAT=int; using BOOL=int;
#define STDMETHODCALLTYPE
#define SUCCEEDED(x) ((x)>=0)
#define FAILED(x) ((x)<0)
#define IID_PPV_ARGS(x) x
constexpr HRESULT S_OK=0, E_FAIL=-1, resizeFailure=static_cast<HRESULT>(0x887a0001u);
constexpr BOOL TRUE=1, FALSE=0;
struct RECT { LONG left=0,top=0,right=0,bottom=0; };
struct Window { RECT client{0,0,3000,1800}; bool query=true; };
using HWND=Window*;
bool GetClientRect(HWND w,RECT* r){if(!w||!w->query)return false;*r=w->client;return true;}
struct DXGI_RATIONAL{UINT Numerator=0,Denominator=0;};
struct DXGI_MODE_DESC {UINT Width=0,Height=0;DXGI_RATIONAL RefreshRate;};
struct DXGI_SWAP_CHAIN_DESC{DXGI_MODE_DESC BufferDesc;HWND OutputWindow=nullptr;BOOL Windowed=TRUE;};
struct DXGI_SWAP_CHAIN_DESC1{UINT Width=0,Height=0;};
struct DXGI_SWAP_CHAIN_FULLSCREEN_DESC{BOOL Windowed=TRUE;};
struct IUnknown{};struct IDXGIFactory{};struct IDXGIFactory2{};struct IDXGIOutput{};
struct ID3D11Resource {int marks=0,refs=0;void SetPrivateData(int,UINT,const BYTE*){++marks;}};
using ID3D11Texture2D=ID3D11Resource;
template<class T> struct ComPtr {
 T* ptr=nullptr; ~ComPtr(){if(ptr)--ptr->refs;} T* Get(){return ptr;}
};
struct IDXGISwapChain {
 UINT width=1280,height=720; HWND window=nullptr;HRESULT bufferResult=0,descResult=0;
 ID3D11Texture2D back;
 HRESULT GetBuffer(UINT,ComPtr<ID3D11Texture2D>* p){if(FAILED(bufferResult))return bufferResult;p->ptr=&back;++back.refs;return bufferResult;}
 HRESULT GetDesc(DXGI_SWAP_CHAIN_DESC* d){if(FAILED(descResult))return descResult;d->BufferDesc.Width=width;d->BufferDesc.Height=height;d->OutputWindow=window;return descResult;}
};
using IDXGISwapChain1=IDXGISwapChain;
std::recursive_mutex lock;
struct { IDXGISwapChain* device=nullptr;int drops=0;void Drop(){++drops;} } bridge;
void Log(const char*,...){}
constexpr wchar_t Section[]=L"DxgiX86";
std::filesystem::path hostFolder="/host/OptiScaler64";
using IniKey=std::tuple<std::string,std::wstring,std::wstring>;
std::map<IniKey,std::wstring> ini;
void GetPrivateProfileStringW(const wchar_t* s,const wchar_t* k,const wchar_t* def,wchar_t* value,UINT count,const char* path){
 auto found=ini.find({path,s,k}); const auto text=found==ini.end()?std::wstring(def):found->second;
 std::wcsncpy(value,text.c_str(),count-1);value[count-1]=0;
}
int _wcsicmp(const wchar_t* a,const wchar_t* b){std::wstring x(a),y(b);for(auto& c:x)c=std::towlower(c);for(auto& c:y)c=std::towlower(c);return x.compare(y);}
double _wtof(const wchar_t* x){return std::wcstod(x,nullptr);}
bool inPresent=false;
namespace virt {
 float scale=1.5f; UINT gameWidth=1920,gameHeight=1080,realWidth=1280,realHeight=720;
 bool hooked=true,failed=false;IDXGISwapChain* chain=nullptr;
 constexpr int Tag=0;
 bool Install(IUnknown*,void*,void*){return true;}
 HRESULT swapDesc(IDXGISwapChain* s,DXGI_SWAP_CHAIN_DESC* d){return s->GetDesc(d);}
}
struct Snapshot{UINT gw,gh,rw,rh;IDXGISwapChain* chain;};
Snapshot state(){return {virt::gameWidth,virt::gameHeight,virt::realWidth,virt::realHeight,virt::chain};}
bool operator==(Snapshot a,Snapshot b){return a.gw==b.gw&&a.gh==b.gh&&a.rw==b.rw&&a.rh==b.rh&&a.chain==b.chain;}
Snapshot beforeNative{};
HRESULT nativeResult=0;UINT calledWidth=0,calledHeight=0,calledCount=0,calledFlags=0;DXGI_FORMAT calledFormat=0;
int nativeCalls=0,dropsAtNative=0;
HRESULT resizeBuffers(IDXGISwapChain* s,UINT count,UINT w,UINT h,DXGI_FORMAT format,UINT flags){
 ++nativeCalls;beforeNative=state();calledWidth=w;calledHeight=h;calledCount=count;calledFormat=format;calledFlags=flags;dropsAtNative=bridge.drops;
 if(SUCCEEDED(nativeResult)){s->width=w?w:3000;s->height=h?h:1800;}return nativeResult;
}
IDXGISwapChain created;
HRESULT createSwapChain(IDXGIFactory*,IUnknown*,DXGI_SWAP_CHAIN_DESC* d,IDXGISwapChain** out){
 ++nativeCalls;beforeNative=state();calledWidth=d->BufferDesc.Width;calledHeight=d->BufferDesc.Height;
 if(SUCCEEDED(nativeResult)&&out){created.width=calledWidth?calledWidth:3000;created.height=calledHeight?calledHeight:1800;created.window=d->OutputWindow;*out=&created;}return nativeResult;
}
HRESULT createSwapChainForHwnd(IDXGIFactory2*,IUnknown*,HWND w,const DXGI_SWAP_CHAIN_DESC1* d,const DXGI_SWAP_CHAIN_FULLSCREEN_DESC*,IDXGIOutput*,IDXGISwapChain1** out){
 ++nativeCalls;beforeNative=state();calledWidth=d?d->Width:0;calledHeight=d?d->Height:0;
 if(SUCCEEDED(nativeResult)&&out){created.width=calledWidth?calledWidth:3000;created.height=calledHeight?calledHeight:1800;created.window=w;*out=&created;}return nativeResult;
}
bool Bridgeable(IUnknown* d){return d!=nullptr;}
bool Setting(const wchar_t*,bool fallback){return fallback;}
void Restyle(HWND,void*,bool){}
void HookSwapChain(IDXGISwapChain*){}
void omSetTargets(){}void omSetTargetsUavs(){}
'''

CASES = [
    "resize_failure", "resize_success_status", "resize_explicit", "resize_both_zero", "resize_width_zero", "resize_height_zero",
    "query_failure_failure", "query_failure_success", "minimized_failure", "minimized_success",
    "missing_window", "desc_failure", "partial_client_zero", "negative_client", "composition_failure",
    "query_failure_width_zero", "query_failure_height_zero", "fallback_recovery", "buffer_query_failure",
    "resize_no_scale", "resize_other_chain", "scale_native_off", "scale_native_missing",
    "scale_upscale_off", "scale_enabled", "scale_upscale_default", "scale_wrong_section",
    "scale_wrong_file", "scale_native_numeric_invalid", "scale_invalid", "scale_off_passthrough",
    "create_failure", "create_hwnd_failure", "create_width_zero", "create_height_zero",
    "create_hwnd_width_zero", "create_hwnd_height_zero", "create_unscaled_zero",
    "create_hwnd_unscaled_zero", "create_buffer_query_failure", "create_hwnd_buffer_query_failure",
]

MAIN = r'''
int errors=0;
void check(bool ok,const char* message){if(!ok){++errors;std::cerr<<"FAIL: "<<message<<"\n";}}
void configured(const wchar_t* section,const wchar_t* key,const wchar_t* value,const char* path="/host/OptiScaler64/OptiScaler.ini"){ini[{path,section,key}]=value;}
void checkOld(Snapshot old){check(state()==old,"last successful virtual geometry and chain preserved");}
void checkDimensions(UINT gw,UINT gh,UINT rw,UINT rh){check(virt::gameWidth==gw&&virt::gameHeight==gh,"game dimensions published");check(virt::realWidth==rw&&virt::realHeight==rh,"physical dimensions published");}
int main(int argc,char** argv){
 if(argc!=2)return 2;std::string test=argv[1];Window window;IDXGISwapChain swap;swap.window=&window;virt::chain=&swap;bridge.device=&swap;
 Snapshot old=state();
 if(test.rfind("scale_",0)==0){
  virt::scale=0;configured(L"DxgiX86",L"RenderScale",L"1.5");configured(L"DlssNr",L"LegacyFsrNative",L"true");configured(L"DlssNr",L"LegacyFsrUpscale",L"true");float expected=1;
  if(test=="scale_native_off"||test=="scale_off_passthrough")configured(L"DlssNr",L"LegacyFsrNative",L"false");
  if(test=="scale_native_missing")ini.erase({"/host/OptiScaler64/OptiScaler.ini",L"DlssNr",L"LegacyFsrNative"});
  if(test=="scale_upscale_off")configured(L"DlssNr",L"LegacyFsrUpscale",L"false");
  if(test=="scale_enabled"){configured(L"DlssNr",L"LegacyFsrNative",L"TrUe");expected=1.5f;}
  if(test=="scale_upscale_default"){ini.erase({"/host/OptiScaler64/OptiScaler.ini",L"DlssNr",L"LegacyFsrUpscale"});expected=1.5f;}
  if(test=="scale_wrong_section"){ini.erase({"/host/OptiScaler64/OptiScaler.ini",L"DlssNr",L"LegacyFsrNative"});configured(L"DxgiX86",L"LegacyFsrNative",L"true");configured(L"FSR",L"Enabled",L"true");}
  if(test=="scale_wrong_file"){ini.clear();configured(L"DlssNr",L"LegacyFsrNative",L"true","/game/OptiScaler.ini");configured(L"DxgiX86",L"RenderScale",L"2","/game/OptiScaler.ini");}
  if(test=="scale_native_numeric_invalid")configured(L"DlssNr",L"LegacyFsrNative",L"1");
  if(test=="scale_invalid")configured(L"DxgiX86",L"RenderScale",L"nan");
  check(virt::Scale()==expected,"effective render scale honors host FSR settings and INI route");
  if(test=="scale_off_passthrough"){old=state();auto hr=HookResize(&swap,2,2560,1440,7,9);check(hr==0&&calledWidth==2560&&calledHeight==1440,"FSR-off resize stays native");checkOld(old);}
 }else if(test.rfind("create_",0)==0){
  IUnknown device;IDXGISwapChain* out=nullptr;DXGI_SWAP_CHAIN_DESC desc;desc.OutputWindow=&window;desc.BufferDesc.Width=2560;desc.BufferDesc.Height=1440;
  const bool hwnd=test.find("hwnd")!=std::string::npos;
  if(test.find("failure")!=std::string::npos&&test.find("buffer")==std::string::npos)nativeResult=resizeFailure;
  if(test.find("width_zero")!=std::string::npos)desc.BufferDesc.Width=0;
  if(test.find("height_zero")!=std::string::npos)desc.BufferDesc.Height=0;
  if(test.find("unscaled_zero")!=std::string::npos){virt::scale=1;desc.BufferDesc.Width=0;}
  if(test.find("buffer_query_failure")!=std::string::npos)created.bufferResult=E_FAIL;
  old=state();DXGI_SWAP_CHAIN_DESC1 desc1{desc.BufferDesc.Width,desc.BufferDesc.Height};
  HRESULT hr=hwnd?HookCreateSwapChainForHwnd(nullptr,&device,&window,&desc1,nullptr,nullptr,&out):HookCreateSwapChain(nullptr,&device,&desc,&out);
  check(hr==nativeResult,"create preserves native HRESULT");check(beforeNative==old,"create does not publish pending dimensions");
  if(FAILED(hr))checkOld(old);
  else if(virt::scale==1){check(calledWidth==0&&calledHeight==1440,"unscaled create preserves DXGI zero sizing contract");checkOld(old);}
  else {const UINT gw=desc.BufferDesc.Width?desc.BufferDesc.Width:3000,gh=desc.BufferDesc.Height?desc.BufferDesc.Height:1800;
    checkDimensions(gw,gh,gw==3000?2000:1707,gh==1800?1200:960);check(virt::chain==out,"successful create publishes new chain");check(virt::Active(),"successful create activates valid geometry");}
  check(created.back.refs==0,"create does not retain a backbuffer reference");
 }else{
  UINT w=2560,h=1440;
  if(test=="resize_failure")nativeResult=resizeFailure;
  if(test=="resize_success_status")nativeResult=1;
  if(test=="resize_both_zero")w=h=0;
  if(test=="resize_width_zero")w=0;
  if(test=="resize_height_zero")h=0;
  const bool fallback=test.find("query_failure")!=std::string::npos||test.find("minimized")!=std::string::npos||test=="missing_window"||test=="desc_failure"||test=="negative_client"||test=="composition_failure"||test=="fallback_recovery";
  if(fallback){w=h=0;if(test.find("minimized")!=std::string::npos)window.client={};else window.query=false;}
  if(test=="query_failure_failure"||test=="minimized_failure")nativeResult=resizeFailure;
  if(test=="query_failure_width_zero")h=1440;
  if(test=="query_failure_height_zero")w=2560;
  if(test=="negative_client"){window.query=true;window.client={0,0,-1,-1};}
  if(test=="composition_failure"){swap.window=nullptr;nativeResult=resizeFailure;}
  if(test=="missing_window")swap.window=nullptr;
  if(test=="desc_failure")swap.descResult=E_FAIL;
  if(test=="partial_client_zero"){w=2560;h=0;window.client.right=0;}
  if(test=="buffer_query_failure")swap.bufferResult=E_FAIL;
  if(test=="resize_no_scale")virt::scale=1;
  IDXGISwapChain other;if(test=="resize_other_chain")virt::chain=&other;
  old=state();HRESULT hr=HookResize(&swap,3,w,h,7,9);
  check(hr==nativeResult,"resize preserves native HRESULT");check(nativeCalls==1,"one native resize call");check(beforeNative==old,"resize does not publish pending dimensions");check(dropsAtNative==1,"bridge releases before native resize");
  check(calledCount==3&&calledFormat==7&&calledFlags==9,"non-size arguments preserved");check(swap.back.refs==0,"resize does not retain a backbuffer reference");
  if(FAILED(hr)){checkOld(old);check(swap.width==1280&&swap.height==720,"failed native resize retains physical buffers");}
  else if(test=="resize_no_scale"||test=="resize_other_chain"){check(calledWidth==w&&calledHeight==h,"untracked or unscaled resize passes through");checkOld(old);}
  else if(fallback){check(calledWidth==w&&calledHeight==h,"unresolved dimensions passed unchanged");check(!virt::Active(),"successful unresolved resize cannot use stale virtual geometry");check(virt::gameWidth==0&&virt::gameHeight==0&&virt::realWidth==0&&virt::realHeight==0,"all stale geometry invalidated");
    if(test=="fallback_recovery"){window.query=true;old=state();hr=HookResize(&swap,3,2560,1440,7,9);check(hr==0&&virt::Active(),"valid resize recovers tracked mapping");checkDimensions(2560,1440,1707,960);check(beforeNative==old,"recovery publishes only after native success");}}
  else {UINT gw=w?w:3000,gh=h?h:1800;checkDimensions(gw,gh,gw==3000?2000:1707,gh==1800?1200:960);check(swap.width==virt::realWidth&&swap.height==virt::realHeight,"physical and virtual buffers agree");
    DXGI_SWAP_CHAIN_DESC d;virt::HookSwapDesc(&swap,&d);check(d.BufferDesc.Width==gw&&d.BufferDesc.Height==gh,"game-facing GetDesc agrees with committed geometry");if(test!="buffer_query_failure")check(swap.back.marks==1,"new backbuffer is tagged");}
 }
 if(!errors)std::cout<<"PASS "<<test<<"\n";return errors?1:0;
}
'''


def harness():
    source = SOURCE.read_text()
    # Extract whole production definitions, including any sizing/config helpers in this block.
    sizing = source[source.index("float Scale()") : source.index("bool Marked(ID3D11View*")]
    swap_desc = function(source, "HRESULT STDMETHODCALLTYPE HookSwapDesc(")
    window = "struct Dxgi {\n" + function(source, "    static HWND Window(") + "\n};\n"
    bodies = [function(source, signature) for signature in (
        "HWND WindowOf(", "HRESULT STDMETHODCALLTYPE HookResize(",
        "HRESULT STDMETHODCALLTYPE HookCreateSwapChain(", "HRESULT STDMETHODCALLTYPE HookCreateSwapChainForHwnd(")]
    return PRELUDE + "\nnamespace virt {\n" + sizing + swap_desc + "\n}\n" + window + "\n".join(bodies) + MAIN


def build(out):
    out.mkdir(parents=True, exist_ok=True)
    cpp, binary = out / "proxy_resize_production.cpp", out / "proxy_resize_production"
    cpp.write_text(harness())
    result = subprocess.run(["g++", "-std=c++20", "-O0", "-g", str(cpp), "-o", str(binary)], text=True, capture_output=True)
    (out / "build.log").write_text(result.stdout + result.stderr)
    if result.returncode:
        raise RuntimeError(result.stderr)
    return binary


class ProxyResize1472(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="proxy-1472-")
        cls.binary = build(pathlib.Path(cls.temporary.name))

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()


def case_test(name):
    def test(self):
        result = subprocess.run([str(self.binary), name], text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
    return test


for case in CASES:
    setattr(ProxyResize1472, "test_" + case, case_test(case))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=pathlib.Path)
    args = parser.parse_args()
    if args.out:
        binary = build(args.out.resolve())
        results = []
        for case in CASES:
            result = subprocess.run([str(binary), case], text=True, capture_output=True)
            (args.out / (case + ".log")).write_text(result.stdout + result.stderr)
            results.append({"name": case, "returncode": result.returncode})
            print(("PASS " if result.returncode == 0 else "FAIL ") + case)
        (args.out / "results.json").write_text(json.dumps({"source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(), "tests": results}, indent=2))
        raise SystemExit(any(row["returncode"] for row in results))
    unittest.main(argv=[__file__])
