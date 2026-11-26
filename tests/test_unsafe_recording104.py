#!/usr/bin/env python3
"""Production proxy admission/recording bodies; native D3D recording is modeled."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess


def function(text, signature):
    start = text.index(signature)
    pos = text.index('{', start)
    depth, end = 1, pos+1
    while depth:
        depth += (text[end]=='{')-(text[end]=='}')
        end += 1
    return text[start:end].replace(' override', '')


PREFIX = r'''
#include <cassert>
#include <atomic>
#include <cstdint>
#include <cstring>
#include <string>
#include <iostream>
#define STDMETHODCALLTYPE
#define LOG_WARN(...) ((void)0)
#define FAILED(x) ((x)<0)
#define SUCCEEDED(x) ((x)>=0)
#define HRESULT_FROM_WIN32(x) (-(x))
using HRESULT=int;using UINT=unsigned;using UINT64=std::uint64_t;
constexpr HRESULT S_OK=0;constexpr int ERROR_NOT_SUPPORTED=50;
struct ID3D12QueryHeap{};struct ID3D12CommandAllocator{};struct ID3D12PipelineState{};
struct ID3D12Resource{int refs=1;void AddRef(){++refs;}void Release(){assert(refs>0);--refs;}};
enum D3D12_QUERY_TYPE{D3D12_QUERY_TYPE_OCCLUSION,D3D12_QUERY_TYPE_BINARY_OCCLUSION,D3D12_QUERY_TYPE_TIMESTAMP,
 D3D12_QUERY_TYPE_PIPELINE_STATISTICS,D3D12_QUERY_TYPE_SO_STATISTICS_STREAM0,D3D12_QUERY_TYPE_SO_STATISTICS_STREAM1,
 D3D12_QUERY_TYPE_SO_STATISTICS_STREAM2,D3D12_QUERY_TYPE_SO_STATISTICS_STREAM3,D3D12_QUERY_TYPE_PIPELINE_STATISTICS1};
enum D3D12_PREDICATION_OP{D3D12_PREDICATION_OP_EQUAL_ZERO,D3D12_PREDICATION_OP_NOT_EQUAL_ZERO};
struct D3D12_RENDER_PASS_RENDER_TARGET_DESC{};struct D3D12_RENDER_PASS_DEPTH_STENCIL_DESC{};
using D3D12_RENDER_PASS_FLAGS=int;
struct ID3D12GraphicsCommandList{
 unsigned begins=0,ends=0,predicates=0,renderBegins=0,renderEnds=0,bundles=0,clears=0;
 void BeginQuery(ID3D12QueryHeap*,D3D12_QUERY_TYPE,UINT){++begins;}
 void EndQuery(ID3D12QueryHeap*,D3D12_QUERY_TYPE,UINT){++ends;}
 void SetPredication(ID3D12Resource*,UINT64,D3D12_PREDICATION_OP){++predicates;}
 void BeginRenderPass(UINT,const D3D12_RENDER_PASS_RENDER_TARGET_DESC*,const D3D12_RENDER_PASS_DEPTH_STENCIL_DESC*,D3D12_RENDER_PASS_FLAGS){++renderBegins;}
 void EndRenderPass(){++renderEnds;}
 void ExecuteBundle(ID3D12GraphicsCommandList*){++bundles;}
 void ClearState(ID3D12PipelineState*){++clears;}
 void Release(){}
};
using ID3D12GraphicsCommandList4=ID3D12GraphicsCommandList;
using ID3D12GraphicsCommandList10=ID3D12GraphicsCommandList;
#include "OptiScaler/dlssnr/submission/QueryStateBook.h"
struct ContinuationBoundary{
 bool hasPredication=false;ID3D12Resource* predicate=nullptr;UINT64 predicateOffset=0;
 D3D12_PREDICATION_OP predicationOp=D3D12_PREDICATION_OP_EQUAL_ZERO;
 // @ON_PREDICATION@
 void Reset(){OnPredication(nullptr,0,D3D12_PREDICATION_OP_EQUAL_ZERO);}
 void OnPso(ID3D12PipelineState*){}
 void ApplyTo(ID3D12GraphicsCommandList*){}
 ~ContinuationBoundary(){Reset();}
};
struct LogicalBoundary{
 ID3D12GraphicsCommandList native;bool split=false,failReset=false;unsigned splits=0;
 ID3D12GraphicsCommandList* Current(){return &native;}
 bool WasSplit()const{return split;}
 HRESULT Split(){++splits;split=true;return S_OK;}
 HRESULT Reset(ID3D12CommandAllocator*,ID3D12PipelineState*){if(failReset)return -1;split=false;return S_OK;}
};
struct ResourceBoundary{bool CanSplit(const char**)const{return true;}void Reset(){}void ApplyExecuteDecay(){}};
struct RetentionBoundary{void Reset(uintptr_t){}void Cancel(uintptr_t){}void Open(uintptr_t,bool=true){}};
namespace FrameLifecycle::Dx12{
inline RetentionBoundary& Uses(){static RetentionBoundary r;return r;}
inline RetentionBoundary& Recordings(){static RetentionBoundary r;return r;}}
namespace slxefg{inline RetentionBoundary& Recordings(){static RetentionBoundary r;return r;}}
class Proxy:public ID3D12GraphicsCommandList10{
public:
 LogicalBoundary logical;ContinuationBoundary contState;ResourceBoundary resBook;
 DlssNr::Submission::QueryStateBook queryBook;
 bool splitIneligible=false;std::atomic<bool> rawInterfaceEscaped=false;
 const char* splitIneligibleReason=nullptr;char openQueryReason[80]{};
 ID3D12GraphicsCommandList* Cur(){return logical.Current();}
 template<class T>T* CurAs(){return static_cast<T*>(Cur());}
 void NotifyRecycled(){}
 // @PROXY_BODIES@
};
'''
MAIN = r'''
int main(int argc,char** argv){
 assert(argc==2);std::string mode=argv[1];Proxy p;ID3D12QueryHeap heap;ID3D12CommandAllocator allocator;
 auto& native=p.logical.native;
 if(mode=="predication"||mode=="clear-predication"){
  ID3D12Resource predicate;
  p.SetPredication(&predicate,8,D3D12_PREDICATION_OP_NOT_EQUAL_ZERO);
  assert(native.predicates==1&&predicate.refs==2&&p.IsSplitIneligible());
  assert(FAILED(p.SplitSegments())&&p.logical.splits==0&&native.predicates==1);
  assert(std::strcmp(p.SplitRejectionReason(),"predication")==0);
  if(mode=="clear-predication")p.ClearState(nullptr);
  else p.SetPredication(nullptr,0,D3D12_PREDICATION_OP_EQUAL_ZERO);
  assert(predicate.refs==1&&!p.IsSplitIneligible()&&p.SplitSegments()==S_OK);
 }else if(mode=="render-pass"){
  p.BeginRenderPass(0,nullptr,nullptr,0);assert(p.IsSplitIneligible());
  assert(FAILED(p.SplitSegments())&&p.logical.splits==0&&native.renderBegins==1&&native.renderEnds==0);
  p.EndRenderPass();assert(native.renderEnds==1&&p.IsSplitIneligible());
  p.logical.failReset=true;assert(FAILED(p.Reset(&allocator,nullptr))&&p.IsSplitIneligible());
  p.logical.failReset=false;assert(p.Reset(&allocator,nullptr)==S_OK&&!p.IsSplitIneligible());
  assert(p.SplitSegments()==S_OK);
 }else if(mode=="bundle"){
  ID3D12GraphicsCommandList bundle;p.ExecuteBundle(&bundle);
  assert(native.bundles==1&&p.IsSplitIneligible()&&FAILED(p.SplitSegments())&&p.logical.splits==0);
  assert(p.Reset(&allocator,nullptr)==S_OK&&!p.IsSplitIneligible()&&p.SplitSegments()==S_OK);
 }else if(mode=="timestamp"){
  p.EndQuery(&heap,D3D12_QUERY_TYPE_TIMESTAMP,0);
  assert(native.ends==1&&!p.IsSplitIneligible()&&p.SplitSegments()==S_OK&&native.ends==1&&native.begins==0);
 }else{
  const auto type=mode=="occlusion"?D3D12_QUERY_TYPE_OCCLUSION:
    mode=="statistics"?D3D12_QUERY_TYPE_PIPELINE_STATISTICS:
    mode=="statistics1"?D3D12_QUERY_TYPE_PIPELINE_STATISTICS1:D3D12_QUERY_TYPE_SO_STATISTICS_STREAM2;
  p.BeginQuery(&heap,type,3);
  assert(native.begins==1&&native.ends==0&&p.IsSplitIneligible());
  assert(FAILED(p.SplitSegments())&&p.logical.splits==0&&native.begins==1&&native.ends==0);
  p.EndQuery(&heap,type,3);
  assert(native.begins==1&&native.ends==1&&!p.IsSplitIneligible());
  assert(p.SplitSegments()==S_OK&&native.begins==1&&native.ends==1);
  assert(p.Reset(&allocator,nullptr)==S_OK);
  p.BeginQuery(&heap,type,5);assert(p.IsSplitIneligible());
  assert(p.Reset(&allocator,nullptr)==S_OK&&!p.IsSplitIneligible());
 }
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    a = parser.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    root = Path(__file__).resolve().parents[1]
    paths = [root / ('OptiScaler/dlssnr/submission/'+name) for name in ['CommandListProxy.h','QueryStateBook.h','ContinuationState.h']]
    proxy, _, continuation = [p.read_text() for p in paths]
    proxy = proxy[proxy.index('class CommandListProxy final'):]
    signatures = ['void MarkSplitIneligible(', 'HRESULT STDMETHODCALLTYPE Reset(',
        'HRESULT STDMETHODCALLTYPE SplitSegments(', 'bool STDMETHODCALLTYPE IsSplitIneligible(',
        'const char* STDMETHODCALLTYPE SplitRejectionReason(', 'void STDMETHODCALLTYPE BeginQuery(',
        'void STDMETHODCALLTYPE EndQuery(', 'void STDMETHODCALLTYPE SetPredication(',
        'void STDMETHODCALLTYPE BeginRenderPass(', 'void STDMETHODCALLTYPE EndRenderPass(',
        'void STDMETHODCALLTYPE ExecuteBundle(', 'void STDMETHODCALLTYPE ClearState(']
    unit = PREFIX.replace('// @ON_PREDICATION@', function(continuation,'void OnPredication('))
    unit = unit.replace('// @PROXY_BODIES@','\n'.join(function(proxy,s) for s in signatures)) + MAIN
    cpp, exe = a.out/'unsafe.cpp', a.out/'unsafe'
    cpp.write_text(unit)
    names = ['statistics','statistics1','stream-output','predication','clear-predication','occlusion','render-pass','bundle','timestamp']
    commands = [('compile',['g++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-no-pie',
        '-I'+str(root/'tests/sl_native103_shims'),'-I'+str(root),str(cpp),'-o',str(exe)])]
    commands += [(name,[str(exe),name]) for name in names]
    results=[]
    for name,cmd in commands:
        run=subprocess.run(cmd,text=True,capture_output=True,timeout=30,
                           env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'})
        (a.out/(name+'.log')).write_text(run.stdout+run.stderr)
        print(name,run.returncode,run.stdout+run.stderr)
        results.append(dict(name=name,exit_code=run.returncode,command=cmd))
        if name=='compile' and run.returncode:break
    passed=len(results)==len(commands) and all(r['exit_code']==0 for r in results)
    (a.out/'results.json').write_text(json.dumps(dict(passed=passed,results=results,
        scope='Production proxy methods, QueryStateBook and OnPredication; logical list/resource-state/retention and native D3D recording boundaries modeled; no Windows/GPU execution',
        source_sha256={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}),indent=2)+'\n')
    return int(not passed)

if __name__=='__main__':
    raise SystemExit(main())
