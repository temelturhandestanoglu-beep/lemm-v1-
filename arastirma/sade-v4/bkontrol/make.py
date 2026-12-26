"""Generate research shaders in external temporary storage. A fault changes readout, never the on-disk product."""
from pathlib import Path
import runpy,sys
directory=Path(sys.argv[1]).resolve()
if directory.is_relative_to(Path.cwd().resolve()):raise ValueError('keep outputs out of checkout')
old=runpy.run_path(str(Path(__file__).resolve().parents[1]/'koruma/make.py'))
src,once,post,marker=(old[k] for k in ['src','once','post','marker'])
frag="""
#ifdef LEMMY_SADE
float bb_peak(vec3 v) {v=abs(v);return max(v.x,max(v.y,v.z));}
void bb_pair(uint i,out vec3 p,out vec3 q,out vec3 e) {
    vec3 current=now_at(i).rgb,prev=own_at(i).rgb;
    vec3 x,other;seen_at(i,x,other);
    e=current-prev;
    p=pc.slot==0u ? current : other;
    q=pc.slot==0u ? other : current;
}
void bb_add(uint at,inout vec3 ps,inout vec3 qs,inout vec3 zs,inout float change){
    vec3 p,q,e;bb_pair(7u*at,p,q,e);
    ps+=p;qs+=q;zs+=clamp(.5*q,vec3(-.0195),vec3(.0195));
    change=max(change,bb_peak(e));
}
vec3 bb_extra(vec3 u){
    int y=int(gl_LocalInvocationID.y);
    uint x=gl_LocalInvocationID.x,c=line_at(y)+x;
    vec3 p,q,e;bb_pair(7u*c,p,q,e);
    float change=bb_peak(e);
    vec3 ps=vec3(0.),qs=vec3(0.),zs=vec3(0.);
    bb_add(c-1u,ps,qs,zs,change);
    bb_add(c+1u,ps,qs,zs,change);
    bb_add(line_at(y-1)+x,ps,qs,zs,change);
    bb_add(line_at(y+1)+x,ps,qs,zs,change);
    vec3 r=q-.8*p;
    vec3 d=r-.25*(qs-.8*ps);
    float support=1.-smoothstep(6./255.,18./255.,bb_peak(p-.25*ps));
    float risk=smoothstep(3./255.,9./255.,bb_peak(d))*support;
    vec3 s=sign(u),cap=vec3(pc.strength_delta*(2./255.));
    vec3 supported=clamp(.25*pc.strength_delta*s*zs,vec3(0.),1.5*abs(u));
    vec3 raw=clamp(.84*s*supported-.46*u,-cap,cap);
    float age=clamp(g_new,0.,1.);
    float w=(1.-age)*(1.-smoothstep(1./255.,5./255.,change));
    vec3 normal=mix(clamp(.38*u,-cap,cap),raw,w);
    vec3 repair=clamp(-.35*pc.strength_delta*d,-cap,cap);
    BALANCED
    return clamp(mix(normal,repair,risk*(1.-age)),-cap,cap);
}
#endif
"""
balanced="""
    float gain=(pc.slot==0u?.50:.25)*(1.-smoothstep(2./255.,6./255.,bb_peak(e)))*(1.-age);
    normal=clamp(normal+pc.strength_delta*gain*e,-cap,cap);
    float broad=smoothstep(6./255.,12./255.,bb_peak(r));
    repair=mix(repair,clamp(-.22*pc.strength_delta*r,-cap,cap),broad);
    risk=max(risk,broad);"""
prefix='float detail_here(vec3 centre) {'
addition=post.replace('g_new==0. && PROTECTED','').replace('k_extra(','bb_extra(')
def inject(shader):
    # Affect B only in the temporary group read. Injection is not visible to
    # candidate logic; c is the clamped *image* coordinate, including halos.
    pattern=', was = pc.slot == 0u ? b : a;'
    sub='''; vec4 was = pc.slot == 0u ? b : a;
    if(pc.slot==0u && c.y>=40 && c.y<172 && ((c.x>=96 && c.x<108)||(c.x>=180 && c.x<250))) {
        was.rgb+=vec3(12.,-8.,6.)/255.;
    }'''
    return once(shader,pattern,sub)
for name in ('v3','raw','blend','spatial','balanced'):
    if name=='v3':text=src
    elif name in ('raw','blend'):text=(directory/(name+'.comp')).read_text()
    else:
        body=frag.replace('BALANCED',balanced if name=='balanced' else '')
        text=once(once(src,prefix,body+prefix),marker,addition)
    for token in ('imageLoad(','texelFetch(','imageStore(','barrier(','st_meta(','post('):
        assert text.count(token)==src.count(token)
    assert text[text.rfind('// (flags & 262144, research'):]==src[src.rfind('// (flags & 262144, research'):]
    (directory/(name+'_clean.comp')).write_text(text)
    (directory/(name+'_fault.comp')).write_text(inject(text))
