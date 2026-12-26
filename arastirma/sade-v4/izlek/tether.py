"""Centre-only residuals. No extra sampling. Use motion solely to weight the two V4 estimates."""
from pathlib import Path
import runpy
g=runpy.run_path(str(Path(__file__).with_name('shader.py')))
body,emit,cut,edit,line=[g[k] for k in ('body','emit','replace_block','edit','line')]
center=cut(body,'    float k=','    float age=','')
center=cut(center,'    ridge=mix','    vec3 d=','')
center=edit(center,'d*=ridge*pc.strength_delta;','if(!in_group())d*=mix(1.,pair_detail(ivec2(gl_GlobalInvocationID.xy),x),daylight);\n    d*=pc.strength_delta;')
residual="""
    vec3 miss=a*(1.+.4*a/max(x,vec3(6./255.)))-b;
    d+=(1.-daylight)*.5*clamp(miss,vec3(-1.5/255.),vec3(1.5/255.));
"""
direct=cut(center,'    vec3 safeX=','    vec3 z=',residual)
emit('tether',direct)
emit('elastic',edit(direct,'.5*clamp(miss,vec3(-1.5/255.),vec3(1.5/255.))',
                    '.75*miss/(1.+127.5*abs(miss))'))
# If the movement at the centre vanishes, rely on the phase-invariant
# residual. Never use the other slot's display as history.
motion="""
    float drive=0.;
    if(in_group()){
        vec2 speed=abs(g_moves*pc.mscale);
        drive=valid_move(speed)?smoothstep(.05,.5,max(speed.x,speed.y)):0.;
    }
    d=mix(d,targetD,conf*(1.-daylight)*(1.-age)*drive);
"""
orbit=edit(center,line,residual+motion)
emit('orbit',orbit)
emit('sail',cut(orbit,'    vec3 z=','    vec3 shortF=',''))
