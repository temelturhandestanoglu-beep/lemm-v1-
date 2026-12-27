"""Portable regression probes for 2.1.21; use real control code with synthetic resources and time."""
from pathlib import Path
import subprocess, tempfile
root = Path(__file__).resolve().parents[2]
opti = root / 'OptiScaler'
header = (opti / 'Config.h').read_text()
cfg = (opti / 'Config.cpp').read_text()
for key in ('LemmyLookProfile','LemmyLookStrength','LemmySkinGuard','LemmyDualHalo','LemmyAutoPostDetail'):
    assert key in header and key+'.set_from_config(' in cfg and ('ini.SetValue("DlssNr", "'+key+'"') in cfg, key
xe = (opti/'framegen/xefg/XeFG_Dx12.cpp').read_text()
op = (opti/'framegen/openfg/OpenFG_Pacer.cpp').read_text()
fg = (opti/'hooks/FG_Hooks.cpp').read_text()
device = (opti/'hooks/D3D12_Hooks.cpp').read_text()
assert 'Fg221::Transition' in xe and '_uiComposition = false;' in xe
assert 'Fg221::Allocate' in op and 'Fg221::Window' in fg and 'Fg221::Window' in op
assert 'Fg221::DirectIntel' in device and 'ReShadeRegisterAddon' in device
with tempfile.TemporaryDirectory() as d:
    out=Path(d)/'fg221'
    subprocess.run(['g++','-std=c++20','-Werror','-Wall','-Wextra','-O1','-no-pie',
        '-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',str(opti),
        str(root/'tests/fg221.cpp'),'-o',str(out)],check=True)
    subprocess.run([str(out)],check=True)
