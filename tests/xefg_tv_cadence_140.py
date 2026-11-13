from pathlib import Path
import subprocess,tempfile
r=Path(__file__).resolve().parents[1]
assert (r/'OptiScaler/misc/TvCadence.h').exists(), 'missing production rational cadence resolver/deadline/checked evidence'
with tempfile.TemporaryDirectory() as t:
 subprocess.run(['g++','-std=c++20','-Wall','-Wextra','-Werror','-I',str(r),str(r/'tests/xefg_tv_cadence_140.cpp'),'-o',t+'/test'],check=True)
 subprocess.run([t+'/test'],check=True)
util=(r/'OptiScaler/Util.cpp').read_text()
assert 'GetActiveDisplayCadence(' in util, 'missing matched physical-output query: integer refresh cannot prove TV cadence'
