"""Exercise the Windows menu adapter on Linux with synthetic process, window and device reports."""
from pathlib import Path
import subprocess
import tempfile

opti = Path(__file__).resolve().parents[2] / 'OptiScaler'
source = r'''
#include <menu/GameAdviceProfile.h>
#include <cassert>
#include <iostream>
#define sscanf_s sscanf
#define LOG_WARN(...) (void)0
#include <OptiTypes.h>
using HMODULE=void*;using PTP_CALLBACK_INSTANCE=void*;using LPCWSTR=const wchar_t*;
using HANDLE=void*;using HWND=void*;using DWORD=unsigned;
#define CALLBACK
constexpr int GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS=4,PROCESS_QUERY_LIMITED_INFORMATION=1,FALSE=0;
constexpr int GA_ROOT=1,GWL_STYLE=2,WS_POPUP=4,WS_CAPTION=8,WS_MAXIMIZE=16;
constexpr unsigned DXGI_FORMAT_B8G8R8A8_UNORM=87,DXGI_FORMAT_R8G8B8A8_UNORM=28,DXGI_FORMAT_R10G10B10A2_UNORM=24;
void FreeLibraryWhenCallbackReturns(void*,void*){}
DWORD GetEnvironmentVariableW(LPCWSTR,wchar_t*,unsigned){return 0;}
bool GetModuleHandleExW(int,LPCWSTR,HMODULE*){return false;}
bool TrySubmitThreadpoolCallback(void(*)(void*,void*),void*,void*){return false;}
void FreeLibrary(void*){}
DWORD owner=431;
unsigned reads=0;
DWORD GetCurrentProcessId(){return 42;}
LPCWSTR GetCommandLineW(){return L"";}
std::wstring command=L"host", pipeName=LR"(\\.\pipe\opti-dx9-x86-431-249)", pid=L"431";
std::wstring path=LR"(C:\Games\A\game.exe)";
wchar_t** CommandLineToArgvW(LPCWSTR,int* n){
    static wchar_t* argv[3]; argv[0]=command.data(); argv[1]=pipeName.data();argv[2]=pid.data();*n=3;return argv;
}
void LocalFree(void*){}
HANDLE OpenProcess(int,int,DWORD id){assert(id==owner);return &owner;}
HANDLE GetCurrentProcess(){return &owner;}
bool QueryFullProcessImageNameW(HANDLE,int,wchar_t* out,DWORD* n){
    ++reads; assert(*n>path.size()); *n=unsigned(path.size()); path.copy(out,*n); return true;
}
void CloseHandle(HANDLE){}
HWND GetAncestor(HWND window,int){return window;}
void GetWindowThreadProcessId(HWND,DWORD* o){*o=owner;}
unsigned GetWindowLongPtrW(HWND,int){return WS_POPUP;}
HWND GetForegroundWindow(){return &owner;}
bool IsIconic(HWND){return false;}
uint64_t GetTickCount64(){return 1000;}
namespace magic_enum {const char* enum_name(int){return "Engine";}}
enum class ColorTransfer {SRGB,PQ,HLG,Linear};
enum class ColorRange {Full,Studio};
enum class ColorModel {RGB};
enum class ColorPrimaries {Rec709};
enum class SwapchainInteropApi {None,Dx9wDx12,Dx11wDx12};
struct Space {bool valid=false;ColorTransfer transfer{}; ColorRange range{};ColorModel model{}; ColorPrimaries primaries{};};
struct Report {Space space{};bool initialSdr=false;unsigned format=0;};
namespace PresentOutput {bool active=true;Report current{};}
struct State {
 std::string gameExe="OptiScalerDx9Host.exe", gameVersion="host1";
 API swapchainApi=DX11,api=NotSelected;
 int activeFgInput=0,activeFgOutput=0,activeFgNvngx=0,gameEngine=1;
 SwapchainInteropApi swapchainInteropApi{};
 Space outputColorSpace{};
 bool hdrOutputActive=false;
};
struct MenuFeature {
 bool IsInited()const{return true;} bool IsFrozen()const{return false;}
 int FrameCount()const{return 85;} unsigned GetUpscalerType()const{return 2;}
 unsigned RenderWidth()const{return 1705;} unsigned RenderHeight()const{return 960;}
 unsigned DisplayWidth()const{return 2560;} unsigned DisplayHeight()const{return 1440;}
 std::string Name()const{return "SR";} bool DynamicResolution()const{return true;}
 bool JitteredMV()const{return false;} bool IsWithDx12()const{return true;}
 API Api()const{return DX12;} bool IsHdr()const{return true;}
};
struct GpuInformation {
 std::string name="Mock"; unsigned deviceId=1; uint64_t dedicatedVramInBytes=16ull<<30;
 bool softwareAdapter=false; struct {int HighPart=4; unsigned LowPart=5;} luid;
 std::filesystem::path driverStore="driver";
};
#define _WIN32
#define small char
#include <menu/GameAdviceLive.h>
#undef small
#undef _WIN32
int main(){
    using namespace GameAdvice;
    State st; View v{}; auto& f=v.frame;
    f.format=87; f.inputKnown=true; f.width=2560;f.height=1440; f.path=Path::Present;
    GpuInformation gpu{};
    Probe p{nullptr,&gpu,&owner};
    auto a=p(st,v);
    assert(a.key && a.name=="game.exe" && a.conditions.origin==101 && a.conditions.api==DX11);
    assert(a.conditions.hostDefault && a.conditions.output==Colour::SDR);
    st.gameVersion="host2";
    assert(p(st,v).key==a.key && reads==1);
    f.format=24;assert(p(st,v).conditions.output==Colour::Unknown);
    PresentOutput::current.initialSdr=true;PresentOutput::current.format=24;
    assert(p(st,v).conditions.output==Colour::SDR);
    owner=432;assert(!p(st,v).key);
    owner=433;pid=L"433";pipeName=LR"(\\.\pipe\opti-dxgi-x86-433-99)";
    path=LR"(C:\Games\B\game.exe)";
    auto b=p(st,v);assert(b.key && b.key!=a.key && b.conditions.origin==102);
    owner=42;st.gameExe="game.exe";auto base=p(st,v);
    assert(base.key && base.conditions.direct && base.conditions.origin==DX11);
    MenuFeature feat; p.feature=&feat; f.path=Path::Before;f.hdrInput=true;
    PresentOutput::current.space.valid=true; PresentOutput::current.space.transfer=ColorTransfer::PQ;
    auto sr=p(st,v);
    assert(sr.conditions.origin==DX12 && sr.conditions.api==DX11 && sr.conditions.output==Colour::HDR);
    assert(sr.conditions.input==Colour::HDR && sr.conditions.bridge && sr.conditions.dynamic);
    assert(sr.conditions.renderW==1705 && sr.conditions.outputW==2560);
    assert(sr.key!=base.key && sr.identity==base.identity);
    f.hdrInput=false;assert(p(st,v).conditions.input==Colour::Unknown);
    std::cout<<"PASS mocked Win32 host, process, SR, hardware, colour and session identity\n";
}
'''
with tempfile.TemporaryDirectory() as tmp:
    Path(tmp, 'windows.h').touch()
    exe = Path(tmp, 'adapter')
    subprocess.run(['g++','-std=c++20','-Wall','-Wextra','-Werror','-I',tmp,'-I',str(opti),
                    '-x','c++','-','-o',str(exe)], input=source, text=True, check=True)
    subprocess.run([str(exe)],check=True)
