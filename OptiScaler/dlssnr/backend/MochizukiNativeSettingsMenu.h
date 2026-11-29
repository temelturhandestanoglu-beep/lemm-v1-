#pragma once
#include "LemmylevniControls.h"
#include "MochizukiRouteController.h"
#include "MochizukiOfficialControlsMenu.h"
#include <imgui/imgui.h>
#include <algorithm>
#include <cstring>
#include <vector>

namespace DlssNr::LemmylevniControls {
// Returns true when native controls own the requested processing. The host must not draw live-looking custom
// controls underneath: their existing ABI addresses the compatibility adapter only.
inline bool DrawNativeSettings(const mochi::settings110::RouteRequest& request=NativeRouteRequest(),const std::string* observation=nullptr)
{
    static std::string status,original;
    static std::vector<char> buffer;
    static bool loaded=false,dirty=false;
    ImGui::SeparatorText("Mochi 0.1.0 işleme yolu");
    ImGui::TextWrapped("%s",Backend::MochizukiRouteStatus().c_str());
    const bool native=request.requiresNative||request.preference==mochi::settings110::Preference::Native;
    const bool editableNative=!request.blocked&&(request.preference==mochi::settings110::Preference::Native||
        (request.preference==mochi::settings110::Preference::Automatic&&request.requiresNative));
    const bool pending=dirty||OfficialControlsPending();
    ImGui::TextWrapped("Aynı Mochi çekirdeği iki kaynak yolunu tek sahiplikle kullanır. Uyumluluk yolu mevcut Lemmylevni denetimlerini; resmî kaynak yolu katmanları, wilsjo2, Present, Frame Reuse ve resmî tanılama araçlarını çalıştırır.");
    ImGui::BeginDisabled(pending);
    if(ImGui::Button("Resmî oyun kaynağına geç")){
        if(SelectNativeAdapter("native",status)){
            loaded=false;RefreshOfficialControls();
            status="Resmî kaynak yolu istendi. Geçiş ve eksik giriş durumu yukarıda gösterilir.";
        }
    }
    ImGui::SameLine();
    if(ImGui::Button("Lemmylevni uyumluluk denetimleri")){
        if(SelectNativeAdapter("compatibility",status)){
            loaded=false;RefreshOfficialControls();status="Uyumluluk yolu istendi. Yalnız resmî yolda çalışabilen etkin ayarlar varsa nedenleri aşağıda gösterilir.";
        }
    }
    ImGui::EndDisabled();
    if(pending)ImGui::TextDisabled("Yol değiştirmeden önce düzenlemeyi uygulayın veya dosyayı yeniden okuyun.");
    ImGui::BeginDisabled(pending||!editableNative);
    if(ImGui::Button("Resmî pencereyi aç"))
        status=Backend::MochizukiOpenNativeControls()?"Resmî pencerenin açılması istendi.":
            "Açılma isteği alınamadı; çalışma yolu durumunu kontrol edin.";
    ImGui::EndDisabled();
    for(const auto& reason:request.reasons)ImGui::TextWrapped("%s",reason.c_str());
    if(request.blocked)ImGui::TextColored(ImVec4(1,.55f,.25f,1),"İstenen yol kullanılamıyor; başka yöntem sessizce seçilmez.");
    if(native&&request.compatibilityExtensions){
        ImGui::TextWrapped("Bu özel ayarları kullanmak için uyumluluk yolunu seçin. Aşağıdaki düğme özel Fast, geçişe uydurma, Halo/Glow Guard ve ek Warm-up tercihlerini kapatır; seçilen modeli ve resmî Fast ayarlarını korur.");
        ImGui::BeginDisabled(pending);
        if(ImGui::Button("Uyumluluk uzantılarını kapat##Mochi010OfficialMethods")){
            std::string current;
            if(ReadNativeConfig(current,status)&&SaveNativeConfig(current,mochi::settings110::DisableCompatibilityExtensionsForNative(current),status)){
                loaded=false;RefreshOfficialControls();status="Özel uyumluluk uzantıları kapatıldı; resmî yöntemler ve model seçimi korundu.";
            }
        }
        ImGui::EndDisabled();
    }

    DrawOfficialControls(editableNative&&!dirty,observation);
    if(dirty)ImGui::TextDisabled("INI düzenlemesi bekliyor; yeni denetimleri kullanmadan önce uygulayın veya yeniden okuyun.");

    if(ImGui::CollapsingHeader("Tüm resmî ayarlar ve katman dosyası##Mochi010Ini")){
        const auto reload=[&](const std::string* current=nullptr){
            std::string text;
            if(current){
                if(current->empty())return;
                text=*current;
            }else if(!ReadNativeConfig(text,status))return;
            original=std::move(text);buffer.assign(mochi::settings110::MaximumBytes+1,0);
            std::copy(original.begin(),original.end(),buffer.begin());loaded=true;dirty=false;status.clear();
        };
        if(!loaded)reload(observation);
        ImGui::TextWrapped("Resmî denetimler aynı dlssnr-amd.ini dosyasını okur. [LayerN] ile her katmanın Network, Processing, Placement ve ayarları ayrı seçilir. Frame Reuse yalnız Present, geçerli hareket ve eşlenmiş gecikmeli girdilerle çalışır; Interleaved ile birleşmez. Oyunu yeniden başlatma gerektiren resmî ayarlar bu gereksinimi korur.");
        ImGui::TextWrapped("Bu düzenleyicide resmî görüntü ayarlarını değiştirmek için [Lemmylevni] Adapter=native seçin. Uyumluluk yolunun mevcut görüntü ayarları aşağıdaki Lemmylevni denetimlerinden değiştirilir.");
        ImGui::TextWrapped("F5 mevcut Lemmylevni işlevinde kalır. Resmî ekran görüntüsü işlevini kendi arayüzündeki düğmeden veya F5 dışında atadığınız tuştan kullanın.");
        if(loaded){
            ImGui::BeginDisabled(OfficialControlsPending());
            if(ImGui::InputTextMultiline("##Mochi010Document",buffer.data(),buffer.size(),
                  ImVec2(-1,ImGui::GetTextLineHeight()*20),ImGuiInputTextFlags_AllowTabInput))dirty=true;
            ImGui::BeginDisabled(!dirty);
            if(ImGui::Button("Dosyayı uygula##Mochi010Apply")){
                const std::string edited(buffer.data());
                if(SaveNativeConfig(original,edited,status)){
                    original=edited;dirty=false;RefreshOfficialControls();
                    status="Ayar dosyası kaydedildi; yeni ayarlar işleme yolu geçişi tamamlanınca uygulanacak.";
                }
            }
            ImGui::EndDisabled();ImGui::SameLine();
            ImGui::EndDisabled();
        }
        if(ImGui::Button("Dosyayı yeniden oku##Mochi010Reload"))reload();
    }
    if(!status.empty())ImGui::TextWrapped("%s",status.c_str());
    if(native)ImGui::TextWrapped("Resmî yol istendi. Yukarıdaki denetimler ve resmî pencere aynı ayar dosyasını kullanır. Lemmylevni uyumluluk ayarları dosyada korunur.");
    return native||request.blocked;
}
} // namespace DlssNr::LemmylevniControls
