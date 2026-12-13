// GPL-3.0. Current-to-previous motion in full-resolution pixels.
Texture2D<float2> Flow : register(t0);
Texture2D<float4> Current : register(t1);
Texture2D<float4> Previous : register(t2);
RWStructuredBuffer<float> Model : register(u0);
Texture2D<uint> Age : register(t3);
Texture2D<uint> Scene : register(t4);
Texture2D<float> Hud : register(t5);
Texture2D<uint> Votes : register(t6);
RWByteAddressBuffer Stats : register(u1);
RWTexture2D<float2> Output : register(u2);
RWTexture2D<uint> Accepted : register(u3);
Texture2D<int2> Sparse : register(t7);
SamplerState LinearClamp : register(s0);
cbuffer Params : register(b0) { uint width, height, reset; float seed; uint f5, hasAge, hasMask, phase, options; }

groupshared float acc[64 * 16];
groupshared float3 rot[3];
groupshared float focal, prior;
groupshared uint failed;
static const float scales[8] = {32, 12, 5, 2, 1, .75, .75, 0};

void updateModel()
{
    float a[20];
    uint k = 0;
    for (uint i=0; i<4; i++)
    {
        for (uint j=i; j<5; j++)
        {
            float z = acc[k++];
            a[i*5+j] = z;
            if (j < 4) a[j*5+i] = z;
        }
        a[i*5+i] += .001;
    }
    a[18] += 50;
    a[19] += 50*log(prior/focal);
    for (int col=0; col<4; col++)
    {
        int p = col;
        for (int row=col+1; row<4; row++)
            if (abs(a[row*5+col]) > abs(a[p*5+col])) p = row;
        if (abs(a[p*5+col]) < 1e-10) { failed=1; return; }
        for (int j=col; j<5; j++)
        {
            float temp = a[col*5+j];
            a[col*5+j] = a[p*5+j];
            a[p*5+j] = temp;
        }
        for (int row=col+1; row<4; row++)
        {
            float ratio = a[row*5+col]/a[col*5+col];
            for (int j=col+1; j<5; j++) a[row*5+j] -= ratio*a[col*5+j];
        }
    }
    float4 delta=0;
    for (int row=3; row>=0; row--)
    {
        float z = a[row*5+4];
        for (int j=row+1; j<4; j++) z -= a[row*5+j]*delta[j];
        delta[row] = z/a[row*5+row];
    }
    if (!all(isfinite(delta))) { failed=1; return; }
    float theta = length(delta.xyz);
    if (theta>1e-10)
    {
        float3 v = delta.xyz/theta;
        float3 x = v.y*rot[2]-v.z*rot[1], y = v.z*rot[0]-v.x*rot[2], z = v.x*rot[1]-v.y*rot[0];
        float sn = sin(theta), cs = 1-cos(theta);
        rot[0]+=sn*x+cs*(v.y*z-v.z*y);
        rot[1]+=sn*y+cs*(v.z*x-v.x*z);
        rot[2]+=sn*z+cs*(v.x*y-v.y*x);
    }
    focal=clamp(focal*exp(clamp(delta.w,-.25,.25)),.2*width,4.0*width);
}

uint2 samplePixel(uint idx)
{
    return uint2(((idx%32)*2+1)*width/64, ((idx/32)*2+1)*height/36);
}

bool cut()
{
    uint first=Scene.Load(int3(0,0,0));
    return f5 ? first!=0 : ((Scene.Load(int3(1,0,0))&1)!=0 || asfloat(first)>.45);
}

