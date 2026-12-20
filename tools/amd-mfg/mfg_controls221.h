#pragma once
#include <atomic>

// NoExcuse-FG v1.5.5.1 keeps a different VRR numbering on disk. Only the OptiScaler
// boundary uses 0=off, 1=auto, 2=manual. The native engine and existing INIs keep 2/1/0.
namespace mfg {
constexpr int MODE_DFG = 0;
constexpr int VRR_MANUAL = 0;
constexpr int VRR_AUTO = 1;
constexpr int VRR_OFF = 2;

struct Settings221 {
    int selectedMode = 2;
    int vrrMode = VRR_OFF;
    int vrrManualHz = 144;
    bool dfgAuto = true;
    int dfgTargetFps = 180;
    int rdna2Int8 = 0;
    int neuralScale = 0;
};

// Publish complete requests. The proxy Present thread owns all live pacing state.
static std::atomic<unsigned> requested221{0};

static unsigned pack221(const Settings221& cfg) {
    const unsigned vrr = cfg.vrrMode == VRR_OFF ? 0u : cfg.vrrMode == VRR_AUTO ? 1u : 2u;
    return unsigned(cfg.selectedMode) | (vrr << 3) | (unsigned(cfg.vrrManualHz) << 5)
        | (unsigned(cfg.dfgTargetFps) << 15) | (unsigned(!cfg.dfgAuto) << 25);
}

static bool unpack221(unsigned value, Settings221& cfg) {
    const unsigned mode = value & 7u;
    const unsigned vrr = (value >> 3) & 3u;
    unsigned hz = (value >> 5) & 1023u;
    unsigned fps = (value >> 15) & 1023u;
    const bool manual = (value & (1u << 25)) != 0;
    if ((value >> 26) || mode == 1 || mode == 7 || vrr == 3) return false;
    if (!hz && vrr != 2) hz = 144;
    if (!fps && !manual) fps = 180;
    if (hz < 40 || hz > 600 || fps < 40 || fps > 600) return false;
    cfg.selectedMode = int(mode);
    cfg.vrrMode = vrr == 0 ? VRR_OFF : vrr == 1 ? VRR_AUTO : VRR_MANUAL;
    cfg.vrrManualHz = int(hz);
    cfg.dfgTargetFps = int(fps);
    cfg.dfgAuto = !manual;
    return true;
}
} // namespace mfg
