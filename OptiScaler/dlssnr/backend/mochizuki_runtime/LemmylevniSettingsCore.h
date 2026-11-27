#pragma once
#include "../../../../third_party/mochizuki/windows/src/core/nr_lemmy_fast.hpp"
#include "MochizukiNrControls.h"
#include "MochizukiSettingsMigration.h"
#include <algorithm>
#include <cctype>
#include <cstdlib>
#include <string>
#include <vector>
namespace lemmy {
enum Model
{
    kSmall = 0,    // CC_SMALL_FP8
    kOld = 2,      // CC_SILVER_AARDWOLD; keep the stored family number stable.
    kModels = 3    // Slot 1 is retired input, never a selectable model.
};
inline constexpr const char* kModelKey[kModels] = { "CC_SMALL_FP8", "CC_SMALL_FP8", "CC_SILVER_AARDWOLD" };
inline constexpr const char* kModelLabel[kModels] = { "CC_SMALL_FP8", "CC_SMALL_FP8",
                                                      "CC_SILVER_AARDWOLD (old)" };

struct Settings
{
    nr::lemmy_fast::Settings fast;
    int model = kOld;          // [Network] Model, as written. Lemmylevni 1.5.1: the old model when the key is absent, as
                               // the page reset and the installed template (Effective: CC_SMALL_FP8 without dlssnr.bin)
    bool oldAvailable = false; // dlssnr-amd\dlssnr.bin is there (the old model can be built)
    bool original = false;     // CC_SILVER_AARDWOLD runs
    // [Network] Optimized = 1: the old model runs as CC_SILVER_AARDWOLD_OPTIMIZED (mochi's 0.0.8.3, Optimized layers
    // Quality) where it can; 0, the default, as it is.
    bool optimizedWanted = false;
    // Semantic 0.1.0 selection; never cast the legacy Model enum into upstream's network enum.
    uint32_t networkChoice = MOCHIZUKI_NR_NETWORK_INHERIT;
    uint32_t optimizedLayers = MOCHIZUKI_NR_LAYERS_INHERIT;
    bool officialModelExplicit = false; // Schema110 canonical selection outranks retired host flags.
    bool historyF16 = true, styleGradeAcceleration = true, preHistory = true, seedFixed = false;
    int warmup = 0; // Custom [Network] Reset Warm-up preference, 0 .. 8; preserved independently of the core.
    // Lemmylevni 1.4.9 (mochi 0.0.9's Passes (fast) Interleaved): [Network] Interleaved Passes, 0 off (the default),
    // 2 .. 8 the passes' worth (one network pass a frame; needs the motion vectors), and Interleaved Preset 1 | 2.
    // While it is on, Fast Passes above does not run (the two are alternatives).
    int interleaved = 0;
    int interleavedPreset = 1;
    bool InterleavedOn() const { return interleaved >= 2; }