void solve(uint lane)
{
    if (lane==0)
    {
        rot[0]=float3(1,0,0); rot[1]=float3(0,1,0); rot[2]=float3(0,0,1);
        prior = seed;
        if (!reset && Model[11]==0 && Model[10]>=.55 && isfinite(Model[9])) prior=Model[9];
        focal=prior;
        failed=0;
    }
    GroupMemoryBarrierWithGroupSync();
    [loop] for (uint iteration=0; iteration<8; iteration++)
    {
        float partial[16];
        [unroll] for (uint k=0;k<16;k++) partial[k]=0;
        float s=scales[iteration];
        [loop] for (uint idx=lane;idx<576;idx+=64)
        {
            uint2 pix = samplePixel(idx);
            float2 obs=Flow.Load(int3(pix,0));
            if (!all(isfinite(obs))) continue;
            if (any(abs(obs)*float2(32,18)>=float2(width,height))) partial[15]+=1;
            float2 uv=float2(pix)+.5-float2(width,height)*.5;
            float3 ray=float3(uv/focal,1);
            float depth=dot(rot[2],ray);
            if (depth < .1) continue;
            float2 pos=float2(dot(rot[0],ray),dot(rot[1],ray))/depth;
            float2 err=uv+obs-focal*pos;
            float d=dot(err,err);
            partial[14]+=1;
            if (iteration==7)
            {
                if (d<2.25) partial[(uv.x>=0?1:0)+(uv.y>=0?2:0)] += 1;
                continue;
            }
            float x=pos.x,y=pos.y,f=focal, w=s*s/(s*s+d);
            float dx[5]={-f*x*y, f*(1+x*x), -f*y, f*(x+(rot[0].z-x*rot[2].z)/depth),err.x};
            float dy[5]={-f*(1+y*y), f*x*y, f*x, f*(y+(rot[1].z-y*rot[2].z)/depth),err.y};
            uint m=0;
            [unroll] for (uint j=0;j<4;j++)
                [unroll] for (uint k=j;k<5;k++) partial[m++]+=w*(dx[j]*dx[k]+dy[j]*dy[k]);
        }
        [unroll] for (uint k=0;k<16;k++) acc[lane*16+k]=partial[k];
        GroupMemoryBarrierWithGroupSync();
        [unroll] for (uint stride=32;stride>0;stride>>=1)
        {
            if (lane<stride)
                [unroll] for (uint j=0;j<16;j++) acc[lane*16+j]+=acc[(lane+stride)*16+j];
            GroupMemoryBarrierWithGroupSync();
        }
        if (lane==0)
        {
            if (acc[14]<32) failed=1;
            if (iteration!=7 && !failed) updateModel();
            if (iteration==7)
            {
                float support=acc[0]+acc[1]+acc[2]+acc[3];
                if (min(min(acc[0],acc[1]),min(acc[2],acc[3]))<4 || support<32) failed=1;
                [unroll] for (uint j=0;j<3;j++)
                    [unroll] for (uint k=0;k<3;k++) Model[j*3+k]=rot[j][k];
                Model[9]=failed ? seed : focal;
                Model[10]=failed ? 0 : support/576.0;
                Model[11]=Model[10]<.55 && acc[15]>288 ? 1 : 0;
            }
        }
        GroupMemoryBarrierWithGroupSync();
    }
}

bool inside(float2 p)
{
    return all(p>=0) && all(p<=float2(width-1,height-1));
}
float2 predicted(int2 q, float3 a, float3 b, float3 c, float f)
{
    float3 r=float3((float2(q)+.5-.5*float2(width,height))/f,1);
    float z=dot(r,c);
    if (z<.1) return float2(-65504,-65504);
    return f16tof32(f32tof16(f*(float2(dot(r,a),dot(r,b))/z-r.xy)));
}
[numthreads(64,1,1)]
void Fit(uint lane:SV_GroupIndex)
{
    if (lane==0) Stats.Store(0,0);
    if (options == 2u || cut())
    {
        if (lane==0) { Model[9]=seed; Model[10]=0; Model[11]=0; }
        return;
    }
    solve(lane);
}

float luma(float4 rgb) { return dot(rgb.rgb,float3(.2126,.7152,.0722))*255; }
float old(float2 q) { return luma(Previous.SampleLevel(LinearClamp,(q+.5)/float2(width,height),0)); }

// Test a family of yaw, pitch and pure pan transforms on the current image
// pair. A candidate is described by centre displacement in half-resolution
// pixels, inverse focal length in screen widths, and the dominant axis.
static const uint wideCount=161*13*2;
static const uint fineCount=25*13;
groupshared float4 totals[64];
groupshared float2 winners[64];

float3 hypothesis(uint index)
{
    if (phase==0) return float3((int(index%161)-80)*2, ((index/161)%13)*.25, index/(161*13));
    return float3(Model[12]+(int(index%25)-12)*.125,
                  max(0.,Model[13]+(int(index/25)-6)*.025),Model[14]);
}

// Each half-resolution texel is an exact 2x2 box on the source. Interpolate
// four of those texels during refinement, with no full CPU or GPU image copy.
float halfOld(float2 uv, float2 size)
{
    float2 base=floor(uv-.5)+.5;
    float2 f=uv-base;
    float a=luma(Previous.SampleLevel(LinearClamp,base/size,0));
    float b=luma(Previous.SampleLevel(LinearClamp,(base+float2(1,0))/size,0));
    float c=luma(Previous.SampleLevel(LinearClamp,(base+float2(0,1))/size,0));
    float d=luma(Previous.SampleLevel(LinearClamp,(base+1)/size,0));
    return lerp(lerp(a,b,f.x),lerp(c,d,f.x),f.y);
}

