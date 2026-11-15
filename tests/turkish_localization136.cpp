#include "menu/LemmylevniLocale.h"
#include "imgui/imgui_internal.h"
#include <cassert>
#include <cstring>
int main(int argc,char** argv){
 using namespace Lemmylevni::Locale;
 assert(argc==2);IMGUI_CHECKVERSION();ImGui::CreateContext();auto& io=ImGui::GetIO();io.IniFilename=nullptr;io.DisplaySize={1280,720};io.DeltaTime=1.f/60.f;
 static const ImWchar ranges[]={0x20,0x17f,0};auto* font=io.Fonts->AddFontFromFileTTF(argv[1],18,nullptr,ranges);assert(font);
 unsigned char* pixels;int w,h;io.Fonts->GetTexDataAsRGBA32(&pixels,&w,&h);assert(pixels&&w>0&&h>0);
 for(auto cp:{0x00c7,0x00e7,0x011e,0x011f,0x0130,0x0131,0x00d6,0x00f6,0x015e,0x015f,0x00dc,0x00fc})assert(font->GetFontBaked(18)->FindGlyphNoFallback(ImWchar(cp)));
 for(const auto& e:Catalogue){assert(FindEntry(e.english)==&e);assert(std::strcmp(Translate(e.english.data()),e.turkish)==0);}
 assert(TranslateDisplay("AMD pre-SR: nonzero colour subrect origin unsupported") ==
        "AMD pre-SR: renk alt alanı sıfırdan başlayan bir konumda olmalı");
 assert(TranslateDisplay("AMD neural on Vulkan: a shared D3D12 fence could not be created; NR is off until the game restarts") ==
        "Vulkan üzerinde AMD NR: paylaşımlı D3D12 fence oluşturulamadı. Oyun yeniden başlatılana kadar NR kapalı");
 assert(TranslateDisplay("person model ready | CPU 12 ms") == "Kişi modeli hazır | CPU 12 ms");
 assert(TranslateDisplay("cannot start person worker (5)") == "Kişi yardımcı işlemi başlatılamadı (5)");
 assert(TranslateDisplay("lmxxf: EnqueueHip failed: VK_ERROR_DEVICE_LOST at C:\\Games\\foo.dll") ==
        "Mochizuki: EnqueueHip başarısız oldu: VK_ERROR_DEVICE_LOST at C:\\Games\\foo.dll");
 assert(TranslateDisplay("NR without upscaling: GPU timeout on the previous frame; NR goes on once that frame finishes")
        .find("önceki kare") != std::string::npos);
 assert(std::strcmp(Translate("CC_SILVER_AARDWOLD"),"CC_SILVER_AARDWOLD")==0);assert(Normalize("en")=="tr");
 for(int pass=0;pass<2;++pass){ImGui::NewFrame();ImGui::SetNextWindowSize({900,500});ImGui::Begin("Yerelleştirme testi");
 auto id=ImGui::GetID("Enable##stable136");{
  Scope scope("tr");assert(ImGui::GetID("Enable##stable136")==id);
  for(const auto& e:Catalogue)if(e.formatSafe)assert(std::strcmp(TranslateFormat(e.english.data()),e.turkish)==0);
  bool enabled=false;ImGui::Checkbox("Enable##stable136",&enabled);ImGui::TextUnformatted("Çığ, ışık, görüntü, öğe, şeffaflık");ImGui::Text("HUD katmanı: %s","Güncel katman kanıtı yok");
  auto label=PrintLabel("Value %u##preserved",17u);assert(label=="Value 17##preserved");
  {Scope nested("en");assert(ActiveDynamicCatalogue!=nullptr);}assert(ActiveDynamicCatalogue!=nullptr);
 }assert(ActiveDynamicCatalogue==nullptr);assert(ImGui::GetID("Enable##stable136")==id);ImGui::End();ImGui::Render();if(pass)assert(ImGui::GetDrawData()->TotalVtxCount>0);
 }
 ImGui::DestroyContext();
}
