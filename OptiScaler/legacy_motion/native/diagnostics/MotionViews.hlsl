// Same-list diagnostic draw. Values are pixels/frame (motion), unitless (confidence/rejection),
// raw device depth, the detector's UINT bit, or hexadecimal FrameIdentity fields.
cbuffer Args : register(b0) {
    uint width, height, view, available;
    uint2 session, renderFrame;
    uint2 present, generation;
    uint viewport, cutTexel, cutBit, unused;
    uint2 fieldOrigin,fieldExtent;
    float2 motionScale;
    uint cutKnown,cutValue;
};
Texture2D<float4> field : register(t0);
Texture2D<float4> picture : register(t1);
Texture2D<uint> cut : register(t2);
RWTexture2D<float4> preview : register(u0);
static const uint glyphs[] = {0x7b6fu,0x74b2u,0x79cfu,0x73cfu,0x13edu,0x73e7u,0x7be7u,0x124fu,0x7befu,0x73efu,0x5beau,0x6baeu,0x7927u,0x6b6eu,0x79a7u,0x49a7u,0x5baeu,0x73e7u,0x2b6du,0x7b6du,0x24adu,0x49aeu,0x5b6fu,0x7b6fu,0x5badu,0x7924u,0x7b67u,0x2482u};
bool ink(uint glyph, uint2 xy) {
    return xy.x<3 && xy.y<5 && ((glyphs[glyph]>>(3*xy.y+2-xy.x))&1)!=0;
}
bool identityInk(uint2 p) {
    uint row=p.y/7, col=p.x/4;
    if (row>=5 || col>17 || col==1) return false;
    uint2 xy=uint2(p.x%4,p.y%7);
    if(col==0) {
        uint labels[]={17,16,21,26,18}; // S,R,P,G,V
        return ink(labels[row],xy);
    }
    // No downstream Present attempt has been bound yet. Draw dashes, not a manufactured ID.
    if(row==2 && all(present==0))return xy.x<3 && xy.y==2;
    uint2 word=row==0?session:row==1?renderFrame:row==2?present:row==3?generation:uint2(viewport,0);
    uint digit=17-col;
    return ink(((digit>=8?word.y:word.x)>>(4*(digit%8)))&15u,xy);
}
bool missingInk(uint2 p) {
    uint letters[]={18,14,16,27,25,20,23,24}; // VERI YOK
    uint c=p.x/4;return p.y<5 && c<8 && c!=4 && ink(letters[min(c,7u)],uint2(p.x%4,p.y));
}
[numthreads(8,8,1)]
void main(uint3 id:SV_DispatchThreadID) {
    uint2 p=id.xy;
    if (p.x>=width || p.y>=height) return;
    uint scale=max(1u,min(width/120,height/40));
    uint2 label=p/scale;
    float3 rgb=0;
    if(available==0) rgb=missingInk(label)?float3(1,0.84,0.3):float3(0.09,0.09,0.09);
    else if(view==5) {
        uint value=cutKnown!=0 ? cutValue*cutBit : cut.Load(int3(cutTexel,0,0));
        rgb=(value&cutBit)!=0?float3(1,0.16,0.07):float3(0.04,0.18,0.10);
    } else if(view==6) {
        uint bw,bh;picture.GetDimensions(bw,bh);
        rgb=picture.Load(int3(min(p*uint2(bw,bh)/uint2(width,height),uint2(bw-1,bh-1)),0)).rgb;
        if(label.x<73 && label.y<35)rgb=identityInk(label)?float3(1,1,1):rgb*0.25;
    } else {
        uint fw,fh;field.GetDimensions(fw,fh);
        uint2 extent=all(fieldExtent!=0)?fieldExtent:uint2(fw,fh);
        uint2 at=min(fieldOrigin+min(p*extent/uint2(width,height),extent-1),uint2(fw-1,fh-1));
        float4 v=field.Load(int3(at,0));
        if(view<2) {
            v.xy*=motionScale;
            float speed=length(v.xy);
            rgb=float3(0.5+0.5*v.xy/max(speed,1e-5),1.0)*saturate(speed/16.0);
        } else if(view==2) rgb=saturate(v.w).xxx;
        else rgb=saturate(v.x).xxx;
        if(!all(isfinite(v)))rgb=float3(1,0,1);
    }
    preview[p]=float4(rgb,1);
}
