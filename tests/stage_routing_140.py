#!/usr/bin/env python3
"""Execute actual seam/bridge/caller slices with scalar D3D12 command doubles."""
from pathlib import Path
import argparse, os, subprocess, tempfile
ROOT=Path(__file__).resolve().parents[1]
BASE='41c6df9d3ca4740089c13d62a66e52c14a488e20'
def function(s, start):
 p=s.index(start); b=s.index('{',p); depth=1
 for i in range(b+1,len(s)):
  depth+=(s[i]=='{')-(s[i]=='}')
  if not depth:return s[p:i+1]
 raise ValueError(start)
def between(s,start,end):
 p=s.index(start);return s[p:s.index(end,p)]
p=argparse.ArgumentParser();p.add_argument('--baseline',action='store_true');p.add_argument('--mutation',choices=['ignored-source','config-state','duplicate-model','unsafe-copy','wrong-placement','duplicate-gap','ignored-reset']);args=p.parse_args()
def read(path):
 return subprocess.check_output(['git','show',BASE+':'+path],cwd=ROOT,text=True) if args.baseline else (ROOT/path).read_text()
s=read('OptiScaler/shaders/dlssnr/DlssNr_Dx12.cpp')
with tempfile.TemporaryDirectory() as directory:
 d=Path(directory)
 code='\n'.join(function(s,x) for x in ['void EvaluateAtSeam(', 'void EvaluateBeforeUpscale(', 'void EvaluateAfterUpscale(', 'ID3D12Resource* EvaluateAfterDenoise(', 'bool EvaluateStage('])
 (d/'seam.inc').write_text(code)
 bridge=read('OptiScaler/dlssnr/amd/AmdBridge.cpp')
 pool=read('OptiScaler/dlssnr/amd/PreSrGameSubmission.h')
 feature=read('OptiScaler/upscalers/IFeature_Dx12.cpp')
 ngx=read('OptiScaler/inputs/NVNGX_DLSS_Dx12.cpp')
 if not args.baseline:
  (d/'stage.inc').write_text(function(bridge,'bool Stage('))
  (d/'reset.inc').write_text(between(bridge,'    event.sourceResetKnown = params->Get(NVSDK_NGX_Parameter_Reset, &reset)','    params->Get(NVSDK_NGX_Parameter_MV_Scale_X'))
  (d/'gap-consume.inc').write_text(bridge.split('                    person->Submitted(actualQueue,1,&list);',1)[1].split('                    preSrHistory.Commit',1)[0])
  (d/'foveation-jitter.inc').write_text(function(bridge,'        if (jitterHistory && haveFoveationJitter'))
  legacy_run=function(bridge,'static bool Run(')
  (d/'suppress.inc').write_text(legacy_run.split('    std::lock_guard frameGuard(frameMutex);\n',1)[1].split('    DlssNr::Backend::LmxxfProbe::CurrentEvidence()',1)[0])
  (d/'native.inc').write_text(between(ngx,'            // Pre-SR placement runs on the render-resolution colour','            NVSDK_NGX_Result result ='))
  for name in ['Dx11','Vk']:
   path='OptiScaler/upscalers/IFeature_'+('Dx11wDx12' if name=='Dx11' else 'VkwDx12')+'.cpp'
   text=read(path)
   start=text.index('        if (dx12Feature != nullptr && dx12Feature->GetUpscalerType() != Upscaler::FSR_RR)')
   end=text.index('        DlssNr::AmdBridge::Restore(InParameters);',start)+len('        DlssNr::AmdBridge::Restore(InParameters);')
   (d/(name+'.inc')).write_text(text[start:end])
  (d/'default.inc').write_text(function(feature,'bool IFeature_Dx12::Evaluate(').replace('bool IFeature_Dx12::Evaluate','bool Evaluate'))
  (d/'request.inc').write_text(between(ngx,'        const auto ngxFeature = ctxData.featureID;','        // Resource tracking'))
  (d/'bind.inc').write_text(between(bridge,'    AmdPreSr::Frame f {};','    auto haveFlags =')+between(bridge,'    if (stage)\n        f.colourState','    if (cfg.MVResourceBarrier'))
  (d/'duplicate.inc').write_text(function(pool,'    template<class F> void Each(')+'\n'+function(pool,'    bool HasStageRecording(')+'\n'+function(pool,'    void Recycled('))
  (d/'select.inc').write_text(between(bridge,'    if(stage) {\n        if(replacement && applyModel','    return true;\n}'))
  (d/'ordinary.inc').write_text(between(feature,'    const bool ordinaryNr =','    struct RestoreNr'))
  (d/'setup.inc').write_text(between(feature,'                                 if(!nextOutput || !enlargementReady)return nullptr;','                             },'))
  (d/'dispatch.inc').write_text(between(feature,'                                 if (nrStageReady &&','                             } });'))
 else:
  (d/'ordinary.inc').write_text(between(ngx,'    // FSR-RR runs the before-SR pass itself, between its denoise and its upscale (FSRDFeatureDx12::EvaluateInternal).','    // OptiScaler internal handling'))
  (d/'stage.inc').write_text('')
  (d/'bind.inc').write_text('')
  (d/'duplicate.inc').write_text('')
  (d/'select.inc').write_text('')
  (d/'setup.inc').write_text('')
  (d/'dispatch.inc').write_text('')
 (d/'d3d12.h').write_text((ROOT/'tests/stage_routing_d3d12_140.h').read_text())
 if args.mutation:
  file,old,new={
   'ignored-reset':('reset.inc','f.reset = reset != 0 || stageGapReset;','f.reset = reset != 0;'),
   'duplicate-gap':('suppress.inc','    ++runSerial;',''),
   'ignored-source':('bind.inc','stage ? stage->source :','false ? stage->source :'),
   'config-state':('bind.inc','f.colourState = stage->sourceState;','f.colourState = D3D12_RESOURCE_STATE_COPY_SOURCE;'),
   'duplicate-model':('suppress.inc','if(pool->HasStageRecording(cmd,*stage)) {++stageHistoryGap;event.reason=NrDiag::Reason::DuplicateStage;return true;}','if(false)return true;'),
   'unsafe-copy':('stage.inc','!StageDeviceMatches(cmd,frame)','false'),
   'wrong-placement':('ordinary.inc','&& !nrStageReady','&& true'),
  }[args.mutation]
  target=d/file;text=target.read_text();assert old in text;target.write_text(text.replace(old,new)+('    ++runSerial;\n' if args.mutation=='duplicate-gap' else ''))
 source=(ROOT/'tests/stage_routing_140.cpp').read_text()
 (d/'driver.cpp').write_text(source)
 cmd=[os.environ.get('CXX','g++'),'-std=c++20','-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie',*(['-DBASELINE'] if args.baseline else []),'-I',str(d),'-I',str(ROOT),str(d/'driver.cpp'),'-o',str(d/'test')]
 subprocess.run(cmd,check=True)
 subprocess.run([str(d/'test')],check=True)
