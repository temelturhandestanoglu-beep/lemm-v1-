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
SamplerState LinearClamp : register(s0);
cbuffer Params : register(b0) { uint width, height, reset; float seed; uint f5, hasAge, hasMask, unused; }

groupshared float acc[64 * 16];
groupshared float3 rot[3];
groupshared float focal, prior;
groupshared uint failed;
static const float scales[8] = {32, 12, 5, 2, 1, .75, .75, 0};

void updateModel(bool retry, bool last)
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
    // The focal step and rotation step are coupled. Constrain the whole
    // update on a retry, then settle the rotation at the recovered focal.
    if (retry && last)
    {
        a[3]=a[8]=a[13]=a[15]=a[16]=a[17]=a[19]=0;
        a[18]=1;
    }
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
    if (retry) delta*=min(1.,.2/max(1e-6,abs(delta.w)));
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

void solve(uint lane, bool retry)
{
    if (lane==0)
    {
        rot[0]=float3(1,0,0); rot[1]=float3(0,1,0); rot[2]=float3(0,0,1);
        prior = seed;
        if (!retry && !reset && Model[10]>=.55 && isfinite(Model[9])) prior=Model[9];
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
            if (retry)
            {
                if (Model[16+idx*3+2]==0) continue;
                obs=float2(Model[16+idx*3],Model[17+idx*3]);
            }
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
            if (iteration!=7 && !failed) updateModel(retry,iteration==6);
            if (iteration==7)
            {
                float support=acc[0]+acc[1]+acc[2]+acc[3];
                if (min(min(acc[0],acc[1]),min(acc[2],acc[3]))<4 || support<32) failed=1;
                [unroll] for (uint j=0;j<3;j++)
                    [unroll] for (uint k=0;k<3;k++) Model[j*3+k]=rot[j][k];
                Model[9]=failed ? seed : focal;
                Model[10]=failed ? 0 : support/576.0;
                Model[11]=retry ? 2 : (Model[10]<.55 && acc[15]>288 ? 1 : 0);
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
    if (cut())
    {
        if (lane==0) { Model[9]=seed; Model[10]=0; Model[11]=0; }
        return;
    }
    solve(lane,false);
}

float luma(float4 rgb) { return dot(rgb.rgb,float3(.2126,.7152,.0722))*255; }
float old(float2 q) { return luma(Previous.SampleLevel(LinearClamp,(q+.5)/float2(width,height),0)); }

// Half resolution texels are box averages of four source pixels. There is no CPU
// proposal, frame readback or saved velocity. Search only on a weak, fast frame.
groupshared float refBlock[25];
groupshared float costs[64];
groupshared float2 shifts[64];
groupshared float2 origin;
groupshared float usable;
[numthreads(64,1,1)]
void Search(uint lane:SV_GroupIndex, uint3 block:SV_GroupID)
{
    if (Model[11]!=1) return;
    uint idx=block.x;
    float2 size=float2(width,height);
    float2 centre=floor(float2(samplePixel(idx))*.5)*2+1;
    if (lane==0) origin=0;
    if (lane<25)
    {
        float2 p=centre+(float2(lane%5,lane/5)-2)*4;
        refBlock[lane]=luma(Current.SampleLevel(LinearClamp,p/size,0));
    }
    GroupMemoryBarrierWithGroupSync();
    if (lane==0)
    {
        float lo=255,hi=0;
        [unroll] for(uint i=0;i<25;i++){lo=min(lo,refBlock[i]);hi=max(hi,refBlock[i]);}
        usable=hi-lo>12 ? 1 : 0;
    }
    GroupMemoryBarrierWithGroupSync();
    // A coarse two-dimensional scan followed by shorter and subpixel steps.
    // All coordinates except texture lookups are in half-resolution pixels.
    [loop] for (uint level=0;level<6;++level)
    {
        const float stepSize=8.0/float(1u<<level);
        uint diameter=level==0 ? 33 : 5;
        float best=1e8;
        float2 win=0;
        [loop] for (uint j=lane;j<diameter*diameter;j+=64)
        {
            float2 shift=origin+(float2(j%diameter,j/diameter)-float(diameter/2))*stepSize;
            float2 dst=centre+2*shift;
            if (usable==0 || any(dst<9) || any(dst>=size-9)) continue;
            float sum=0;
            [loop] for (uint k=0;k<25;k+=(level==0?2:1))
            {
                float2 q=dst+(float2(k%5,k/5)-2)*4;
                sum+=abs(luma(Previous.SampleLevel(LinearClamp,q/size,0))-refBlock[k]);
            }
            sum+=.001*length(shift);
            if (sum<best) {best=sum;win=shift;}
        }
        costs[lane]=best; shifts[lane]=win;
        GroupMemoryBarrierWithGroupSync();
        [unroll] for (uint stride=32;stride>0;stride>>=1)
        {
            if (lane<stride && costs[min(63u,lane+stride)]<costs[lane])
            {
                costs[lane]=costs[lane+stride]; shifts[lane]=shifts[lane+stride];
            }
            GroupMemoryBarrierWithGroupSync();
        }
        if (lane==0) origin=shifts[0];
        GroupMemoryBarrierWithGroupSync();
    }
    if (lane==0)
    {
        Model[16+idx*3]=2*origin.x; Model[17+idx*3]=2*origin.y;
        Model[18+idx*3]=costs[0]<300 ? 1 : 0;
    }
}

[numthreads(64,1,1)]
void Refit(uint lane:SV_GroupIndex)
{
    if (Model[11]!=1) return;
    // A flat pan has no observable focal length. Try a translation only
    // when a supermajority of all samples agree to half a full pixel.
    // The nine independent seeds are from the current pair, never history.
    if (lane<9)
    {
        uint base=16+3*(uint((lane/3)*6+3)*32+(lane%3)*10+5);
        float2 shift=float2(Model[base],Model[base+1]);
        float n=0;
        if (Model[base+2]!=0)
        {
            [loop] for (uint i=16;i<16+576*3;i+=3)
            {
                float2 d=float2(Model[i],Model[i+1])-shift;
                if (Model[i+2]!=0 && dot(d,d)<=.25) ++n;
            }
        }
        costs[lane]=n;
        shifts[lane]=shift;
    }
    GroupMemoryBarrierWithGroupSync();
    if (lane==0)
    {
        uint best=0;
        [unroll] for (uint k=1;k<9;k++) if (costs[k]>costs[best]) best=k;
        usable=costs[best]/576.;
        origin=shifts[best];
    }
    GroupMemoryBarrierWithGroupSync();
    if (usable<.75) solve(lane,true);
    else if (lane==0)
    {
        Model[0]=Model[4]=Model[8]=1;
        Model[1]=Model[3]=Model[6]=Model[7]=0;
        Model[2]=origin.x/seed;
        Model[5]=origin.y/seed;
        Model[9]=seed;
        Model[10]=usable;
        Model[11]=2;
    }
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

bool eligible(int2 p)
{
    if (Model[10]<.55 || protectedPixel(p)) return false;
    float2 v=Flow.Load(int3(p,0));
    if (!all(isfinite(v))) return false;
    bool edge=!inside(p+v);
    if (!edge && (Model[11]!=2 || all(abs(v)<.75))) return false;
    float2 m=project(p);
    if (!inside(p+m) || all(v==m)) return false;
    float sum=0,sq=0,cost=0,rawCost=0,wins=0;
    [loop] for(int y=-2;y<=2;++y)
        [loop] for(int x=-2;x<=2;++x)
        {
            int2 q=clamp(p+int2(x,y),int2(0,0),int2(width,height)-1);
            float2 dst=q+project(q);
            if (!inside(dst)) return false;
            float cur=luma(Current.Load(int3(q,0)));
            float e=abs(cur-old(dst));
            if (edge)
            {
                if (x==0 && y==0 && e>=20) return false;
                wins+=e<12 ? 1 : 0;
            }
            else
            {
                float2 src=q+Flow.Load(int3(q,0));
                if (!inside(src)) return false;
                float r=abs(cur-old(src));
                if (x==0 && y==0 && e>r+1) return false;
                wins+=e<r ? 1 : 0;
                rawCost+=r;
            }
            sum+=cur; sq+=cur*cur; cost+=e;
        }
    return sq/25-(sum/25)*(sum/25)>9 && cost<300 && wins>14 &&
           (edge || (rawCost-cost>37.5 && cost<.75*rawCost));
}

[numthreads(8,8,1)]
void Vote(uint3 tid:SV_DispatchThreadID)
{
    if (tid.x<width && tid.y<height) Accepted[tid.xy]=eligible(tid.xy)?1:0;
}

[numthreads(8,8,1)]
void Select(uint3 tid:SV_DispatchThreadID)
{
    if (tid.x>=width || tid.y>=height) return;
    int2 p=tid.xy;
    float2 v=Flow.Load(int3(p,0));
    Output[p]=v;
    if (!Votes.Load(int3(p,0))) return;
    // Protect unmoving overlays even without a separate HUD plane. The 5x5
    // consensus is on proposals, not on the post-selection colour veto.
    if (all(abs(Current.Load(int3(p,0)).rgb-Previous.Load(int3(p,0)).rgb)<=2.01/255)) return;
    if (any(p<2) || any(p>=int2(width,height)-2)) return;
    [loop] for(int y=-2;y<=2;y++)
        [loop] for(int x=-2;x<=2;x++)
            if (!Votes.Load(int3(p+int2(x,y),0))) return;
    Output[p]=project(p);
    Stats.InterlockedAdd(0,1);
}
