// Mochizuki Windows st_prep, st_box and st_apply (Extrapolation mode 9,
// Fast Match Passes). Only the scalar lightness edit is needed in this mode,
// so four quarter-grid moments fit in one RGBA32F texture. Source/model remain SRVs.
cbuffer Frame : register(b0) { uint2 size; uint2 low; float gain; };
Texture2D<float4> input0 : register(t0); // source or quarter grid
Texture2D<float4> model : register(t1);
Texture2D<float2> fine : register(t2);
Texture2D<float4> meanCoeff : register(t3);
RWTexture2D<float4> target : register(u0);
RWTexture2D<float2> fineTarget : register(u1);

float DecodeChannel(float s) { return s>.04045 ? pow((s+.055)/1.055,2.4) : s/12.92; }
float3 Lab(float3 s) {
    s = max(s,0);
    float3 rgb = float3(DecodeChannel(s.r),DecodeChannel(s.g),DecodeChannel(s.b));
    float3 cone = float3(dot(rgb,float3(.4122214708,.5363325363,.0514459929)),
                         dot(rgb,float3(.2119034982,.6806995451,.1073969566)),
                         dot(rgb,float3(.0883024619,.2817188376,.6299787005)));
    float3 q = pow(abs(cone),1./3.);
    return float3(dot(q,float3(.2104542553,.7936177850,-.0040720468)),
                  dot(q,float3(1.9779984951,-2.4285922050,.4505937099)),
                  dot(q,float3(.0259040371,.7827717662,-.8086757660)));
}
float3 Linear(float3 lab) {
    float3 q = lab.x + float3(.3963377774,-.1055613458,-.0894841775)*lab.y
                     + float3(.2158037573,-.0638541728,-1.2914855480)*lab.z;
    float3 m = q*q*q;
    return float3(dot(m,float3(4.0767416621,-3.3077115913,.2309699292)),
                  dot(m,float3(-1.2684380046,2.6097574011,-.3413193965)),
                  dot(m,float3(-.0041960863,-.7034186147,1.7076147010)));
}
bool InGamut(float3 rgb) { return all(rgb >= -.000001) && all(rgb <= 1.000001); }
float EncodeChannel(float x) { return x>.0031308 ? 1.055*pow(x,1./2.4)-.055 : x*12.92; }
float3 Encode(float3 rgb) {
    rgb = saturate(rgb);
    return float3(EncodeChannel(rgb.r),EncodeChannel(rgb.g),EncodeChannel(rgb.b));
}
groupshared float sourceL[20][20], modelL[20][20], edit[20][20];
[numthreads(16,16,1)]
void Prep(uint2 tile:SV_GroupID, uint2 local:SV_GroupThreadID, uint index:SV_GroupIndex) {
    int2 origin = int2(tile)*16;
    for (uint i=index; i<400; i+=256) {
        uint x=i%20, y=i/20;
        int2 p=clamp(origin-2+int2(x,y),0,int2(size)-1);
        float lp=Lab(input0[p].rgb).x, ln=Lab(model[p].rgb).x;
        sourceL[y][x]=lp; modelL[y][x]=ln; edit[y][x]=ln-lp;
    }
    GroupMemoryBarrierWithGroupSync();
    uint2 p=tile*16+local;
    if (all(p<size)) {
        static const float weights[5]={1,4,6,4,1};
        float sum=0;
        [unroll] for(uint y=0;y<5;++y)
            [unroll] for(uint x=0;x<5;++x) sum+=weights[x]*weights[y]*edit[local.y+y][local.x+x];
        fineTarget[p]=float2(edit[local.y+2][local.x+2]-sum/256,modelL[local.y+2][local.x+2]);
    }
    uint2 cell=tile*4+local;
    if (all(local<4) && all(cell<low)) {
        float4 moments=0; uint count=0;
        for(uint y=0;y<4;++y) for(uint x=0;x<4;++x) {
            if(any(cell*4+uint2(x,y)>=size)) continue;
            uint2 t=local*4+uint2(x,y)+2;
            float I=sourceL[t.y][t.x], d=edit[t.y][t.x];
            moments+=float4(I,I*I,d,I*d); ++count;
        }
        target[cell]=moments/count;
    }
}

