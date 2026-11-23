#pragma once
#include "Kind.h"
#include <imgui/imgui.h>
#include <initializer_list>
namespace DlssNr::Backend::EngineMenu
{
struct Availability { bool checked = false, mochi = false, daniel = false; };
inline const char* Name(Kind kind)
{
    if (kind == Kind::Mochizuki) return "Mochizuki NR";
    if (kind == Kind::Daniel) return "Daniel NR";
    return "Kapalı";
}
// Local checks never load a provider or infer GPU compatibility.
template<class Check, class Queue>
void Draw(Availability& files, Kind running, Kind pending, bool selectable, Check check, Queue queue)
{
    ImGui::Text("Bu oturumun NR motoru: %s", Name(running));
    if (ImGui::Button("Yerel model dosyalarını denetle")) files = check();
    if (!files.checked)
        ImGui::TextDisabled("Yerel motor ve model dosyaları henüz denetlenmedi.");
    else {
        ImGui::TextWrapped(files.mochi ? "Mochizuki: yerel DLL, model kimlikleri ve gölgelendiriciler doğrulandı."
                                      : "Mochizuki kullanılamıyor: yerel dosya, model veya bildirim eksik ya da geçersiz.");
        ImGui::TextWrapped(files.daniel ? "Daniel: yerel host ve NR model dosyasının kimliği doğrulandı."
                                       : "Daniel kullanılamıyor: yerel host veya NR model kaydı eksik ya da geçersiz.");
    }
    if (pending != running)
        ImGui::TextWrapped("Sonraki başlangıç: %s. Kaydedip oyunu yeniden başlatın.", Name(pending));
    else
        ImGui::TextDisabled("Motor değişikliği kayıttan sonra oyunun yeniden başlatılmasını gerektirir.");
    if (!selectable)
        ImGui::TextDisabled("Motor seçimi bu oturumun ayar şemasında kullanılamıyor.");
    ImGui::TextDisabled("Dosya doğrulaması GPU uyumluluğunu ve görüntü işlemeyi doğrulamaz.");
    ImGui::BeginDisabled(!selectable || !files.checked);
    if (ImGui::BeginCombo("NR motoru", Name(pending))) {
        for (const auto kind : {Kind::Mochizuki, Kind::Daniel}) {
            const bool available = kind == Kind::Mochizuki ? files.mochi : files.daniel;
            ImGui::BeginDisabled(!available);
            if (ImGui::Selectable(Name(kind), pending == kind)) queue(kind, available);
            ImGui::EndDisabled();
            if (pending == kind) ImGui::SetItemDefaultFocus();
        }
        ImGui::EndCombo();
    }
    ImGui::EndDisabled();
}
}
