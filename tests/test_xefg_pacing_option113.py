#!/usr/bin/env python3
"""Replay the production PaceFrame against a deterministic performance counter."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

def block(text,marker):
    start=text.index(marker);end=text.index('{',start)+1;depth=1
    while depth:
        depth+=(text[end]=='{')-(text[end]=='}');end+=1
    return text[start:end]

SOURCE=r'''
#include <algorithm>
#include <atomic>
#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>
template<class T>struct Option {T value;T value_or_default()const{return value;}};
struct Config{Option<std::string> LemmylevniXeFgPacing{"auto"};static Config* Instance(){static Config c;return &c;}};
struct LARGE_INTEGER{int64_t QuadPart=0;};
int64_t clockTicks=1000000000;
unsigned qpcReads=0;
std::atomic<int64_t> g_bypassUntil{0};
void QueryPerformanceCounter(LARGE_INTEGER* p){++qpcReads;p->QuadPart=clockTicks;}
int64_t QpcFromNs(int64_t v){return v;}
std::vector<int64_t> waits;
void WaitUntil(int64_t v){waits.push_back(v);clockTicks=std::max(clockTicks,v);}
void RecordGap(int64_t){}
void NoteFrame(uint64_t,uint64_t,int64_t){}
int64_t g_periodNs=16000000,g_intervalQpc=3600000,g_targetQpc=0,g_burstBlockQpc=0;
bool g_loggedFirstBurst=false;
unsigned g_pacedFrames=0;
#define LOG_INFO(...) ((void)0)
// @BYPASS@
// @PACE@
void require(bool value,const char* message){if(!value)throw std::runtime_error(message);}
int main(int argc,char** argv){try{
 require(argc==2,"mode required");Config::Instance()->LemmylevniXeFgPacing.value=argv[1];
 const bool bypassed=Bypassed();
 PaceFrame(1,3);PaceFrame(2,3);PaceFrame(3,3);
 std::cout<<"mode="<<argv[1]<<" waits="<<waits.size()<<" paced="<<g_pacedFrames<<" bypassed="<<bypassed<<" qpc_reads="<<qpcReads<<" trace=";
 for(auto t:waits)std::cout<<t<<',';std::cout<<'\n';
 if(std::string(argv[1])=="off")require(waits.empty()&&g_pacedFrames==0&&bypassed&&qpcReads==0,"off still paced, read QPC or altered native forwarding");
 else require(waits==std::vector<int64_t>{1003600000,1007200000,1010800000}&&g_pacedFrames==3,"auto/on changed baseline trace");
 return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}}
'''

def main():
 p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
 root=a.repo.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
 path=root/'OptiScaler/proxies/XeFGPacing.h';before=path.read_bytes();text=before.decode()
 cpp=out/'option.cpp';cpp.write_text(SOURCE.replace('// @BYPASS@',block(text,'inline bool Bypassed()')).replace('// @PACE@',block(text,'inline void PaceFrame(')));exe=out/'option'
 cmd=['c++','-std=c++20','-O1','-Wall','-Wextra','-fsanitize=undefined','-fno-sanitize-recover=all',str(cpp),'-o',str(exe)]
 build=subprocess.run(cmd,text=True,capture_output=True);(out/'compile.log').write_text(build.stdout+build.stderr);rows=[]
 if not build.returncode:
  for mode in ['off','auto','on']:
   r=subprocess.run([str(exe),mode],capture_output=True,text=True);output=r.stdout+r.stderr
   rows.append({'mode':mode,'exit_code':r.returncode,'output':output});(out/(mode+'.log')).write_text(output);print(output,end='')
 else:print(build.stderr)
 passed=not build.returncode and len(rows)==3 and all(x['exit_code']==0 for x in rows)
 (out/'results.json').write_text(json.dumps({'passed':passed,'compile_exit_code':build.returncode,'command':cmd,'cases':rows,'source_sha256':hashlib.sha256(before).hexdigest(),'source_unchanged':path.read_bytes()==before,'windows_executed':False,'gpu_executed':False},indent=2)+'\n')
 return int(not passed)
if __name__=='__main__':raise SystemExit(main())
