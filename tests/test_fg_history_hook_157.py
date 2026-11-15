"""Compose production hook receipt selection with actual dispatch-ring selection."""
import argparse,hashlib,json,subprocess
from pathlib import Path
from test_custom_fg_runtime import block
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True)
out=p.parse_args().out;out.mkdir(parents=True,exist_ok=False)
hook=(ROOT/'OptiScaler/hooks/FG_Hooks.cpp').read_text()
selector=block((ROOT/'OptiScaler/framegen/IFGFeature.cpp').read_text(),'int IFGFeature::GetDispatchIndex(')
a=hook.index('    const bool finalImage = willPresent &&');a=hook.index('\n',a)+1
b=hook.index('    if (finalImage)',a)
capture=hook[a:b]
a=hook.index('    // A submitted/reset-tagged frame')
a=hook.index('    if (willPresent',a);b=hook.index('\n\n',a)
ack=hook[a:b]
unit=(ROOT/'tests/fg_history_hook_fixture.cpp.in').read_text().replace('// @SELECT@',selector).replace('// @CAPTURE@',capture).replace('// @ACK@',ack)
(out/'hook.cpp').write_text(unit)
cmd=['c++','-std=c++20','-O1','-g','-fsanitize=undefined','-fno-sanitize-recover=all','-I'+str(ROOT/'OptiScaler'),str(out/'hook.cpp'),'-o',str(out/'hook')]
build=subprocess.run(cmd,capture_output=True,text=True);(out/'compile.log').write_text(build.stdout+build.stderr)
run=subprocess.run([str(out/'hook')],capture_output=True,text=True) if not build.returncode else build
(out/'run.log').write_text(run.stdout+run.stderr);print(run.stdout+run.stderr)
(out/'results.json').write_text(json.dumps(dict(passed=not build.returncode and not run.returncode,gpu_executed=False,
    fragments_sha256={k:hashlib.sha256(v.encode()).hexdigest() for k,v in [('capture',capture),('ack',ack),('selector',selector)]},command=cmd),indent=2)+'\n')
raise SystemExit(0 if not build.returncode and not run.returncode else 1)
