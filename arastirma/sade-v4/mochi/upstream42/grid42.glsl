// Quadratic reconstruction or a coarser bilinear lattice, never both.
#ifdef SPLINE42
vec3 weights42(float offset) {
    vec2 outer = vec2(.5-offset,.5+offset);
    vec2 w = .5*outer*outer;
    return vec3(w.x,1.-(w.x+w.y),w.y);
}
#endif
void sample42(ivec2 size, vec2 p, int pitch, bool guided, float target,
              out vec4 supported[2], out vec4 plain[2]) {
    vec2 u=(p*(1./64.)-.5)/float(pitch);
#ifdef SPLINE42
    const int width=3;
    ivec2 center=ivec2(floor(u+.5));
    vec2 offset=u-vec2(center);
    vec3 wx=weights42(offset.x), wy=weights42(offset.y);
    ivec2 base=center-1;
#else
    const int width=2;
    ivec2 base=ivec2(floor(u));
    vec2 t=fract(u);
    vec2 wx=vec2(1.-t.x,t.x), wy=vec2(1.-t.y,t.y);
#endif
    vec4 a=vec4(0), b=vec4(0), ag=vec4(0), bg=vec4(0);
    float sum=0.;
    for(int j=0;j<width;++j) for(int i=0;i<width;++i) {
        ivec2 where=clamp(base+ivec2(i,j),ivec2(0),(size-1)/pitch)*pitch;
        vec4 p0=texelFetch(L6,where,0);
        vec4 p1=texelFetch(L6,where+ivec2(size.x,0),0);
        float w=wx[i]*wy[j];
        a+=p0*w;
        b+=p1*w;
        if(guided) {
            vec2 area=texelFetch(DP6,where,0).xy;
            float z=(area.y>1.e-6) ? area.x/area.y : -1.;
            float r=z<0. ? 1. : abs(z-target)/max(max(z,target),1.e-7);
            float d=w*(1.-smoothstep(.05,.20,r));
            ag+=p0*d;
            bg+=p1*d;
            sum+=d;
        }
    }
    plain[0]=a;
    plain[1]=b;
    float scale=sum>1.e-4 ? min(4.,1./sum) : 0.;
    supported[0]=guided ? ag*scale : a;
    supported[1]=guided ? bg*scale : b;
}
#ifdef EXPAND42
void expand42(ivec2 size, vec2 p, bool guided, float target,
              vec4 local[2], out vec3 value[2]) {
    vec4 layer[2], unused[2];
    vec2 gap=vec2(1.);
    value[0]=vec3(0);
    value[1]=vec3(0);
    for(int stepIndex=0;stepIndex<3;++stepIndex) {
        if(stepIndex==0) {
            layer[0]=local[0];
            layer[1]=local[1];
        } else {
            sample42(size,p,1<<stepIndex,guided,target,layer,unused);
        }
        for(int i=0;i<2;++i) {
            float a=layer[i].a;
            if(a>1.e-6) {
                float weight=min(a*16.,1.);
                value[i]+=gap[i]*weight*(layer[i].rgb/a);
                gap[i]*=1.-weight;
            }
            if(stepIndex==2 && unused[i].a>1.e-6)
                value[i]+=gap[i]*(unused[i].rgb/unused[i].a);
        }
        if(all(equal(gap,vec2(0)))) break;
    }
}
#endif
