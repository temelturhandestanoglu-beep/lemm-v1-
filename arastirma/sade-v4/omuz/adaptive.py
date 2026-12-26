"""Cross-check support against the current contrast before applying the earlier increment."""
from pathlib import Path
import runpy
s=runpy.run_path(str(Path(__file__).with_name('final.py')))
g=s['s']
temporal,limited,move=[g[k]for k in ('temporal','limited','move')]
def response(lo,hi):
    test=f"""
    float e=v4_abs(mx);
    float valid=1.-smoothstep({lo}./255.,{hi}./255.,e);
    na*=valid*smoothstep(0.,.5/255.,e)*(1.-smoothstep(2./255.,8./255.,v4_abs(na)-e));
    mx*=valid;
"""
    return limited.replace('    vec3 detail=',test+'    vec3 detail=')
near=response(8,32)
far=response(20,45)
medium=move.replace('2.5/255.,4.','1.5/255.,3.')
assert move!=medium and near!=far
temporal('relative',move,far)
temporal('closer',move,near)
temporal('gentle',medium,far)
temporal('gentlenear',medium,near)
