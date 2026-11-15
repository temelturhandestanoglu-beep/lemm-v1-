#include "../OptiScaler/dlssnr/backend/mochizuki_runtime/VramPressure.h"
#include <cassert>
using namespace Lemmylevni::VramPressure;
int main(){
 constexpr auto M=1024ull*1024;Gate gate;Key a{100*M,1920,1080,1},b{100*M,1920,1080,2};
 assert(gate.Check(a,100*M,true)==Decision::Admit);
 assert(gate.Check(a,99*M,true)==Decision::Insufficient);
 assert(gate.Check(a,101*M,true)==Decision::RecoveryMargin);
 assert(gate.Check(b,101*M,true)==Decision::Admit); // a different allocation purpose.
 assert(gate.Check(a,105*M,true)==Decision::Admit);
 assert(gate.Check(a,100*M,true)==Decision::Admit); // no permanent tax after recovery.
 assert(gate.Check(a,0,false)==Decision::Unknown);
 assert(gate.Check(a,0,true)==Decision::Insufficient);
 assert(gate.Check(a,0,false)==Decision::Unknown);
 assert(gate.Check(a,101*M,true)==Decision::RecoveryMargin); // unknown does not erase pressure.
 assert(RetryDelay(0)==10000&&RetryDelay(1)==10000&&RetryDelay(2)==20000&&RetryDelay(3)==40000&&RetryDelay(99)==60000);
 assert(Add(UINT64_MAX,1)==UINT64_MAX&&Add(50,51)==101);
 assert(!RetiredReady(UINT64_MAX,5,4,4));assert(!RetiredReady(5,UINT64_MAX,4,4));
 assert(!RetiredReady(3,5,4,4));assert(!RetiredReady(5,3,4,4));assert(RetiredReady(5,5,4,4));
 for(unsigned i=0;i<10000;++i){auto k=Key{100*M,100+i,100,1};assert(gate.Check(k,99*M,true)==Decision::Insufficient);assert(gate.Check(k,105*M,true)==Decision::Admit);}
}
