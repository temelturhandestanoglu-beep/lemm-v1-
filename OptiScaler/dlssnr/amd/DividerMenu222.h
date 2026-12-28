#pragma once
#include "Divider222.h"
#include "../../menu/BenchmarkText222.h"

namespace Divider222
{
inline const char* Note(Status status)
{
    using LemmyBench222::Tr;
    switch (status)
    {
    case Status::Shown: return Tr(u8"Menü açıkken çizgiyi fareyle sürükleyin.");
    case Status::Reused: return Tr(u8"Çizgi beklemede. NR önceki kareyi kullandı.");
    case Status::Geometry: return Tr(u8"Çözünürlük veya görüntü alanı değişti.");
    case Status::Colour: return Tr(u8"HDR veya belirsiz renk uzayı için karşılaştırma kapalı.");
    case Status::Upscaler: return Tr(u8"Yükseltici geçişinde aynı kare doğrulanamıyor. Çizgi yalnız son görüntüde kullanılabilir.");
    case Status::Recording: return Tr(u8"Görüntü kopyası hazırlanamadı. Tam NR çıkışı korundu.");
    case Status::Unverified: return Tr(u8"NR çıkışı ve özgün kare eşleşmedi.");
    default: return Tr(u8"Aynı kareye ait son görüntü bekleniyor.");
    }
}

inline void Controls()
{
    using LemmyBench222::Tr;
    bool enabled = control.Enabled();
    if (ImGui::Checkbox(Tr(u8"Önce / sonra çizgisi"), &enabled))
        control.Set(enabled, control.split);
    if (!enabled)
        return;
    int percent = int(control.split * 100.f + .5f);
    if (ImGui::SliderInt(Tr(u8"Önce (sol)"), &percent, 0, 100, "%d%%"))
        control.Set(true, percent * .01f);
    ImGui::TextWrapped("%s", Note(control.last));
}
} // namespace Divider222
