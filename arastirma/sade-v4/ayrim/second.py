"""Separate the stale contribution into luminance and chromatic residuals, no V3 output."""
import runpy
from pathlib import Path
g=runpy.run_path(str(Path(__file__).with_name('make.py')))
emit,pulse,shield,light=[g[k] for k in ('emit','pulse','shield','light')]
change="""
    vec3 past=f;
    if(in_group()) past=own_at(7u*(line_at(int(gl_LocalInvocationID.y))+gl_LocalInvocationID.x)).rgb;
    float h=smoothstep(.75/255.,6./255.,v4_abs(f-past));
    float disagree=pc.slot==0u?smoothstep(.4/255.,2.5/255.,v4_abs(a-b)):smoothstep(1.75/255.,5./255.,v4_abs(a-b));
    vec3 e=past-b;
    float y=dot(e,vec3(1./3.));
    vec3 z=e-vec3(y);
    vec3 adj=(.5*min(y,0.)+.75*z)*(1.-smoothstep(0.,6./255.,y))-.125*max(y,0.);
    vec3 temp=pc.slot==0u?1.25*a-b:1.75*b-a+adj;
    d=mix(d,temp,h*disagree*(1.-age));
"""
second=change.replace('.5*min(y,0.)+.75*z','.75*min(y,0.)+.5*z').replace('1.75*b-a','1.55*b-a')
# Keep the shared light term identical. Separate the chromatic part from the timing response.
noadj=change.replace('1.75*b-a+adj','1.75*b-a')
emit('timing',shield+noadj+light,14)
emit('split',shield+change+light,14)
emit('gentle',shield+second+light,14)
emit('direct',pulse+change+light,14)