[numthreads(64,1,1)]
void Search(uint lane:SV_GroupIndex, uint3 groupId:SV_GroupID)
{
    if (Model[11]!=1) return;
    uint idx=groupId.x;
    float3 h=hypothesis(idx);
    float2 size=.5*float2(width,height);
    float inv=h.y/size.x;
    float tangent=h.x*inv;
    float4 sum=0;
    // Subsample only the broad scan. All 576 cells take part in the final check.
    uint step=phase==0 ? 3 : 1;
    [loop] for (uint k=lane*step;k<576;k+=64*step)
    {
        float2 pos=floor(float2(samplePixel(k))*.5)+.5;
        float2 uv=pos-size*.5;
        if (h.z!=0) uv=uv.yx;
        float z=1-uv.x*tangent*inv;
        float2 dst=float2(uv.x+h.x,uv.y*sqrt(1+tangent*tangent))/max(z,.1);
        dst=(h.z!=0 ? dst.yx : dst)+size*.5;
        bool valid=z>.1 && all(dst>=.5) && all(dst<=size-.5);
        float cur=luma(Current.SampleLevel(LinearClamp,pos/size,0));
        float e=abs(cur-halfOld(dst,size));
        float idle=abs(cur-luma(Previous.SampleLevel(LinearClamp,pos/size,0)));
        sum+=float4(valid?min(e,16.):10.,valid && e<5 ? 1:0,min(idle,16.),valid && e+2<idle ? 1:0);
    }
    totals[lane]=sum;
    GroupMemoryBarrierWithGroupSync();
    [unroll] for (uint s=32;s>0;s>>=1)
    {
        if (lane<s) totals[lane]+=totals[lane+s];
        GroupMemoryBarrierWithGroupSync();
    }
    if (!lane)
    {
        Model[16+idx]=totals[0].x;
        if (phase!=0)
        {
            Model[16+wideCount+idx]=totals[0].y;
            Model[16+wideCount+fineCount+idx]=totals[0].z;
            Model[16+wideCount+fineCount*2+idx]=totals[0].w;
        }
    }
}

[numthreads(64,1,1)]
void Refit(uint lane:SV_GroupIndex)
{
    if (Model[11]!=1) return;
    float best=1e9;
    uint chosen=0;
    [loop] for (uint i=lane;i<(phase==0?wideCount:fineCount);i+=64)
    {
        float cost=Model[16+i];
        if (cost<best) { best=cost; chosen=i; }
    }
    winners[lane]=float2(best,chosen);
    GroupMemoryBarrierWithGroupSync();
    [unroll] for (uint s=32;s>0;s>>=1)
    {
        if (lane<s)
        {
            float2 a=winners[lane],b=winners[lane+s];
            if (b.x<a.x || (b.x==a.x && b.y<a.y)) winners[lane]=b;
        }
        GroupMemoryBarrierWithGroupSync();
    }
    if (lane!=0) return;
    uint idx=uint(winners[0].y);
    float3 h=hypothesis(idx);
    if (phase==0)
    {
        Model[12]=h.x; Model[13]=h.y; Model[14]=h.z;
        return;
    }
    float support=Model[16+wideCount+idx]/576.;
    float idle=Model[16+wideCount+fineCount+idx];
    float wins=Model[16+wideCount+fineCount*2+idx];
    // Reject weak, static or ambiguous pairs before considering local votes.
    Model[11]=2;
    Model[10]=0;
    if (support<.55 || abs(h.x)<1 || winners[0].x>=.65*idle || wins<144) return;
    float f=h.y>0 ? width/max(h.y,.001) : seed;
    float t=2*h.x/f;
    float z=h.y>0 ? t : 0;
    float scale=sqrt(1+z*z);
    Model[0]=h.z==0?1:scale; Model[1]=0; Model[2]=h.z==0?t:0;
    Model[3]=0; Model[4]=h.z==0?scale:1; Model[5]=h.z==0?0:t;
    Model[6]=h.z==0?-z:0; Model[7]=h.z==0?0:-z; Model[8]=1;
    Model[9]=f;
    Model[10]=support;
}

float2 project(int2 p)
{
    return predicted(p,float3(Model[0],Model[1],Model[2]),float3(Model[3],Model[4],Model[5]),
                     float3(Model[6],Model[7],Model[8]),Model[9]);
}

bool protectedPixel(int2 p)
{
    if (hasAge && Age.Load(int3(p/2,0))>=8) return true;
    if (hasMask && Hud.Load(int3(p,0))>0) return true;
    return false;
}

// Cache a two-texel apron around each tile. Re-project once per texel
// instead of once for every centre whose patch contains the texel.
groupshared float4 patchData[20*20];

