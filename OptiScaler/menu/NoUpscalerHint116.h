#pragma once
// Lemmylevni 1.1.6 G5: tell the user when frame generation waits for an upscaler that never comes.
// FG takes its input from the upscaler (FGInput=Upscaler), the game has presented MinPresents frames without
// handing OptiScaler a DLSS/FSR/XeSS feature, and the active NR engine's "NR without upscaling" profile is off.
// Then one notification, and a yellow line at the top of the FG and NR menus while the condition lasts.
// Changes no setting. Menu thread only.
#include <cstdint>

namespace Lemmylevni::NoUpscalerHint
{
inline constexpr std::uint64_t MinPresents = 300;

// No printf conversions: ImGuiToast and the menu lines take it as a format string.
inline constexpr char Text[] = "Bu oyunda yükseltici çalışmıyor. Ara kare ve NR için ya oyunun ayarlarında DLSS'i "
                               "açın ya da NR menüsünde 'Ölçekleme olmadan NR' seçeneğini açın.";

class Tracker
{
  public:
    // Once per menu frame. Returns true exactly once per session, when the notification is due.
    bool Update(std::uint64_t presents, bool upscalerNow, bool fgOn, bool fgInputUpscaler, bool nrPresentProfile)
    {
        if (upscalerNow)
            _upscalerSeen = true;
        _active = !_upscalerSeen && presents >= MinPresents && fgOn && fgInputUpscaler && !nrPresentProfile;
        if (!_active || _notified)
            return false;
        _notified = true;
        return true;
    }

    bool Active() const { return _active; }

  private:
    bool _upscalerSeen = false, _active = false, _notified = false;
};

inline Tracker& Instance()
{
    static Tracker tracker;
    return tracker;
}

inline bool Active() { return Instance().Active(); }
} // namespace Lemmylevni::NoUpscalerHint
