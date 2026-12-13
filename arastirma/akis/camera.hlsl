// Offline compute prototype. One group fits the CURRENT motion field. Only focal length persists.
// t0 and t1/t2 are the engine output and the two unprocessed SDR inputs.
Texture2D<float2> Flow : register(t0);
Texture2D<float4> Current : register(t1);
Texture2D<float4> Previous : register(t2);
RWStructuredBuffer<float> Model : register(u0);
RWTexture2D<float2> Output : register(u1);
cbuffer Params : register(b0) { uint width, height, reset; float seed; }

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

[numthreads(64,1,1)]
void Fit(uint lane:SV_GroupIndex)
{
    if (lane==0)
    {
        rot[0]=float3(1,0,0); rot[1]=float3(0,1,0); rot[2]=float3(0,0,1);
        prior = seed;
        if (!reset && Model[10]>0 && isfinite(Model[9])) prior=Model[9];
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
            uint2 pix = uint2(((idx%32)*2+1)*width/64,((idx/32)*2+1)*height/36);
            float2 obs=Flow.Load(int3(pix,0));
            if (!all(isfinite(obs))) continue;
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
float previousLuma(float2 p)
{
    int2 i=min((int2)p,int2(width,height)-2);
    float2 uv=p-i;
    float a=Previous.Load(int3(i,0)).r, b=Previous.Load(int3(i+int2(1,0),0)).r;
    float c=Previous.Load(int3(i+int2(0,1),0)).r, d=Previous.Load(int3(i+1,0)).r;
    return lerp(lerp(a,b,uv.x),lerp(c,d,uv.x),uv.y)*255;
}

// Frozen sparse_rescue criteria. No history of choices, no fusion with valid vectors.
[numthreads(8,8,1)]
void Select(uint3 id:SV_DispatchThreadID)
{
    if (id.x>=width || id.y>=height) return;
    int2 p=id.xy;
    float2 raw=Flow.Load(int3(p,0));
    Output[p]=raw;
    if (inside(p+raw) || Model[10]<.55) return;
    float3 a=float3(Model[0],Model[1],Model[2]),b=float3(Model[3],Model[4],Model[5]);
    float3 c=float3(Model[6],Model[7],Model[8]);
    float f=Model[9], sum=0, sq=0, cost=0, wins=0;
    float2 candidate=0;
    [loop] for (int y=-2;y<=2;y++)
        [loop] for (int x=-2;x<=2;x++)
        {
            int2 q=clamp(p+int2(x,y),int2(0,0),int2(width,height)-1);
            float2 m=predicted(q,a,b,c,f);
            float2 dst=q+m;
            if (!inside(dst)) return;
            float cur=round(255*Current.Load(int3(q,0)).r);
            float e=abs(cur-previousLuma(dst));
            if (x==0 && y==0)
            {
                if (e>=20) return;
                candidate=m;
            }
            sum+=cur; sq+=cur*cur; cost+=e; wins+=e<12?1:0;
        }
    if (sq/25-(sum/25)*(sum/25)>9 && cost<300 && wins>14) Output[p]=candidate;
}
