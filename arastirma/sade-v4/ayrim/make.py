"""Independent display on shared two-pass inputs, only in a temporary tree."""
from pathlib import Path
import runpy,sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'bagimsiz'))
engine=runpy.run_path(str(D.parent/'bagimsiz/fourth.py'))
emit=engine['emit']
pulse="""
    vec3 d=.625*b-.075*a-clamp(.625*(b-a),vec3(-1.5/255.),vec3(1.5/255.));
"""
light="""
    vec3 shortF=clamp(f,vec3(-18./255.),vec3(18./255.));
    float sh=1.-smoothstep(30./255.,60./255.,dot(x,vec3(1./3.)));
    vec3 wanted=clamp(.55*f,vec3(-14./255.),vec3(14./255.))+.30*f+9.5*sh*shortF*shortF;
    d=mix(d,wanted,gap);
"""
# Vary only the illumination response at low levels. Do not use age for a brightness ramp.
dark="""
    float lift=smoothstep(10./255.,48./255.,dot(x,vec3(.25,.5,.25)));
"""
tint="""
    vec3 tint=base-vec3(base.g);
    tint-=vec3(dot(tint,vec3(1./3.)));
    vec3 pigment=.025*a-.03125*b+.40*(n-a)-.15*(x-m);
    pigment-=vec3(dot(pigment,vec3(1./3.)));
    float limitC=min(.5*v4_abs(tint),2./255.);
    pigment*=min(1.,limitC/max(v4_abs(pigment),1.e-7));
"""
shield=engine['low']+tint+"""
    d+=(1.-k)*pigment;
"""
# Same support and light term as Pulse4, old exposure data never enters the last three.
emit('dim',pulse+dark+'    d*=lift;\n'+light,14)
emit('chroma',shield+light,14)
emit('muted',shield+dark+'    d*=lift;\n'+light,14)