    // The network that runs: the old one asked for without its file is the new one.
    int Effective() const { return model == kOld && oldAvailable ? kOld : kSmall; }
    // The next one in the order (dir +1 / -1), the old one left out without its file.
    int Next(int dir) const
    {
        int m = Effective();
        do
            m = (m + kModels + (dir < 0 ? -1 : 1)) % kModels;
        while (m == 1 || (m == kOld && !oldAvailable));
        return m;
    }
};

namespace detail
{
inline std::string Trim(std::string s)
{
    while (!s.empty() && std::isspace(static_cast<unsigned char>(s.back())))
        s.pop_back();
    size_t i = 0;
    while (i < s.size() && std::isspace(static_cast<unsigned char>(s[i])))
        ++i;
    return s.substr(i);
}
inline std::string Lower(std::string s)
{
    for (auto& c : s)
        c = char(std::tolower(static_cast<unsigned char>(c)));
    return s;
}
// "Fast Passes" -> "fastpasses": the comparison the file's keys get.
inline std::string KeyOf(const std::string& s)
{
    std::string k = Lower(Trim(s));
    k.erase(std::remove(k.begin(), k.end(), ' '), k.end());
    return k;
}
inline int Bool(const std::string& v)
{
    const std::string l = Lower(v);
    if (l == "1" || l == "true" || l == "on" || l == "yes")
        return 1;
    if (l == "0" || l == "false" || l == "off" || l == "no")
        return 0;
    return -1;
}
inline float Number(const std::string& v, float lo, float hi, float otherwise)
{
    std::string t = v;
    std::replace(t.begin(), t.end(), ',', '.'); // a Turkish "1,5"
    char* end = nullptr;
    const float f = std::strtof(t.c_str(), &end);
    if (end == t.c_str() || !mochi::settings110::Finite(f))
        return otherwise;
    return std::clamp(f, lo, hi);
}
inline float StrictNumber(const std::string& v, float lo, float hi, float otherwise)
{
    std::string t = v; std::replace(t.begin(), t.end(), ',', '.');
    char* end = nullptr; const float f = std::strtof(t.c_str(), &end);
    return end != t.c_str() && *end == '\0' && mochi::settings110::Finite(f) ? std::clamp(f, lo, hi) : otherwise;
}
} // detail
// Parses [Network] of the file's lines.
inline Settings Parse(const std::vector<std::string>& lines)
{
    using namespace detail;
    Settings s;
    std::string section;
    float savedFastStrength = 2.f;
    bool hasExplicitOptimized = false;
    for (std::string text : lines)
    {
        if (text.compare(0, 3, "\xEF\xBB\xBF") == 0) text.erase(0, 3);
        const auto comment = text.find_first_of(";#");
        if (comment != std::string::npos)
            text = text.substr(0, comment);
        text = Trim(text);
        if (text.empty())
            continue;
        if (text.front() == '[')
        {
            section = Lower(Trim(text.substr(1, text.find(']') - 1)));
            continue;
        }
        const auto eq = text.find('=');
        if (section != "network" || eq == std::string::npos)
            continue;
        const std::string key = KeyOf(text.substr(0, eq)), v = Trim(text.substr(eq + 1));
        int b;
        if (key == "model")
        {
            const std::string m = Lower(v);
            const bool optimizedAlias = m == "cc_silver_aardwold_optimized" || m == "optimized";
            // Model supplies this preference only in the absence of a valid Optimized key.
            if (!hasExplicitOptimized) s.optimizedWanted = optimizedAlias;
            s.model = optimizedAlias || m == "cc_silver_aardwold" || m == "old" || m == "310.8" || m == "original" ||
                          m == "legacy_int4" || m == "cc_silver_aardwold_int4_mixed" ? kOld
                                                                                                 : kSmall;
        }
        else if (key == "optimized" && (b = Bool(v)) >= 0)
        {
            hasExplicitOptimized = true;
            s.optimizedWanted = b != 0;
        }
        else if (key == "fastpasses" && (b = Bool(v)) >= 0)
            s.fast.on = b != 0;
        else if (key == "fastmethod")
        {
            const std::string m = Lower(v);
            s.fast.method = m == "neural detail" || m == "4" ? nr::lemmy_fast::kNeuralDetail : m == "edit strength" || m == "editstrength" || m == "3" ? nr::lemmy_fast::kEditStrength
                                                                                    : nr::lemmy_fast::kExtrapolation;
        }
        else if (key == "fastsavedstrength")
            savedFastStrength = StrictNumber(v, 1.f, 8.f, 2.f);
        else if (key == "fastdetailstrength")
            s.fast.detail_strength = StrictNumber(v, 0.f, 1.f, s.fast.detail_strength);
        else if (key == "faststrength")
            s.fast.passes = Number(v, 1.f, 8.f, s.fast.passes);
        else if (key == "fastfine")
            s.fast.fine = Number(v, 0.f, 2.f, s.fast.fine);
        else if (key == "fasthalolimit" && (b = Bool(v)) >= 0)
            s.fast.halo_limit = b != 0;
        else if (key == "fastmatchpasses" && (b = Bool(v)) >= 0)
            s.fast.match = b != 0;
        else if (key == "haloguard")
            s.fast.halo_guard = Number(v, 0.f, 1.f, s.fast.halo_guard);
        else if (key == "glowguard")
            s.fast.glow_guard = Number(v, 0.f, 1.f, s.fast.glow_guard);
        else if (key == "fasteditstrength")
            s.fast.edit_strength = Number(v, 0.f, 4.f, s.fast.edit_strength);
        else if (key == "interleavedpasses")
        {
            const int n = int(Number(v, 0.f, 8.f, 0.f) + 0.5f);
            s.interleaved = n >= 2 ? n : 0;
        }
        else if (key == "interleavedpreset")
            s.interleavedPreset = int(Number(v, 1.f, 2.f, 1.f) + 0.5f);
        else if (key == "resetwarm-up" || key == "resetwarmup")
            s.warmup = int(Number(v, 0.f, 8.f, float(s.warmup)) + 0.5f);
    }
    if (s.fast.method == nr::lemmy_fast::kNeuralDetail) s.fast.passes = savedFastStrength;
    std::string document;
    for(const auto& line:lines)document+=line+'\n';
    using mochi::settings110::Read;
    using mochi::settings110::Number;
    const auto storedModel=Read(document,"Network","Model");
    const auto model=Lower(storedModel.value_or(kModelKey[s.model]));
    s.networkChoice = model=="cc_small_fp8_optimized" ? MOCHIZUKI_NR_NETWORK_SMALL_OPTIMIZED
        : s.model==kOld ? (s.optimizedWanted?MOCHIZUKI_NR_NETWORK_SILVER_OPTIMIZED:MOCHIZUKI_NR_NETWORK_SILVER)
        : MOCHIZUKI_NR_NETWORK_SMALL;
    if((model=="cc_silver_aardwold"&&Lower(Read(document,"Lemmylevni","CompatibilityModel").value_or(""))=="legacy_int4")||
       model=="legacy_int4"||model=="cc_silver_aardwold_int4_mixed"){
        s.networkChoice=MOCHIZUKI_NR_NETWORK_SILVER;s.optimizedWanted=false;
    }
    s.officialModelExplicit=Read(document,"Lemmylevni","SettingsSchema").value_or("")=="110"&&
        storedModel.has_value()&&mochi::settings110::OfficialModel(*storedModel);
    if(s.officialModelExplicit){
        s.networkChoice=model=="cc_small_fp8_optimized"?MOCHIZUKI_NR_NETWORK_SMALL_OPTIMIZED:
            model=="cc_silver_aardwold_optimized"?MOCHIZUKI_NR_NETWORK_SILVER_OPTIMIZED:
            model=="cc_silver_aardwold"?MOCHIZUKI_NR_NETWORK_SILVER:MOCHIZUKI_NR_NETWORK_SMALL;
        s.optimizedWanted=s.networkChoice==MOCHIZUKI_NR_NETWORK_SILVER_OPTIMIZED;
    }
    const auto layersSection=s.networkChoice==MOCHIZUKI_NR_NETWORK_SMALL_OPTIMIZED?
        "CC_SMALL_FP8_OPTIMIZED":"CC_SILVER_AARDWOLD_OPTIMIZED";
    if(const auto layers=Read(document,layersSection,"Layers"))
        s.optimizedLayers=mochi::settings110::Layers(*layers,MOCHIZUKI_NR_LAYERS_INHERIT);
    else if(s.optimizedWanted)s.optimizedLayers=0; // Legacy optimized preference was always Quality.
    if(const auto precision=Read(document,"Network","History Precision"))
        s.historyF16=Number(*precision,16,16,32)!=32;
    if(const auto accel=Read(document,"Network","Style Grade Acceleration"))
        s.styleGradeAcceleration=mochi::settings110::Boolean(*accel).value_or(true);
    if(const auto history=Read(document,"RenoDX","NRPreHistory"))
        s.preHistory=mochi::settings110::Boolean(*history).value_or(true);
    if(const auto noise=Read(document,"RenoDX","NRNoiseEveryFrame"))
        s.seedFixed=!mochi::settings110::Boolean(*noise).value_or(true);
    if(Lower(Read(document,"Lemmylevni","Adapter").value_or("compatibility"))!="native"){
        // Old temporal/no-motion toggles are supplied live by FillControls. A one-time native
        // snapshot must not disable their later host-menu changes or freeze temporal noise.
        if(mochi::settings110::Boolean(Read(document,"Lemmylevni","LegacyHostTemporal").value_or("0")).value_or(false))
            s.preHistory=true;
        if(mochi::settings110::Boolean(Read(document,"Lemmylevni","LegacyMotionNoise").value_or("0")).value_or(false))
            s.seedFixed=false;
    }
    return s;
}

} // lemmy
