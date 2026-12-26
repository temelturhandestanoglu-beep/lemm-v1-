"""Keep one RGB direction at the colour boundary. Compare a centre rule, a luma term and temporal controls."""
import runpy
from pathlib import Path
engine=runpy.run_path(str(Path(__file__).with_name('make.py')))
emit=engine['emit']
env=emit.__globals__
env['finish']=env['finish'].replace('min(room,','min(max(room-vec3(.51/255.),vec3(0.)),')
center="""
    vec3 m=mix(.3125*b,.25*b,k)-.0625*a;
    vec3 d=mix(.25*a+.0625*b,.0625*a+.5*b,k)+vec3(dot(m,vec3(1./3.)));
"""
emit('neutral',center,14)
low="""
    vec3 high=.625*b-.075*a-clamp(.625*(b-a),vec3(-1.5/255.),vec3(1.5/255.));
    vec3 low=.25*a+vec3(dot(.375*b-.0625*a+.125*(n-a),vec3(1./3.)));
    vec3 d=mix(low,high,k);
"""
light="""
    vec3 shortF=clamp(f,vec3(-18./255.),vec3(18./255.));
    vec3 wanted=mix(.55*f+vec3(dot(f,vec3(1./12.)))+12.*shortF*shortF,.85*f,k);
    d=mix(d,wanted,gap);
"""
emit('luma',low+light,14)
emit('pulse4',"""
    vec3 d=.625*b-.075*a-clamp(.625*(b-a),vec3(-1.5/255.),vec3(1.5/255.));
    vec3 shortF=clamp(f,vec3(-18./255.),vec3(18./255.));
    float sh=1.-smoothstep(30./255.,60./255.,dot(x,vec3(1./3.)));
    vec3 wanted=clamp(.55*f,vec3(-14./255.),vec3(14./255.))+.30*f+9.5*sh*shortF*shortF;
    d=mix(d,wanted,gap);
""",14)
motion="""
    vec3 past=f;
    if(in_group()) past=own_at(7u*(line_at(int(gl_LocalInvocationID.y))+gl_LocalInvocationID.x)).rgb;
    float h=smoothstep(.75/255.,6./255.,v4_abs(f-past));
    vec3 otherShare=pc.slot==0u?b:a;
    float disagree=smoothstep(.75/255.,4./255.,v4_abs(f-otherShare));
    float risk=h*disagree*(1.-age);
    d=mix(d,1.48*f-otherShare,risk);
"""
emit('react',low+motion+light,14)
