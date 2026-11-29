"""Post-implementation control. Change publication order in a private source copy."""
import argparse
import json
from pathlib import Path
import shutil
import select
import subprocess
import sys
import tempfile

parser=argparse.ArgumentParser()
parser.add_argument('--out',required=True,type=Path)
out=parser.parse_args().out.resolve()
out.mkdir(parents=True,exist_ok=True)
repo=Path(__file__).resolve().parents[2]
commands=[]
with tempfile.TemporaryDirectory() as d:
    tmp=Path(d)
    headers=tmp/'OptiScaler/diagnostics'
    headers.mkdir(parents=True)
    for name in ('FaultEvidence.h','FaultEvidenceState.h','FaultEvidenceSites.def'):
        shutil.copyfile(repo/'OptiScaler/diagnostics'/name,headers/name)
    state=headers/'FaultEvidenceState.h'
    s=state.read_text()
    boundary='    s.bank[index][0].store(data[0],std::memory_order_release);'
    assert s.count(boundary)==1
    mutant='    s.publicationCheck.store((r.invocation<<1)|index,std::memory_order_release);\n    s.published.store((r.invocation<<1)|index,std::memory_order_release);\n'+boundary
    state.write_text(s.replace(boundary,mutant))
    for name,src in [('state','tests/fault_evidence_hf6.cpp'),('child','tests/fault_evidence/child.cpp')]:
        cmd=['c++','-std=c++20','-pthread','-O2','-I'+str(tmp),str(repo/src),'-o',str(tmp/name)]
        commands.append(cmd)
        subprocess.run(cmd,check=True)
    cmd=[str(tmp/'state'),'scopes']
    subprocess.run(cmd,check=True)
    commands.append(cmd)
    path=tmp/'killed.lmvd'
    cmd=[str(tmp/'child'),str(path)]
    child=subprocess.Popen(cmd,stdout=subprocess.PIPE,text=True)
    commands.append(cmd)
    try:
        assert select.select([child.stdout],[],[],10)[0], 'child did not signal readiness'
        assert child.stdout.readline().strip()=='READY'
    finally:
        child.kill()
        child.wait(timeout=10)
    cmd=[sys.executable,'-B',str(repo/'tools/read-fault-evidence.py'),str(path),'--out',str(out/'decoded')]
    subprocess.run(cmd,check=True)
    commands.append(cmd)
    report=json.loads((out/'decoded/Rapor.json').read_text())
    # Run the positive retention assertion against the mutated binary and retain its real nonzero exit.
    cmd=[sys.executable,'-c','import json,sys; r=json.load(open(sys.argv[1])); assert len(r["open"])==1, "previous committed open span lost"',str(out/'decoded/Rapor.json')]
    failed=subprocess.run(cmd,capture_output=True,text=True)
    commands.append(cmd)
    assert failed.returncode!=0 and report['coverage']['unreadable']==[['live',0,'checksum']]
    shutil.copyfile(path,out/'terminated-child.lmvd')
    (out/'results.json').write_text(json.dumps(dict(passed=False,mutation_detected=True,preimplementation=False,
        positive_control='compiled scopes and explicit result test exit 0',injected='publish inactive bank before writing its payload',
        failing_assertion_exit=failed.returncode,output=failed.stderr,commands=commands),indent=2))
    print(f'EXPECTED FAIL {failed.stderr.strip()}')
