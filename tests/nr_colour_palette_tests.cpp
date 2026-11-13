#include "../OptiScaler/dlssnr/amd/NrColourGuardPalette.h"
#include <array>
#include <cassert>
#include <cstring>
#include <iostream>
using Palette=std::array<NcgBin,NCG_BINS>;
Palette anchor(){Palette p{};for(int i:{6,7,11,12,13,17,18})p[i]={1000.f,.04f*i-.35f,.02f*i-.1f,.001f,float(i%5)*.1f,float(i/5)*.1f,-2.f,0.f};return p;}
int main(){
 auto a=anchor();auto chromaticOnly=a;chromaticOnly[12]={};assert(NcgReferenceValid(chromaticOnly.data(),10000));assert(NcgReferenceValid(a.data(),10000));
 auto e=NcgCompare(a.data(),a.data(),10000,1);assert(e.x==0&&e.y==0&&e.confidence>.99f);
 for(int frame=0;frame<1500;++frame){auto b=a;
   // More than 90% sky or ground in alternate pans, but repeated minority
   // materials remain. Bin weighting ignores those wildly different areas.
   for(int i:{6,7,11,12,13,17,18}){b[i].count=60; b[i].x+=.4f;b[i].y-=.3f;}
   b[frame%2?6:18].count=9500;
   e=NcgCompare(a.data(),b.data(),10000,1);
   assert(e.confidence>.99f&&std::abs(e.x-.4f)<1e-6f&&std::abs(e.y+.3f)<1e-6f);
   auto fixed=b;for(auto&v:fixed){v.x-=e.x;v.y-=e.y;}
   auto residual=NcgCompare(a.data(),fixed.data(),10000,1);assert(std::abs(residual.x)+std::abs(residual.y)<1e-6f);
 }
 // Fundamental ambiguity: an intentional scene-wide NR grade on exactly the
 // same source palette is mathematically indistinguishable from an unwanted cast.
 auto b=a; for(auto&v:b)if(v.count){v.x+=.4f;v.y-=.3f;v.luma+=1.f;}
 e=NcgCompare(a.data(),b.data(),10000,1);assert(std::abs(e.x-.4f)<1e-6f&&e.confidence>.99f);
 b[7].x+=1.f;b[7].y-=1.f; // One material changes; six others retain consensus.
 e=NcgCompare(a.data(),b.data(),10000,1);assert(std::abs(e.x-.4f)<1e-6f&&e.confidence>.99f);
 b=a;for(auto&v:b){v.x+=.4f;v.y-=.3f;v.sx+=.5f;}
 e=NcgCompare(a.data(),b.data(),10000,1);assert(e.confidence==0); // Mismatched source palette.
 b=a;for(auto&v:b){v.x+=.4f;v.sourceVariance+=.1f;}
 e=NcgCompare(a.data(),b.data(),10000,1);assert(e.confidence==0); // Same centroid, different population spread.
 Palette empty{};assert(!NcgReferenceValid(empty.data(),10000));
 e=NcgCompare(a.data(),empty.data(),10000,1);assert(e.confidence==0);
 b={};b[12]=a[12];b[12].count=10000;assert(!NcgReferenceValid(b.data(),10000)); // No accidental sky anchor.
 b=a;for(auto&v:b){v.x+=2;v.y-=2;}
 e=NcgCompare(a.data(),b.data(),10000,.75f);assert(std::abs(e.x-e.y)<=.750001f);
 NcgColour n{.43f,.62f,.8f,.73f};auto q=NcgCorrect(n,e);
 auto Y=[](NcgColour c){return .2126f*NcgDecode(c.r)+.7152f*NcgDecode(c.g)+.0722f*NcgDecode(c.b);};
 assert(std::abs(Y(q)-Y(n))<1e-6f&&q.a==n.a);
 e={0,0,0};q=NcgCorrect(n,e);assert(std::memcmp(&q,&n,sizeof n)==0);
 // Capture is a fixed, explicit snapshot; comparing frames never mutates it.
 auto saved=a;for(int i=0;i<1000;++i)(void)NcgCompare(a.data(),b.data(),10000,1);
 assert(std::memcmp(a.data(),saved.data(),sizeof a)==0);
 std::cout<<"nr_colour_palette: persistent pan, exposure, minority palette, outlier and bound tests passed\n";
}
