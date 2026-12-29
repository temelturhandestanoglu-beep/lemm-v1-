// Lab only. No changes to Sade, network memory, temporal history or output guide.
// At both look consumers read a consistent edited surface before computing moments.
float3 Source223(int2 q) { return Proxy.Load(int3(clamp(q,0,int2(NrSize)-1),0)).rgb; }
float3 Made223(int2 q) { return Neural.Load(int3(clamp(q,0,int2(NrSize)-1),0)).rgb; }
bool In223(int2 q) { return all(q>=0) && all(q<int2(NrSize)); }

float3 CleanEdit223(int2 p) {
  float3 n=Made223(p);
  if ((Flags & (256u | kFlagTemporal))!=256u || Halo<=0 || HaloBright<=0) return n;
  float3 s=Source223(p);
  if (dot(n-s,kW)<.025) return n;
  float3 voted=n;
  bool found=false;
  [loop] for (int axis=0;axis<4;++axis) {
    int2 v=axis==0 ? int2(1,0) : axis==1 ? int2(-1,0) : axis==2 ? int2(0,1) : int2(0,-1);
    int2 side=int2(-v.y,v.x);
    int reach=16;
    int2 farPoint=p-reach*v;
    if (!In223(farPoint-2*v) || any(Source223(farPoint)!=s)) continue;
    float3 edit=Made223(farPoint);
    float3 lift=n-edit;
    if (any(lift<.012) || min(lift.r,min(lift.g,lift.b))<.50*dot(lift,kW)) continue;
    // Do not cross an intervening feature to obtain a matching colour.
    bool valid=all(Made223(farPoint-2*v)==edit);
    [loop] for (int i=1;i<=reach+2 && valid;++i) {
      int2 z=p-i*v;
      valid=all(Source223(z)==s) && all(Made223(z)>=edit);
    }
    if (!valid) continue;
    int2 other=p+v;
    [loop] for (int j=1;j<reach && In223(other) && all(Source223(other)==s);++j) other+=v;
    if (!In223(other) || abs(dot(Source223(other)-s,kW))<.14) continue;
    bool repeatEdit=false, repeatLight=false;
    [unroll] for(int k=-1;k<=1;k+=2) {
      int2 a=farPoint+k*side;
      int2 b=p+k*side;
      if(In223(a) && all(Source223(a)==s) && all(Made223(a)==edit)) repeatEdit=true;
      // A sloped or curved edge need not recur at exactly the same column.
      // Accept only a tangent supported by the original proxy material.
      [unroll] for(int offset=-2;offset<=2;++offset) {
        int2 t=b+offset*v;
        if(In223(t) && all(Source223(t)==s) && all(Made223(t)-edit>.30*lift)) repeatLight=true;
      }
    }
    if(!repeatEdit || !repeatLight) continue;
    if(found && any(voted!=edit)) return n;
    found=true;
    voted=edit;
  }
  return voted;
}
