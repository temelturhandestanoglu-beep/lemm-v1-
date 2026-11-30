// Three full-resolution GPU stages. Statistics reduce to a tiny source-colour
// palette; the image and the network NEVER run at a reduced resolution.
#include "NrColourGuardPalette.h"
Texture2D<float4> sourcePicture : register(t0);
Texture2D<float4> modelPicture : register(t1);
RWTexture2D<float4> composed : register(u0);
RWStructuredBuffer<float4> state : register(u1); // 25 anchored bins + metadata + current correction
RWStructuredBuffer<float4> statistics : register(u2);
cbuffer Parameters : register(b0) {
    uint width,height,tilesX,captureToken;
    uint epoch,resetReference;float correctionLimit;float elapsed;
    float chromaFidelity;
}
cbuffer ModelAdmission : register(b1) {uint modelAdmitted;}
#define NCG_BANKS 4
#define NCG_BANK_META 200
#define NCG_CANDIDATE 204
#define NCG_META 254
#define NCG_SHIFT 255
#define NCG_CALIB 256
#define NCG_CLOCK 257
#define NCG_TONE_SAMPLES 258
#define NCG_TONE_BUCKETS 16
#define NCG_TONE_INTERVAL .05f
groupshared int counters[NCG_BINS*8];
groupshared NcgBin currentBins[NCG_BINS];
groupshared NcgBin anchorBins[NCG_BINS];
NcgColour Colour(float4 x){NcgColour c={x.r,x.g,x.b,x.a};return c;}
NcgBin Unpack(float4 a,float4 b){NcgBin v={a.x,a.y,a.z,a.w,b.x,b.y,b.z,b.w};return v;}
void Observe(uint2 p){
    if(p.x>=width||p.y>=height)return;
    NcgColour s=Colour(sourcePicture.Load(int3(p,0))),n=Colour(modelPicture.Load(int3(p,0)));
    if(!NcgValidColour(s)||!NcgValidColour(n))return;
    s.r=NcgDecode(s.r);s.g=NcgDecode(s.g);s.b=NcgDecode(s.b);
    n.r=NcgDecode(n.r);n.g=NcgDecode(n.g);n.b=NcgDecode(n.b);
    float low=min(min(s.r,min(s.g,s.b)),min(n.r,min(n.g,n.b)));
    float high=max(max(s.r,max(s.g,s.b)),max(n.r,max(n.g,n.b)));
    if(low<.002f||high>.98f)return; // dark, missing channels, clipping, HDR
    float sx=log2(s.r/s.g),sy=log2(s.b/s.g);
    float x=log2(n.r/n.g)-sx,y=log2(n.b/n.g)-sy;
    if(abs(x)>2.f||abs(y)>2.f||abs(log2(NcgLuma(n)/NcgLuma(s)))>4.f)return;
    int k=NcgIndex(sx,sy)*8;
    InterlockedAdd(counters[k],1);
    InterlockedAdd(counters[k+1],int(round(x*4096.f)));
    InterlockedAdd(counters[k+2],int(round(y*4096.f)));
    InterlockedAdd(counters[k+3],int(round((x*x+y*y)*4096.f)));
    InterlockedAdd(counters[k+4],int(round(sx*4096.f)));
    InterlockedAdd(counters[k+5],int(round(sy*4096.f)));
    InterlockedAdd(counters[k+6],int(round(log2(NcgLuma(s))*4096.f)));
    InterlockedAdd(counters[k+7],int(round((sx*sx+sy*sy)*4096.f)));
}
[numthreads(16,16,1)]
void Tiles(uint3 group:SV_GroupID,uint3 tid:SV_GroupThreadID,uint index:SV_GroupIndex){
    if(modelAdmitted==0)return;
    if(index<NCG_BINS*8)counters[index]=0;
    GroupMemoryBarrierWithGroupSync();
    uint2 base=group.xy*32+tid.xy*2;
    Observe(base);Observe(base+uint2(1,0));Observe(base+uint2(0,1));Observe(base+uint2(1,1));
    GroupMemoryBarrierWithGroupSync();
    if(index<NCG_BINS){uint k=index*8,t=(group.y*tilesX+group.x)*NCG_BINS*2+index*2;
        statistics[t]=float4(float(counters[k]),float(counters[k+1])/4096.f,float(counters[k+2])/4096.f,float(counters[k+3])/4096.f);
        statistics[t+1]=float4(counters[k+4],counters[k+5],counters[k+6],counters[k+7])/4096.f;
    }
}
void SavePalette(uint base){
    for(int i=0;i<NCG_BINS;++i){NcgBin v=currentBins[i];
        state[base+i*2]=float4(v.count,v.x,v.y,v.variance);
        state[base+i*2+1]=float4(v.sx,v.sy,v.luma,v.sourceVariance);
    }
}
void LoadPalette(uint base){
    for(int i=0;i<NCG_BINS;++i)anchorBins[i]=Unpack(state[base+i*2],state[base+i*2+1]);
}
[numthreads(32,1,1)]
void Reduce(uint index:SV_GroupIndex){
    if(modelAdmitted==0)return;
    if(index<NCG_BINS){
        float4 a=0,b=0;uint tiles=tilesX*((height+31)/32);
        for(uint t=0;t<tiles;++t){uint k=t*NCG_BINS*2+index*2;a+=statistics[k];b+=statistics[k+1];}
        float count=a.x;
        if(count>0){a.yzw/=count;b/=count;a.w=max(0.f,a.w-a.y*a.y-a.z*a.z);b.w=max(0.f,b.w-b.x*b.x-b.y*b.y);}
        currentBins[index]=Unpack(a,b);
    }
    GroupMemoryBarrierWithGroupSync();
    if(index!=0)return;
    uint4 meta=uint4(0,0,0,0),clock=uint4(0,0,0,0);
    float4 calibration=0;
    bool reset=(resetReference&1u)!=0,manualLock=(resetReference&2u)!=0;
    if(!reset){meta=asuint(state[NCG_META]);clock=asuint(state[NCG_CLOCK]);calibration=state[NCG_CALIB];}
    if(reset||meta.x!=epoch){
        meta=uint4(epoch,0,0,0);clock=uint4(0,0,0,0);calibration=0;
        for(uint clearBank=0;clearBank<NCG_BANKS;++clearBank)state[NCG_BANK_META+clearBank]=asfloat(uint4(0,0,0,0));
    }
    clock.x++; // GPU submissions only, never CPU recordings that were abandoned.
    float pixels=float(width)*float(height),dt=clamp(elapsed,0.f,.1f);
    NcgEstimate shift={0,0,0,0},previous={0,0,0,0};uint selected=NCG_BANKS;
    // Hysteresis: keep a qualified active reference even when another palette
    // also matches. Never pick the anchor merely requiring the smallest edit.
    if(clock.y>0&&clock.y<=NCG_BANKS){uint active=clock.y-1;
        if(asuint(state[NCG_BANK_META+active]).x!=0){LoadPalette(active*50);shift=NcgCompare(anchorBins,currentBins,pixels,correctionLimit);
            previous=shift;if(shift.confidence>=.8f)selected=active;}
    }
    if(selected==NCG_BANKS){shift.x=0;shift.y=0;shift.confidence=0;
        for(uint bank=0;bank<NCG_BANKS;++bank){
            if(asuint(state[NCG_BANK_META+bank]).x==0)continue;
            LoadPalette(bank*50);NcgEstimate candidate=NcgCompare(anchorBins,currentBins,pixels,correctionLimit);
            if(candidate.confidence>shift.confidence){shift=candidate;selected=bank;}
        }
        if(shift.confidence<.8f){
            // Confidence attenuates the cast continuously; the .8 threshold is
            // for anchor selection, never a discontinuous on/off colour step.
            if(previous.confidence>0.f)shift=previous;
            selected=NCG_BANKS;
        }
    }
    bool currentValid=NcgReferenceValid(currentBins,pixels);
    if(currentValid){clock.z++;clock.w=asuint(asfloat(clock.w)+dt);}
    else{clock.z=0;clock.w=asuint(0.f);}
    uint bankCount=0,replace=NCG_BANKS,oldest=0xffffffff;
    for(uint scan=0;scan<NCG_BANKS;++scan){uint4 v=asuint(state[NCG_BANK_META+scan]);
        if(v.x!=0){bankCount++;if(replace==NCG_BANKS&&v.y<oldest){oldest=v.y;}}
        else if(replace==NCG_BANKS)replace=scan;
    }
    if(replace==NCG_BANKS)for(uint lru=0;lru<NCG_BANKS;++lru){uint4 v=asuint(state[NCG_BANK_META+lru]);if(v.y==oldest&&lru!=selected){replace=lru;break;}}
    bool accept=false;
    if(captureToken!=0){
        meta.y=captureToken;meta.z=currentValid?1:2;
        accept=currentValid;
        if(selected<NCG_BANKS)replace=selected; // Optional explicit preferred-tone override.
        if(manualLock&&accept){
            // The explicit accepted reference is the only manual anchor. A
            // rejected capture must leave the previous preferred tone intact.
            replace=0;bankCount=0;
            for(uint clearManual=0;clearManual<NCG_BANKS;++clearManual)
                state[NCG_BANK_META+clearManual]=asfloat(uint4(0,0,0,0));
        }
        calibration=0;
    }else if(manualLock||selected<NCG_BANKS){calibration=0;}
    else{
        // Weak but real overlap is not permission to relearn a camera cast.
        // Only prolonged absence of useful evidence can add a new reference.
        calibration.z=shift.confidence>.05f?0.f:calibration.z+dt;
        // Brief eligibility warm-up ignores initial NR settling without adding
        // model passes and without requiring the camera to stop moving.
        if(!currentValid||(bankCount==0&&(clock.z<8||asfloat(clock.w)<.25f))){calibration.x=0;calibration.y=0;calibration.w=0;}
        else{
            bool coherent=false;NcgEstimate variation={0,0,0,0};
            if(calibration.w!=0){LoadPalette(NCG_CANDIDATE);variation=NcgCompare(anchorBins,currentBins,pixels,2.f);
                // Compare SHAPE after removing the coherent common cast; a pan
                // itself must not prevent calibration. Gate on raw movement,
                // before confidence weighting or correction-limit clamping.
                coherent=variation.confidence>=.99f&&variation.rawExtent<=1.5f;
            }
            if(!coherent){SavePalette(NCG_CANDIDATE);calibration.x=1;calibration.y=0;calibration.w=1;
                for(uint bucket=0;bucket<NCG_TONE_BUCKETS;++bucket)state[NCG_TONE_SAMPLES+bucket]=0;
            }else{
                calibration.x+=1;
                // Integrate duration, not frame count. Each completed 50 ms
                // interval contributes ONE vote, including gaps crossing buckets.
                // The first palette supplies shape, never an unconditional tone.
                float remaining=dt;float2 tone=float2(variation.x,variation.y)/variation.confidence;
                for(uint piece=0;piece<3&&remaining>0.f&&calibration.y<.8f;++piece){
                    uint bucket=min(NCG_TONE_BUCKETS-1,uint((calibration.y+.000001f)/NCG_TONE_INTERVAL));
                    float end=float(bucket+1)*NCG_TONE_INTERVAL;
                    float duration=min(remaining,max(0.f,end-calibration.y));
                    state[NCG_TONE_SAMPLES+bucket]+=float4(tone*duration,duration,0);
                    remaining-=duration;calibration.y+=duration;
                    if(end-calibration.y<.000001f)calibration.y=end;
                }
            }
            // Do not learn a passing sky view. A new scene needs prolonged loss
            // of ALL retained references plus stable source-conditioned evidence.
            accept=calibration.x>=12&&calibration.y>=.8f&&(bankCount==0||calibration.z>=3.f);
        }
    }
    if(accept&&replace<NCG_BANKS){
        // Accepted palette is immutable until explicit recapture or bounded LRU
        // replacement after a prolonged unsupported scene. Returning pans retain
        // their old anchor rather than slowly training it toward the cast.
        if(captureToken!=0)SavePalette(replace*50);
        else{
            float tx[NCG_BINS],ty[NCG_BINS];
            for(uint sample=0;sample<NCG_TONE_BUCKETS;++sample){float4 v=state[NCG_TONE_SAMPLES+sample];
                tx[sample]=v.x/max(v.z,.000001f);ty[sample]=v.y/max(v.z,.000001f);}
            float2 representative=float2(NcgMedian(tx,NCG_TONE_BUCKETS),NcgMedian(ty,NCG_TONE_BUCKETS));
            for(uint saved=0;saved<NCG_BINS;++saved){float4 a=state[NCG_CANDIDATE+saved*2];
                a.yz+=representative;state[replace*50+saved*2]=a;
                state[replace*50+saved*2+1]=state[NCG_CANDIDATE+saved*2+1];}
        }
        state[NCG_BANK_META+replace]=asfloat(uint4(1,clock.x,0,0));
        if(bankCount<NCG_BANKS&&asuint(meta.w)<NCG_BANKS)bankCount=min(NCG_BANKS,bankCount+1);
        selected=replace;LoadPalette(replace*50);shift=NcgCompare(anchorBins,currentBins,pixels,correctionLimit);calibration=0;meta.z=1;
    }
    if(selected<NCG_BANKS){uint4 v=asuint(state[NCG_BANK_META+selected]);v.y=clock.x;state[NCG_BANK_META+selected]=asfloat(v);clock.y=selected+1;}
    // Keep prior active index during a low-confidence view, so returning to the
    // same palette selects it before trying other bank entries.
    meta.w=0;for(uint number=0;number<NCG_BANKS;++number)if(asuint(state[NCG_BANK_META+number]).x!=0)meta.w++;
    if(meta.z!=2)meta.z=meta.w?1:3;
    state[NCG_META]=asfloat(meta);state[NCG_SHIFT]=float4(shift.x,shift.y,shift.confidence,0);
    state[NCG_CALIB]=calibration;state[NCG_CLOCK]=asfloat(clock);
}
[numthreads(8,8,1)]
void Apply(uint3 id:SV_DispatchThreadID){
    if(id.x>=width||id.y>=height)return;
    NcgColour model=Colour(modelPicture.Load(int3(id.xy,0)));
    if(modelAdmitted==0){composed[id.xy]=float4(model.r,model.g,model.b,model.a);return;}
    float4 v=state[NCG_SHIFT];NcgEstimate shift={v.x,v.y,v.z,0};
    NcgColour result=NcgCorrect(model,shift);
    if(chromaFidelity>0.f)result=NcgChromaFidelity(result,Colour(sourcePicture.Load(int3(id.xy,0))),chromaFidelity);
    composed[id.xy]=float4(result.r,result.g,result.b,result.a);
}
