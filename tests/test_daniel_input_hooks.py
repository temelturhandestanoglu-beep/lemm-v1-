#!/usr/bin/env python3
"""Compile the real narrow hook installer/removal bodies with fake Detours/Win32."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess

def block(text, signature):
    start=text.index(signature)
    end=text.index('{', start)+1
    depth=1
    while depth:
        depth += (text[end]=='{')-(text[end]=='}')
        end+=1
    return text[start:end]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    out=args.out.resolve(); out.mkdir(parents=True,exist_ok=True)
    text=(args.repo/'OptiScaler/menu/input/input_system_detours.cpp').read_text()
    if 'bool InstallDanielOverlayKeyHooks()' not in text:
        print('FAIL: production Daniel early key hook installer is absent')
        return 1
    names=re.findall(r'static bool (\w+) = false;',text)
    functions='\n'.join(block(text,sig) for sig in ['bool InstallKeyStateHooksLocked(', 'bool InstallDanielOverlayKeyHooks()', 'bool RemoveHooks()'])
    pairs=sorted(set(re.findall(r'reinterpret_cast<PVOID\*>\(&([\w]+)\), (\w+)',functions)))
    declarations='\n'.join('void '+hook+'(){} void (*'+original+')() = nullptr;' for original,hook in pairs)
    # API addresses only for the two early keys, the other pointers are menu mocks.
    declarations+='\nvoid GetAsyncKeyState(){} void GetKeyState(){}\n'
    fixture=r'''
#include <cassert>
#include <mutex>
#include <string>
#include <vector>
using LONG=long; using PVOID=void*; constexpr LONG NO_ERROR=0;
static int failAt=0, transactions=0, step=0;
static std::vector<PVOID*> attached,detached;
LONG DetourTransactionBegin(){++transactions;step=0;return failAt==1?9:0;}
LONG DetourUpdateThread(int){return failAt==2?9:0;}
LONG DetourAttach(PVOID* p, void(*)()){attached.push_back(p);return failAt==3?9:0;}
LONG DetourDetach(PVOID* p, void(*)()){detached.push_back(p);return 0;}
LONG DetourTransactionCommit(){return failAt==4?9:0;}
LONG DetourTransactionAbort(){return 0;}
int GetCurrentThread(){return 0;}
void RemoveCursorIatHooks(){}
#define LOG_INFO(...) ((void)0)
#define LOG_WARN(...) ((void)0)
#define LOG_ERROR(...) ((void)0)
struct InputState{std::mutex Mutex; bool HooksInstalled=false;} _state;
struct State{bool isRunningOnLinux=false;static State& Instance(){static State s;return s;}};
// @DECLARATIONS@
// @FLAGS@
// @PRODUCTION@
int main(int argc,char** argv){assert(argc==2);std::string test=argv[1];
 if(test=="early-success"){
  assert(InstallDanielOverlayKeyHooks());assert(o_GetAsyncKeyState && o_GetKeyState);
  assert(attached.size()==2);const int n=transactions;assert(InstallDanielOverlayKeyHooks());assert(n==transactions);
  assert(RemoveHooks());assert(keyStateHooks);assert(detached.empty());
 }else if(test=="menu-removal"){
  assert(InstallKeyStateHooksLocked());assert(attached.size()==3);
  assert(InstallDanielOverlayKeyHooks());assert(RemoveHooks());assert(keyStateHooks);
  assert(detached.size()==1 && detached[0]==reinterpret_cast<PVOID*>(&o_GetKeyboardState));
 }else if(test=="menu-only"){
  assert(InstallKeyStateHooksLocked());assert(RemoveHooks());assert(!keyStateHooks);assert(detached.size()==3);
 }else{
  failAt=std::stoi(test);assert(!InstallDanielOverlayKeyHooks());assert(!keyStateHooks);
  failAt=0;assert(InstallDanielOverlayKeyHooks());assert(RemoveHooks());assert(keyStateHooks);
 }
}
'''
    source=out/'daniel_input_hooks.cpp'
    source.write_text(fixture.replace('// @DECLARATIONS@',declarations).replace('// @FLAGS@','\n'.join('static bool '+name+'=false;' for name in names)).replace('// @PRODUCTION@',functions))
    binary=out/'daniel_input_hooks'
    command=['c++','-std=c++20','-g','-O1','-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-pie','-no-pie',str(source),'-o',str(binary)]
    compiled=subprocess.run(command,capture_output=True,text=True)
    (out/'compile.log').write_text(compiled.stdout+compiled.stderr)
    if compiled.returncode: print(compiled.stderr);return compiled.returncode
    records=[]
    for test in ['early-success','menu-removal','menu-only','1','2','3','4']:
        run=subprocess.run([str(binary),test],capture_output=True,text=True,env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'})
        records.append(dict(case=test,exit_code=run.returncode,stderr=run.stderr));print(test,run.returncode,run.stderr)
    messages=(args.repo/'OptiScaler/menu/input/input_system_messages.cpp').read_text()
    key_bodies='\n'.join(block(messages,sig) for sig in ['SHORT WINAPI hkGetAsyncKeyState(int vk)', 'SHORT WINAPI hkGetKeyState(int vk)'])
    key_source=out/'daniel_key_callers.cpp'
    key_source.write_text(r'''
#include <cassert>
#include <cstdint>
#include <mutex>
#include <string>
#define WINAPI
#define OPTIINPUT_LOG_VERBOSE(...) ((void)0)
using SHORT=short;
static const void* caller=nullptr;
#define OPTI_INPUT_RETURN_ADDRESS() caller
namespace DanielRuntime {bool ShouldSuppressOverlayKey(int key,const void* address){return key==255 && address==reinterpret_cast<void*>(0x1234);}}
static bool menuBlocks=false;
struct {std::mutex Mutex;std::uint64_t GetAsyncKeyStateBlockedCount=0,GetKeyStateBlockedCount=0;} _state;
bool ShouldBlockVirtualKey(int){return menuBlocks;}
SHORT Original(int){return 123;}
auto o_GetAsyncKeyState=Original;auto o_GetKeyState=Original;
''' + key_bodies + r'''
int main(int argc,char** argv){assert(argc==2);std::string test=argv[1];
 if(test=="host-only-255"){
  caller=reinterpret_cast<void*>(0x1234);
  for(int key=0;key<256;++key){assert(hkGetAsyncKeyState(key)==(key==255?0:123));assert(hkGetKeyState(key)==(key==255?0:123));}
 }else if(test=="other-caller"){
  caller=reinterpret_cast<void*>(0x5678);assert(hkGetAsyncKeyState(255)==123);assert(hkGetKeyState(255)==123);
 }else{
  menuBlocks=true;caller=reinterpret_cast<void*>(0x5678);
  assert(hkGetAsyncKeyState(35)==0 && hkGetKeyState(35)==0);
  assert(_state.GetAsyncKeyStateBlockedCount==1 && _state.GetKeyStateBlockedCount==1);
 }
}
''')
    key_command=['c++','-std=c++20','-g','-O1','-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-pie','-no-pie',str(key_source),'-o',str(out/'daniel_key_callers')]
    key_compile=subprocess.run(key_command,capture_output=True,text=True)
    (out/'key-compile.log').write_text(key_compile.stdout+key_compile.stderr)
    if key_compile.returncode: print(key_compile.stderr);return key_compile.returncode
    for test in ['host-only-255','other-caller','menu-key-block']:
        run=subprocess.run([str(out/'daniel_key_callers'),test],capture_output=True,text=True,env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'})
        records.append(dict(case=test,exit_code=run.returncode,stderr=run.stderr));print(test,run.returncode,run.stderr)
    (out/'results.json').write_text(json.dumps(dict(cases=records,windows_executed=False,detours_executed=False,boundary='Real extracted installer/removal, fake Win32/Detours'),indent=2)+'\n')
    return int(any(r['exit_code'] for r in records))
if __name__=='__main__': raise SystemExit(main())
