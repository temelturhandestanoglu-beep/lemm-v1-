#pragma once
// Lemmylevni Edition: the settings this edition adds to OpenNR's mochizuki runtime, which OptiScaler's menu does not
// carry. They live in dlssnr-amd.ini beside MochizukiNrRuntime.dll, section [Network], under the keys mochi's own
// Windows package uses (DLSSNR-AMD 0.0.7 Lemmylevni Edition), and are read again whenever the file changes. Three
// hotkeys flip them in game and write the file, with a tone:
//   Ctrl+F10  Passes (fast) on / off                       (high tone on, low tone off)
//   Ctrl+F11  the network: CC_SMALL_FP8 -> CC_SMALL_FP8_EXPERIMENTAL -> CC_SILVER_AARDWOLD (310.8, when
//             dlssnr-amd\dlssnr.bin is there) -> CC_SILVER_AARDWOLD_OPTIMIZED (the same model with Optimized = 1)
//             -> CC_SMALL_FP8   (the tone rises with each)
//   Ctrl+F9   Halo guard + Glow guard on / off
//
//   [Network]
//   Model = CC_SMALL_FP8_EXPERIMENTAL   ; or CC_SMALL_FP8, or CC_SILVER_AARDWOLD (the old model, 310.8's: needs
//                                       ; dlssnr-amd\dlssnr.bin). OptiScaler's "Old model" switch picks it too;
//                                       ; int4 mixed stays OptiScaler's switch
//   Optimized = 0                       ; 1: the old model runs as CC_SILVER_AARDWOLD_OPTIMIZED (mochi's 0.0.8.3,
//                                       ; Optimized layers Quality: ACO, RX 9000); int4 mixed stays as it is
//   Fast Passes = 1                     ; one network pass, its answer strengthened as more passes would
//   Fast Strength = 2                   ; 1 to 4 passes' worth (Extrapolation)
//   Fast Match Passes = 1               ; the values fitted to a real second pass (0: mochi's)
//   Fast Fine = 0                       ; with Fast Match Passes = 0: the fine part, 0 to 2
//   Halo Guard = 1                      ; 0 to 1
//   Glow Guard = 1                      ; 0 to 1
//   Reset Warm-up = 4                   ; extra network runs on a frame whose history starts again (0: off)
//
// With Passes (fast) on, the RenoDX stage runs one model pass whatever MochizukiRenoPasses says (fast stands for the
// later ones), and the halo and glow guards act inside fast. With it off, the guards act on the stage's later passes.
#include <windows.h>

#include "nr_fast.hpp"
#include "nr_log.hpp"
#include "nr_native_plan.hpp"
#include "LemmylevniSettingsCore.h"
#include "LemmylevniSettingsWin.h"

#include <algorithm>
#include <cctype>
#include <cstdio>
#include <cstdlib>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

namespace lemmy
{

inline constexpr const char* kEdition = "Mochi 0.0.7 Lemmylevni Edition v0.7";

// [Network] Model: the networks the panel and Ctrl+F11 go through, in order.
namespace detail
{
inline std::vector<std::string> Lines(const std::string& path)
{
    std::string text; bool missing = false;
    if (!store::ReadText(store::Utf8Path(path), text, missing)) return {};
    return document::Lines(text);
}
// Replacing the INI changes file identity even on coarse-timestamp filesystems.
struct FileStamp
{
    uint64_t id = 0, written = 0, bytes = 0;
    DWORD volume = 0;
    bool operator==(const FileStamp&) const = default;
    explicit operator bool() const { return id || written || bytes || volume; }
};
inline FileStamp Stamp(const std::string& path)
{
    const auto filePath = store::Utf8Path(path);
    const auto file = CreateFileW(filePath.c_str(), FILE_READ_ATTRIBUTES,
        FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file == INVALID_HANDLE_VALUE) return {};
    BY_HANDLE_FILE_INFORMATION info {};
    const bool ok = GetFileInformationByHandle(file, &info) != FALSE;
    CloseHandle(file);
    if (!ok) return {};
    return { (uint64_t(info.nFileIndexHigh) << 32) | info.nFileIndexLow,
             (uint64_t(info.ftLastWriteTime.dwHighDateTime) << 32) | info.ftLastWriteTime.dwLowDateTime,
             (uint64_t(info.nFileSizeHigh) << 32) | info.nFileSizeLow, info.dwVolumeSerialNumber };
}
inline void Tone(DWORD hz)
{
    std::thread([hz] { Beep(hz, 110); }).detach();
}
} // namespace detail

// Writes `Name = value` under [Network], replacing the key's line or adding it (and the section). Through a temporary
// file and a rename, so the game never reads half a file.
inline bool SetKey(const std::string& path, const std::string& name, const std::string& value)
{
    return store::Save(store::Utf8Path(path), {{ name, value }});
}

// The file and the hotkeys, polled from the render thread (Poll each frame: the keys need every frame for their edges,
// the file is read again only when its time stamp or size changed, at most every 250 ms).
class File
{
public:
    void SetPath(const std::string& path)
    {
        std::lock_guard lock(mutex_);
        if (path_ == path)
            return;
        path_ = path;
        stamp_ = {};
    }

