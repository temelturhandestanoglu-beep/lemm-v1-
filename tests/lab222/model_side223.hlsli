// Diagnostic look_compose candidate. The caller supplies only look textures,
// an explicit Dual bit and the original band witnesses. Never sample LookOutput.
float3 Proxy223(int2 p) { return Proxy.Load(int3(p,0)).rgb; }
float3 Answer223(int2 p) { return Neural.Load(int3(p,0)).rgb; }
bool Valid223(int2 p) { return all(p>=0) && all(p<int2(NrSize)); }
bool Similar223(float3 p, float3 q) { return all(abs(p-q)<1.5/255.0); }

// The far-side estimate must recur on the same surface and along the edge.
// Fail closed at another material transition or a nonstationary colour edit.
bool Stable223(int2 p, int2 across, int2 along, float3 surface) {
  if (!Valid223(p) || !Valid223(p+across*2) || !Similar223(Proxy223(p),surface)) return false;
  float3 value = Answer223(p);
  if (!Similar223(Proxy223(p+across*2),surface) || !Similar223(Answer223(p+across*2),value)) return false;
  int votes = 0;
  [unroll] for (int k=-1; k<=1; k+=2) {
    int2 n = p+along*(2*k);
    if (Valid223(n)) {
      if (!Similar223(Proxy223(n),surface) || !Similar223(Answer223(n),value)) return false;
      ++votes;
    }
  }
  return votes!=0;
}

bool Added223(int2 p, int2 farPoint, int2 tangent) {
  float3 edit = Answer223(farPoint)-Proxy223(farPoint);
  float3 surface = Proxy223(p);
  float3 surplus = Answer223(p)-surface-edit;
  float lift = dot(kW,surplus);
  if (lift<.025 || any(surplus<.50*lift)) return false;
  [unroll] for (int signT=-1; signT<=1; signT+=2) {
    int2 q=p+signT*tangent;
    if (Valid223(q) && Similar223(Proxy223(q),surface)
        && all(Answer223(q)-surface-edit>.30*lift)) return true;
  }
  return false;
}

// Response at the near material of a guided box spanning two locally uniform
// surfaces. f is the fraction on the other side. With log intensity difference
// d, the retained fraction of the opposite *edit* is f*eps/(eps+d²*f*(1-f)).
// Integrate only crossing boxes. Entirely near and far boxes have weights 0 and 1.
float Mix223(int centre, int edge, int extent, bool forward, int window, float contrast2) {
  int r=int(Radius);
  int low=max(0,centre-window), high=min((extent-1)/2,centre+window);
  int left=edge/2-r, right=(edge+1)/2+r;
  float sum=forward ? max(0,high-max(low,right)+1) : max(0,min(high+1,left)-low);
  [loop] for (int i=max(low,left); i<=min(right-1,high); ++i) {
    int a=max(0,2*(i-r)), b=min(extent,2*(i+r+1));
    float f=saturate(float(b-edge)/float(b-a));
    if (!forward) f=1.0-f;
    sum+=f*GfEps/(GfEps+contrast2*f*(1.0-f));
  }
  return sum/float(high-low+1);
}

float3 SurfaceEdit223(int2 p, float3 shown, float peak, float trough) {
  float3 surface=Proxy223(p);
  if (dot(kW,shown-surface)<=0.0 || (Flags & kFlagTemporal)!=0u) return shown;
  int reach=clamp(int(MinRadius)*2+2,8,18);
  int2 last=int2(NrSize)-1;
  [loop] for (int axis=0; axis<4; ++axis) {
    int2 ray=axis==0 ? int2(1,0) : axis==1 ? int2(-1,0) : axis==2 ? int2(0,1) : int2(0,-1);
    int2 tangent=int2(-ray.y,ray.x);
    if (abs(dot(kW,Proxy223(clamp(p+ray*reach,0,last))-surface))<.14) continue;
    int2 other=p+ray;
    [loop] for (int i=1; i<reach && Similar223(Proxy223(other),surface); ++i) other+=ray;
    if (!Valid223(other)) continue;
    float3 across=Proxy223(other);
    if (abs(dot(kW,across-surface))<.14) continue;
    int2 nearPixel=other-ray;
    int2 a=nearPixel-reach*ray, b=other+reach*ray;
    if (!Stable223(a,-ray,tangent,surface) || !Stable223(b,ray,tangent,across)) continue;
    if (!Added223(nearPixel,a,tangent) && !Added223(other,b,tangent)) continue;
    // Estimate what the clean profile would have produced at this coordinate,
    // retaining its existing bilateral lift. This is not a clamp to game RGB.
    Edit local=ReadEdit(a);
    Edit farEdit=ReadEdit(b);
    bool forward=(axis & 1)==0;
    int edge=axis<2 ? other.x : other.y;
    if (!forward) ++edge;
    int extent=axis<2 ? int(NrSize.x) : int(NrSize.y);
    float pos=max(0.0,(float(axis<2 ? p.x : p.y)-.5)*.5);
    int q=int(floor(pos));
    float d=local.I-farEdit.I;
    float2 weights;
    [unroll] for (int level=0; level<2; ++level) {
      int window=level==0 ? int(Radius) : int(MidRadius);
      weights[level]=lerp(Mix223(q,edge,extent,forward,window,d*d),
                          Mix223(q+1,edge,extent,forward,window,d*d),frac(pos));
    }
    float2 bands=local.a+(farEdit.a-local.a)*weights;
    float3 predicted=ShapeEdit(local,bands.x,local.a-bands.x,bands.x-bands.y,local.c,peak,trough);
    float3 target=SrgbEncode(local.n*exp2(local.t*(predicted-local.e)));
    if (all(shown>=target-1./255.) && dot(kW,shown-target)>.0005) return min(shown,target);
  }
  return shown;
}
