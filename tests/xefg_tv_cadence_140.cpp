#include "OptiScaler/misc/TvCadence.h"
#include <cassert>
#include <cstdio>
using namespace TvCadence;
int main(){
 Input i{}; i.native2x=true;i.width=3840;i.height=2160;i.forceVsync=true;i.syncInterval=1;i.explicitCap=60;i.display=Rate{60000,1001};
 auto p=CadencePlan::Resolve(i);assert(p.profile && p.sdkIntervalUs==16683 && p.realPeriod.numerator==2002 && p.realPeriod.denominator==60000);
 i.display=Rate{60,1};assert(CadencePlan::Resolve(i).sdkIntervalUs==16667);
 i.explicitCap=59;assert(CadencePlan::Resolve(i).outputRate==Rate(59,1));
 i.explicitCap=0;assert(!CadencePlan::Resolve(i).profile);i.explicitCap=61;assert(!CadencePlan::Resolve(i).profile);i.explicitCap=60;
 for(int k=0;k<5;++k){auto v=i;if(k==0)v.display.reset();if(k==1)v.vrrKnownOn=true;if(k==2)v.dynamic=true;if(k==3)v.tearing=true;if(k==4)v.syncInterval=0;assert(!CadencePlan::Resolve(v).profile);}
 i.external=true;assert(CadencePlan::Resolve(i).owner==Owner::External);i.external=false;i.gameSleepFresh=true;assert(CadencePlan::Resolve(i).owner==Owner::XeLL);
 const uint64_t oracle[]={3333333333ULL,1193181666ULL,3336666666ULL,1194374848ULL};unsigned oracleIndex=0;
 for(auto rate:{Rate{60,1},Rate{60000,1001}})for(uint64_t hz:{10000000ULL,3579545ULL}){Deadline d;d.Reset(0,hz,rate);uint64_t last=0;for(uint64_t n=1;n<=10000;++n){last=d.Next(last);assert(last==n*hz*2*rate.denominator/rate.numerator);}assert(last==oracle[oracleIndex++]);auto after=d.Next(last+hz);assert(after>last+hz);assert(after<=last+hz+hz*2*rate.denominator/rate.numerator+1);}
 Evidence e;e.Reset(7);auto a=e.ReserveSleep(7,0);assert(a);assert(!e.ReserveSleep(7,0));e.CommitSleep(a,true);for(unsigned n=0;n<6;++n){auto m=e.ReserveMarker(7,0,n);assert(m);assert(e.Quality(7,0)!=Quality::SdkAccepted);e.CommitMarker(m,true);}assert(e.Quality(7,0)==Quality::SdkAccepted);assert(e.Quality(7,1)==Quality::Missing);
 e.Reset(8);e.CommitSleep(a,true);assert(e.Quality(8,0)==Quality::Missing);a=e.ReserveSleep(8,42);e.CommitSleep(a,false);assert(!e.ReserveSleep(8,42));assert(e.Quality(8,42)!=Quality::SdkAccepted);
 e.Reset(9);a=e.ReserveSleep(9,42);e.CommitSleep(a,true);auto m=e.ReserveMarker(9,42,1);e.CommitMarker(m,true);assert(e.Quality(9,42)!=Quality::SdkAccepted);
 std::puts("PASS rational profile, external owner, 10000 exact ticks, hiccup, immutable checked evidence");
}
