#pragma once
#include <fsr4/PresetStatus.h>
#include <upscalers/IFeature_Dx11wDx12.h>

class FFXFeatureDx11on12 : public IFeature_Dx11wDx12, public FsrProvider::PresetSource
{
  public:
    std::optional<uint32_t> ConfirmedPreset() const override
    {
        return FsrProvider::PresetSource::Read(dx12Feature.get());
    }
    Upscaler GetUpscalerType() const final { return Upscaler::FFX_on12; }

    FFXFeatureDx11on12(unsigned int InHandleId, NVSDK_NGX_Parameter* InParameters);
};