[numthreads(16,16,1)]
void Vote(uint3 group:SV_GroupID, uint3 tid:SV_DispatchThreadID, uint lane:SV_GroupIndex)
{
    int2 p=tid.xy;
    bool valid=all(tid.xy < uint2(width,height));
    bool strong=Model[10]>=.55;
    bool retry=Model[11]==2;
    bool outside=valid && !inside(p+Flow.Load(int3(p,0)));
    // On a well-supported engine field skip whole tiles with no bad endpoint.
    if (lane==0) failed=0;
    GroupMemoryBarrierWithGroupSync();
    if (outside) InterlockedOr(failed,1);
    GroupMemoryBarrierWithGroupSync();
    if (strong && (retry || failed!=0))
    {
        [loop] for (uint k=lane;k<400;k+=256)
        {
            int2 q=clamp(int2(group.xy)*16+int2(k%20,k/20)-2,int2(0,0),int2(width,height)-1);
            float2 v=Flow.Load(int3(q,0)), m=project(q);
            float c=luma(Current.Load(int3(q,0)));
            float e=inside(q+m) ? abs(c-old(q+m)) : 1000;
            float r=inside(q+v) ? abs(c-old(q+v)) : 1000;
            patchData[k]=float4(c,e,r,any(m!=v)?1:0);
        }
    }
    GroupMemoryBarrierWithGroupSync();
    if (!valid) return;
    Accepted[p]=0;
    if (!strong || (!outside && !retry) || protectedPixel(p)) return;
    float2 v=Flow.Load(int3(p,0));
    if (!all(isfinite(v)) || (!outside && all(abs(v)<.75))) return;
    uint start=(lane/16)*20+lane%16;
    float4 mid=patchData[start+42];
    if (!mid.w || (outside ? mid.y>=20 : mid.y>mid.z+1)) return;
    float sum=0,sq=0,cost=0,rawCost=0,wins=0;
    [unroll] for (uint y=0;y<5;++y)
        [unroll] for (uint x=0;x<5;++x)
        {
            float4 d=patchData[start+y*20+x];
            sum+=d.x; sq+=d.x*d.x; cost+=d.y;
            rawCost+=d.z;
            wins+=(outside ? d.y<12 : d.y<d.z) ? 1 : 0;
        }
    // A single invalid colour score (1000) rejects that entire candidate.
    if (sq/25-(sum/25)*(sum/25)>9 && cost<300 && wins>14 &&
        (outside || (rawCost-cost>37.5 && cost<.75*rawCost)))
    {
        if (!outside)
        {
            [loop] for (uint row=0;row<5;row++)
                [loop] for (uint col=0;col<5;col++)
                    if (patchData[start+row*20+col].z>=1000) return;
        }
        Accepted[p]=1;
    }
}

// Only the XeFG guide sees this reconstruction. Preserve the SDK motion near a
// cut, on a still overlay, or when there is no supported local alternative.
float patchLoss(int2 p, float2 v)
{
    float2 q = p+v;
    if (any(q<1) || any(q>float2(width,height)-2)) return 1e5;
    float loss = 0;
    const int2 taps[5] = { int2(0,0), int2(1,0), int2(-1,0), int2(0,1), int2(0,-1) };
    [unroll] for (uint k=0; k<5; k++)
        loss += min(64.,abs(luma(Current.Load(int3(p+taps[k],0)))-old(q+taps[k])));
    return loss;
}

float2 expandBlock(int2 p, float2 raw)
{
    float2 pos = (p+.5)/8.-.5;
    int2 base = int2(floor(pos));
    float2 f = frac(pos);
    uint sw,sh;
    Sparse.GetDimensions(sw,sh);
    float3 centre = Current.Load(int3(p,0)).rgb;
    float2 total = 0;
    float weight = 0;
    float low = 1e6, high = 0;
    float2 minV = 65504, maxV = -65504;
    [unroll] for (int i=0; i<4; ++i)
    {
        int2 offset = int2(i&1,i>>1);
        int2 b = clamp(base+offset,0,int2(sw,sh)-1);
        int2 anchor = min(8*b+4,int2(width,height)-1);
        float3 diff = abs(Current.Load(int3(anchor,0)).rgb-centre)*255.;
        float distance = max(max(diff.r,diff.g),diff.b);
        low=min(low,distance);
        high=max(high,distance);
        float2 v = float2(Sparse.Load(int3(b,0)));
        minV=min(minV,v);
        maxV=max(maxV,v);
        float w = (offset.x ? f.x : 1-f.x)*(offset.y ? f.y : 1-f.y);
        w /= 1.+distance*distance/144.;
        total+=w*v;
        weight+=w;
    }
    if (low>20 || high<low+22 || all(maxV-minV<2) || weight<.055) return raw;
    float2 proposal = f16tof32(f32tof16(total/weight));
    if (all(abs(proposal-raw)<.5)) return raw;
    float cost = patchLoss(p,proposal);
    if (cost>=60) return raw;
    float priorCost = patchLoss(p,raw);
    return cost+12 < priorCost*.65 ? proposal : raw;
}

