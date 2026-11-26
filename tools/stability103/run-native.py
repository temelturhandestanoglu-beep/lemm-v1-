"""Each D3D12 injection runs in a fresh child with an external hard deadline."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

p=argparse.ArgumentParser(description=__doc__)
p.add_argument("--exe",type=Path,required=True)
p.add_argument("--backend",choices=("warp","physical"),required=True)
p.add_argument("--out",type=Path,required=True)
a=p.parse_args()
a.out.mkdir(parents=True,exist_ok=False)
cases=[]
exe=a.exe.resolve()
for scenario in ("50","100","250","1000","resize"):
    row=dict(scenario=scenario,backend=a.backend,status="NOT_RUN",reason="native Windows required")
    if os.name=="nt":
        start=time.monotonic()
        try:
            proc=subprocess.run([exe,a.backend,scenario],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=15)
            data=proc.stdout
            row.update(status="PASS" if proc.returncode==0 else "FAIL",exit_code=proc.returncode,reason=None)
        except subprocess.TimeoutExpired as e:
            data=e.stdout or b""
            row.update(status="FAIL",reason="external hard watchdog",exit_code=None)
        (a.out/(scenario+".log")).write_bytes(data)
        row["wall_ms"]=round(1000*(time.monotonic()-start),3)
    cases.append(row)
report=dict(exe_sha256=hashlib.sha256(exe.read_bytes()).hexdigest(),cases=cases,game_acceptance=False)
(a.out/"native-results.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report))
raise SystemExit(0 if all(x["status"]=="PASS" for x in cases) else 2)
