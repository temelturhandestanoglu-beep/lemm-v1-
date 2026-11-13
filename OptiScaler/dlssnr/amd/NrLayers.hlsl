#include "NrLayersCore.h"
cbuffer Params:register(b0){uint width,height;float strength;uint reserved;};
Texture2D<float4> Original:register(t0);
Texture2D<float4> Hudless:register(t1);
Texture2D<float4> Model:register(t2);
RWTexture2D<float4> Output:register(u0);
[numthreads(8,8,1)]
void CSMain(uint3 at:SV_DispatchThreadID){
 if(at.x>=width||at.y>=height)return;
 float4 o=Original.Load(int3(at.xy,0)),h=Hudless.Load(int3(at.xy,0)),n=Model.Load(int3(at.xy,0));
 // A HUD pixel keeps ALL original channels, including transparent text edges.
 bool keep=any(abs(o.rgb-h.rgb)>1.0/1024.0)||!Finite(n.r)||!Finite(n.g)||!Finite(n.b)||!Finite(h.r)||!Finite(h.g)||!Finite(h.b);
 Output[at.xy]=keep?o:float4(n.rgb,o.a);
}
