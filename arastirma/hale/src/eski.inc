// HALO_BEGIN
// Fit the NR edit between opposite sides of the original edge. A normal exposure or colour change
// follows that fit. An added bright fringe rises above it. Never blend neighbouring pixels into the image.
float3 ReduceHalo(int2 p,float3 f,float3 e,bool hdr){
 const float3 luma=float3(.2126,.7152,.0722);
 float y=dot(f,luma),z=dot(e,luma),lift=z-y;
 if(!(lift>(hdr?max(y*.012,1e-7):4./255.))||y<0)return e;
 float best=0,base=0,peak=0; uint axes=0;
 float gx=0,gy=0,support=0;bool onSide=false,flatAxis=false;
 // A softer edge needs two independent crossings AND evidence of a narrow band
 // continuing on both sides along the edge. Reuse this pass's existing samples.
 float softMax=0,softPair=0,bandError=1;
 float flatTolerance=hdr?max(y*.058,1e-6):5./255.;
 for(int k=0;k<4;++k){
  int2 d=k==0?int2(4,0):k==1?int2(0,4):k==2?int2(4,4):int2(4,-4);
  int2 q=clamp(p+d,0,int2(w-1,h-1));
  int2 r=clamp(p-d,0,int2(w-1,h-1));
  float a=dot(frame.Load(int3(q,0)).rgb,luma),b=dot(frame.Load(int3(r,0)).rgb,luma);
  float da=dot(answer.Load(int3(q,0)).rgb,luma)-a,db=dot(answer.Load(int3(r,0)).rgb,luma)-b;
  if(k<2&&max(abs(a-y),abs(b-y))<flatTolerance)flatAxis=true;
  float gap=abs(a-b),top=max(a,b);
  // Do not remove an existing local peak, e.g. a lit hair or a title stroke.
  float reach=max(y-top,min(a,b)-y);
  float score=gap*(1-smoothstep(.025,.12,max(0.,reach)/max(gap,1e-7)));
  // A small highlight already above the brighter side can be a real reflection on a hard rim.
  score*=1-smoothstep(.003,.014,(y-top)/(hdr?max(top,1e-6):1.));
  bool crossing=score>(hdr?top*0.53:.14);
  bool clean=abs(da)<(hdr?max(a*0.027,top*0.0035):3.5/255.)&&abs(db)<(hdr?max(b*0.027,top*0.0035):3.5/255.);
  // For a common offset or gain accept only a centre on one side of the edge.
  // A clipped white endpoint alone cannot predict the edit on an anti-aliased edge.
  bool shift=min(da,db)>(hdr?top*.01:3.5/255.)&&max(da,db)<(hdr?top*.04:8.5/255.)&&abs(da-db)<=(hdr?top*.01:2.001/255.);
  bool gain=min(da,db)>(hdr?top*.0002:.5/255.)&&max(da,db)>top*.06&&max(da,db)<top*.125&&
    abs(da*b-db*a)<=(hdr?a*b*.01:top*.75/255.);
  bool side=min(abs(y-a),abs(y-b))<(hdr?max(.025*y,.0005*top):2./255.);
  if(!crossing&&side&&clean&&score>(hdr?top*.23:.068)){
   float soft=smoothstep(hdr?max(top*.23,1e-6):.068,hdr?max(top*.43,2e-6):.12,score);
   // Retain isolated highlights and edits larger than the underlying contrast.
   soft*=1-smoothstep(.78,1.25,lift/max(gap,1e-7));
   softPair=max(softPair,min(softMax,soft));softMax=max(softMax,soft);
  }
  // A clamped endpoint must not count the centre as its own supporting pixel.
  bool plus=q.x!=p.x||q.y!=p.y,minus=r.x!=p.x||r.y!=p.y;
  support=max(support,max(plus?da:0.,minus?db:0.));
  // Sobel normal from the same eight source samples.
  float slope=(a-b)*(k<2?2.:1.);
  gx+=slope*d.x;gy+=slope*d.y;
  if(plus&&minus){
   // At a staircase step one endpoint may cross the edge. Both must still match the lift.
   float spread=min(abs(a-y),abs(b-y));
   float mismatch=max(abs(da-lift),abs(db-lift));
   bandError=min(bandError,max(spread/flatTolerance,mismatch/lift));
  }
  clean=(clean&&(hdr||max(a+da,b+db)<.99))||(side&&(shift||gain||clean));
  if(crossing&&clean)++axes;
  if(crossing&&clean&&score>best){
   best=score;peak=top;onSide=side;
   float t=saturate((y-min(a,b))/max(gap,1e-7));
   base=a<b?lerp(da,db,t):lerp(db,da,t);
  }
 }
 bool hard=axes>=2&&best>0;
 float floorLift=hdr?max(y*.035,1e-6):3.5/255.;
 // At a bend, the true tangent can lie between the original four directions.
 // Check it at shorter range only for an unresolved bright edge candidate.
 bool unresolved=hard?support<.25*lift:(softPair>0&&bandError>.24&&lift>1.6*floorLift);
 if(unresolved&&max(abs(gx),abs(gy))>1e-7){
  float scale=(hard?3.:2.)/max(max(abs(gx),abs(gy)),1e-7);
  // For a hard edge, look three pixels along the contour with a subpixel bias
  // toward its boundary. A 3x3 glint alone cannot extend that far.
  int2 n=abs(gx)>=abs(gy)?int2(gx>0?1:-1,0):int2(0,gy>0?1:-1);
  float bias=hard?(y<peak-.5*best?.67:-.67):0.;
  int2 left=int2(round(-gy*scale+bias*n.x),round(gx*scale+bias*n.y));
  int2 right=int2(round(gy*scale+bias*n.x),round(-gx*scale+bias*n.y));
  int2 l=clamp(p+left,0,int2(w-1,h-1)),r=clamp(p+right,0,int2(w-1,h-1));
  if((l.x!=p.x||l.y!=p.y)&&(r.x!=p.x||r.y!=p.y)){
   float a=dot(frame.Load(int3(l,0)).rgb,luma),b=dot(frame.Load(int3(r,0)).rgb,luma);
   float da=dot(answer.Load(int3(l,0)).rgb,luma)-a,db=dot(answer.Load(int3(r,0)).rgb,luma)-b;
   support=max(support,max(da,db));
   // A one-pixel fringe can fall on the other side of a rounded sample.
   // Revisit only hard candidates that still look like isolated glints.
   if(hard&&support<.25*lift){
    int2 o=bias>0?p-n:p+n;
    // A shallow, one-pixel staircase can miss both rounded tangents. Where
    // the short sample still matches the centre (or the normal is axial),
    // try that one-pixel step over twice the distance, with the same two taps.
    int2 t=int2(-3*n.y,3*n.x);
    bool axial=flatAxis&&min(abs(gx),abs(gy))<.1*max(abs(gx),abs(gy));
    bool farL=onSide&&abs(n.x!=0?left.x:left.y)==1&&(axial||abs(a-y)<flatTolerance);
    bool farR=onSide&&abs(n.x!=0?right.x:right.y)==1&&(axial||abs(b-y)<flatTolerance);
    int2 u=clamp((farL?p+t:o)+left,0,int2(w-1,h-1));
    int2 v=clamp((farR?p-t:o)+right,0,int2(w-1,h-1));
    float du=dot(answer.Load(int3(u,0)).rgb-frame.Load(int3(u,0)).rgb,luma);
    float dv=dot(answer.Load(int3(v,0)).rgb-frame.Load(int3(v,0)).rgb,luma);
    // Ignore an unrelated glint or a partial sample at the active boundary.
    if(farL&&(abs(du-lift)>.25*lift||abs(n.x!=0?u.y-p.y:u.x-p.x)<6))du=0;
    if(farR&&(abs(dv-lift)>.25*lift||abs(n.x!=0?v.y-p.y:v.x-p.x)<6))dv=0;
    support=max((u.x!=p.x||u.y!=p.y)?du:0.,(v.x!=p.x||v.y!=p.y)?dv:0.);
   }
   float spread=min(abs(a-y),abs(b-y)),mismatch=max(abs(da-lift),abs(db-lift));
   bandError=min(bandError,max(spread/flatTolerance,mismatch/lift));
  }
 }
 if(!hard){
  float coherent=softPair*(1-smoothstep(.24,.60,bandError))*smoothstep(1.6,3.,lift/floorLift);
  if(coherent>0)
   return e+(f-e)*(.80*coherent*saturate(1-floorLift/lift));
  // A diffuse fringe can lift the entire near neighbourhood. Look across the silhouette for
  // a flat continuation of the darker side whose added light falls off with distance.
  float minLift=hdr?max(y*.45,1e-6):max(.18*y,8./255.);
  if(!(lift>minLift))return e;
  float safe=hdr?1.-smoothstep(.94,.995,lift/max(z,1e-7)):1.-smoothstep(.25,.45,lift);
  float first=0,second=0; float nx=0,ny=0,radial=0,weight=0;
  for(int i=0;i<4;++i){
   int2 d=i==0?int2(16,0):i==1?int2(0,16):i==2?int2(12,12):int2(12,-12);
   int2 q=clamp(p+d,0,int2(w-1,h-1)),r=clamp(p-d,0,int2(w-1,h-1));
   float a=dot(frame.Load(int3(q,0)).rgb,luma),b=dot(frame.Load(int3(r,0)).rgb,luma);
   float lo=min(a,b),hi=max(a,b);
   float range=hdr?max(y*.65,1e-6):max(.42*y,15./255.);
   float agree=hdr?max(.44*y,.05*z):max(5./255.,.09*y);
   float edge=smoothstep(range,range*2.,hi-y)*(1-smoothstep(.55,1.8,abs(lo-y)/agree));
   int2 farPt=a<b?q:r;
   int2 step4=i==0?int2(4,0):i==1?int2(0,4):i==2?int2(3,3):int2(3,-3);
   int2 nearPt=clamp(a<b?p+step4:p-step4,0,int2(w-1,h-1));
   float m=dot(frame.Load(int3(nearPt,0)).rgb,luma);
   float dm=dot(answer.Load(int3(nearPt,0)).rgb,luma)-m;
   float df=dot(answer.Load(int3(farPt,0)).rgb,luma)-lo;
   float fall=lift-max(df,0.);
   float shape=smoothstep(.05,.3,dm/lift)*(1-smoothstep(1.2,1.75,dm/lift));
   float score=edge*shape*(1-smoothstep(.65,2.1,abs(m-y)/agree))*(1-smoothstep(.1,.24,abs(df)/lift));
   score*=smoothstep(.8,1.42,fall/minLift)*saturate((fall-.35*minLift)/lift);
   float orient=a>b?score:-score; nx+=orient*d.x;ny+=orient*d.y; radial+=score*dm;weight+=score;
   second=max(second,min(first,score));first=max(first,score);
  }
  if(!(second>0&&safe>0))return e;
  // A fringe continues along the edge and decays across it. A round point light tends
  // to decay in both directions. Only sample the tangent for a two-axis candidate.
  float norm=3./max(sqrt(nx*nx+ny*ny),1e-7);
  int2 along=int2(round(-ny*norm),round(nx*norm));
  int2 u=clamp(p+along,0,int2(w-1,h-1)),v=clamp(p-along,0,int2(w-1,h-1));
  float au=dot(frame.Load(int3(u,0)).rgb,luma),av=dot(frame.Load(int3(v,0)).rgb,luma);
  float du=dot(answer.Load(int3(u,0)).rgb,luma)-au,dv=dot(answer.Load(int3(v,0)).rgb,luma)-av;
  float match=smoothstep(.24,.62,min(du,dv)/lift)*smoothstep(.04,.35,((du+dv)*.5-radial/max(weight,1e-6))/lift);
  return e+(f-e)*safe*match*(.69*second+.22*min(first,second*4.));
 }

 // A small particle can lie right on a silhouette without continuing along it.
 if(support<.25*lift)return e;
 // The distant endpoints can straddle a wire close to a brighter background.
 // If the source is between the two levels, check for a genuine local extremum.
 if(!onSide){
  int2 across=abs(gx)>abs(gy)?int2(1,0):int2(0,1);
  int2 l=clamp(p+across,0,int2(w-1,h-1)),r=clamp(p-across,0,int2(w-1,h-1));
  float a=dot(frame.Load(int3(l,0)).rgb,luma),b=dot(frame.Load(int3(r,0)).rgb,luma);
  if(max(y-max(a,b),min(a,b)-y)>flatTolerance)return e;
 }
 float unit=hdr?max(peak,1e-6):1.;
 float edge=smoothstep(.09,.28,best/unit);
 float noise=hdr?max(y*.02,unit*.002):2./255.;
 float excess=lift-max(0.,base);
 float mix=edge*smoothstep(noise*2.5,noise*4.5,excess);
 // Only retract an increase toward the unmodified centre, never below it. No SDR clamp in linear light.
 return e+(f-e)*saturate(mix*max(0.,excess-noise)/max(lift,1e-7));
}
