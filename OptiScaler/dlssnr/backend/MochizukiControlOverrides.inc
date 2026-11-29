// Host overrides only. Other ABI fields retain the defaults returned by this runtime.
    MZ_OVERRIDE(history_strength, MzSetting(cfg.MochizukiHistoryStrength.value_or_default(), 0.f, 1.f, 1.f))
    MZ_OVERRIDE(apply_model, cfg.MochizukiApplyModel.value_or_default() ? 1u : 0u)
    // Dynamic resolution: 0 exact, 1 auto (the key's default, and anything the key does not name), 2 always. The
    // runtime's own default is exact, for hosts that do not ask.
    MZ_OVERRIDE(drs_mode, MochizukiDrs(cfg.MochizukiDynamicResolution.value_or_default()))
    MZ_OVERRIDE(preprocess, cfg.MochizukiPreprocess.value_or_default() ? 1u : 0u)
    MZ_OVERRIDE(preprocess_exposure, std::min(cfg.MochizukiPreprocessExposure.value_or_default(), 2u))
    MZ_OVERRIDE(preprocess_bias_ev, MzSetting(cfg.MochizukiPreprocessBias.value_or_default(), -8.f, 8.f, 0.f))
    MZ_OVERRIDE(preprocess_curve, std::min(cfg.MochizukiPreprocessCurve.value_or_default(), 6u))
    MZ_OVERRIDE(preprocess_contrast, MzSetting(cfg.MochizukiPreprocessContrast.value_or_default(), .5f, 2.f, 1.f))
    MZ_OVERRIDE(preprocess_saturation, MzSetting(cfg.MochizukiPreprocessSaturation.value_or_default(), .05f, 2.f, 1.f))
    // Strength 0..1: 1 holds a pixel to the first pass's range, 0 lets a quarter past it (no effect in the stage).
    MZ_OVERRIDE(anti_halo_margin, .25f * (1.f - MzSetting(cfg.MochizukiAntiHaloStrength.value_or_default(), 0.f, 1.f, .8f)))
    MZ_OVERRIDE(noise_every_frame, cfg.MochizukiNoiseEveryFrame.value_or_default() ? 1u : 0u)
    MZ_OVERRIDE(style_grade, cfg.MochizukiStyleGrade.value_or_default() ? 1u : 0u)
    MZ_OVERRIDE(renodx, 1u)
    // RenoDX's NeuralUplift switch: Enable NR already turns the stage off, so it has no key of its own
    MZ_OVERRIDE(reno_nr_enabled, 1u)
#define MZR_F(name, def, lo, hi, group, label, member, help)                                                           \
    MZ_OVERRIDE(member, MzSetting(cfg.name.value_or_default(), lo, hi, def))
#define MZR_U(name, def, lo, hi, group, label, member, help)                                                           \
    MZ_OVERRIDE(member, std::clamp(cfg.name.value_or_default(), uint32_t(lo), uint32_t(hi)))
#define MZR_B(name, def, lo, hi, group, label, member, help) MZ_OVERRIDE(member, cfg.name.value_or_default() ? 1u : 0u)
#include "MochizukiRenoKeys.inc"
#undef MZR_F
#undef MZR_U
#undef MZR_B
