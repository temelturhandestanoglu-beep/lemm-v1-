#!/usr/bin/env python3
"""Run complete production DanielRuntime against controlled Win32/file boundaries."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from test_daniel_bootstrap import runtime_boundary

ROOT = Path(__file__).resolve().parents[1]
CASES = ('capacity-off', 'capacity-mochi', 'capacity-fg', 'owner-union', 'stale-owner',
         'write-retry','model-drain', 'settings-race', 'bounded-owners', 'rapid-demand')
MAIN = r'''
void Need(bool ok,const char* why){if(!ok)throw std::runtime_error(why);}
std::string ReadIni(){std::ifstream file(std::filesystem::path(argsRetained->iniPath),std::ios::binary);
    return std::string(std::istreambuf_iterator<char>(file),{});}
#if LIVE_DEMAND
void Delivered(std::uintptr_t owner,std::uint64_t epoch,bool enabled){
    const auto end=std::chrono::steady_clock::now()+std::chrono::seconds(4);
    while(!DanielRuntime::SetNrDemand(owner,epoch,enabled)){
        Need(std::chrono::steady_clock::now()<end,"bounded Provider delivery timed out");
        std::this_thread::sleep_for(std::chrono::milliseconds(2));
    }
}
void Provider(bool enabled){Need(ReadIni().find(enabled?"[Enhancement]\r\nProvider=DLSS-NR\r\n":
    "[Enhancement]\r\nProvider=Off\r\n")!=std::string::npos,"wrong actual Provider file");}
#endif
int main(int argc,char** argv){try{
    Need(argc==3,"case and output required");const std::string name=argv[1];
    fixtureCase="success";fixtureNewRuntime=true;fixtureNrAssets=true;
    fixtureSelectedKind=name=="capacity-mochi"?DlssNr::Backend::Kind::Mochizuki:DlssNr::Backend::Kind::Off;
    fixtureRoot=argv[2];std::filesystem::remove_all(fixtureRoot);std::filesystem::create_directories(fixtureRoot);
    const bool fg=name!="capacity-off" && name!="capacity-mochi";
    config.FGNvngxReplacement.value=fg?FGNvngxReplacement::Daniel:FGNvngxReplacement::None;
    ConfigureFixture();
    Need(DanielRuntime::EnsureStarted(),"Off/Mochizuki launch cannot provision verified live NR capacity");
    Need(DanielRuntime::NrReady()&&DanielRuntime::FgReady()==fg,"capacity changed the selected FG slot");
    Need(ReadIni().find("[Enhancement]\r\nProvider=Off\r\n")!=std::string::npos,
         "startup capacity incorrectly enabled NR work");
    const auto* args=argsRetained;
    const auto originalSettings=DanielRuntime::WrittenNrSettings();
    Need(originalSettings.has_value(),"verified NR capacity lost its settings snapshot");
#if LIVE_DEMAND
    if(name=="owner-union"){
        Delivered(11,1,true);Provider(true);Delivered(22,1,true);
        Delivered(11,2,false);Provider(true);Delivered(22,2,false);Provider(false);
    }else if(name=="stale-owner"){
        Delivered(11,2,true);Delivered(11,4,true);
        Need(!DanielRuntime::SetNrDemand(11,3,false),"late close erased the newer source demand");Provider(true);
        Delivered(11,5,false);Provider(false);
        Need(!DanielRuntime::SetNrDemand(11,4,true),"late callback revived a retired source");
    }else if(name=="write-retry"){
        liveWriteFail=true;
        const auto start=std::chrono::steady_clock::now();
        Need(!DanielRuntime::SetNrDemand(11,1,true),"undelivered Provider write was reported accepted");
        Need(std::chrono::steady_clock::now()-start<std::chrono::milliseconds(100),"frame caller performed blocking INI I/O");
        std::this_thread::sleep_for(std::chrono::milliseconds(50));Provider(false);
        Need(DanielRuntime::NrDemandWriteFailed(),"failed file delivery looked like a temporary pending probe");
        liveWriteFail=false;Delivered(11,1,true);Provider(true);
        Need(!DanielRuntime::NrDemandWriteFailed(),"successful delivery retained a stale failure latch");
        Delivered(11,2,false);Provider(false);
    }else if(name=="model-drain"){
        Delivered(11,1,true);
        auto desired=*originalSettings; desired.model="CC";
#ifdef NR_DEFER_MODEL
        DanielRuntime::NrContextCreated();
        Need(DanielRuntime::RequestNrSettings(desired),"failed to queue selected model");
#else
        Need(DanielRuntime::ApplyNrSettings(desired),"failed to request selected model");
#endif
        Need(DanielRuntime::WrittenNrSettings()==originalSettings,"old context still live when new model reached host file");
#ifdef NR_DEFER_MODEL
        desired.model="HT";
        Need(DanielRuntime::RequestNrSettings(desired),"replacement request was lost");
        DanielRuntime::NrContextDestroyed();
        Delivered(11,2,true);
        Need(DanielRuntime::WrittenNrSettings()==desired,"latest drained model did not reach host");
#endif
    }else if(name=="settings-race"){
        liveWriteBlock=true;Need(!DanielRuntime::SetNrDemand(11,1,true),"blocked write was accepted");
        const auto end=std::chrono::steady_clock::now()+std::chrono::seconds(2);
        while(!liveWriteEntered){Need(std::chrono::steady_clock::now()<end,"worker never reached controlled file boundary");std::this_thread::yield();}
        const DanielRuntime::Shared::NrSettings desired{3,"reference",1.25f,2.f};
        auto menu=std::async(std::launch::async,[&]{return DanielRuntime::ApplyNrSettings(desired);});
        Need(menu.wait_for(std::chrono::milliseconds(15))==std::future_status::timeout,"menu write escaped serialized file publication");
        liveWriteBlock=false;Delivered(11,1,true);Need(menu.get(),"menu settings publication failed");
        Need(DanielRuntime::WrittenNrSettings()==desired,"demand worker restored a stale settings snapshot");
        Delivered(11,2,false);Provider(false);
        Need(ReadIni().find("Quality=Reference\r\nPasses=3\r\nStructureIntensity=1.25\r\nToneIntensity=2\r\n")!=std::string::npos,
             "Provider Off discarded the requested model controls");
    }else if(name=="bounded-owners"){
        for(unsigned i=1;i<=64;++i)DanielRuntime::SetNrDemand(i,1,true);
        Need(!DanielRuntime::SetNrDemand(65,1,true),"owner capacity silently evicted a live owner");
        for(unsigned i=1;i<=64;++i)DanielRuntime::SetNrDemand(i,2,false);
        Delivered(64,2,false);Provider(false);
    }else if(name=="rapid-demand"){
        std::vector<std::thread> writers;
        for(unsigned owner=1;owner<=4;++owner)writers.emplace_back([owner]{
            for(unsigned epoch=1;epoch<=500;++epoch){DanielRuntime::SetNrDemand(owner,epoch,(epoch%3)!=0);
                if(epoch>1)Need(!DanielRuntime::SetNrDemand(owner,epoch-1,false),"stress stale epoch accepted");}
            DanielRuntime::SetNrDemand(owner,501,false);
        });
        for(auto& thread:writers)thread.join();Delivered(4,501,false);Provider(false);
        Need(liveThreads==2,"demand changes spawned repeated workers");
    }
#endif
    Need(hostCalls==1&&loadCalls==1&&carrierLoads==1&&argsRetained==args,"live demand restarted/unloaded/rebound the shared host");
    Need(DanielRuntime::FgReady()==fg,"NR demand changed immutable FG readiness");
    Need(ReadIni().find(fg?"[FrameGeneration]\r\nProvider=DLSS-FG\r\n":
        "[FrameGeneration]\r\nProvider=Passthrough\r\n")!=std::string::npos,"NR request altered FG settings");
    std::cout<<"PASS "<<name<<" host_starts="<<hostCalls<<"\n";
    return 0;
}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}}
'''

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--baseline',help='Use this committed runtime body for the behavioral capacity RED case')
    a=p.parse_args();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    path='OptiScaler/framegen/nvngx/DanielRuntime.cpp'
    body=subprocess.check_output(['git','show',a.baseline+':'+path],cwd=ROOT,text=True) if a.baseline else (ROOT/path).read_text()
    boundary=runtime_boundary(ROOT)
    boundary=boundary.replace('static bool fixtureNewRuntime=false;', '''static bool fixtureNewRuntime=false, fixtureNrAssets=false;
static std::atomic<bool> liveWriteFail{false},liveWriteBlock{false},liveWriteEntered{false};
static std::atomic<unsigned> liveThreads{0};
static DlssNr::Backend::Kind fixtureSelectedKind=DlssNr::Backend::Kind::Off;''')
    boundary=boundary.replace('return selectNr ? Kind::Daniel : Kind::Off;','return fixtureSelectedKind;')
    boundary=boundary.replace('if (selectNr) {','if (selectNr || fixtureNrAssets) {')
    boundary=boundary.replace('const auto file=std::filesystem::path(path);','''const auto file=std::filesystem::path(path);
    if(creation==CREATE_NEW && liveWriteFail){fixtureLastError=5;return INVALID_HANDLE_VALUE;}
    if(creation==CREATE_NEW && liveWriteBlock){liveWriteEntered=true;while(liveWriteBlock)std::this_thread::yield();}''')
    boundary=boundary.replace('const bool checkCarrierScope =', '++liveThreads;const bool checkCarrierScope =')
    source=out/'daniel-live.cpp';source.write_text(boundary+'\n'+re.sub(r'^\s*#include.*$','',body,flags=re.M)+'\n'+MAIN)
    binary=out/'daniel-live';command=['c++','-std=c++20','-O1','-g','-pthread','-fsanitize=address,undefined',
        '-fno-sanitize-recover=all','-fno-pie','-no-pie','-DLIVE_DEMAND='+str(int(not a.baseline)),*(['-DNR_DEFER_MODEL'] if 'void NrContextCreated()' in body else []),
        '-I'+str(ROOT/'OptiScaler'),str(source),'-o',str(binary)]
    built=subprocess.run(command,capture_output=True,text=True);(out/'compile.log').write_text(built.stdout+built.stderr)
    records=[]
    if built.returncode:print(built.stderr)
    else:
        for case in (('capacity-off',) if a.baseline else CASES):
            run=subprocess.run([str(binary),case,str(out/('files-'+case))],capture_output=True,text=True,timeout=15,
                env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0'})
            record=dict(case=case,exit_code=run.returncode,output=run.stdout+run.stderr);records.append(record)
            (out/(case+'.log')).write_text(record['output']);print(case,run.returncode,record['output'].strip(),flush=True)
    report=dict(compile_exit_code=built.returncode,compile_command=command,baseline=a.baseline,cases=records,
        production_sha256=hashlib.sha256(body.encode()).hexdigest(),windows_executed=False,gpu_executed=False,real_host_executed=False)
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    return int(bool(built.returncode) or any(x['exit_code'] for x in records))
if __name__=='__main__':raise SystemExit(main())
