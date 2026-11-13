from pathlib import Path
import subprocess,tempfile
r=Path(__file__).resolve().parents[1]
s=(r/'OptiScaler/Util.cpp').read_text()
a=s.index('namespace\n{\nstd::atomic_uint64_t displayCadenceEpoch');b=s.index('int Util::GetActiveRefreshRate',a)
body=s[a:b]
pre=r'''#include <numeric>
#include <atomic>
#include <mutex>
#include <optional>
#include <vector>
#include <cstdint>
#include <cwchar>
#include <cassert>
#include <cstring>
using DWORD=uint32_t;using LONG=int32_t;using UINT32=uint32_t;using HWND=void*;using HMONITOR=void*;
struct LUID{DWORD LowPart=1;LONG HighPart=0;};
constexpr int SM_REMOTESESSION=1,MONITOR_DEFAULTTONULL=0,ERROR_SUCCESS=0,ERROR_INSUFFICIENT_BUFFER=122;
constexpr unsigned QDC_ONLY_ACTIVE_PATHS=2,QDC_VIRTUAL_MODE_AWARE=16,DISPLAYCONFIG_PATH_SUPPORT_VIRTUAL_MODE=8,DISPLAYCONFIG_PATH_ACTIVE=1,DISPLAYCONFIG_DEVICE_INFO_GET_SOURCE_NAME=1,DISPLAYCONFIG_MODE_INFO_TYPE_TARGET=2;
#define FAILED(x) ((x)<0)
#define SUCCEEDED(x) ((x)>=0)
#define IID_PPV_ARGS(x) x
#define _wcsicmp wcscasecmp
struct Rational{unsigned Numerator=60000,Denominator=1001;};
struct DXGI_OUTPUT_DESC{bool AttachedToDesktop=true;HMONITOR Monitor=(void*)5;wchar_t DeviceName[32]=L"DISPLAY1";};
struct DXGI_ADAPTER_DESC{LUID AdapterLuid;};
struct IDXGIAdapter{int GetDesc(DXGI_ADAPTER_DESC* p){*p={};return 0;}void Release(){}};
struct IDXGIOutput{DXGI_OUTPUT_DESC desc;int GetDesc(DXGI_OUTPUT_DESC* p){*p=desc;return 0;}int GetParent(IDXGIAdapter** p){static IDXGIAdapter a;*p=&a;return 0;}void Release(){}};
struct IDXGISwapChain{IDXGIOutput out;int GetContainingOutput(IDXGIOutput** p){*p=&out;return 0;}};
struct DISPLAYCONFIG_PATH_INFO{struct{LUID adapterId;unsigned id=0;}sourceInfo;struct{LUID adapterId;unsigned id=7,modeInfoIdx=0,targetModeInfoIdx=0;bool targetAvailable=true;Rational refreshRate;}targetInfo;unsigned flags=1;};
struct DISPLAYCONFIG_MODE_INFO{unsigned infoType=2,id=7;LUID adapterId;struct{struct{Rational vSyncFreq;}targetVideoSignalInfo;}targetMode;};
struct DISPLAYCONFIG_SOURCE_DEVICE_NAME{struct{unsigned type,size;LUID adapterId;unsigned id;}header;wchar_t viewGdiDeviceName[32]=L"DISPLAY1";};
struct OSVERSIONINFOW{unsigned dwOSVersionInfoSize=0,dwBuildNumber=22621;};
unsigned queries=0,insufficient=0;uint64_t ticks=0;bool remote=false;HMONITOR windowMonitor=(void*)5;
std::vector<DISPLAYCONFIG_PATH_INFO> paths(1);std::vector<DISPLAYCONFIG_MODE_INFO> modes(1);
int GetSystemMetrics(int){return remote;}HMONITOR MonitorFromWindow(HWND,int){return windowMonitor;}uint64_t GetTickCount64(){return ticks;}
int GetDisplayConfigBufferSizes(unsigned,unsigned* p,unsigned* m){*p=paths.size();*m=modes.size();return 0;}
int QueryDisplayConfig(unsigned flags,unsigned* pc,DISPLAYCONFIG_PATH_INFO* p,unsigned* mc,DISPLAYCONFIG_MODE_INFO* m,void*){++queries;assert(flags&0x40);if(insufficient){--insufficient;return 122;}*pc=paths.size();*mc=modes.size();for(unsigned i=0;i<*pc;++i)p[i]=paths[i];for(unsigned i=0;i<*mc;++i)m[i]=modes[i];return 0;}
int DisplayConfigGetDeviceInfo(void*){return 0;}
namespace Util{struct Luid{DWORD LowPart;LONG HighPart;auto operator<=>(const Luid&)const=default;};struct DisplayCadence{Luid adapterLuid{};unsigned targetId=0,numerator=0,denominator=0;bool fixedKnown=false;};bool GetRealWindowsVersion(OSVERSIONINFOW&){return true;}void InvalidateDisplayCadence();std::optional<DisplayCadence> GetActiveDisplayCadence(IDXGISwapChain*,HWND);}
'''
test=r'''int main(){IDXGISwapChain sc;auto get=[&]{return Util::GetActiveDisplayCadence(&sc,(void*)1);};auto fresh=[&]{Util::InvalidateDisplayCadence();return get();};
 auto x=get();assert(x&&x->numerator==60000&&x->denominator==1001&&!x->fixedKnown);assert(queries==1);get();assert(queries==1);ticks=2001;get();assert(queries==2);
 paths.push_back(paths[0]);assert(!fresh());paths.resize(1);
 paths[0].targetInfo.targetAvailable=false;assert(!fresh());paths[0].targetInfo.targetAvailable=true;
 paths[0].targetInfo.refreshRate={60,1};assert(!fresh());paths[0].targetInfo.refreshRate={60000,1001};
 paths[0].targetInfo.modeInfoIdx=0x12340000;paths[0].flags|=8;assert(fresh());paths[0].flags=1;assert(!fresh());paths[0].targetInfo.modeInfoIdx=0;
 modes[0].targetMode.targetVideoSignalInfo.vSyncFreq={0,1};assert(!fresh());modes[0].targetMode.targetVideoSignalInfo.vSyncFreq={60000,1001};
 windowMonitor=(void*)6;assert(!fresh());windowMonitor=(void*)5;remote=true;assert(!fresh());remote=false;
 insufficient=4;auto before=queries;assert(!fresh());assert(queries-before==3);insufficient=2;before=queries;assert(fresh());assert(queries-before==3);
 modes[0].id=8;assert(!fresh());modes[0].id=7;assert(fresh());
 paths[0].targetInfo.adapterId.LowPart=9;assert(!fresh());paths[0].targetInfo.adapterId.LowPart=1;
 modes[0].adapterId.LowPart=9;assert(!fresh());modes[0].adapterId.LowPart=1;
 sc.out.desc.AttachedToDesktop=false;assert(!fresh());sc.out.desc.AttachedToDesktop=true;
 sc.out.desc.Monitor=windowMonitor=(void*)9;auto oldQueries=queries;assert(get());assert(queries==oldQueries+1);
 paths[0].targetInfo.refreshRate=modes[0].targetMode.targetVideoSignalInfo.vSyncFreq={60,1};ticks+=2001;x=get();assert(x&&x->numerator==60&&x->denominator==1);
 modes.clear();assert(!fresh());
}
'''
with tempfile.TemporaryDirectory() as t:
 p=Path(t);(p/'x.cpp').write_text(pre+body+test)
 subprocess.run(['g++','-std=c++20','-Wall','-Wextra','-Werror','-I',str(r),str(p/'x.cpp'),'-o',str(p/'x')],check=True)
 subprocess.run([str(p/'x')],check=True,timeout=10)
print('PASS actual display query: matching rational/target, cache, virtual index, clone, removal, remote, mismatch, invalid mode and bounded retries')