groupshared float4 rows[24][16];
void Box(uint2 tile,uint2 local,bool solve) {
    int2 q=int2(tile*16+local);
    for(int k=int(local.y);k<24;k+=16) {
        int row=int(tile.y)*16-4+k;
        if(row<0 || row>=int(low.y) || q.x>=int(low.x)) continue;
        int first=max(0,q.x-4),last=min(int(low.x)-1,q.x+4);
        float4 total=0;
        for(int x=first;x<=last;++x) total+=input0[int2(x,row)];
        rows[k][local.x]=total/(last-first+1);
    }
    GroupMemoryBarrierWithGroupSync();
    if(any(uint2(q)>=low)) return;
    float4 sum=0; int count=0;
    for(int dy=-4;dy<=4;++dy) {
        if(q.y+dy<0 || q.y+dy>=int(low.y)) continue;
        sum+=rows[int(local.y)+4+dy][local.x]; ++count;
    }
    precise float4 m=sum/count;
    if(solve) {
        float a=(m.w-m.x*m.z)/(max(0,m.y-m.x*m.x)+.001);
        target[q]=float4(a,m.z-a*m.x,0,0);
    } else target[q]=m;
}
[numthreads(16,16,1)] void Coefficients(uint2 tile:SV_GroupID,uint2 local:SV_GroupThreadID) {Box(tile,local,true);}
[numthreads(16,16,1)] void Mean(uint2 tile:SV_GroupID,uint2 local:SV_GroupThreadID) {Box(tile,local,false);}

float Guided(uint2 p,float guide) {
    float2 q=clamp((float2(p)+.5)/4-.5,0,float2(low)-1);
    int2 a=int2(q), b=min(a+1,int2(low)-1);
    float2 f=frac(q);
    float2 ab=lerp(lerp(meanCoeff[a].xy,meanCoeff[int2(b.x,a.y)].xy,f.x),
                   lerp(meanCoeff[int2(a.x,b.y)].xy,meanCoeff[b].xy,f.x),f.y);
    return ab.x*guide+ab.y;
}
float Soft(float anchor,float extra) {
    float a=clamp(anchor,.0001,.9999);
    return extra<0 ? a*exp(extra/a) : 1-(1-a)*exp(-extra/(1-a));
}
float3 Overlay(float3 O,float amp,float2 delta,float f,float t) {
    float L=Soft(O.x,(t-1)*amp);
    float g=min(1,pow(abs(L/max(O.x,.0001)),.1875));
    float e=(t-1)/.8125;
    // Match Mochi's rounded chroma scale before subtracting its neutral value.
    precise float tc=1+(t-1)/pow(abs(1+e*e*e*e),.25);
    precise float chromaDelta=tc-1;
    float2 ab=(O.yz+chromaDelta*f*delta)*g;
    float c=length(ab), co=length(O.yz);
    if(co>.005 && c>1e-6) {
        float2 u=ab/c, v=O.yz/co;
        float angle=.225*atan2(u.x*v.y-u.y*v.x,dot(u,v));
        float s,cs; sincos(angle,s,cs);
        ab=c*float2(u.x*cs-u.y*s,u.x*s+u.y*cs);
    }
    return float3(L,ab);
}
[numthreads(16,16,1)] void Apply(uint2 p:SV_DispatchThreadID) {
    if(any(p>=size)) return;
    float4 n=model[p]; float3 src=input0[p].rgb;
    if (!all(n.rgb>=0) || !all(n.rgb<=1) || !all(src>=0) || !all(src<=1)) {target[p]=n;return;}
    float3 X=Lab(src), O=Lab(n.rgb);
    float B=Guided(p,X.x), F=fine[p].x;
    float amp=1.075*B+1.3125*F+1.3375*(O.x-X.x-B-F);
    float2 delta=O.yz-X.yz;
    float rel=length(delta)/(length(X.yz)+.01)/2;
    float floorF=.6*smoothstep(.4,.65,O.x), f=floorF+(1-floorF)/(1+rel*rel);
    float t=gain;
    float3 lab=Overlay(O,amp,delta,f,t), rgb=Linear(lab);
    if(!InGamut(rgb)) {
        float lo=1,hi=t;
        [loop] for(int i=0;i<12;++i) {
            float m=(lo+hi)*.5;
            if(InGamut(Linear(Overlay(O,amp,delta,f,m)))) lo=m;
            else hi=m;
        }
        t=lo; lab=Overlay(O,amp,delta,f,t); rgb=Linear(lab);
    }
    float minL=1e9;
    [unroll] for(int y=-1;y<=1;++y) [unroll] for(int x=-1;x<=1;++x)
        minL=min(minL,fine[clamp(int2(p)+int2(x,y),0,int2(size)-1)].y);
    lab.x=max(lab.x,min(Soft(O.x,(t-1)*(amp-.3125*F)),minL));
    float3 guarded=Linear(lab);
    if(InGamut(guarded)) rgb=guarded;
    target[p]=float4(InGamut(rgb)?Encode(rgb):n.rgb,n.a);
}
