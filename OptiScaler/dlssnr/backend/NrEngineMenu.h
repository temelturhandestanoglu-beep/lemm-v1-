#pragma once
#include "Kind.h"
#include "NrAssetValidity.h"
#include <imgui/imgui.h>
#include <initializer_list>
namespace DlssNr::Backend::EngineMenu
{

inline const char* Name(Kind kind)
{
    if (kind == Kind::Mochizuki) return "Mochizuki NR";
    if (kind == Kind::Daniel) return "Daniel NR";
    return "Kapalı";
}
// Local checks never load a provider or infer GPU compatibility.
template<class Read,class Check,class Queue>
void Draw(Kind running,Kind pending,bool selectable,Read read,Check check,Queue queue)
{
    ImGui::Text("Son gerçek kaynağın NR motoru: %s", Name(running));
    ImGui::Text("Düzenlenen ve istenen profil: %s", Name(pending));
    if (ImGui::Button("Yerel model dosyalarını denetle")) check();
    const auto files=read();
    if (files.State()==AssetValidity::Phase::Pending)
        ImGui::TextDisabled("Yerel motor ve model dosyaları denetleniyor.");
    else if (files.State()==AssetValidity::Phase::StartFailed)
        ImGui::TextDisabled("Denetim başlatılamadı. Yeniden deneyebilirsiniz.");
    else if (files.State()!=AssetValidity::Phase::Checked)
        ImGui::TextDisabled("Yerel motor ve model dosyaları henüz denetlenmedi.");
    else {
        ImGui::TextWrapped(files.Mochi() ? "Mochizuki: yerel DLL, model kimlikleri ve gölgelendiriciler doğrulandı."
                                      : "Mochizuki kullanılamıyor: yerel dosya, model veya bildirim eksik ya da geçersiz.");
        ImGui::TextWrapped(files.Daniel() ? "Daniel: yerel host ve NR model dosyasının kimliği doğrulandı."
                                       : "Daniel kullanılamıyor: yerel host veya NR model kaydı eksik ya da geçersiz.");
    }
    if (pending != running)
        ImGui::TextWrapped("İstenen motor: %s. Hazırlık ve mevcut işin tamamlanması bekleniyor; önceki motor korunuyor.", Name(pending));
    else
        ImGui::TextDisabled("Motor seçimi bu oturumda uygulanır. Kaydet, seçimi sonraki oturum için saklar.");
    if (!selectable)
        ImGui::TextDisabled("Motor seçimi bu oturumun ayar şemasında kullanılamıyor.");
    ImGui::TextDisabled("Dosya doğrulaması GPU uyumluluğunu ve görüntü işlemeyi doğrulamaz.");
    ImGui::BeginDisabled(!selectable);
    if (ImGui::BeginCombo("NR motoru", Name(pending))) {
        for (const auto kind : {Kind::Off,Kind::Mochizuki, Kind::Daniel}) {
            const bool available = kind==Kind::Off || (kind == Kind::Mochizuki ? files.Mochi() : files.Daniel());
            ImGui::BeginDisabled(!available);
            if (ImGui::Selectable(Name(kind), pending == kind)) {
                const auto current=read();
                if(kind==Kind::Off || (current.word==files.word &&
                   (kind==Kind::Mochizuki ? current.Mochi() : current.Daniel())))queue(kind,true);
            }
            ImGui::EndDisabled();
            if (pending == kind) ImGui::SetItemDefaultFocus();
        }
        ImGui::EndCombo();
    }
    ImGui::EndDisabled();
}
}
