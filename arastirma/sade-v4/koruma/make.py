"""Build only temporary Sade experiments. Run from the root of the pinned repository."""
from pathlib import Path
import sys,hashlib
d=Path(sys.argv[1]).resolve()
if d.is_relative_to(Path.cwd().resolve()):raise ValueError('temporary outputs must be outside the repository')
d.mkdir(exist_ok=True,parents=True)
src=Path('third_party/mochizuki/windows/shaders/renodx-fast/il.comp').read_text()
if hashlib.sha256(src.encode()).hexdigest()!='1862401e3660e04885a8fb3f4e128c10400061afbf084e990dfed2f65c074053':
    raise ValueError('V3 changed')
def once(text,old,new):
    if text.count(old)!=1:raise ValueError(old)
    return text.replace(old,new)
func="""
#ifdef LEMMY_SADE
// All reads are from the group cache already prepared by read_group.
// B comes from the other slot on A frames and the current slot on B frames.
vec3 k_read(uint pos,inout float uncertainty,inout float mismatch) {
    uint i=7u*pos;
    vec4 n=now_at(i);
    SENSE
    vec3 q=n.rgb;
    if(pc.slot==0u) {vec3 dummy; seen_at(i,dummy,q);}
    return clamp(.5*q,vec3(-.0195),vec3(.0195));
}
vec3 k_extra(vec3 u) {
    int y=int(gl_LocalInvocationID.y);
    uint x=gl_LocalInvocationID.x,c=line_at(y)+x;
    float uncertainty=0., mismatch=0.;
    CENTER
    vec3 q=k_read(c-1u,uncertainty,mismatch);
    q+=k_read(c+1u,uncertainty,mismatch);
    q+=k_read(line_at(y-1)+x,uncertainty,mismatch);
    q+=k_read(line_at(y+1)+x,uncertainty,mismatch);
    float w=1.;
    WEIGHT
    vec3 s=sign(u);
    vec3 supported=clamp(.25*pc.strength_delta*s*q,vec3(0.),1.5*abs(u));
    vec3 cap=vec3(pc.strength_delta*(2./255.));
    return w*clamp(.84*s*supported-.46*u,-cap,cap);
}
#endif
"""
marker='            o = pair_strength(first, o, pc.strength_delta, confidence);'
post="""
#ifdef LEMMY_SADE
            const vec3 k_base = clamp(o,0.,1.);
#endif
"""+marker+"""
#ifdef LEMMY_SADE
            if (pc.strength_delta>0. && in_group() && g_new==0. && PROTECTED
                ((pc.flags & 2048u)==0u || ((pc.styles & 15u)==0u && all(equal(pc.inten.xy,vec2(1.)))))) {
                o=clamp(o+k_extra(o-k_base),0.,1.);
            }
#endif"""
for variant in ('raw','risk','calm','both','full','center','blend'):
    sense='';weight='';center=''
    if variant in ('risk','calm','both'):
        sense='vec4 old=own_at(i);'
        center='k_read(c,uncertainty,mismatch);'
        weight='''vec2 mv=g_moves*pc.mscale;
    vec2 previous=vec2(gl_GlobalInvocationID.xy)+.5+mv;
    if(!valid_move(mv)||!all(greaterThanEqual(previous,vec2(0.)))||!all(lessThan(previous,vec2(pc.size)))) return vec3(0.);'''
    if variant in ('risk','both'):
        sense+=' uncertainty=max(uncertainty,max(1.-n.a,old.a));'
        weight+=' w*=1.-smoothstep(.015,.32,max(uncertainty,max(1.-g_used,g_late)));'
    if variant in ('calm','both'):
        sense+=' vec3 e=abs(n.rgb-old.rgb); mismatch=max(mismatch,max(e.r,max(e.g,e.b)));'
        weight+=' w*=(1.-smoothstep(.125,.625,length(mv)))*(1.-smoothstep(1./255.,5./255.,mismatch));'
    guard='g_late==0. && g_here==0. && g_used==1. &&' if variant in ('raw','calm') else ''
    body=func
    if variant in ('center','blend'):
        if variant=='center':
            weight='w=(g_new==0. && g_late==0. && g_here==0. && g_used==1.) ? 1. : 0.;'
        else:
            sense='vec3 e=abs(n.rgb-own_at(i).rgb); mismatch=max(mismatch,max(e.r,max(e.g,e.b)));'
            center='k_read(c,uncertainty,mismatch);'
            weight='w=(1.-clamp(g_new,0.,1.))*(1.-smoothstep(1./255.,5./255.,mismatch));'
        body=body.replace('return w*clamp(.84*s*supported-.46*u,-cap,cap);',
                          'return mix(clamp(.38*u,-cap,cap),clamp(.84*s*supported-.46*u,-cap,cap),w);')
    fragment=post if variant not in ('full','center','blend') else post.replace('g_new==0. && PROTECTED','PROTECTED')
    frag=body.replace('SENSE',sense).replace('CENTER',center).replace('WEIGHT',weight)
    k='float detail_here(vec3 centre) {'
    text=once(once(src,k,frag+k),marker,fragment.replace('PROTECTED',guard))
    for token in ['imageLoad(','texelFetch(','imageStore(','barrier(','st_meta(','post(']:
        assert text.count(token)==src.count(token)
    assert text[text.rfind('// (flags & 262144, research'):]==src[src.rfind('// (flags & 262144, research'):]
    (d/(variant+'.comp')).write_text(text)
# Third replay. Compare a pure same-slot residual with its bounded, age-aware form.
for variant in ('axis','soft'):
    g=func.replace('SENSE','').replace('CENTER','').replace('WEIGHT','')
    eq='''vec3 old=own_at(7u*c).rgb;
    vec3 e=now_at(7u*c).rgb-old;
    float gain=pc.slot==0u ? .50 : .25;
    vec3 base=.84*s*supported-.46*u;'''
    if variant=='soft':
        eq+='''
    float peak=max(abs(e.x),max(abs(e.y),abs(e.z)));
    gain*=1.-smoothstep(2./255.,6./255.,peak);
    base=mix(base,.38*u,clamp(g_new,0.,1.));
    gain*=1.-clamp(g_new,0.,1.);'''
    eq+='\n    return clamp(base+pc.strength_delta*gain*e,-cap,cap);'
    g=once(g,'return w*clamp(.84*s*supported-.46*u,-cap,cap);',eq)
    add=post.replace('g_new==0. && PROTECTED','')
    text=once(once(src,k,g+k),marker,add)
    for token in ['imageLoad(','texelFetch(','imageStore(','barrier(','st_meta(','post(']:
        assert text.count(token)==src.count(token)
    (d/(variant+'.comp')).write_text(text)
