#!/usr/bin/env python3
"""Run the production Daniel session with injected DLL/GPU boundaries, including concurrent lifetime calls."""
import argparse, hashlib, json, os, subprocess
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",type=Path,default=Path(__file__).resolve().parents[1])
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args(); repo=a.repo.resolve(); out=a.out.resolve(); out.mkdir(parents=True,exist_ok=True)
    boundary=(repo/"tests/daniel_ngx_bridge.cpp.in").read_text().split("void CheckNoDependentCalls")[0]
    test=(repo/"tests/daniel_provider_session.cpp.in").read_text()
    source=out/"session.cpp"; source.write_text(boundary+test)
    binary=out/"session"
    cmd=["c++","-std=c++20","-O1","-g","-Wall","-Wextra","-Werror","-fsanitize=address,undefined",
         "-fno-sanitize-recover=all","-fno-omit-frame-pointer","-fno-pie","-no-pie","-pthread",
         "-I"+str(repo/"OptiScaler"),"-I"+str(repo/"external/nvngx_dlss_sdk"),str(source),"-o",str(binary)]
    c=subprocess.run(cmd,text=True,capture_output=True); (out/"compile.log").write_text(c.stdout+c.stderr)
    cases=["init-once","different-device","capacity-absent","feature-scope","native-lifecycle",
           "release-failure","create-error-cleanup","create-error-retained","shutdown-busy","shutdown-terminal",
           "duplicate-handle","concurrent-callback-release","fg-capability-isolation","export-routing",
           "capability-vulkan","capability-failure","capability-recovery",
           "shared-nr-shutdown","shared-nr-foreign","shared-nr-busy"]
    records=[]
    if c.returncode: print(c.stderr)
    else:
        for case in cases:
            r=subprocess.run([str(binary),case],text=True,capture_output=True,
                env={**os.environ,"ASAN_OPTIONS":"detect_leaks=0"},timeout=20)
            records.append(dict(case=case,exit_code=r.returncode,stdout=r.stdout,stderr=r.stderr))
            (out/(case+".log")).write_text(r.stdout+r.stderr)
            print(case,"exit="+str(r.returncode),r.stdout.strip(),r.stderr.strip(),flush=True)
    production={}
    for name in ["DanielProviderSession.h","DanielNgxBridge.h","DanielNgxRouting.h","DanielFgCapabilityPolicy.h"]:
        path=repo/"OptiScaler/framegen/nvngx"/name
        production[name]=hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
    (out/"results.json").write_text(json.dumps(dict(compile_exit_code=c.returncode,command=cmd,cases=records,
        production_sha256=production,windows_executed=False,gpu_executed=False,real_host_executed=False,
        boundaries="Actual session/bridge/routing; injected host functions and opaque graphics objects. Concurrency executed on CPU."),indent=2)+"\n")
    return int(c.returncode!=0 or any(r["exit_code"] for r in records))
if __name__=="__main__": raise SystemExit(main())

