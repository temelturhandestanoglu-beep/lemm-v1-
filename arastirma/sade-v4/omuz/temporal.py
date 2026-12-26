"""Do not confuse the old response to an illumination pulse with a present mismatch."""
from pathlib import Path
import runpy
g=runpy.run_path(str(Path(__file__).with_name('spatial.py')))
add,floor,limited,ratio,joint,apply,light=[g[k]for k in ('add','floor','limited','ratio','joint','apply','light')]
win='    conf*=smoothstep(.75/255.,3./255.,v4_abs(b-bb));\n'
bwin=win.replace('conf*=', 'if(pc.slot!=0u)conf*=')
strict=bwin.replace('.75/255.,3.', '1.5/255.,3.5')
adapt=bwin.replace('.75/255.,3./255.', '.08*change,.35*change+.05/255.')
def temporal(tag,extra,detail=limited):
    add(tag,floor+detail+ratio+joint+extra+apply+light)
for name,eq in [('bothwin',win),('bonly',bwin),('bstrong',strict),('bscale',adapt)]:
    temporal(name,eq)
