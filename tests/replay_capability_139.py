#!/usr/bin/env python3
"""Execute replay's actual runtime API-admission code against controlled exports."""
from pathlib import Path
import subprocess, tempfile
root=Path(__file__).resolve().parents[1]
s=(root/'tools/nr-replay-136.cpp').read_text()
body=s[s.index('  auto get=reinterpret_cast'):s.index('  auto dir=assets.wstring()')]
harness=r'''
#include <cstdint>
#include <stdexcept>
#include <cstdio>
#define LMXXF_NR_ABI_VERSION 1
#define MOCHIZUKI_NR_FEATURE_OBSERVED_WORK 2u
struct Api { unsigned struct_size; void *Create,*PrepareSession,*PrepareFrame,*RecordInputs,*RecordOutputs,*EnqueueHip,*Retire,*CancelUnsubmitted,*Drain,*Destroy; };
using LmxxfNrApi=Api;
using PFN_MochizukiNrSetControls=void(*)();
using PFN_MochizukiNrGetInfo=void(*)();
using PFN_MochizukiNrSetExposure=void(*)();
using PFN_MochizukiNrGetFeatures=uint32_t(*)();
static int features; static bool exists;
static uint32_t getfeatures(){return features;}
static void dummy(){}
static int getapi(uint32_t,Api* a){a->Create=a->PrepareSession=a->PrepareFrame=a->RecordInputs=a->RecordOutputs=a->EnqueueHip=a->Retire=a->CancelUnsubmitted=a->Drain=a->Destroy=(void*)1;return 0;}
static void* GetProcAddress(void*,const char* n){
 if(__builtin_strcmp(n,"LmxxfNrGetApi")==0)return (void*)getapi;
 if(__builtin_strcmp(n,"MochizukiNrGetFeatures")==0)return exists?(void*)getfeatures:nullptr;
 return (void*)dummy;
}
static void Require(bool x,const char*){if(!x)throw std::runtime_error("rejected");}
static void Rc(int x,const char* s){Require(x==0,s);}
static bool admitted(){try {void* module=nullptr;Api api{};PFN_MochizukiNrSetControls controls;PFN_MochizukiNrGetInfo info;PFN_MochizukiNrSetExposure exposure;
''' + body + r'''
 return true;}catch(...){return false;}}
int main(){for(int i=0;i<4;++i){exists=i!=0;features=i==2?1:i==3?2:0;bool got=admitted();bool expected=i==3;if(got!=expected){std::fprintf(stderr,"case %d: got %d expected %d\n",i,got,expected);return 1;}}}
'''
with tempfile.TemporaryDirectory() as d:
 p=Path(d);(p/'test.cpp').write_text(harness)
 subprocess.run(['g++','-std=c++20',str(p/'test.cpp'),'-o',str(p/'test')],check=True)
 subprocess.run([str(p/'test')],check=True)