    // dlssnr-amd.ini beside the DLL, the network's files in dlssnr-amd\ beside it.
    Settings Read() const
    {
        Settings s = Parse(detail::Lines(path_));
        const size_t slash = path_.find_last_of("\\/");
        const std::string old = (slash == std::string::npos ? std::string() : path_.substr(0, slash + 1)) +
                                "dlssnr-amd\\dlssnr.bin";
        const DWORD a = GetFileAttributesW(store::Utf8Path(old).c_str());
        s.oldAvailable = a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY);
        s.experimental = s.Effective() == kExperimental;
        s.original = s.Effective() == kOld;
        return s;
    }

    Settings Poll()
    {
        std::lock_guard lock(mutex_);
        Keys();
        const DWORD now = GetTickCount();
        if (path_.empty() || (loaded_ && now - checked_ < 250))
            return settings_;
        checked_ = now;
        const auto stamp = detail::Stamp(path_);
        if (loaded_ && stamp == stamp_)
            return settings_;
        stamp_ = stamp;
        if (!loaded_)
            nr::logf("[lemmy] %s (MochizukiNrRuntime.dll for OpenNR 0.5.9): settings from %s%s", kEdition,
                     path_.c_str(), stamp ? "" : " (not there: the defaults, Passes (fast) off)");
        loaded_ = true;
        settings_ = Read();
        nr::set_fast_settings(settings_.fast);
        nr::set_reset_warmup(settings_.warmup);
        Describe();
        return settings_;
    }

    // What the file says now (no read): for the panel.
    Settings Current()
    {
        std::lock_guard lock(mutex_);
        if (!loaded_ && !path_.empty())
            settings_ = Read();
        return settings_;
    }

    // Writes one key (the panel); the next Poll reads the file again at once.
    bool Set(const std::string& name, const std::string& value)
    {
        std::lock_guard lock(mutex_);
        if (path_.empty())
            return false;
        const bool ok = SetKey(path_, name, value);
        stamp_ = {};
        checked_ = GetTickCount() - 1000;
        // Applied at once too, so the panel shows the new value before the next frame reads the file.
        settings_ = Read();
        nr::set_fast_settings(settings_.fast);
        nr::set_reset_warmup(settings_.warmup);
        loaded_ = true;
        stamp_ = detail::Stamp(path_);
        Describe();
        return ok;
    }

private:
    void Keys()
    {
        const bool ctrl = (GetAsyncKeyState(VK_CONTROL) & 0x8000) != 0;
        const int keys[3] = { VK_F10, VK_F11, VK_F9 };
        for (int i = 0; i < 3; ++i)
        {
            const bool down = ctrl && (GetAsyncKeyState(keys[i]) & 0x8000) != 0;
            if (down && !down_[i])
                Pressed(i);
            down_[i] = down;
        }
    }

