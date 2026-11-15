#include "../OptiScaler/legacy_motion/motion/NrLocalConfidence.hlsli"
#include <cassert>
#include <limits>
int main(){
 using namespace Lemmylevni::NrLocal;
 assert(NrLocalRejection(.2f,.2f,0.f,.15f)==0.f);
 assert(NrLocalRejection(.21f,.2f,.01f,.15f)==0.f); // quantization/noise
 assert(NrLocalRejection(.5f,.2f,.02f,.15f)>.99f); // added smoke/flash
 assert(NrLocalRejection(.2f,.5f,.02f,.15f)>.99f); // smoke clearing
 assert(NrLocalRejection(.5f,.48f,.4f,.15f)==0.f); // stable textured patch
 assert(NrLocalRejection(.0f,.0f,0.f,.15f)==0.f);
 assert(NrLocalRejection(std::numeric_limits<float>::quiet_NaN(),.2f,0.f,.15f)==1.f);
 assert(NrLocalRejection(.2f,std::numeric_limits<float>::infinity(),0.f,.15f)==1.f);
 assert(NrLocalRejection(.2f,.2f,-1.f,.15f)==1.f);
 assert(NrMaskMemory(std::numeric_limits<float>::quiet_NaN(),.5f)==1.f);
 assert(NrMaskMemory(.8f,.5f)==.4f);
 for(int i=0;i<=100;++i){float x=i*.01f;const auto m=NrLocalRejection(x,.2f,0.f,.15f);assert(m>=0&&m<=1);}

 // Independent Wolfram reference values for x*x*(3-2*x), with inputs chosen
 // so the real shader helper's normalized excess is x (dark-patch floor branch).
 const float xs[]={0.f,.001f,.25f,.5f,.75f,.999f,1.f};
 const float expected[]={0.f,1499.f/500000000.f,5.f/32.f,.5f,27.f/32.f,499998501.0/500000000.0,1.f};
 const float allowed=.04f*.05f+2.f/255.f;
 for(unsigned i=0;i<7;++i)assert(std::abs(NrLocalRejection(allowed*(1+xs[i]),0,0,0)-expected[i])<2e-6f);
}
