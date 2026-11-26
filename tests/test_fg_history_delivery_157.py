"""Skipped-frame regression through actual feeder, plus exact present receipt latch."""
import argparse,hashlib,json,subprocess
from pathlib import Path
from test_custom_fg_runtime import block
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True)
out=p.parse_args().out;out.mkdir(parents=True,exist_ok=False)
source=(ROOT/'OptiScaler/with_dx12/dx9_with_dx12.cpp').read_text()
body=block(source,'void FeedFrameGeneration(')
unit=(ROOT/'tests/fg_history_delivery_fixture.cpp.in').read_text().replace('// @FEED@',body)
guide_source=(ROOT/'OptiScaler/dlssnr/amd/PresentExperimental.h').read_text()
unit=unit.replace('// @GUIDE_RESET@',block(guide_source,'    bool ResetForNativeFg() const'))
(out/'delivery.cpp').write_text(unit)
cmd=['c++','-std=c++20','-g','-O1','-fsanitize=undefined','-fno-sanitize-recover=all','-I'+str(ROOT/'OptiScaler'),str(out/'delivery.cpp'),'-o',str(out/'delivery')]
build=subprocess.run(cmd,capture_output=True,text=True);(out/'compile.log').write_text(build.stdout+build.stderr)
run=subprocess.run([str(out/'delivery')],capture_output=True,text=True) if not build.returncode else build
(out/'run.log').write_text(run.stdout+run.stderr);print(run.stdout+run.stderr)
(out/'results.json').write_text(json.dumps(dict(passed=not build.returncode and not run.returncode,gpu_executed=False,
    body_sha256=hashlib.sha256(body.encode()).hexdigest(),latch_sha256=hashlib.sha256((ROOT/'OptiScaler/framegen/FinalImageHistory.h').read_bytes()).hexdigest(),command=cmd),indent=2)+'\n')
raise SystemExit(0 if not build.returncode and not run.returncode else 1)
