"""Activation from the present centre pixel. No dependence on a moving neighbour in the gate."""
import runpy
from pathlib import Path
e=runpy.run_path(str(Path(__file__).with_name('edge.py')))
head,pre,limit,emit,guard,once=[e[k] for k in ('head','pre','limit','emit','guard','once')]
edges=e['bounded'].replace('vec3(1./255.)','vec3(2./255.)')
assert 'vec3(2./255.)' in edges
edges=edges.replace("k=vec3","boundLimit=vec3").replace("-k,k","-boundLimit,boundLimit")
common=limit+guard.split('    float light=')[0]+"""
    float k=smoothstep(.12,.24,y0);
    vec3 da=support*(n-a),db=support*crossB;
"""
t="""
    float light=mix(smoothstep(3.5/255.,8./255.,spread),1.,k);
    vec3 low=.10*sa+.48*sb+1.4*db+.25*da;
    vec3 high=-.125*sa+.72*sb+1.5*db;
    vec3 d=mix(mix(low,high,k),.55*f,l_missing);
    return light*clamp(pc.strength_delta*d,-cap,cap);
"""
regular=head+'    vec3 crossB=m-b;\n'+common
emit('calm',regular+t)
emit('bound',pre+edges+common+t)
emit('balance',regular+"""
    float g=smoothstep(5./255.,14./255.,spread);
    float h=smoothstep(3.001/255.,5./255.,spread);
    vec3 z=g*(.45*sa-.95*sb)+h*(.625*da-.25*db);
    vec3 dark=g*(-.125*sa+.95*sb)+1.75*h*db+z-vec3(dot(z,vec3(1./3.)));
    vec3 bright=.25*sa+.32*sb+db+.125*da;
    vec3 d=mix(mix(dark,bright,k),.55*f,l_missing*mix(g,1.,k));
    return clamp(pc.strength_delta*d,-cap,cap);
""")
