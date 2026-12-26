"""Use local texture instead of pixel chroma for the activation of dark deltas."""
import runpy
from pathlib import Path
m=runpy.run_path(str(Path(__file__).with_name('make.py')))
regular,emit,once,e=[m[k] for k in ['regular','emit','once','e']]
bounded=e['pre']+e['edges']+e['common']
func="""
float local_range(uint pixel,vec3 centerRGB) {
    vec3 diff=abs(centerRGB-colour_at(pixel));
    return max(diff.r,max(diff.g,diff.b));
}
"""
# Use the same FP16 RGB precision at the centre and all four sites, including on flat fields.
local="""
    vec3 refRGB=colour_at(c);
    float leftRange=local_range(c-1u,refRGB), rightRange=local_range(c+1u,refRGB);
    float upRange=local_range(line_at(y-1)+x,refRGB), downRange=local_range(line_at(y+1)+x,refRGB);
    float restRange=(leftRange+rightRange+upRange+downRange)-max(max(leftRange,rightRange),max(upRange,downRange));
    float textureWeight=max(smoothstep(.02/255.,.30/255.,restRange),smoothstep(12./255.,20./255.,spread));
"""
def prefix(text):return once(text,'vec3 kb_extra(',func+'vec3 kb_extra(')+local
mixdark="""
    vec3 z=.0975*sa-.21575*sb+.27*da+.13*db;
    vec3 darkResponse=.19*sa+.3095*sb+.105*da+1.12*db+z-vec3(dot(z,vec3(1./3.)));
"""
light="""
    vec3 bright=.25*sa+.32*sb+db+.125*da;
    vec3 d=mix(mix(textureWeight*darkResponse,bright,k),.55*f,l_missing*mix(textureWeight,1.,k));
    return clamp(pc.strength_delta*d,-cap,cap);
"""
orig="""
    vec3 z=.45*sa-.95*sb+.625*da-.25*db;
    vec3 darkResponse=-.125*sa+.95*sb+1.75*db+z-vec3(dot(z,vec3(1./3.)));
"""
emit('grain',prefix(regular)+orig+light)
emit('tone',prefix(regular)+mixdark+light)
emit('limited',prefix(bounded)+mixdark+light)
