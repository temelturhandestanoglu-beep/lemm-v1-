"""Test sensitivity to 8-bit grain and to the relative contributions of passes A and B."""
import runpy
from pathlib import Path
g=runpy.run_path(str(Path(__file__).with_name('light.py')))
regular,emit,once,texture=[g[k] for k in ('regular','emit','once','texture')]
local="""
    vec3 c0=colour_at(c), c1=colour_at(c-1u), c2=colour_at(c+1u);
    vec3 c3=colour_at(line_at(y-1)+x), c4=colour_at(line_at(y+1)+x);
    vec3 lo=min(c0,min(min(c1,c2),min(c3,c4)));
    vec3 hi=max(c0,max(max(c1,c2),max(c3,c4)));
    float radius=max(hi.x,max(hi.y,hi.z))-min(lo.x,min(lo.y,lo.z));
    float g=smoothstep(6.001/255.,24./255.,radius);
    float h=smoothstep(6.001/255.,11./255.,radius);
    vec3 z=g*(.45*sa-.95*sb)+h*.625*da;
    vec3 dark=g*(-.125*sa+.95*sb)+1.75*h*db+z-vec3(dot(z,vec3(1./3.)));
"""
def make(hot):
    return """
    vec3 bright="""+hot+""";
    float k2=k*k;
    vec3 d=mix(mix(dark,bright,k),.55*f,l_missing*k2*k2);
    return clamp(pc.strength_delta*d,-cap,cap);
"""
moreA='.625*sa-.125*sb+.875*da+.25*db'
emit('lead',texture+make(moreA))
emit('span',regular+local+make('.25*sa+.32*sb+.125*da+db'))
emit('pivot',regular+local+make(moreA))
