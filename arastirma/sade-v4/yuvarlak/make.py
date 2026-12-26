"""Generate only temporary shaders. Keep the two common inputs and the light term fixed."""
from pathlib import Path
import runpy
D=Path(__file__).resolve().parent
engine=runpy.run_path(str(D.parent/'ayrim/fourth.py'))
emit,soft,pulse,light=[engine[x]for x in ('emit','soft','pulse','light')]
floor=soft+pulse+'    d*=mix(.5,1.,daylight);\n'
for name,k in [('low25','.25'),('low37','.375'),('low62','.625')]:
    emit(name,floor.replace('mix(.5,1.,daylight)',f'mix({k},1.,daylight)')+light,14)
