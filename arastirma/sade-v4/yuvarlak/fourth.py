"""Model the zero-support response in the same units as the stable colour estimate."""
from pathlib import Path
import runpy
g=runpy.run_path(str(Path(__file__).with_name('third.py')))
emit,light,limited,floor,ratio,guard,apply=[g[k]for k in ('emit','light','limited','floor','ratio','guard','apply')]
# If both responses equal the fresh one, the full gain has slope .55.
# Upper correction on the low end has slope .275, or .20 RGB and .375 neutral for the colour term.
tag='    d=mix(d,wanted,gap);'
level="""
    vec3 neutralF=vec3(dot(f,vec3(1./3.)));
    vec3 shift=mix(.275*f,.20*f+.375*neutralF,w)-.55*f;
    wanted+=(1.-daylight)*shift;
"""
comp=light.replace(tag,level+tag)
assert comp!=light
# Softly reject a coloured neighbour when the centre does not have matching support.
near=limited.replace('    vec3 dc=', '''    detail*=(1.-smoothstep(5./255.,25./255.,v4_abs(mx)))*(1.-age);
    vec3 dc=''')
assert near!=limited
stop=guard+"""
    conf*=smoothstep(.75/255.,3./255.,v4_abs(b-bb));
"""
emit('comp',floor+limited+comp,14)
emit('bridge',floor+limited+ratio+guard+apply+comp,14)
emit('nearby',floor+near+comp,14)
emit('window',floor+near+ratio+stop+apply+comp,14)
