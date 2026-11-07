#pragma once
#include "Kind.h"
#include <imgui/imgui.h>
namespace DlssNr::Backend::EngineMenu
{
struct Availability { bool checked = false, mochi = false; };
inline const char* Name(Kind kind)
{
    return kind == Kind::Mochizuki ? "Mochizuki NR" : "Kapalı";
}
// Local checks never load a provider or infer GPU compatibility.
template<class Check, class Queue>
void Draw(Availability& files, Kind running, Kind pending, bool selectable, Check check, Queue queue)
{
    ImGui::Text("Sinir ağı motoru: %s", Name(running));
    if (ImGui::Button("Yerel model dosyalarını denetle")) files = check();
    if (!files.checked)
        ImGui::TextDisabled("Yerel motor ve model dosyaları henüz denetlenmedi.");
    else
        ImGui::TextWrapped(files.mochi ? "Mochizuki: yerel DLL, model kimlikleri ve gölgelendiriciler doğrulandı."
                                      : "Mochizuki kullanılamıyor: yerel dosya, model veya bildirim eksik ya da geçersiz.");
    if (running != Kind::Mochizuki)
        ImGui::TextWrapped("Bu oturumda sinir ağıyla görüntü işleme kapalı. Doğrulanmış Mochizuki paketini kurup oyunu yeniden başlatın.");
    ImGui::TextDisabled("Dosya doğrulaması GPU uyumluluğunu ve görüntü işlemeyi doğrulamaz.");
}
}
