#include "../OptiScaler/legacy_motion/motion/NrLocalConfidence.hlsli"
#include <cassert>
#include <limits>
using namespace Lemmylevni::NrLocal;
int main(){
 float ratios[9];for(float& x:ratios)x=1.2f;
 assert(std::abs(NrExposureGain(ratios)-1.2f)<1e-6f);
 ratios[8]=2.5f;assert(std::abs(NrExposureGain(ratios)-1.2f)<1e-6f);
 ratios[7]=.6f;assert(NrExposureGain(ratios)==1.f);
 for(float& x:ratios)x=1.6f;assert(NrExposureGain(ratios)==1.f); // flashes retain rejection.
 for(float& x:ratios)x=.9f;assert(NrExposureGain(ratios)==.9f);
 ratios[0]=std::numeric_limits<float>::quiet_NaN();assert(NrExposureGain(ratios)==.9f);
 ratios[1]=std::numeric_limits<float>::infinity();assert(NrExposureGain(ratios)==1.f);
 assert(NrLocalRejection(.24f,.2f*1.2f,.01f,.15f)==0.f); // globally explained.
 assert(NrLocalRejection(.5f,.2f*1.2f,.01f,.15f)>.99f); // local smoke survives compensation.
 assert(std::abs(NrExposureRatio(.24f,.2f)-1.2f)<1e-6f);
 assert(NrExposureRatio(.01f,.008f)==0.f);assert(NrExposureRatio(.99f,.8f)==0.f);
}
