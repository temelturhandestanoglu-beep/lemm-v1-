// Legacy parser snapshot from 448ab9e (same as released139); original SHA256 5b05a31b19fdc78e7738d55d38d5afc37e6f2c6dc4c64ec9f4f1885c2d216b24
#pragma once
#include "third_party/mochizuki/windows/src/core/nr_native_plan.hpp"
#include <algorithm>
#include <cctype>
#include <cstdlib>
#include <string>
#include <vector>
namespace legacy_lemmy {
enum Model
{
    kSmall,        // CC_SMALL_FP8: the new model (310.9.16's dlssnr-small.bin)
    kExperimental, // CC_SMALL_FP8_EXPERIMENTAL: mochi's difference on it
    kOld,          // CC_SILVER_AARDWOLD: the old model (310.8's dlssnr.bin)
    kModels
};
inline constexpr const char* kModelKey[kModels] = { "CC_SMALL_FP8", "CC_SMALL_FP8_EXPERIMENTAL", "CC_SILVER_AARDWOLD" };
inline constexpr const char* kModelLabel[kModels] = { "CC_SMALL_FP8", "CC_SMALL_FP8_EXPERIMENTAL",
                                                      "CC_SILVER_AARDWOLD (old)" };

struct Settings
{
    nr::fast::Settings fast;
    int model = kSmall;        // [Network] Model, as written
    bool oldAvailable = false; // dlssnr-amd\dlssnr.bin is there (the old model can be built)
    bool experimental = false; // CC_SMALL_FP8_EXPERIMENTAL runs
    bool original = false;     // CC_SILVER_AARDWOLD runs
    // [Network] Optimized = 1: the old model runs as CC_SILVER_AARDWOLD_OPTIMIZED (mochi's 0.0.8.3, Optimized layers
    // Quality) where it can; 0, the default, as it is. OptiScaler's int4 switch keeps running int4 mixed.
    bool optimizedWanted = false;
    int warmup = nr::kResetWarmupDefault; // [Network] Reset Warm-up (nr_native_plan.hpp), 0 .. 8

    // The network that runs: the old one asked for without its file is the new one.
    int Effective() const { return model == kOld && !oldAvailable ? kSmall : model; }
    // The next one in the order (dir +1 / -1), the old one left out without its file.
    int Next(int dir) const
    {
        int m = Effective();
        do
            m = (m + kModels + (dir < 0 ? -1 : 1)) % kModels;
        while (m == kOld && !oldAvailable);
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
    if (end == t.c_str() || !(f == f))
        return otherwise;
    return std::clamp(f, lo, hi);
}
} // detail
// Parses [Network] of the file's lines.
inline Settings Parse(const std::vector<std::string>& lines)
{
    using namespace detail;
    Settings s;
    std::string section;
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
            s.model = m == "cc_small_fp8_experimental" || m == "experimental" ? kExperimental
                      : m == "cc_silver_aardwold" || m == "old" || m == "310.8" || m == "original" ? kOld
                                                                                                 : kSmall;
        }
        else if (key == "optimized" && (b = Bool(v)) >= 0)
            s.optimizedWanted = b != 0;
        else if (key == "fastpasses" && (b = Bool(v)) >= 0)
            s.fast.on = b != 0;
        else if (key == "fastmethod")
        {
            const std::string m = Lower(v);
            s.fast.method = m == "edit strength" || m == "editstrength" || m == "3" ? nr::fast::kEditStrength
                                                                                    : nr::fast::kExtrapolation;
        }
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
        else if (key == "resetwarm-up" || key == "resetwarmup")
            s.warmup = int(Number(v, 0.f, 8.f, float(s.warmup)) + 0.5f);
    }
    return s;
}

} // lemmy
