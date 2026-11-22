#!/usr/bin/env python3
"""Execute menu shortcut and production host transition policy; GPU/OS boundaries are modeled."""
import argparse
from pathlib import Path
import subprocess
import os
import json
import hashlib

def block(text, marker):
    begin=text.index('{', text.index(marker)); end=begin+1; depth=1
    while depth:
        depth+=(text[end]=='{')-(text[end]=='}');end+=1
    return text[begin+1:end-1]

p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--case',action='append');a=p.parse_args()
root=Path(__file__).resolve().parents[1];a.out.mkdir(parents=True,exist_ok=True)
menu=(root/'OptiScaler/menu/menu_common.cpp').read_text()
shortcut=block(menu,'if (ImGui::Button("XeMFG\'ye dön##customfg"))')
unit=r'''
#include <string>
#include <iostream>
#define LOG_INFO(...)
enum class FGInput { Upscaler };enum class FGOutput { XeFG };enum class FGNvngxReplacement { None };
struct Configuration {::FGInput FGInput{};::FGOutput FGOutput{};::FGNvngxReplacement FGNvngxReplacement{};int saves=0;bool SaveIni(){++saves;return true;}};
int main(){ Configuration c;auto* config=&c;struct {std::string fgNvngxCustom;} state;
bool customFgSaveFailed=false,customFgSaved=false;int queued=0;auto saveFgSelection=[&]{++queued;return true;};
// @SHORTCUT@
if(queued!=1||c.saves){std::cerr<<"host selection changed only config: queued="<<queued<<" saves="<<c.saves<<'\n';return 1;}}
'''.replace('// @SHORTCUT@',shortcut)
source=a.out/'menu.cpp';source.write_text(unit);binary=a.out/'menu'
r=subprocess.run(['c++','-std=c++20',str(source),'-o',str(binary)],capture_output=True,text=True)
if r.returncode: print(r.stderr);raise SystemExit(r.returncode)
r=subprocess.run([str(binary)],capture_output=True,text=True);print(r.stdout+r.stderr,end='')
if r.returncode:raise SystemExit(r.returncode)
source=root/'tests/host_fg_switch.cpp';binary=a.out/'policy'
r=subprocess.run(['c++','-std=c++20','-pthread','-fsanitize=address,undefined','-I'+str(root/'OptiScaler'),str(source),'-o',str(binary)],capture_output=True,text=True)
if r.returncode:print(r.stderr);raise SystemExit(r.returncode)
r=subprocess.run([str(binary)],env={**os.environ,"ASAN_OPTIONS":"detect_leaks=0"})
if r.returncode:raise SystemExit(r.returncode)
import re
settings=(root/'OptiScaler/framegen/HostFgSwitchSettings.h').read_text()
settings=re.sub(r'^#.*$', '', settings, flags=re.M)
wrapper=(root/'OptiScaler/with_dx12/dx11_with_dx12_sc.cpp').read_text()
signature='uint32_t Dx11wDx12SC::HostPresentBoundary(uint64_t generation)'
body=signature+'{'+block(wrapper,signature)+'}'
fixture=(root/'tests/host_fg_switch_boundary.cpp.in').read_text().replace('// @SETTINGS@',settings).replace('// @BOUNDARY@',body).replace('// @NATIVE_PRESENT@','HRESULT Dx11wDx12SC::_PresentHostNative(UINT interval, UINT flags){'+block(wrapper,'HRESULT Dx11wDx12SC::_PresentHostNative(')+'}')
# Exercise the explicit selection and the automatic end-of-draw change check in their actual order.
opti_button=block(menu,'##customfgopti"')
auto_start=menu.index('            if (initialFgSelection != HostFgSwitch::Selected()')
auto_end=menu.index('            const auto status =',auto_start)
fixture=fixture.replace('// @DANIEL_BUTTON@',block(menu,'if (ImGui::Button("Daniel DLSS MFG##quickfg"))')).replace('// @ANR_BUTTON@',opti_button).replace('// @MENU_CHANGE@',menu[auto_start:auto_end])
# Replay the actual successful inner DXGI factory publication and the native
# final-image guard in a bridged ANR transition. The COM calls remain modeled.
factory=(root/'OptiScaler/hooks/DxgiFactory_Hooks.cpp').read_text()
start=factory.index('State::Instance().swapchainInteropApi = SwapchainInteropApi::None;',factory.index('result = o_CreateSwapChainForHwnd(realFactory, pDevice, hWnd, &localDesc,'))
publication=factory[start:factory.index(';',start)+1]
overlay=(root/'OptiScaler/menu/menu_overlay_dx.cpp').read_text()
start=overlay.index('    if (state.swapchainInteropApi',overlay.index('void MenuOverlayDx::FinalImageFrameGen('))
guard=overlay[start:overlay.index('    if (fgSwapChain !=',start)]
fixture=fixture.replace('// @FACTORY_PUBLICATION@',publication).replace('// @NATIVE_SOURCE_GUARD@',guard)
host=(root/'tools/dx9-x86/host.cpp').read_text()
device_guard='if (hr == DXGI_ERROR_DEVICE_REMOVED || hr == DXGI_ERROR_DEVICE_RESET || hr == DXGI_ERROR_DEVICE_HUNG)'
guard=device_guard+'{'+block(host,device_guard)+'}'
reply_start=host.index('        return Reply(Kind::Frame, FAILED(hr)')
reply=host[reply_start:host.index(';',reply_start)+1]
response='bool HostResponse(HRESULT hr){FakeDevice d;auto* device=&d;struct{uint64_t id=1;}frame;uint32_t state=0;'+guard+reply+'}'
entry_start=wrapper.index('HRESULT STDMETHODCALLTYPE Dx11wDx12SC::Present(UINT SyncInterval, UINT Flags)')
entry=wrapper[wrapper.index('{',entry_start)+1:wrapper.index('    if (_fg == nullptr)',entry_start)]
fixture=fixture.replace('// @HOST_RESPONSE@',response).replace('// @PRESENT_ENTRY@','HRESULT Dx11wDx12SC::Present(UINT SyncInterval,UINT Flags){'+entry+'return S_OK;}')
# Use the real ownership record and resize admission/queue publication. Only
# surrounding provider-specific graphics work and native calls are test doubles.
hooks=(root/'OptiScaler/hooks/FG_Hooks.cpp').read_text()
def definition(source, signature):
    start=source.index(signature)
    return source[start:source.index('{',start)]+'{'+block(source,signature)+'}'
