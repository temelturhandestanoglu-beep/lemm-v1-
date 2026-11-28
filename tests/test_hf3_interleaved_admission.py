#!/usr/bin/env python3
"""Execute real HF3 request/admission bodies with deterministic external boundaries.

Production NetworkKey, PrepareFrame's key and job snapshot, Serves,
EnsureNetwork, BuildFailed, AdmitNetwork, NetworkEstimate and exception classifiers
are copied unchanged. Real Stage::check exceptions cross into real KindOf.
The asynchronous builder/completion, GPU ownership, VRAM measurements and preset
environment lookup are controlled boundaries. This is no Windows/GPU/game test.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

from test_lmxxf_own_submit import function

SOURCE = 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp'
CASES = ['request-key', 'off-canonical', 'startup', 'off-to-on', 'on-to-off',
         'slot-change', 'capacity-contract', 'preset-change', 'rapid-reverse', 'equal-request',
         'failed-build', 'busy-admission', 'budget-refusal', 'budget-reclaim', 'stale-budget-refusal',
         'old-key-compatible', 'no-motion', 'preset-override', 'memory-estimate',
         'stage-host-oom', 'stage-device-oom', 'stage-device-lost', 'stage-timeout',
         'stage-other-error', 'stage-success']

FIXTURE = r'''
#include "OptiScaler/dlssnr/backend/mochizuki_runtime/LemmylevniSettingsCore.h"
#include "OptiScaler/dlssnr/backend/mochizuki_runtime/VramPressure.h"
#include "nr_renodx.hpp"
#include "nr_owned_build104.hpp"
#include <cmath>
#include <cstdio>
#include <cstring>
#include <iostream>
#include <mutex>
#include <optional>
#include <stdexcept>
using UINT=unsigned; using UINT64=uint64_t; using ULONGLONG=uint64_t;
using HRESULT=long;
constexpr HRESULT S_OK=0,DXGI_ERROR_DEVICE_REMOVED=-11,DXGI_ERROR_DEVICE_RESET=-12,DXGI_ERROR_DEVICE_HUNG=-13,
    ERROR_TIMEOUT=1460,E_OUTOFMEMORY=-15,E_INVALIDARG=-16;
HRESULT HRESULT_FROM_WIN32(HRESULT value){return value;}
constexpr uint32_t kMaxPasses=30;
constexpr unsigned LMXXF_NR_FRAME_FLAG_INT4=1, LMXXF_NR_FRAME_FLAG_ORIGINAL_MODEL=2;
constexpr unsigned kDrainWaitMs=99;
uint64_t GetTickCount64(){return 1;}
void require(bool value,const char* message){if(!value)throw std::runtime_error(message);}
uint32_t presetOverride=0;
namespace nr::renodx {
// The environment boundary is controlled here. Stage's real resolver and Vulkan
// preparation are exercised by the separate real-Stage regression.
uint32_t resolve_interleaved_preset(uint32_t configured){
    return presetOverride ? presetOverride : configured==1 || configured==2 ? configured : fast::kDefaultInterleavedPreset;
}
@WORKING_RESOLUTION@
}
@KEY@;
@MEMORY_CONSTANTS@
struct Geometry {UINT width=1920,height=1080;bool operator==(const Geometry&)const=default;};
struct Snapshot {NetworkKey key;nr::renodx::Settings reno;};
Snapshot request(nr::renodx::Settings reno={},lemmy::Settings lemmySet={},
                 UINT motionW=1920,UINT motionH=1080,bool renodx=true) {
    Geometry g;
    VkFormat netVk=VK_FORMAT_R16G16B16A16_SFLOAT;
    float scale=1;uint32_t maxPasses=1,networkChoice=2,optimizedLayers=0,served=1;
    bool linear=false,cascade=false,original=false,firstPass=false,explicitControl=false,lemmySingle=false;
    struct {bool prepWanted=false;} session;auto* s=&session;
    struct {unsigned flags=0;} frameInfo;auto* info=&frameInfo;
    @MAKE_KEY@
    struct {nr::renodx::Settings reno;} next;
    @JOB_SNAPSHOT@
    return {key,next.reno};
}
Snapshot il(unsigned count=3,unsigned preset=1) {
    nr::renodx::Settings settings;
    settings.passes_mode=1; settings.fast_method=0;
    settings.fast_interleaved_passes=count; settings.fast_interleaved_preset=preset;
    return request(settings);
}
@ERROR_CLASSIFIERS@
namespace stage_boundary {
@STAGE_CHECK@
}
struct ID3D12Resource{};
struct FrameBuffers {Geometry geometry;int resultDesc=0;};
struct ProductRuntime {NetworkKey prepared;explicit ProductRuntime(NetworkKey key):prepared(key){}};
struct Hold {
    struct {bool Matches(const NetworkKey&)const{return false;}std::string message;} oom;
    bool held=false,memoryReason=false,again=false;uint64_t until=0;std::string message="build failed";
    NetworkKey key;
    template<class K>bool Holds(const K& candidate,uint64_t)const {
        if constexpr (std::is_same_v<K,NetworkKey>)return held && key==candidate;
        return false;
    }
    uint64_t Failed(NetworkKey failed,NrError::Kind,const char*){key=failed;held=true;return 0;}
    void Refused(NetworkKey refused,const char*){key=refused;held=true;memoryReason=true;}
};
struct Session {
    struct {int queue=1,buildQueue=2;bool rdna3=false;} vk;
    struct {uint64_t networkMb=0;} hooks;
    struct {void Retry(uint64_t,unsigned){}void Clear(){}} modelTelemetry;
    struct {void join(){}} builder;
    std::mutex buildMutex,submitMutex;
    std::unique_ptr<ProductRuntime> runtime,built;
    std::unique_ptr<FrameBuffers> builtBuffers;
    NetworkKey net,buildKey;Geometry geometry;
    std::optional<nr::OwnedBuildLease104> lease;
    bool building=false,buildDone=false,infoBuilding=false;
    std::string rdna3Off;Hold buildHold,geometryHold;
    NrError::Kind buildErrorKind=NrError::Other;char buildError[64]="controlled build failure";
    uint64_t buildBaseUsage=0;
    bool enough=true,reclaimFits=false,releasing=false;
    std::vector<int> buried;
    unsigned starts=0,installs=0,taken=0,drains=0,releases=0,checks=0;
    void ready(NetworkKey key){net=key;runtime=std::make_unique<ProductRuntime>(key);}
    void complete(bool success=true){
        require(building,"completion without a build");
        if(success)built=std::make_unique<ProductRuntime>(buildKey);
        buildDone=true;lease.reset();
    }
    void ReleaseBuilderModule(){}
    void Install(){require(bool(built),"install without built runtime");runtime=std::move(built);net=buildKey;++installs;}
    template<class H,class F>bool Recover(H&,F&&,uint64_t*){return false;}
    uint64_t NetworkNeed(const NetworkKey&,const Geometry&){return 100;}
    uint64_t NetworkBytes(const NetworkKey&){return 80;}
    uint64_t FrameBytes(const Geometry&){return 10;}
    void RetireGeometry(){geometry={0,0};}
    int ResultDesc(ID3D12Resource*){return 1;}
    void RememberError(const char*){}void NoteError(const char*){}
    void LogNetworkTime(const char*){}void ReleaseGeometry(){geometry={0,0};}
    void Drain(){++drains;}void ReleasesDone(unsigned){++releases;}
    bool Releasing(){return releasing;}
    bool VramAdmits(uint64_t,UINT,UINT,const char*,std::string& why,uint64_t* = nullptr,
                    uint64_t reclaim=0,bool =false) {
        ++checks;why="controlled low VRAM";
        return enough || (reclaimFits && (reclaim || drains));
    }
    std::unique_ptr<ProductRuntime> TakeNetwork(const char*,uint64_t& finished){
        ++taken;finished=17;return std::move(runtime);
    }
    void ReleaseLater(std::unique_ptr<ProductRuntime>,uint64_t){}
    void StartBuild(std::unique_ptr<ProductRuntime> old,uint64_t finished,
                    std::unique_ptr<FrameBuffers> buffers,bool keep,nr::OwnedBuildLease104 admission) {
        require(bool(admission),"builder has no owned admission");
        if(old)require(finished==17,"old network lost its last-use fence");
        if(keep)require(bool(runtime),"keep lost the runtime");
        ++starts;building=infoBuilding=true;lease.emplace(std::move(admission));
        builtBuffers=std::move(buffers);
    }
    @ESTIMATE@
    @BUILD_FAILED@
    @SERVES@
    @ADMIT@
    @ENSURE@
};
bool ensure(Session& s,const Snapshot& value) {
    Geometry geometry;ID3D12Resource colour;std::string why;
    const bool result=s.EnsureNetwork(value.key,geometry,&colour,why);
    if(result)require(s.runtime && s.runtime->prepared==s.net,"unpublished runtime served");
    return result;
}
void switch_case(const Snapshot& before,const Snapshot& after) {
    Session s;s.ready(before.key);
    require(!ensure(s,after),"unprepared Interleaved request was accepted");
    require(s.starts==1 && s.buildKey==after.key,"requested resources not sent to builder");
    require(!ensure(s,after) && s.starts==1,"pending request bypassed readiness or duplicated build");
    s.complete();require(ensure(s,after),"prepared request never became ready");
    require(s.net==after.key && s.installs==1,"wrong prepared key installed");
}
int main(int argc,char** argv) {
    try {
        require(argc==2,"case required");std::string name=argv[1];
        const auto off=request(),a=il(),b=il(4),c=il(3,2);
        if(name.starts_with("stage-")) {
            const VkResult result=name=="stage-host-oom"?VK_ERROR_OUT_OF_HOST_MEMORY:
                name=="stage-device-oom"?VK_ERROR_OUT_OF_DEVICE_MEMORY:
                name=="stage-device-lost"?VK_ERROR_DEVICE_LOST:
                name=="stage-timeout"?VK_TIMEOUT:
                name=="stage-other-error"?VK_ERROR_INITIALIZATION_FAILED:VK_SUCCESS;
            const NrError::Kind expected=name=="stage-host-oom" || name=="stage-device-oom"?NrError::OutOfMemory:
                name=="stage-device-lost"?NrError::DeviceLost:name=="stage-timeout"?NrError::Timeout:NrError::Other;
            bool threw=false;
            try {stage_boundary::check(result,"memory");}
            catch(const std::exception& error) {
                threw=true;
                require(KindOf(error)==expected,"Stage exception lost its recoverable Vulkan error kind");
            }
            require(threw==(result!=VK_SUCCESS),"Stage success/failure contract changed");
        } else if(name=="request-key") {
            require(!(off.key==a.key),"off and Interleaved share the resource key");
            require(!(a.key==b.key) && !(a.key==c.key),"slot/preset omitted from resource key");
            lemmy::Settings ini;ini.interleaved=4;ini.interleavedPreset=2;
            const auto legacy=request({},ini);require(legacy.key==il(4,2).key,"legacy override happens after admission");
            require(legacy.reno.fast_interleaved_passes==4 && legacy.reno.fast_interleaved_preset==2,
                    "job snapshot disagrees with requested resources");
        } else if(name=="off-canonical") {
            nr::renodx::Settings settings;settings.fast_interleaved_passes=8;settings.fast_interleaved_preset=2;
            require(request(settings).key==off.key,"inactive IL settings rebuild non-IL resources");
            settings.passes_mode=1;settings.fast_method=1;
            const auto other=request(settings);settings.fast_interleaved_passes=2;settings.fast_interleaved_preset=1;
            require(request(settings).key==other.key,"another Fast method retained IL resource settings");
            require(il(1).key==il(2).key && il(99).key==il(8).key,"IL slot bounds differ between request and recording");
        } else if(name=="startup") {
            Session s;require(!ensure(s,a) && s.starts==1,"cold selected IL was ready before build");
            require(s.buildKey==a.key && !(s.buildKey==off.key),"cold startup did not request IL preparation");
            s.complete();require(ensure(s,a) && s.starts==1,"cold preparation was not published");
        } else if(name=="off-to-on")switch_case(off,a);
        else if(name=="on-to-off") {
            Session s;s.ready(a.key);s.enough=false;auto* owner=s.runtime.get();
            for(auto active:{off,a,il(2),off})require(ensure(s,active),"installed capacity did not serve selection");
            require(s.runtime.get()==owner && s.net==a.key && !s.starts && !s.checks && !s.taken,"IL toggle changed installed allocation or budget");
        }
        else if(name=="slot-change")switch_case(a,b);
        else if(name=="preset-change")switch_case(a,c);
        else if(name=="rapid-reverse") {
            Session s;s.ready(a.key);require(!ensure(s,b),"A to B bypassed readiness");
            require(!ensure(s,a) && s.starts==1,"pending B served A after old owner was taken");
            s.complete();require(ensure(s,a),"completed larger capacity failed smaller selection");
            require(s.installs==1 && s.starts==1 && s.net==b.key,"smaller selection replaced actual capacity");
            require(!ensure(s,c) && s.starts==2,"new preset needs a distinct owner");
            s.complete();require(ensure(s,c),"latest completed key not accepted");
        } else if(name=="equal-request") {
            Session s;s.ready(a.key);for(int i=0;i<10;++i)require(ensure(s,a),"equal settings became unavailable");
            require(s.starts==0 && s.taken==0,"equal settings rebuilt or retired current resources");
        } else if(name=="failed-build") {
            Session s;s.ready(a.key);require(!ensure(s,b),"failed path began by serving unprepared B");
            s.complete(false);require(!ensure(s,b),"failed build was treated as ready");
            require(!s.runtime && !s.building && s.starts==1 && s.buildHold.held,"failed key not held");
            require(!ensure(s,b) && s.starts==1,"failed unchanged key retried immediately");
            require(!ensure(s,a) && s.starts==2,"previous key could not recover after failed switch");
            s.complete();require(ensure(s,a),"rollback build never became ready");
        } else if(name=="busy-admission") {
            Session s;s.ready(a.key);auto other=nr::OwnedBuildLease104::TryAcquire();
            require(bool(other),"test admission unavailable");auto* original=s.runtime.get();
            require(!ensure(s,b),"busy admission served incompatible IL settings");
            require(s.runtime.get()==original && s.starts==0 && s.taken==0,"busy admission changed ownership");
            require(ensure(s,a),"busy admission blocked existing matching key");
        } else if(name=="budget-reclaim") {
            Session s;s.ready(a.key);s.enough=false;s.reclaimFits=true;s.buried.push_back(1);s.releasing=true;
            Geometry g;std::string why;
            require(!s.AdmitNetwork(b.key,g,why),"IL budget policy synchronously reclaimed the active runtime");
            require(s.drains==0 && s.releases==0 && s.runtime,"IL budget policy waited or discarded rollback");
            Session legacy;legacy.ready(off.key);legacy.enough=false;legacy.reclaimFits=true;
            require(legacy.AdmitNetwork(off.key,g,why) && legacy.drains==1,
                    "legacy non-IL synchronous reclaim behavior changed");
        } else if(name=="budget-refusal") {
            Session s;s.ready(a.key);s.enough=false;s.reclaimFits=true;s.buried.push_back(1);s.releasing=true;
            auto* original=s.runtime.get();
            require(!ensure(s,b),"low budget admitted unprepared IL");
            require(s.drains==0 && s.releases==0,"IL switch blocked the frame on synchronous reclamation");
            require(s.runtime.get()==original && s.taken==0 && s.starts==0,"budget refusal discarded rollback runtime");
            require(ensure(s,a),"rollback after low budget was unavailable");
        } else if(name=="stale-budget-refusal") {
            Session s;s.ready(a.key);require(!ensure(s,b),"B transition did not build");s.complete();
            s.enough=false;s.reclaimFits=true;
            require(ensure(s,a),"usable larger capacity rejected under budget pressure");
            require(s.installs==1 && s.starts==1 && s.drains==0,"stale completion blocked/rebuilt during budget refusal");
            require(s.runtime && s.net==b.key,"refusal did not retain the completed runtime");
            require(ensure(s,b),"matching completed runtime could not be restored");
        } else if(name=="capacity-contract") {
            Session s;s.ready(a.key);
            auto active=il(2).key;
            require(s.net.Covers(active) && s.Serves(active),"compatible smaller selection rejected");
            for(auto field:{&NetworkKey::width,&NetworkKey::height,&NetworkKey::renoWidth,&NetworkKey::renoHeight,&NetworkKey::maxPasses,&NetworkKey::sourceEncoding}) {
                auto changed=active;++(changed.*field);
                require(!s.net.Covers(changed) && !s.Serves(changed),"reused a different extent or layout");
            }
            for(auto field:{&NetworkKey::network,&NetworkKey::layers}) {
                auto changed=active;++(changed.*field);
                require(!s.net.Covers(changed) && !s.Serves(changed),"reused a different model or quality");
            }
            for(auto field:{&NetworkKey::linear,&NetworkKey::prep,&NetworkKey::cascade,&NetworkKey::original,&NetworkKey::firstPass,&NetworkKey::renodx}) {
                auto changed=active;changed.*field=!(changed.*field);
                require(!s.net.Covers(changed) && !s.Serves(changed),"reused a different model contract");
            }
            auto changed=active;changed.format=VK_FORMAT_UNDEFINED;require(!s.net.Covers(changed),"reused a different format");
            changed=active;changed.scale+=.25f;require(!s.net.Covers(changed),"reused a different scale");
            changed=active;changed.linearNits+=1.f;require(!s.net.Covers(changed),"reused different working units");
        } else if(name=="old-key-compatible") {
            auto changed=off;changed.key.network=0;
            Session s;s.ready(off.key);require(ensure(s,changed),"legacy non-IL compatible serving regressed");
            require(s.starts==1 && s.runtime && s.net==off.key,"compatible model transition discarded old runtime");
            auto more=off;more.key.network=2;require(ensure(s,more),"pending model build cannot serve non-IL key");
            s.complete();require(ensure(s,changed),"non-IL model completion not installed");
        } else if(name=="no-motion") {
            auto settings=a.reno;const auto absent=request(settings,{},0,0);
            require(absent.key==a.key,"temporary missing motion changed prepared IL resources");
            require(!(absent.key==off.key),"missing motion silently disabled requested IL resources");
            Session s;s.ready(a.key);require(ensure(s,absent) && s.starts==0,"motion outage rebuilt prepared runtime");
        } else if(name=="preset-override") {
            presetOverride=2;const auto one=il(3,1),two=il(3,2);
            require(one.key==two.key,"effective environment preset disagrees with resource key");
            require(one.reno.fast_interleaved_preset==2,"job snapshot ignored effective environment preset");
        } else if(name=="memory-estimate") {
            Session s;const auto base=s.NetworkEstimate(off.key),three=s.NetworkEstimate(a.key);
            // Independently derived minimum: selected image pixels, six ceil-half
            // pyramid levels, debug worst case and extra FP32 neural histories.
            constexpr uint64_t p=1920ull*1080;
            const uint64_t minimum=(62+16*3+8)*p + 8*4*(960ull*540+480*270+240*135+120*68+60*34+30*17)
                + 16*(3-1)*p;
            require(three>=base+minimum,"admission omits selected IL textures/neural histories");
            require(s.NetworkEstimate(b.key)>three,"slot count does not increase reserved VRAM");
            require(s.NetworkEstimate(c.key)>three,"preset 2 extra surfaces are not reserved");
            s.hooks.networkMb=123;require(s.NetworkEstimate(b.key)==(123ull<<20),"test budget override changed");
        } else throw std::runtime_error("unknown case");
        std::cout<<"PASS "<<name<<'\n';return 0;
    } catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--source-ref')
    parser.add_argument('--stage-source-ref', help='Run exact Stage helpers from this revision (RED evidence).')
    parser.add_argument('--cases', nargs='*', choices=CASES)
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    source = (subprocess.check_output(['git', 'show', f'{args.source_ref}:{SOURCE}'], cwd=repo, text=True)
              if args.source_ref else (repo/SOURCE).read_text())
    stage_path = 'third_party/mochizuki/windows/src/core/nr_renodx.cpp'
    stage = (subprocess.check_output(['git','show',f'{args.stage_source_ref}:{stage_path}'], cwd=repo, text=True)
             if args.stage_source_ref else (repo/stage_path).read_text())
    key_start = source.index('            NetworkKey key {')
    job_start = source.index('            next.reno = reno;')
    constant_start = source.index('constexpr UINT64 kNetworkFixedBytes')
    error_start = source.index('struct NrError : std::runtime_error')
    pieces = {
        'KEY': function(source, 'struct NetworkKey'),
        'MAKE_KEY': source[key_start:source.index('            std::string why;', key_start)],
        'JOB_SNAPSHOT': source[job_start:source.index('            next.renoExposure = exposure;', job_start)],
        'MEMORY_CONSTANTS': source[constant_start:source.index('constexpr UINT64 kFramePixelBytes', constant_start)],
        'WORKING_RESOLUTION': function(stage, 'void working_resolution('),
        'ERROR_CLASSIFIERS': source[error_start:source.index('void Check(HRESULT', error_start)],
        'STAGE_CHECK': function(stage, 'void check(VkResult'),
    }
    for token, marker in [('SERVES','bool Serves('), ('ENSURE','bool EnsureNetwork('),
                          ('ADMIT','bool AdmitNetwork('), ('BUILD_FAILED','void BuildFailed('),
                          ('ESTIMATE','UINT64 NetworkEstimate(')]:
        pieces[token] = function(source, marker)
    code = FIXTURE
    for key, value in pieces.items():
        assert code.count('@'+key+'@') == 1
        code = code.replace('@'+key+'@', value)
        (out/(key+'.body')).write_text(value)
    cpp, exe = out/'interleaved_admission.cpp', out/'interleaved-admission'
    cpp.write_text(code)
    command = ['g++','-std=c++20','-O1','-g','-Wall','-Werror','-Wno-missing-field-initializers',
               '-Wno-unused-parameter','-Wno-misleading-indentation', '-fsanitize=address,undefined',
               '-fno-sanitize-recover=all','-fno-omit-frame-pointer','-fno-pie','-no-pie','-pthread',
               '-I'+str(repo),'-I'+str(repo/'third_party/mochizuki/windows/src/core'),
               '-I'+str(repo/'external/vulkan/include'), str(cpp),'-o',str(exe)]
    compiled = subprocess.run(command, capture_output=True, text=True)
    (out/'compile.log').write_text(compiled.stdout+compiled.stderr)
    rows = []
    if compiled.returncode:
        print(compiled.stderr)
    else:
        for case in args.cases or CASES:
            result = subprocess.run([str(exe), case], capture_output=True, text=True, timeout=10,
                                    env={**os.environ, 'ASAN_OPTIONS':'detect_leaks=0'})
            output = result.stdout+result.stderr
            (out/(case+'.log')).write_text(output)
            rows.append(dict(case=case, exit_code=result.returncode, output=output))
            print(('PASS' if result.returncode == 0 else 'FAIL'), case, output.strip())
    receipt = dict(scope=__doc__, source_ref=args.source_ref, stage_source_ref=args.stage_source_ref,
                   source_sha256=hashlib.sha256(source.encode()).hexdigest(),
                   stage_sha256=hashlib.sha256(stage.encode()).hexdigest(),
                   generated_sha256=hashlib.sha256(code.encode()).hexdigest(),
                   exact_body_sha256={k:hashlib.sha256(v.encode()).hexdigest() for k,v in pieces.items()},
                   compile_command=command, compile_exit=compiled.returncode, cases=rows,
                   physical_gpu=False, windows=False, uploaded_game_reproduced=False, asan_ubsan=True,
                   controlled_boundaries=['builder start/completion and Install', 'GPU ownership retirement',
                                          'VRAM measurements/reclamation', 'preset environment lookup'])
    (out/'results.json').write_text(json.dumps(receipt, indent=2)+'\n')
    return int(compiled.returncode != 0 or any(row['exit_code'] for row in rows))


if __name__ == '__main__':
    raise SystemExit(main())
