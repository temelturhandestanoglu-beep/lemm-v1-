#define FSR_HOOK_FIXTURE_ONLY
#include "0682aaf-fsr_hook_status/fsr-hook-status.cpp"
#include <array>
void PriorSentinel() {}
int main(int argc, char** argv) {
Require(argc==2,"one provider");
const bool isFsr3=std::string_view(argv[1])=="fsr3";
const std::array<Function*,5> fsr2Slots{&o_ffxFsr2ContextCreate_Dx12,&o_ffxFsr2ContextDispatch_Dx12,&o_ffxFsr2ContextDestroy_Dx12,&o_ffxFsr2GetUpscaleRatioFromQualityMode_Dx12,&o_ffxFsr2GetRenderResolutionFromQualityMode_Dx12};
const std::array<Function*,5> fsr3Slots{&o_ffxFsr3UpscalerContextCreate_Dx12,&o_ffxFsr3UpscalerContextDispatch_Dx12,&o_ffxFsr3UpscalerContextDestroy_Dx12,&o_ffxFsr3UpscalerGetUpscaleRatioFromQualityMode_Dx12,&o_ffxFsr3UpscalerGetRenderResolutionFromQualityMode_Dx12};
auto slots=isFsr3?fsr3Slots:fsr2Slots;
const auto& probe=isFsr3?fsr3:fsr2;
for(auto slot:slots) *slot=PriorSentinel;
o_ffxFSR3GetInterfaceDX12=PriorSentinel;
State::Instance().fsrHooks=true;
failCommit=true;
probe.hook(&emptyModule);
Require(commitCalls==1 && lastTargetCount==0,"not an empty rejected transaction");
for(auto slot:slots) Require(*slot==PriorSentinel,"existing slot lost");
Require(o_ffxFSR3GetInterfaceDX12==PriorSentinel,"unrelated backend slot altered");
RequireDetection(true,"previous detection lost");
}
