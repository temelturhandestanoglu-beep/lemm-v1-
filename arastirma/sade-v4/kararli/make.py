"""Only the positive strength display term changes in temporary generated files."""
from pathlib import Path
import runpy
D=Path(__file__).resolve().parent
e=runpy.run_path(str(D.parent/'denge/center.py'))
regular,emit,once=[e[k] for k in ('regular','emit','once')]
# Keep the exact same operations downstream so the first comparison isolates g.
body="""
    vec3 z=g*(.45*sa-.95*sb)+h*(.625*da-.25*db);
    vec3 dark=g*(-.125*sa+.95*sb)+1.75*h*db+z-vec3(dot(z,vec3(1./3.)));
    vec3 bright=.25*sa+.32*sb+db+.125*da;
    vec3 d=mix(mix(dark,bright,k),.55*f,l_missing*mix(g,1.,k));
    return clamp(pc.strength_delta*d,-cap,cap);
"""
original="smoothstep(3.001/255.,5./255.,spread)"
ramp="clamp((spread*255.-3.10)/16.,0.,1.)"
def gate(g,h=original):
    return '\n    float g='+g+';\n    float h='+h+';\n'
emit('ramp',regular+gate(ramp)+body)
emit('wide',regular+gate('smoothstep(3.10/255.,18./255.,spread)')+body)
# Negative control: no adaptation of DC in dark regions.
emit('constant',regular+gate('1.')+body)
