#!/usr/bin/env python3
"""Execute real NR helper call/cleanup blocks; GPU and SDK are boundary doubles."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('--out', type=Path, required=True)
p.add_argument('--source-ref')
a = p.parse_args()
a.out = a.out.resolve()
a.out.mkdir(parents=True, exist_ok=True)
path = 'OptiScaler/shaders/dlssnr/DlssNr_Dx12.cpp'
source = (subprocess.check_output(['git', 'show', a.source_ref + ':' + path], cwd=ROOT, text=True)
          if a.source_ref else (ROOT / path).read_text())

def between(start, end, offset=0):
    lo = source.index(start, offset)
    return source[lo:source.index(end, lo)]

parts = {
    'meter': between('    if (g_nr.meter != nullptr && wantExposure)', '    g_nr.gamePreExposure ='),
    'encode': between('    TransitionTarget(D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);\n',
                      '    // Below full resolution', source.index('    DlssNrConstants encodeParams {}')),
    'down': between('            DlssNrConstants down {};', '\n        modelInput = g_nr.colorSmall;'),
    'resolve': between('        ID3D12Resource* resolveProxy =', '    if (g_gpuTime != nullptr)',
                       source.index('        bool superDownOk = false;')),
}
# Down's enclosing blocks belong to the control path under test. Preserve their
# actual braces by opening the corresponding unavailable-upscaler branches here.
unit = r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <optional>
#include <string>
#include <vector>
#define LOG_WARN(...) ((void)0)
#define LOG_ERROR(...) ((void)0)
using D3D12_RESOURCE_STATES=int;
constexpr int D3D12_RESOURCE_STATE_UNORDERED_ACCESS=1;
constexpr int D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE=2;
constexpr int D3D12_RESOURCE_STATE_COPY_SOURCE=3;
constexpr int D3D12_RESOURCE_STATE_COPY_DEST=4;
constexpr int DlssNrMode_Meter=1,DlssNrMode_Encode=2,DlssNrMode_Downsample=3;
constexpr int NVSDK_NGX_Result_Success=1;
struct Resource { int state=D3D12_RESOURCE_STATE_UNORDERED_ACCESS; };
using ID3D12Resource=Resource;
struct Device {int releases=0;void Release(){++releases;}};
struct List {int copies=0;void CopyResource(Resource*,Resource*){++copies;}};
struct Timer {int ends=0;void End(List*){++ends;}};
struct Params {int Mode=0,Width=0,Height=0;};
using DlssNrConstants=Params;
struct Frame {Resource* ExposureTexture=nullptr;} frame;
struct Option {bool has_value(){return false;}int value(){return 0;}};
struct Config {Option ExposureResourceBarrier;} cfg;
struct State {Resource *meter=nullptr,*colorCopy=nullptr,*hdrCopy=nullptr,*colorSmall=nullptr,
 *outputNative=nullptr,*output=nullptr,*passScratch=nullptr;
 bool wroteTarget=false,failed=false;std::string reason;} g_nr;
struct Capture {int records=0;bool isActive(){return true;}
 void record(List*,Device*,Resource*,int,Resource*,int){++records;}
 bool readyToWrite(){return true;}} g_capture;
std::uint64_t g_captureWriteAtFrame=0,g_frames=1;
Timer* g_gpuTime=nullptr;
bool helperSucceeded=false;
int copiedMeter=0,consumedMeter=0,finishCalls=0;
bool copiedBack=false;
std::vector<std::pair<Resource*,int>> barriers;
void Barrier(List*,Resource* r,int from,int to){
 if(r && from!=to){assert(r->state==from);r->state=to;barriers.emplace_back(r,to);}
}
bool DispatchPass(List*,const Params&,Resource*,Resource*,Resource*,Resource*,Resource*,Resource*,Resource*){
 return helperSucceeded;
}
void CopyMeterToReadback(List*,Device*,bool){++copiedMeter;}
void ConsumeMeterReadback(){++consumedMeter;}
const char* NgxResultName(unsigned int){return "boundary-result";}
struct Harness {
 Device dev;List list;Timer timer;Resource targetStorage,sourceStorage,exposure,colour,hdr,small,output,native,guide;
 Device* device=&dev;List* cmdList=&list;Resource* target=&targetStorage;Resource* source=&sourceStorage;
 Resource *modelInput=&colour,*finalAnswer=&output,*motionIn=&guide,*exposureTex=&exposure;
 int sourceIdle=D3D12_RESOURCE_STATE_UNORDERED_ACCESS,targetState=D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
 bool targetSupportsUav=true,wantExposure=true,superDownOk=false;
 unsigned workWidth=64,workHeight=32;Params encodeParams,resolveParams;
 int result=NVSDK_NGX_Result_Success;
 Harness(){g_nr={};g_nr.meter=&small;g_nr.colorCopy=&colour;g_nr.hdrCopy=&hdr;g_nr.colorSmall=&small;
  g_nr.output=&output;g_nr.outputNative=&native;frame.ExposureTexture=&exposure;
  exposure.state=D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;g_gpuTime=&timer;}
 void TransitionTarget(int state){Barrier(cmdList,target,targetState,state);targetState=state;}
 void FinishColor(bool copy){++finishCalls;copiedBack=copy;TransitionTarget(D3D12_RESOURCE_STATE_UNORDERED_ACCESS);}
 void MakeModelWritable(Resource* r){if(r)r->state=D3D12_RESOURCE_STATE_UNORDERED_ACCESS;}
 void Meter(){@METER@}
 void Encode(){@ENCODE@}
 void Down(){if(true){if(true){@DOWN@}}
 void Resolve(){if(result==NVSDK_NGX_Result_Success){@RESOLVE@}
};
int main(int argc,char** argv){assert(argc==2);std::string which=argv[1];Harness h;
 if(which=="meter_failure"){
  h.Meter();assert(copiedMeter==0 && consumedMeter==0);
  assert(h.source->state==h.sourceIdle && h.exposure.state==D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);
 }else if(which=="encode_failure"){
  h.Encode();assert(finishCalls==1 && !copiedBack && h.timer.ends==1 && h.dev.releases==1);
  assert(h.colour.state==D3D12_RESOURCE_STATE_UNORDERED_ACCESS && h.hdr.state==D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
 }else if(which=="down_failure"){
  h.colour.state=h.hdr.state=D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
  h.Down();assert(finishCalls==1 && !copiedBack && h.timer.ends==1 && h.dev.releases==1);
  assert(h.colour.state==D3D12_RESOURCE_STATE_UNORDERED_ACCESS && h.hdr.state==D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
  assert(h.small.state==D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
 }else if(which=="resolve_failure" || which=="resolve_success"){
  helperSucceeded=which=="resolve_success";h.targetSupportsUav=false;h.superDownOk=true;
  h.targetState=h.target->state=h.hdr.state=h.colour.state=h.native.state=D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
  h.Resolve();assert(g_nr.wroteTarget==helperSucceeded && copiedBack==helperSucceeded);
  assert(h.list.copies==(helperSucceeded?1:0) && g_capture.records==(helperSucceeded?1:0));
  assert(h.hdr.state==D3D12_RESOURCE_STATE_UNORDERED_ACCESS && h.native.state==D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
  assert(!g_nr.failed);
 }else return 2;
 std::printf("PASS %s\n",which.c_str());
}
'''
for name, body in parts.items():
    unit = unit.replace('@' + name.upper() + '@', body)
cpp = a.out / 'actual-helper-callers.cpp'
binary = a.out / 'actual-helper-callers'
cpp.write_text(unit)
cmd = ['g++', '-std=c++20', '-g', '-O1', '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
       '-fno-omit-frame-pointer', str(cpp), '-o', str(binary)]
compile_result = subprocess.run(cmd, capture_output=True, text=True)
(a.out / 'compile.log').write_text(compile_result.stdout + compile_result.stderr)
if compile_result.returncode:
    print(compile_result.stderr)
    raise SystemExit(compile_result.returncode)
records = []
env = dict(os.environ, ASAN_OPTIONS='detect_leaks=0')
for case in ('meter_failure', 'encode_failure', 'down_failure', 'resolve_failure', 'resolve_success'):
    result = subprocess.run([str(binary), case], env=env, capture_output=True, text=True)
    (a.out / (case + '.log')).write_text(result.stdout + result.stderr)
    records.append(dict(case=case, passed=result.returncode == 0, exit_code=result.returncode))
    print(('PASS ' if result.returncode == 0 else 'FAIL ') + case, flush=True)
(a.out / 'results.json').write_text(json.dumps(dict(cases=records,
    source_sha256=hashlib.sha256(source.encode()).hexdigest(),
    actual_blocks_sha256={name:hashlib.sha256(body.encode()).hexdigest() for name,body in parts.items()},
    simulated_boundaries=['D3D resources and driver', 'shader dispatch return', 'SDK return'],
    gpu_executed=False, windows_executed=False), indent=2) + '\n')
raise SystemExit(0 if all(r['passed'] for r in records) else 1)
