"""Estimate a missing response from the fresh edit instead of amplifying an old pixel."""
from pathlib import Path
import runpy
g=runpy.run_path(str(Path(__file__).with_name('second.py')))
emit,floor,light=[g[k]for k in ('emit','floor','light')]
limited="""
    vec3 na=n-a, mx=m-x;
    vec3 detail=.35*na+.15*mx-vec3(dot(.125*na+.15*mx,vec3(1./3.)));
    detail*=min(1.,(1.5/255.)/max(1.e-7,v4_abs(detail)));
    vec3 dc=.20*a+vec3(dot(.125*a+.25*b,vec3(1./3.)))+detail;
    float spread=max(x.r,max(x.g,x.b))-min(x.r,min(x.g,x.b));
    float w=(1.-daylight)*smoothstep(3.25/255.,9./255.,spread);
    d=mix(d,dc,w);
"""
ratio="""
    vec3 safeX=max(x,vec3(6./255.));
    vec3 bb=a*(1.+a/safeX);
    vec3 aa=b*(1.-a/max(x+a,vec3(3./255.)));
    vec3 b2=aa*(1.+aa/safeX);
    vec3 u=pc.slot==0u?a:aa, v=pc.slot==0u?bb:b2;
    vec3 targetD=(u-a)+(v-b)+.5*(.625*v-.075*u-clamp(.625*(v-u),vec3(-1.5/255.),vec3(1.5/255.)));
    vec3 conf=smoothstep(vec3(.25/255.),vec3(1.5/255.),abs(b-bb));
"""
guard="""
    vec3 past=f;
    if(in_group()) past=own_at(7u*(line_at(int(gl_LocalInvocationID.y))+gl_LocalInvocationID.x)).rgb;
    float change=v4_abs(f-past);
    conf*=smoothstep(.5/255.,2./255.,change);
"""
apply='    d=mix(d,targetD,conf*(1.-daylight)*(1.-age));\n'
emit('limited',floor+limited+light,14)
high=ratio.replace('vec3(.25/255.),vec3(1.5/255.)','vec3(1.5/255.),vec3(3./255.)')
assert high!=ratio
emit('ratio',floor+high+guard+apply+light,14)
emit('tracking',floor+ratio+guard+apply+light,14)
emit('layer',floor+limited+ratio+guard+apply+light,14)