// Veto a separately moving layer even when the centre alone agrees by chance.
// Require support on both sides at two scales, using the camera to reproject
// each neighbour. If a coherent, different object flow explains a sample better,
// keep the engine vector. Never blend object and background velocities.
bool backgroundPatch(int2 p, float2 m)
{
    if (!inside(p+m) || abs(luma(Current.Load(int3(p,0))) - old(p+m)) > 8.) return false;
    const int2 axis[4] = {int2(-1,0),int2(1,0),int2(0,-1),int2(0,1)};
    uint agreeing=0, objectVotes=0;
    [loop] for (uint i=0; i<8; i++)
    {
        int2 x=p+axis[i%4]*(i<4 ? 5 : 12);
        if (!inside(x) || protectedPixel(x)) return false;
        float2 v=Flow.Load(int3(x,0)), camera=project(x);
        if (!inside(x+camera)) return false;
        float c=luma(Current.Load(int3(x,0)));
        float camError=abs(c-old(x+camera));
        if (camError<10.) ++agreeing;
        if (inside(x+v) && length(v-camera)>2.5 &&
            abs(c-old(x+v))+3. < camError) ++objectVotes;
    }
    return agreeing>=7 && objectVotes==0;
}

// Local reverse block match from the previous endpoint into the current image.
// The reverse answer is obtained from samples, never by negating the forward
// vector. Refuse repeating textures, occlusion and a round trip over one pixel.
bool roundTrip(int2 p, float2 m)
{
    float2 q=p+m;
    if (any(q<2) || any(q>float2(width,height)-3) ||
        any(p<10) || any(p>=int2(width,height)-10)) return false;
    const int2 taps[9] = {int2(0,0),int2(-2,0),int2(2,0),int2(0,-2),int2(0,2),
                          int2(-1,-1),int2(1,1),int2(1,-1),int2(-1,1)};
    float patch[9];
    float low=256., high=-1.;
    [unroll] for (uint j=0; j<9; j++)
    {
        float sampleValue=old(q+taps[j]);
        patch[j]=sampleValue;
        low=min(low,sampleValue);
        high=max(high,sampleValue);
    }
    if (high-low<12.) return false;
    float nearCost=1e6, farCost=1e6;
    [loop] for (int i=0; i<33; i++)
    {
        int2 d;
        if (i<25) d=int2(i%5-2,i/5-2);
        else d=taps[i-24]*4;
        float sum=0;
        [unroll] for (uint j=0; j<9; j++)
            sum+=min(48.,abs(patch[j]-luma(Current.Load(int3(p+d+taps[j],0)))));
        if (dot(float2(d),float2(d))<=1.) nearCost=min(nearCost,sum);
        else farCost=min(farCost,sum);
    }
    return nearCost<63. && nearCost+9.<.8*farCost;
}

[numthreads(8,8,1)]
void Select(uint3 tid:SV_DispatchThreadID)
{
    if (tid.x>=width || tid.y>=height) return;
    int2 p=tid.xy;
    float2 v=Flow.Load(int3(p,0));
    Output[p]=v;
    if (any(p<2) || any(p>=int2(width,height)-2) || protectedPixel(p)) return;
    if (all(abs(Current.Load(int3(p,0)).rgb-Previous.Load(int3(p,0)).rgb)<=2.01/255)) return;
    float2 chosen = v;
    if ((options & 2u) && !cut())
        chosen = expandBlock(p,v);
    if ((options & 28u) && Votes.Load(int3(p,0)))
    {
        bool consensus=true;
        [loop] for(int y=-2;y<=2;y++)
            [loop] for(int x=-2;x<=2;x++)
                if (!Votes.Load(int3(p+int2(x,y),0))) consensus=false;
        if (consensus)
        {
            float2 proposal=project(p);
            bool accept=true;
            [branch] if (options & 4u) accept=backgroundPatch(p,proposal);
            [branch] if (accept && (options & 8u)) accept=roundTrip(p,proposal);
            if (accept) chosen=proposal;
        }
    }
    if (any(chosen!=v))
    {
        Output[p]=chosen;
        Stats.InterlockedAdd(0,1);
    }
}
