"""Ablate the two four-neighbour detail terms. Keep the centre, light and ridge fixed."""
from pathlib import Path
import runpy
s=runpy.run_path(str(Path(__file__).with_name('main.py')))
g,add=s['g'],s['add']
floor,limited,ratio,joint,apply,light=[g[k] for k in ('floor','limited','ratio','joint','apply','light')]
def spatial(tag,setup):
    test=limited.replace('    vec3 detail=',setup+'\n    vec3 detail=')
    assert test!=limited
    add(tag,floor+test+ratio+joint+apply+light)
spatial('nodetail','    na=vec3(0.);mx=vec3(0.);')
spatial('editonly','    mx=vec3(0.);')
spatial('inputonly','    na=vec3(0.);')
support="""
    float stable=(1.-smoothstep(3./255.,13./255.,v4_abs(mx)))*(1.-smoothstep(1./255.,6./255.,v4_abs(na)));
    na*=stable; mx*=stable;"""
spatial('support',support)
