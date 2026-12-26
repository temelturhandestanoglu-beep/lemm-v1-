"""Separate timing of the two raw shares and protect the relative hues of dark textures."""
from pathlib import Path
import runpy
g=runpy.run_path(str(Path(__file__).with_name('second.py')))
emit,axis,motion,low=[g[k] for k in ('emit','center','motion','low')]
phase=motion.replace('1.48*f','(pc.slot==0u?1.125:1.875)*f')
assert phase!=motion
light="""
    vec3 t=clamp(f,vec3(-18./255.),vec3(18./255.));
    float sh=1.-smoothstep(30./255.,60./255.,dot(x,vec3(1./3.)));
    vec3 wanted=mix(.60*f+vec3(dot(f,vec3(.1))),.85*f,k)+9.*sh*t*t;
    d=mix(d,wanted,gap);
"""
def chroma(expr):
    return """
    vec3 pigment=FIX;
    d+=(1.-k)*(pigment-vec3(dot(pigment,vec3(1./3.))));
""".replace("FIX",expr)
emit('phase',low+phase+light,14)
emit('relay',low+chroma('.30*(n-a)')+phase+light,14)
protected='.025*a-.03125*b+.40*(n-a)-.15*(x-m)'
rich='.1125*a-.05*b+.50*(n-a)-.1875*(x-m)+.04*x'
# m is independently reconstructed from the four input colours. Expose the existing value.
env=emit.__globals__
env['prefix']=env['prefix'].replace('vec3 n=a;', 'vec3 n=a,m=x;').replace('vec3 m=.25*','m=.25*')
emit('prism',low+chroma(protected)+phase+light,14)
emit('grain8',low+chroma(rich)+phase+light,14)
