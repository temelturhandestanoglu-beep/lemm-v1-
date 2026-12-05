// The host INI written for NR without upscaling: NR on, every other host feature off, values clamped.
#include "common.h"
#include "dlssnr/daniel010/Settings.h"
#include <string>
using namespace Daniel010;
int main()
{
    const std::string defaults = GameSettings({});
    CHECK(defaults == "[Enhancement]\r\nProvider=DLSS-NR\r\nPosition=Pre-upscale\r\n"
                      "[Upscaling]\r\nProvider=Passthrough\r\n"
                      "[RayReconstruction]\r\nProvider=Passthrough\r\n"
                      "[FrameGeneration]\r\nProvider=Passthrough\r\nMultiplierMode=Game\r\n"
                      "[Compatibility]\r\nGpuSpoof=Off\r\n"
                      "[DLSS-NR]\r\nModel=Auto\r\nQuality=Fast\r\nPasses=1\r\nStructureIntensity=1\r\n"
                      "ToneIntensity=0\r\n");
    const auto custom = GameSettings({ 3, "Reference", 1.25f, 0.5f, "cc" });
    CHECK(custom.find("Model=CC\r\n") != std::string::npos);
    CHECK(custom.find("Quality=Reference\r\n") != std::string::npos);
    CHECK(custom.find("Passes=3\r\n") != std::string::npos);
    CHECK(custom.find("StructureIntensity=1.25\r\n") != std::string::npos);
    CHECK(custom.find("ToneIntensity=0.5\r\n") != std::string::npos);
    CHECK(GameSettings({ 1, "superfast", 1, 0, "ht" }).find("Quality=Superfast\r\nPasses=1") != std::string::npos);
    const auto n = Normalize({ 9, "ultra", 7.f, -3.f, "xx" });
    CHECK(n.passes == 3 && n.quality == "fast" && n.structure == 2.f && n.tone == 0.f && n.model == "Auto");
    const float nan = __builtin_nanf("");
    const float inf = __builtin_inff();
    const auto f = Normalize({ 0, "FAST", nan, inf, "Auto" });
    CHECK(f.passes == 1 && f.quality == "fast" && f.structure == 1.f && f.tone == 0.f);
    PASS("daniel010_settings");
}