def resize_prefix(entry, stop):
    start=hooks.index(entry)
    return hooks[start:hooks.index(stop,start)]
resize=resize_prefix('HRESULT FGHooks::hkResizeBuffers(', '\n    if (State::Instance().activeFgOutput')
resize+='return o_FGSCResizeBuffers(This, BufferCount, Width, Height, NewFormat, SwapChainFlags);}'
resize1=resize_prefix('HRESULT FGHooks::hkResizeBuffers1(', '\n    if (State::Instance().activeFgOutput')
commit=hooks[hooks.index('    if (SUCCEEDED(result) && ppPresentQueue)'):hooks.index('\nHRESULT FGHooks::hkFGPresent(')]
resize1+='const auto result=o_FGSCResizeBuffers1(This,BufferCount,Width,Height,Format,SwapChainFlags,pCreationNodeMask,ppPresentQueue);\n'+commit
hook_header=(root/'OptiScaler/hooks/FG_Hooks.h').read_text()
ownership=hook_header[hook_header.index('    struct HostQueueOwnership'):hook_header.index('    static bool HasFGHooks()')]
wait='\n'.join(definition(hooks,signature) for signature in ['static std::uintptr_t FGSwapchainIdentity(IUnknown* swapchain)\n{', 'static bool IsFGQueueOwner(', 'static bool IsActiveFGSwapchain('])
hook_bodies='\n'.join(definition(hooks,signature) for signature in ['HRESULT FGHooks::WaitForFGOwner(', 'FGHooks::HostQueueOwnership FGHooks::CaptureHostFGQueueOwnership(', 'bool FGHooks::ResetHostFGHooks(', 'bool FGHooks::RestoreHostFGSwapchain(', 'void FGHooks::SetFGSwapchain('])
fixture=fixture.replace('// @HOOK_DECLARATIONS@',ownership).replace('// @QUEUE_WAIT@',wait).replace('// @HOOK_BODIES@',hook_bodies+'\n'+resize+'\n'+resize1)
queue_headers=a.out/'queue_headers';queue_headers.mkdir(exist_ok=True)
for filename in ['QueueIdle.h','GpuFence.h','GpuRetirement.h']:
    (queue_headers/filename).write_bytes((root/'OptiScaler/misc'/filename).read_bytes())
for filename in ['d3d12.h','windows.h','DeferredRelease.h']:
    (queue_headers/filename).write_text('#pragma once\n#include "swapchain_queue_idle_140_fake.h"\n')
