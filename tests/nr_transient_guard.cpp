#include <array>
#include <cmath>
#include <cstdio>
#include <limits>
#if __has_include("../OptiScaler/legacy_motion/motion/SceneTransientPolicy.hlsli")
#include "../OptiScaler/legacy_motion/motion/SceneTransientPolicy.hlsli"
#else
// Before the optional guard exists, every histogram cut passes through unchanged.
bool NrTransientStable(float,float,float,float,float,float){return false;}
bool NrTransientSuppress(unsigned,bool,bool){return false;}
#endif
struct Moments {
 float a=0,b=0,aa=0,bb=0,ab=0,bad=0;
 void Add(float x,float y){a+=x/256;b+=y/256;aa+=x*x/256;bb+=y*y/256;ab+=x*y/256;
  bad+=(!std::isfinite(x)||!std::isfinite(y)||x<0||y<0||x>4||y>4)?1:0;}
 bool Stable()const{return NrTransientStable(a,b,aa,bb,ab,bad);}
};
int main(){
 std::array<float,256> base{};unsigned rng=0x12345678;
 for(auto&v:base){rng=1664525u*rng+1013904223u;v=.05f+.7f*float(rng&65535)/65535;}
 int checks=0;
 auto check=[&](bool ok,const char*name){++checks;if(!ok){std::printf("FAIL: %s\n",name);return false;}return true;};
 for(auto scale:{.30f,.6f,1.0f,1.8f,3.0f}){
  Moments m;for(float v:base)m.Add(v,scale*v+.22f);
  if(!check(m.Stable(),"same geometry under additive fog/exposure must support continuity"))return 1;
 }
 Moments hard,inverted,flat,opaque,invalid,weak,clipped;
 for(unsigned i=0;i<256;++i){
  hard.Add(base[i],.1f+.7f*base[(i*73+19)%256]);
  inverted.Add(base[i],1-base[i]);flat.Add(.5f,.8f);opaque.Add(base[i],.8f);
  invalid.Add(base[i],i==2?std::numeric_limits<float>::quiet_NaN():base[i]);
  weak.Add(base[i],.1f*base[i]+.8f);clipped.Add(base[i],1.0f);
 }
 if(!check(!hard.Stable(),"unrelated spatial contents")||!check(!inverted.Stable(),"contrast inversion")||
    !check(!flat.Stable(),"flat scenes cannot prove correspondence")||!check(!opaque.Stable(),"opaque veil")||
    !check(!invalid.Stable(),"invalid sample")||!check(!weak.Stable(),"lost contrast")||!check(!clipped.Stable(),"clipped flash"))return 1;
 if(!check(NrTransientSuppress(8,true,true),"eight supported tiles and global fit")||
    !check(!NrTransientSuppress(7,true,true),"insufficient area")||
    !check(!NrTransientSuppress(9,false,true),"global mismatch")||
    !check(!NrTransientSuppress(9,true,false),"no previous frame"))return 1;
 std::printf("PASS: %d spatial continuity policy cases (CPU, no GPU execution)\n",checks);
}
