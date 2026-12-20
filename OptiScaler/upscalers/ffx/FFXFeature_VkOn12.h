#pragma once
#include <fsr4/PresetStatus.h>
#include <upscalers/IFeature_VkwDx12.h>

class FFXFeatureVkOn12 : public IFeature_VkwDx12, public FsrProvider::PresetSource
{
  public:
    std::optional<uint32_t> ConfirmedPreset() const override
    {
        return FsrProvider::PresetSource::Read(dx12Feature.get());
    }
    Upscaler GetUpscalerType() const final { return Upscaler::FFX_on12; }

    FFXFeatureVkOn12(unsigned int InHandleId, NVSDK_NGX_Parameter* InParameters);
};
