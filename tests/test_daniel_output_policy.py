#!/usr/bin/env python3
"""Execute the real public output admission policy; no GPU/model assertions."""
import argparse,hashlib,json,os,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args()
root=Path(__file__).resolve().parents[1];out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
source=root/'tests/daniel_output_policy.cpp';binary=out/'policy'
command=['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',
         '-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-pie','-no-pie','-I'+str(root/'OptiScaler'),str(source),'-o',str(binary)]
compiled=subprocess.run(command,capture_output=True,text=True);(out/'compile.log').write_text(compiled.stdout+compiled.stderr)
env=os.environ.copy();env['ASAN_OPTIONS']='detect_leaks=0'
run=subprocess.run([str(binary)],capture_output=True,text=True,timeout=10,env=env) if compiled.returncode==0 else None
report=dict(passed=bool(run and run.returncode==0),compile_exit_code=compiled.returncode,
            exit_code=run.returncode if run else None,stdout=run.stdout if run else '',stderr=run.stderr if run else compiled.stderr,
            command=command,sources={str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in
             [source,root/'OptiScaler/dlssnr/amd/DanielOutputPolicy.h',root/'OptiScaler/dlssnr/backend/NrFrameReceipt.h']},
            gpu_executed=False,model_executed=False)
(out/'results.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
raise SystemExit(0 if report['passed'] else 1)
