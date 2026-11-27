#include "../OptiScaler/menu/LemmylevniLocale.h"
#include "../OptiScaler/menu/LemmylevniFont.h"
#include "../OptiScaler/dlssnr/backend/LemmylevniControlsMenu.h"
#include "../OptiScaler/include/imgui/imgui_internal.h"
#include <cassert>
#include <iostream>

static bool translatedLanguage=false,translatedCheckbox=false,translatedColumn=false,translatedCopy=false;
static ImGui::DisplayTextTranslator productionTranslator=nullptr;
static void ObserveDisplay(const char*& text,const char*& end)
{
    productionTranslator(text,end);
    const std::string_view displayed(text,end?static_cast<size_t>(end-text):std::strlen(text));
    translatedLanguage|=displayed=="Arayüz dili: Türkçe";
    translatedCheckbox|=displayed=="Hızlı geçişleri aç";
    translatedColumn|=displayed=="Sütunu sığdır";
    translatedCopy|=displayed=="Bağlantıyı kopyala";
}

int main()
{
    ImGui::CreateContext();auto& io=ImGui::GetIO();io.IniFilename=nullptr;
    io.DisplaySize={1400,1000};io.DeltaTime=1.f/60;io.BackendFlags|=ImGuiBackendFlags_RendererHasTextures;
    // A missing custom font must still render Turkish; old EN preferences normalize to TR.
    io.FontDefault=Lemmylevni::UI::AddMenuFont(*io.Fonts,17,"/a/nonexistent/menu-font.ttf");
    assert(io.FontDefault);
    DlssNr::LemmylevniControls::Options request;request.fast.on=true;
    MochizukiNrInfo info{};info.struct_size=sizeof info;info.fast_state=MOCHIZUKI_NR_FAST_SUBMITTED;
    info.fast_settings_key=nr::lemmy_fast::settings_key(request.fast);info.fast_observed_tick=1000;
    info.fast_real_passes=1;info.fast_requested_passes=3;info.fast_frame_id=17;
    ImGuiID checkboxId=0,languageId=0;
    auto draw=[&](const char* lang){
        ImGui::NewFrame();Lemmylevni::Locale::Scope locale(lang);
        productionTranslator=ImGui::SetDisplayTextTranslator(ObserveDisplay);
        assert(productionTranslator==Lemmylevni::Locale::TranslateSpan);
        ImGui::SetNextWindowPos({10,10});ImGui::SetNextWindowSize({1300,950});ImGui::Begin("UI fixture");
        const auto current=ImGui::GetID("Passes (fast)##Lemmylevni");
        const auto currentLanguage=ImGui::GetID("Menu language##LemmylevniLanguage");
        if(checkboxId)assert(checkboxId==current&&languageId==currentLanguage);
        checkboxId=current;languageId=currentLanguage;
        ImGui::LogToBuffer();std::string language=lang;Lemmylevni::Locale::DrawLanguageSelector(language);
        assert(language=="tr" && Lemmylevni::Locale::Normalize(lang)=="tr");
        DlssNr::LemmylevniControls::DrawFastPasses(request);
        DlssNr::LemmylevniControls::DrawFastStatus(request,&info,true,true,1001);
        ImGui::MenuItem(ImGui::LocalizeGetMsg(ImGuiLocKey_TableSizeOne));
        ImGui::MenuItem(ImGui::LocalizeGetMsg(ImGuiLocKey_CopyLink));
        const std::string visible=ImGui::GetCurrentContext()->LogBuffer.c_str();
        ImGui::TextUnformatted("Çç Ğğ İı Öö Şş Üü");
        auto* baked=ImGui::GetFontBaked();
        for(ImWchar point:{0x00C7,0x00E7,0x011E,0x011F,0x0130,0x0131,0x00D6,0x00F6,0x015E,0x015F,0x00DC,0x00FC,0x2013,0x2014,0x2019}){
            const auto* glyph=baked->FindGlyph(point);assert(glyph&&glyph->Codepoint==point);
        }
        ImGui::LogFinish();ImGui::End();ImGui::Render();return visible;
    };
    const auto en=draw("en"),tr=draw("tr"),unknown=draw("invalid");
    // ImGui's log intentionally retains original widget labels; observe its
    // actual display callback after translation, where the glyphs are drawn.
    assert(en.find("Arayüz dili: Türkçe")!=en.npos&&translatedLanguage&&translatedCheckbox);
    assert(en.find("submitted to the GPU")==en.npos&&tr.find("GPU kuyruğuna gönderildi")!=tr.npos);
    assert(unknown.find("Arayüz dili: Türkçe")!=unknown.npos);
    assert(translatedColumn&&translatedCopy);
    assert(tr.find("Last submitted frame")==tr.npos&&tr.find("Son gönderilen kare: 17")!=tr.npos);
    request.fast.on=false;const auto off=draw("tr");
    assert(off.find("Hızlı Geçiş: Kapalı")!=off.npos&&off.find("GPU kuyruğuna gönderildi")==off.npos);
    request.fast.on=true;info.struct_size=352;const auto old=draw("tr");
    assert(old.find("Bu çalışma zamanı sürümü")!=old.npos&&old.find("GPU kuyruğuna gönderildi")==old.npos);
    info.struct_size=sizeof info;request.fast.passes=3;const auto pending=draw("tr");
    assert(pending.find("Yeni ayarlar için kare bekleniyor")!=pending.npos&&pending.find("GPU kuyruğuna gönderildi")==pending.npos);
    request.interleaved=3;request.interleavedPreset=2;
    const auto selected=draw("tr");
    assert(selected.find("Interleaved")!=selected.npos && selected.find("Fast ayarı")!=selected.npos);
    assert(selected.find("Yeni ayarlar için kare bekleniyor")==selected.npos);
#ifdef MOCHIZUKI_NR_INFO_INTERLEAVED_BYTES
    info.interleaved_state=MOCHIZUKI_NR_IL_SUBMITTED;info.interleaved_requested_passes=3;info.interleaved_preset=2;
    info.interleaved_flags=MOCHIZUKI_NR_IL_ACTIVE|MOCHIZUKI_NR_IL_MOTION|MOCHIZUKI_NR_IL_RESET;
    info.fast_real_passes=3;const auto interleaved=draw("tr");
    assert(interleaved.find("Interleaved: GPU kuyruğuna gönderildi")!=interleaved.npos);
    assert(interleaved.find("gerçek ağ geçişi: 3")!=interleaved.npos && interleaved.find("Derinlik: yok")!=interleaved.npos);
#endif
    ImGui::DestroyContext();
    std::cout<<"Gerçek ImGui CPU çizimi: EN/geçersiz tercihler Türkçeye döndü; kimlikler, hızlı geçiş durumları ve Türkçe glifler korundu\n";
}