source=a.out/'boundary.cpp';source.write_text(fixture);binary=a.out/'boundary' 
r=subprocess.run(['c++','-std=c++20','-pthread','-fno-pie','-no-pie','-fsanitize=address,undefined','-I'+str(root/'OptiScaler'),'-I'+str(root/'tests'),'-I'+str(queue_headers),str(source),'-o',str(binary)],capture_output=True,text=True)
if r.returncode:print(r.stderr);raise SystemExit(r.returncode)
records=[]
for case in a.case or ['daniel-pending-apply','daniel-pending-rollback','ok','copy','fence','init','detach','candidate','wrong-provider','rollback','stale','carrier','window','unsafe-cleanup','unsafe-retire','retire-gate','restored-resize','tracked-queue-busy','ambiguous-destroy','getter-missing','getter-null','getter-failed','getter-foreign','getter-identity','reattach','alias-restore','alias-inactive','failed-reactivation','preflight-reactivation','detach-reactivation','preflight-menu']:
    r=subprocess.run([str(binary),case],env={**os.environ,"ASAN_OPTIONS":"detect_leaks=0"},capture_output=True,text=True)
    (a.out/(case+'.log')).write_text(r.stdout+r.stderr)
    print(r.stdout+r.stderr,end='')
    records.append({"case":case,"exit_code":r.returncode})

(a.out/'results.json').write_text(json.dumps({"cases":records,"production_sha256":hashlib.sha256((shortcut+settings+body+wait+hook_bodies+resize+resize1+(root/'OptiScaler/framegen/HostFgSwitch.h').read_text()).encode()).hexdigest(),"windows_executed":False,"gpu_executed":False,"boundaries":"Production host transition, hook detach/publication, resize queue admission, and QueueIdle; fake COM/SDK/fence/OS boundaries"},indent=2)+'\n')
if any(row['exit_code'] for row in records):raise SystemExit(1)

hidden=root/'OptiScaler/misc/HiddenWindow.h'
win=a.out/'windows.h'
win.write_text(r"""
#pragma once
#include <cstdint>
using HWND=void*;using HANDLE=void*;using HINSTANCE=void*;using UINT=unsigned;using DWORD=unsigned;using WPARAM=uintptr_t;using LPARAM=intptr_t;using LRESULT=intptr_t;
#define CALLBACK
constexpr int WM_NCHITTEST=1,WM_MOUSEACTIVATE=2,HTTRANSPARENT=-1,MA_NOACTIVATE=3,ERROR_CLASS_ALREADY_EXISTS=1410,WS_EX_TOOLWINDOW=1,WS_POPUP=2,SW_HIDE=0;
struct WNDCLASSEXW{unsigned cbSize;unsigned style;LRESULT(*lpfnWndProc)(HWND,UINT,WPARAM,LPARAM);int cbClsExtra,cbWndExtra;HINSTANCE hInstance;void* hIcon;void* hCursor;void* hbrBackground;const wchar_t* lpszMenuName;const wchar_t* lpszClassName;void* hIconSm;};
HANDLE GetPropW(HWND,const wchar_t*);LRESULT DefWindowProcW(HWND,UINT,WPARAM,LPARAM);bool IsWindow(HWND);HINSTANCE GetModuleHandleW(const wchar_t*);unsigned RegisterClassExW(const WNDCLASSEXW*);DWORD GetLastError();HWND CreateWindowExW(DWORD,const wchar_t*,const wchar_t*,DWORD,int,int,int,int,HWND,void*,HINSTANCE,void*);bool ShowWindow(HWND,int);bool DestroyWindow(HWND);
""")
first=a.out/'hidden_factory.cpp';second=a.out/'hidden_consumer.cpp'
first.write_text('#include "'+str(hidden)+'"\nvoid publish(){g_hiddenSwapchainWindow=reinterpret_cast<HWND>(uintptr_t(17));}\n')
second.write_text('#include "'+str(hidden)+'"\nvoid publish();int main(){publish();return g_hiddenSwapchainWindow==reinterpret_cast<HWND>(uintptr_t(17))?0:1;}\n')
for level in ['-O0','-O2']:
    binary=a.out/('hidden'+level)
    subprocess.run(['c++','-std=c++20',level,'-I'+str(a.out),str(first),str(second),'-o',str(binary)],check=True)
    subprocess.run([str(binary)],check=True)
print('production hidden-window header shares identity across two translation units: passed')
window_methods=''
for signature in ['bool Dx11wDx12SC::_PrepareHostNativeFallback()', 'void Dx11wDx12SC::_RestoreHostHiddenWindow()', 'bool Dx11wDx12SC::_EnableHostNativeFallback()']:
    window_methods+=signature+'{'+block(wrapper,signature)+'}\n'
source=a.out/'window.cpp';source.write_text((root/'tests/host_fg_window.cpp.in').read_text().replace('// @WINDOW_METHODS@',window_methods));binary=a.out/'window'
subprocess.run(['c++','-std=c++20',str(source),'-o',str(binary)],check=True)
for case in ['ok','registry','class','pid','size','parent','position']:
    subprocess.run([str(binary),case],check=True)