    void Pressed(int which)
    {
        if (path_.empty())
            return;
        if (!loaded_)
            settings_ = Read();
        bool ok = false;
        if (which == 0)
        {
            const bool on = !settings_.fast.on;
            ok = SetKey(path_, "Fast Passes", on ? "1" : "0");
            detail::Tone(on ? 1175 : 523);
            nr::logf("[lemmy] Ctrl+F10: Passes (fast) %s%s", on ? "on" : "off", ok ? "" : " (dlssnr-amd.ini not written)");
        }
        else if (which == 1)
        {
            // Four steps: the three models, then the old one again as CC_SILVER_AARDWOLD_OPTIMIZED (step kModels,
            // [Network] Optimized = 1); the old model's two left out without its file.
            const int at = settings_.Effective() == kOld && settings_.optimizedWanted ? int(kModels)
                                                                                    : settings_.Effective();
            int next = at;
            do
                next = (next + 1) % (kModels + 1);
            while ((next == kOld || next == kModels) && !settings_.oldAvailable);
            const bool optimized = next == kModels;
            const int m = optimized ? int(kOld) : next;
            ok = store::Save(store::Utf8Path(path_), {{ "Model", kModelKey[m] }, { "Optimized", optimized ? "1" : "0" }});
            detail::Tone(optimized ? 2093 : m == kOld ? 1760 : m == kExperimental ? 1320 : 660);
            nr::logf("[lemmy] Ctrl+F11: network %s%s",
                     optimized ? "CC_SILVER_AARDWOLD_OPTIMIZED (the old model, Optimized = 1)" : kModelLabel[m],
                     ok ? "" : " (dlssnr-amd.ini not written)");
        }
        else
        {
            const bool on = !(settings_.fast.halo_guard > 0.f || settings_.fast.glow_guard > 0.f);
            ok = store::Save(store::Utf8Path(path_), {{ "Halo Guard", on ? "1" : "0" },
                                                        { "Glow Guard", on ? "1" : "0" }});
            detail::Tone(on ? 988 : 440);
            nr::logf("[lemmy] Ctrl+F9: halo and glow guard %s%s", on ? "on" : "off",
                     ok ? "" : " (dlssnr-amd.ini not written)");
        }
        stamp_ = {}; // read again at once
        checked_ = GetTickCount() - 1000;
    }

    // The network asked for, for the log.
    std::string Asked() const
    {
        if (settings_.model == kOld && !settings_.oldAvailable)
            return "CC_SILVER_AARDWOLD asked for, but dlssnr-amd\\dlssnr.bin is not there: CC_SMALL_FP8";
        if (settings_.model == kOld)
            return settings_.optimizedWanted
                       ? "CC_SILVER_AARDWOLD_OPTIMIZED (the old model, 310.8, with Optimized = 1; int4 mixed runs instead "
                         "with OptiScaler's int4 switch)"
                       : "CC_SILVER_AARDWOLD (the old model, 310.8)";
        return settings_.model == kExperimental ? "CC_SMALL_FP8_EXPERIMENTAL asked for" : "CC_SMALL_FP8";
    }

    void Describe()
    {
        const nr::fast::Settings& f = settings_.fast;
        const std::string asked = Asked();
        char d[400];
        if (!f.on)
            std::snprintf(d, sizeof d, "[lemmy] %s; Passes (fast) off; halo guard %.2f, glow guard %.2f (on the RenoDX "
                          "stage's later passes)",
                          asked.c_str(), f.halo_guard, f.glow_guard);
        else if (f.method == nr::fast::kNeuralDetail)
            std::snprintf(d, sizeof d, "[lemmy] %s; Nöral ayrıntı %.2f; tek ağ geçişi, ikinci ağ değerlendirmesi yok",
                          asked.c_str(), f.detail_strength);
        else if (f.method == nr::fast::kEditStrength)
            std::snprintf(d, sizeof d, "[lemmy] %s; Passes (fast) on, Edit strength %.2f; one model pass",
                          asked.c_str(), f.edit_strength);
        else
            std::snprintf(d, sizeof d, "[lemmy] %s; Passes (fast) on: strength %.2f passes (gain %.2f), %s, halo guard "
                          "%.2f, glow guard %.2f; one model pass",
                          asked.c_str(), f.passes,
                          nr::fast::gain(f.passes),
                          f.match ? "values fitted to a real second pass" : "mochi's values", f.halo_guard,
                          f.glow_guard);
        char w[96];
        std::snprintf(w, sizeof w, "; reset warm-up %d extra run%s", settings_.warmup, settings_.warmup == 1 ? "" : "s");
        const std::string line = std::string(d) + w;
        if (said_ != line)
        {
            said_ = line;
            nr::logf("%s", line.c_str());
        }
    }

    std::mutex mutex_;
    std::string path_, said_;
    detail::FileStamp stamp_ {};
    DWORD checked_ = 0;
    bool loaded_ = false;
    bool down_[3] = {};
    Settings settings_;
};

inline File& TheFile()
{
    static File f;
    return f;
}

} // namespace lemmy
