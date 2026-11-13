#pragma once
#include "../dlssnr/backend/mochizuki_runtime/MochizukiNrControls.h"
#include <array>
#include <cstddef>
#include <cstdint>
#include <cstring>

namespace Lemmylevni::Telemetry
{
struct ModelIdentity
{
    std::uint32_t kind=0, flags=0, frameWidth=0, frameHeight=0, modelWidth=0, modelHeight=0, maxPasses=0;
    std::uint64_t generation=0, settingsGeneration=0, baseBytes=0, auxiliaryBytes=0;
    std::uint64_t fastSettingsKey=0;
    std::uint32_t fastRequestedPasses=0,realPasses=0;
    std::array<char,65> baseSha{}, auxiliarySha{};
    bool operator==(const ModelIdentity&) const = default;
    bool Resolved() const { return generation && kind>=1 && kind<=4 && (flags&MOCHIZUKI_NR_MODEL_RESOLVED); }
    static bool Hash(const char* value)
    {
        for (std::size_t n=0;n<64;++n)
            if (!((value[n]>='0'&&value[n]<='9')||(value[n]>='a'&&value[n]<='f'))) return false;
        return value[64]==0;
    }
    bool Verified() const
    {
        if (!Resolved() || (flags&~7u) || !(flags&MOCHIZUKI_NR_MODEL_BASE_PINNED) ||
            !baseBytes || !Hash(baseSha.data())) return false;
        return kind!=MOCHIZUKI_NR_MODEL_INT4 || ((flags&MOCHIZUKI_NR_MODEL_AUX_PINNED) &&
            auxiliaryBytes && Hash(auxiliarySha.data()));
    }
    static ModelIdentity FromInfo(const MochizukiNrInfo& info)
    {
        ModelIdentity out;
        if (info.failed || info.struct_size < offsetof(MochizukiNrInfo,auxiliary_sha256)+sizeof(info.auxiliary_sha256))
            return out;
        out.kind=info.active_model;out.flags=info.model_identity_flags;out.generation=info.model_generation;
        if(info.struct_size>=offsetof(MochizukiNrInfo,model_settings_generation)+sizeof(info.model_settings_generation))
            out.settingsGeneration=info.model_settings_generation;
        out.baseBytes=info.model_bytes;out.auxiliaryBytes=info.auxiliary_bytes;
        out.frameWidth=info.frame_w;out.frameHeight=info.frame_h;out.modelWidth=info.model_w;out.modelHeight=info.model_h;
        out.maxPasses=info.max_passes;
        out.fastSettingsKey=info.fast_settings_key;
        out.fastRequestedPasses=info.fast_requested_passes;out.realPasses=info.fast_real_passes;
        std::memcpy(out.baseSha.data(),info.model_sha256,out.baseSha.size());
        std::memcpy(out.auxiliarySha.data(),info.auxiliary_sha256,out.auxiliarySha.size());
        if (!out.Resolved()) return {};
        return out;
    }
};
inline const char* ModelName(std::uint32_t kind)
{
    switch(kind) {
    case MOCHIZUKI_NR_MODEL_SMALL:return "Küçük FP8 modeli";
    case MOCHIZUKI_NR_MODEL_CLASSIC:return "Klasik FP8 modeli";
    case MOCHIZUKI_NR_MODEL_EXPERIMENTAL:return "Deneysel küçük FP8 modeli";
    case MOCHIZUKI_NR_MODEL_INT4:return "Karma INT4 modeli";
    default:return "Doğrulanamadı";
    }
}
}
