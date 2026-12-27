"""Generate temporary shaders. Reuse the previous centre sample only where it exists."""
from pathlib import Path
import json,runpy
D=Path(__file__).resolve().parent
lib=runpy.run_path(str(D/'residualshader.py'))
target,edit,emit,cut,validate=(lib[k]for k in ('target','edit','emit','cut','validate'))
weights=json.loads((D/'evidence/jointweights.json').read_text())['weights']
body="""
    vec3 s=base-x, t=b-a;
    float day=smoothstep(24./255.,72./255.,dot(x,vec3(.25,.5,.25)));
    vec3 h=s*max(0.,1.-(8./255.)/max(v4_abs(s),1.e-6));
    float ms=dot(s,vec3(1./3.)), mt=dot(t,vec3(1./3.)), mh=dot(h,vec3(1./3.));
    vec3 d=vec3(0.);
"""
measure="""
    if(in_group() && v4_valid && gap<1.){
        uint ix=7u*(line_at(int(gl_LocalInvocationID.y))+gl_LocalInvocationID.x);
        vec3 u=now_at(ix).rgb-own_at(ix).rgb;
        vec3 curve=min(a*a/max(x,vec3(6./255.)),.5*abs(a));
        vec3 v=pc.slot==0u?a+curve-b:b-a-curve;
        float agreement=clamp(dot(u,v)/(dot(v,v)+.25/(255.*255.)),0.,1.);
        float amplitude=smoothstep(.5/255.,2./255.,v4_abs(u))*smoothstep(.5/255.,2./255.,v4_abs(v));
        float centre=v4_change<0.?1.:smoothstep(.5/255.,3./255.,v4_change);
        float gain=(pc.slot==0u?1.6328125:1.0078125)*(1.-clamp(g_new,0.,1.))*amplitude;
        d+=FORMULA;
    }
"""
proposals={'plane':'gain*v','facet':'(gain*centre)*v','rivet':'(gain*centre*agreement)*v',
           'relief':'(gain*centre)*clamp(v,min(u,vec3(0.)),max(u,vec3(0.)))'}
assert list(proposals)==list(weights)
for name,record in weights.items():
    formula=body
    for i,(sig,scale) in enumerate([('s','1.'),('t','1.'),('s','day'),('t','day'),('h','1.'),('h','day')]):
        a,b=record['weights'][2*i:2*i+2]
        if a or b:formula+=f'    d+={scale}*({a}*{sig}+vec3({b}*m{sig}));\n'
    formula+=measure.replace('FORMULA',proposals[name])
    main=cut(lib['g']['g']['centre'],'    ridge=mix','    vec3 shortF=',formula)
    main=edit(main,'pair_detail(','v4_edge(')
    assert not any(w in main for w in ('pair_','v3','imageLoad','imageStore','barrier(','texelFetch'))
    emit(name,lib['guard']+main)
    for suffix in ('clean','fault'):
        path=target/(name+'_'+suffix+'.comp')
        before=path.read_text()
        code=edit(before,'float v4_gap=0.;','float v4_gap=0.; bool v4_valid=false; float v4_change=-1.;')
        code=edit(code,'    float fits = 0.0;','    v4_valid=usable;\n    float fits = 0.0;')
        line='    if (slow) [[unroll]] for (int k = 0; k < 5; ++k) before[k] = texelFetch(BasePrev, clamp(ip + kAround[k], ivec2(0), last), 0).rgb;'
        code=edit(code,line,line+'\n    if (slow && speed<.25) v4_change=v4_abs(here-before[0]);')
        for word in ('imageLoad(','imageStore(','texelFetch(','barrier(','post(','st_meta('):
            assert before.count(word)==code.count(word)
        validate(code)
        path.write_text(code)
