#!/usr/bin/env python3
"""Run actual SL adapter + menu card. Fake DXGI/SDK/UI and deterministic clock only."""
import argparse, hashlib, json, pathlib, subprocess, sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
def block(text, start):
    pos=text.index(start); b=text.index('{',pos); depth=1; end=b+1
    while depth:
        depth+=(text[end]=='{')-(text[end]=='}');end+=1
    return text[pos:end]
p=argparse.ArgumentParser();p.add_argument('--out',type=pathlib.Path,required=True);p.add_argument('--source-ref');a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
def read(path):
    if a.source_ref: return subprocess.check_output(['git','show',f'{a.source_ref}:{path}'],cwd=ROOT,text=True)
    return (ROOT/path).read_text()
cpp=read('OptiScaler/inputs/FG/Streamline_Inputs.cpp')
menu=read('OptiScaler/menu/menu_common.cpp')
card=block(menu,'if (ScopedCard::Shows("fg_sl_inputs")').replace('state.slFGInputs','input')
body=cpp[cpp.index('struct Sl_Inputs::ModernState'):].replace('std::chrono::steady_clock','TestClock')
fixture=(ROOT/'tests/streamline_status_s6.inc').read_text()
code='#include "tests/xefg_streamline_input_140_runtime.h"\n'+fixture.split('// PRODUCTION')[0]+body+'\nvoid RenderPanel(Sl_Inputs& input){auto& state=State::Instance();(void)input;'+card+'}\n'+fixture.split('// PRODUCTION')[1]
source=a.out/'probe.cpp';source.write_text(code)
cmd=['g++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-sanitize-recover=all','-no-pie','-pthread','-I',str(ROOT/'tests/sl_native103_shims'),'-I',str(ROOT/'OptiScaler'),'-I',str(ROOT),str(source),'-o',str(a.out/'probe')]
r=subprocess.run(cmd,text=True,capture_output=True)
result={'source_ref':a.source_ref or subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'dirty_worktree':subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True),'compile_command':cmd,'compile_exit':r.returncode,'compile_output':r.stdout+r.stderr,'scope':'Actual modern adapter + actual menu card; SDK/DXGI/ImGui boundaries fake. Only steady clock is substituted. No Windows/GPU.'}
if r.returncode==0:
    r=subprocess.run([str(a.out/'probe')],text=True,capture_output=True,timeout=25)
    result.update(run_exit=r.returncode,run_output=r.stdout+r.stderr)
result['production_sha256']={n:hashlib.sha256(read(n).encode()).hexdigest() for n in ['OptiScaler/inputs/FG/Streamline_Inputs.cpp','OptiScaler/menu/menu_common.cpp']}
(a.out/'results.json').write_text(json.dumps(result,indent=2));print(result.get('run_output',result['compile_output']),end='');sys.exit(result.get('run_exit',result['compile_exit']))
