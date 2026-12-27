"""Generate the echo group. Keep the original state and all texture bindings."""
from pathlib import Path
import runpy,json,sys
D=Path(__file__).resolve().parent
g=runpy.run_path(str(D/'fitshader.py'))
edit,cut,emit=(g[k] for k in ('edit','cut','emit'))
target=Path(sys.argv[1])
validate=g['g']['prior']['validate']
def weight(file,name):return json.loads((D/'evidence'/file).read_text())[name]['coef']
grad,ratio=weight('gradweights.json','grad'),weight('weights.json','ratio')
helpers="""
vec3 v4_limit(vec3 q,vec3 z){
    vec3 r=max(mix(q,1.-q,greaterThan(z,vec3(0.)))-vec3(.60/255.),vec3(0.));
    return sign(z)*min(abs(z),min(r,min(vec3(14./255.),min(q,1.-q))));
}
vec3 v4_excess(vec3 v,float r){
    return v*(1.-min(1.,(r/255.)/max(v4_abs(v),1.e-7)));
}
vec3 v4_settled(vec3 a,vec3 b,float day){
    float noise=dot(b-a,b-a)/(12./(255.*255.)+dot(a,a)+dot(b,b));
    float ma=dot(a,vec3(1./3.)),mb=dot(b,vec3(1./3.));
    vec3 d=vec3(0.);
"""
for w,a,b in zip(('1.','day','noise','day*noise'),grad,ratio,strict=True):
    u,h,v,k=[(13*i+3*j)/16 for i,j in zip(a,b,strict=True)]
    helpers+=f'    d+={w}*({u}*a+{v}*b+vec3({h}*ma+{k}*mb));\n'
helpers+='    return d;\n}\n'
calc="""
    float day=smoothstep(24./255.,72./255.,dot(x,vec3(.25,.5,.25)));
    vec3 d=v4_settled(a,b,day);
"""
delta="""
    if(in_group() && v4_energy>=0.){
        uint ix=7u*(line_at(int(gl_LocalInvocationID.y))+gl_LocalInvocationID.x);
        vec3 dv=now_at(ix).rgb-own_at(ix).rgb;
        vec3 field=-1.25*v4_mean-.25*dv;
        float e=max(0.,1.25*v4_energy-.25*dot(dv,dv));
        const float eps=(.015625/255.)*(.015625/255.);
        float align=dot(dv,field)/max(dot(dv,dv),eps);
        float wide=min(1.,dot(field,field)/(e+eps))*smoothstep(.125,.75,align);
        vec2 shift=abs(g_moves*pc.mscale);
        float stop=valid_move(shift)?1.-smoothstep(.05,.5,max(shift.x,shift.y)):0.;
        float ready=(1.-clamp(g_new,0.,1.))*(1.-gap)*stop*(1.-day);
        vec3 op=clamp(clamp(p,0.,1.)-(pc.slot==0u?dv:vec3(0.)),0.,1.);
        vec3 oq=clamp(op+b-(pc.slot==0u?vec3(0.):dv),0.,1.);
        vec3 old=oq+v4_limit(oq,v4_settled(op-x,oq-op,day));
        vec3 diff=base+v4_limit(base,d)-old;
        vec3 hue=diff-vec3(dot(diff,vec3(1./3.)));
        vec3 ahead=clamp(pc.slot==0u?a-b:b-a,min(vec3(0.),dv),max(vec3(0.),dv));
        d+=ready*(EXTRA);
    }
"""
for name,extra in dict(bridge='',chord='-(1.-wide)*v4_excess(hue,.25)',
         slew='-(1.-wide)*v4_excess(diff,.5)',
         lead='.75*ahead-.5*(1.-wide)*v4_excess(hue,.25)').items():
    body=cut(g['centre'],'    ridge=mix','    vec3 shortF=',calc+(delta.replace('EXTRA',extra) if extra else ''))
    emit(name,helpers+body)
    for variant in ('clean','fault'):
        path=target/(name+'_'+variant+'.comp')
        s=path.read_text()
        s=edit(s,'float v4_gap=0.;','float v4_gap=0.; vec3 v4_mean=vec3(0.); float v4_energy=-1.;')
        s=edit(s,'        if (usable) fits =','        if (usable){v4_mean=gap;v4_energy=gg;}\n        if (usable) fits =')
        validate(s)
        path.write_text(s)
