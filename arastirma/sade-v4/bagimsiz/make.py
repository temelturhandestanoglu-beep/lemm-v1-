"""Build temporary independent upper-strength shaders, never in the source directory."""
from pathlib import Path
import sys,hashlib
from independent import validate
D=Path(__file__).resolve().parent
target=Path(sys.argv[1]).resolve()
if target.is_relative_to(Path.cwd().resolve()):raise ValueError("temporary build must stay outside the checkout")
target.mkdir(exist_ok=True,parents=True)
src=Path('third_party/mochizuki/windows/shaders/renodx-fast/il.comp').read_text()
assert hashlib.sha256(src.encode()).hexdigest()=='1862401e3660e04885a8fb3f4e128c10400061afbf084e990dfed2f65c074053'
def swap(text,old,new):
    assert text.count(old)==1,old
    return text.replace(old,new)
def inject(s):
    return swap(s,', was = pc.slot == 0u ? b : a;',"""; vec4 was = pc.slot == 0u ? b : a;
    if(pc.slot==0u && c.y>=40 && c.y<172 && ((c.x>=96 && c.x<108)||(c.x>=180 && c.x<250))) {
        was.rgb+=vec3(12.,-8.,6.)/255.;
    }""")
for label,s in [('clean',src),('fault',inject(src))]:(target/f'v3_{label}.comp').write_text(s)
start=src.index('            // The joined share holds no line')
end=src.index('        // (flags & 262144, research',start)
orig=src[start:end]
suffix=orig[orig.index('#else'):].replace('#endif\n            o = pair_strength','            o = pair_strength').replace('confidence);\n        }','confidence);\n#endif\n        }')
assert suffix.count('pair_strength(')==1 and suffix.count('#endif')==1
# No positive strength may run the legacy strength function. The negative side keeps the lower endpoint.
route="""            // V4_ROUTE
            if (pc.strength_delta > 0.0) { o = v4_picture(b.rgb,first,o); }
            // END_ROUTE
            else { o = pair_strength(first,o,pc.strength_delta,1.0); }
"""+suffix
common=swap(src,orig,route)
common=swap(common,'float g_here = 0.0,','float v4_gap=0.;\nfloat g_here = 0.0,')
line='    const float some = mix(wide, 1.0, used);'
common=swap(common,line,line+'\n    v4_gap=clamp(1.-some,0.,1.);')
prefix="""float v4_abs(vec3 u){ u=abs(u);return max(u.x,max(u.y,u.z)); }
vec3 v4_a(uint pos){
    if(pc.slot==0u)return now_at(7u*pos).rgb;
    vec3 dummy,prevA;seen_at(7u*pos,dummy,prevA);return prevA;
}
vec3 v4_picture(vec3 x,vec3 p,vec3 q){
    vec3 base=clamp(q,0.,1.);
    vec3 a=clamp(p,0.,1.)-x,b=base-clamp(p,0.,1.);
    float k=smoothstep(17./255.,47./255.,dot(x,vec3(.25,.5,.25)));
    vec3 n=a;
    float ridge=1.;
    if(in_group()){
        int row=int(gl_LocalInvocationID.y);
        uint col=gl_LocalInvocationID.x,c=line_at(row)+col;
        n=.25*(v4_a(c-1u)+v4_a(c+1u)+v4_a(line_at(row-1)+col)+v4_a(line_at(row+1)+col));
        vec3 m=.25*(colour_at(c-1u)+colour_at(c+1u)+colour_at(line_at(row-1)+col)+colour_at(line_at(row+1)+col));
        ridge=1.-.65*smoothstep(.05,.18,v4_abs(m-x));
    }else{
        ridge=pair_detail(ivec2(gl_GlobalInvocationID.xy),x);
    }
    float age=clamp(g_new,0.,1.), gap=v4_gap;
    vec3 f=pc.slot==0u?a:b;
"""
finish="""
    d*=ridge*pc.strength_delta;
    vec3 room=mix(base,1.-base,greaterThan(d,vec3(0.)));
    vec3 bound=min(room,vec3(LIMIT/255.))/max(abs(d),vec3(1.e-7));
    float s=min(1.,min(bound.r,min(bound.g,bound.b)));
    return base+s*d;
}
// END_PICTURE
"""
def emit(name,equation,cap):
    body=prefix+equation+finish.replace('LIMIT',str(float(cap)))
    tag='float detail_here(vec3 centre) {'
    s=swap(common,tag,body+tag)
    for t in ('imageLoad(','texelFetch(','imageStore(','barrier(','st_meta(','post('):
        assert s.count(t)==src.count(t),t
    assert s[s.rfind('// (flags & 262144, research'):]==src[src.rfind('// (flags & 262144, research'):]
    validate(s)
    (target/(name+'_clean.comp')).write_text(s)
    (target/(name+'_fault.comp')).write_text(inject(s))
axis="""
    vec3 m=mix(.3125*b-.0625*a+.125*(n-a),.25*b-.0625*a+.125*(a-n),k);
    vec3 d=mix(.25*a+.0625*b,.0625*a+.5*b,k)+vec3(dot(m,vec3(1./3.)));
"""
emit('linear','    vec3 d=.1875*a+.4375*b;\n',7)
emit('axis',axis,9)
emit('trim',axis+"""
    float bad=smoothstep(.013,.073,v4_abs(a-b));
    d=mix(d,.5*a, .625*bad);
    d=mix(d,.98*f,gap);
    d*=1.-age*.65;
""",7)
emit('clear',"""
    vec3 d=.125*a+.5625*b;
    d=mix(d,.93*f,gap);
    d*=1.-.86*age;
""",7)
