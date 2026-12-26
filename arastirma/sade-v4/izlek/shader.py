"""Probe the cross-phase correction with fixed spatial response and output guard."""
from pathlib import Path
import runpy
D=Path(__file__).resolve().parent
g=runpy.run_path(str(D.parent/'eksen/ridge.py'))
ctx=g['ctx']
target=ctx['target']
validate=ctx['validate']
inject=ctx['inject']
src=(target/'shield_clean.comp').read_text()
start=src.index('vec3 v4_picture(')
stop=src.index('// END_PICTURE',start)
body=src[start:stop]
def edit(b,old,new):
    assert b.count(old)==1,old
    return b.replace(old,new)
def emit(name,b):
    code=src[:start]+b+src[stop:]
    for t in ('imageLoad(','texelFetch(','imageStore(','barrier(','st_meta(','post('):
        assert code.count(t)==src.count(t)
    validate(code)
    (target/f'{name}_clean.comp').write_text(code)
    (target/f'{name}_fault.comp').write_text(inject(code))
def replace_block(b,begin,end,val):
    i=b.index(begin)
    return b[:i]+val+b[b.index(end,i):]
# A counterfactual. Keep the two measured edits and the analytic third stage.
line='    d=mix(d,targetD,conf*(1.-daylight)*(1.-age));'
emit('anchor',replace_block(body,'    vec3 safeX=','    vec3 z=', ''))
# The discrepancy has to be supported in the direction of the actual
# history change. Limit each channel to the supported correction.
b=edit(body,'float change=0.;','float change=0.; vec3 diff=vec3(0.);')
b=edit(b,'change=v4_abs(now_at(ix).rgb-own_at(ix).rgb);','diff=now_at(ix).rgb-own_at(ix).rgb; change=v4_abs(diff);')
proposal="""
    vec3 delta=targetD-d;
    vec3 allowed=clamp(delta,min(diff,vec3(0.)),max(diff,vec3(0.)));
    d+=conf*(1.-daylight)*(1.-age)*allowed;
"""
emit('vector',edit(b,line,proposal))
# Isolate a luminance-only proposal. Do not scale down the measured RGB.
emit('common',edit(body,line,"""
    vec3 update=conf*(1.-daylight)*(1.-age)*(targetD-d);
    d+=vec3(dot(update,vec3(1./3.)));
"""))
