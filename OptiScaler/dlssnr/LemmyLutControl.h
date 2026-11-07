#pragma once
#include "LemmyLutLooks.h"
#include "LemmyFilmLutData.h"
#include "backend/mochizuki_runtime/LemmylevniSettingsWin.h"
#include "../menu/LemmylevniHelp.h"
#include <Util.h>
#include <imgui/imgui.h>
#include <filesystem>
#include <cctype>
#include <fstream>
#include <mutex>
#include <map>
#include <locale>
#include <windows.h>

namespace LemmyLut {
struct PreparedSettings {Settings settings;std::shared_ptr<const Stack> stack;std::string error;};
class Control {
 std::filesystem::path root,ini;
 std::vector<std::string> files;
 std::vector<Request> requests;
 std::map<std::string,std::shared_ptr<const Cube>> cache;
 LookSession lookSession;
 bool enabled=false;
 std::string error,gpu="Not used yet. LUT requires an eligible source picture.";
 mutable std::mutex mutex;
 std::shared_ptr<const Stack> published=std::make_shared<Stack>();
 static bool Safe(const std::string& f){
  if(!SafeCubeName(f))return false;
  try {
   auto p=std::filesystem::u8path(f);auto ext=p.extension().string();for(auto& c:ext)c=char(std::tolower((unsigned char)c));
   return ext==".cube"&&p.filename()==p;
  } catch(const std::filesystem::filesystem_error&) { return false; }
 }
 bool Publish(const Settings& settings){
  auto ownership=lookSession;ownership.Observe(settings);
  PreparedSettings next;
  if(!PrepareSettings(settings,next)){
   error=next.error.empty()?"LUT ayarı geçersiz; önceki görüntü ayarı korunuyor.":std::move(next.error);return false;
  }
  CommitPrepared(std::move(next));lookSession=ownership;return true;
 }
 static std::shared_ptr<const Cube> BuiltinFilmCube(){
  static const std::shared_ptr<const Cube> cube=[] {
   auto next=std::make_shared<Cube>();next->size=FilmData::Size;
   next->rgb.assign(FilmData::Rgb.begin(),FilmData::Rgb.end());return next;
  }();
  return cube;
 }
 void Scan(){
  files.clear();std::error_code ec;
  for(std::filesystem::directory_iterator it(root,ec),end;!ec&&it!=end;it.increment(ec)){
   if(it->is_regular_file(ec)){auto bytes=it->path().filename().u8string();std::string n(bytes.begin(),bytes.end());if(Safe(n))files.push_back(n);}
   if(files.size()>=256)break;
  }
  std::sort(files.begin(),files.end());cache.clear();
 }
 void Load(){
  std::string text;bool missing=false;Settings settings;
  if(!lemmy::store::ReadText(ini,text,missing)||!ParseSettings(text,settings,error)){
   enabled=false;requests.clear();if(error.empty())error="LUT ayarları okunamadı; LUT kapalı.";return;
  }
  enabled=settings.enabled;requests=std::move(settings.layers);Scan();Publish({enabled,requests});
 }
 bool Save(){
  const auto text=SerializeSettings({enabled,requests});
  lemmy::store::WindowsOps ops(ini);std::string previous;bool missing=false;
  if(text.empty()||!ops.Lock()||!ops.Read(previous,missing)||!ops.Stage(text)||!ops.Publish()){
   error="LUT settings were not saved. Previous file kept.";return false;}
  return true; // WindowsOps releases the lock and removes failed temporary files.
 }
 public:
 explicit Control(std::filesystem::path folder):root(folder/L"LUTs"),ini(folder/L"lemmylevni-lut.ini"){try{Load();}catch(const std::exception&){enabled=false;requests.clear();error="Could not load LUT settings. LUT is off.";}}
 std::shared_ptr<const Stack> Snapshot()const{std::lock_guard lock(mutex);return published;}
 Settings CurrentSettings()const{return {enabled,requests};} // UI thread only, including disabled/missing files.
 bool PrepareSettings(const Settings& settings,PreparedSettings& prepared){
  prepared={};
  if(!ValidSettings(settings)){prepared.error="LUT ayarı geçersiz; önceki görüntü ayarı korunuyor.";return false;}
  auto next=std::make_shared<Stack>();next->enabled=settings.enabled;prepared.settings=settings;
  for(const auto& r:settings.layers){
   if(!settings.enabled||!r.enabled||r.file.empty()){
    next->layers.push_back({nullptr,r.strength,r.input,r.file,r.enabled});continue;
   }
   if(IsBuiltinFilmReference(r.file)){
    next->layers.push_back({BuiltinFilmCube(),r.strength,r.input,r.file,r.enabled});continue;
   }
   auto p=cache.find(r.file);
   if(p==cache.end()){
    auto cube=std::make_shared<Cube>();std::string why;const auto path=root/std::filesystem::u8path(r.file);
    const DWORD attributes=GetFileAttributesW(path.c_str()),folderAttributes=GetFileAttributesW(root.c_str());
    const bool safe=Safe(r.file)&&attributes!=INVALID_FILE_ATTRIBUTES&&folderAttributes!=INVALID_FILE_ATTRIBUTES&&
      !(attributes&FILE_ATTRIBUTE_REPARSE_POINT)&&!(folderAttributes&FILE_ATTRIBUTE_REPARSE_POINT);
    std::ifstream f;if(safe)f.open(path);
    if(!safe||!f||!Parse(f,*cube,why)){
     prepared.error+=r.file+": "+(why.empty()?"LUT yüklenemedi.":why)+"\n";continue;
    }
    p=cache.emplace(r.file,std::move(cube)).first;
   }
   next->layers.push_back({p->second,r.strength,r.input,r.file,r.enabled});
  }
  if(!prepared.error.empty())return false;
  prepared.stack=std::move(next);return true;
 }
 void CommitPrepared(PreparedSettings next){
  // Full profile callers publish here too: they cannot inherit an earlier session's ownership.
  lookSession.Clear();
  enabled=next.settings.enabled;requests=std::move(next.settings.layers);error=std::move(next.error);
  std::lock_guard lock(mutex);published=std::move(next.stack);
 }
 bool SetSettings(const Settings& settings){
  PreparedSettings prepared;if(!PrepareSettings(settings,prepared))return false;
  CommitPrepared(std::move(prepared));return true;
 }
 bool ApplyFilm(){
  auto ownership=lookSession;Settings settings;std::string why;
  if(!ownership.StageFilm(CurrentSettings(),settings,why)){error=std::move(why);return false;}
  PreparedSettings next;
  if(!PrepareSettings(settings,next)){
   error=next.error.empty()?"Film hazırlanamadı; önceki LUT ayarları korunuyor.":std::move(next.error);return false;
  }
  CommitPrepared(std::move(next));lookSession=ownership;return true;
 }
 bool UndoFilm(){
  auto ownership=lookSession;Settings settings;std::string why;
  if(!ownership.StageUndo(CurrentSettings(),settings,why)){error=std::move(why);return false;}
  PreparedSettings next;
  if(!PrepareSettings(settings,next)){
   error=next.error.empty()?"Film geri alınamadı; önceki LUT ayarları korunuyor.":std::move(next.error);return false;
  }
  CommitPrepared(std::move(next));lookSession=ownership;return true;
 }
 void Status(const std::string& text){std::lock_guard lock(mutex);gpu=text;}
 void Draw(bool finalLinear=false,bool turkish=false){
  if(!ImGui::TreeNode("Post-NR LUT"))return;
  auto editing=CurrentSettings();
  bool changed=ImGui::Checkbox("Enable LUT stack",&editing.enabled);
  Lemmylevni::UI::Tooltip("Optional colour grading after NR. Off preserves the existing render path. This is not a neural model or an FPS boost.");
  if(finalLinear)ImGui::TextWrapped("%s",turkish?
   "Son doğrusal Rec.709 görüntüsüne yukarıdan aşağıya uygulanır. sRGB LUT için ikinci girdi uzayını seçin; dönüşümsüz mod doğrusal LUT verisidir.":
   "Applied top to bottom to the final linear Rec.709 picture. Select the second input-space mode for an sRGB LUT; no-conversion mode means linear LUT data.");
  else ImGui::TextWrapped("Applied top to bottom after NR, at the selected NR placement.");
  ImGui::TextWrapped("Film renk ve ton LUT’u, özgün bir sRGB renk tablosudur. Başlangıç kuvveti 0.75; girdi 0 görüntü değerlerini doğrudan kullanır. Yalnız gerçek doğrusal Rec.709 görüntüsünde girdi 1 seçin. HDR veya renk uzayı otomatik değiştirilmez.");
  if(!editing.enabled)ImGui::TextWrapped("Film etkisini görmek için genel LUT kutusunu açın. Genel anahtar kapalıyken katman eklenebilir.");
  ImGui::TextWrapped("Renk karşılaştırması için Film katmanının açık/kapalı kutusunu kullanın; kuvveti 0–1 arasında ayarlayın. Geri alma, sonradan düzenlediğiniz Film katmanını korur.");
  for(size_t i=0;i<editing.layers.size();++i){
   auto& r=editing.layers[i];ImGui::PushID(int(i));
   changed|=ImGui::Checkbox("Katman açık",&r.enabled);
   Lemmylevni::UI::Tooltip("Kapalı katman işlenmez; dosyası, kuvveti ve sırası korunur. Genel LUT anahtarı katmanların kendi durumunu değiştirmez.");
   const char* selected=IsBuiltinFilmReference(r.file)?"Film renk ve ton LUT’u":(r.file.empty()?"Select a .cube file":r.file.c_str());
   if(ImGui::BeginCombo("LUT file",selected)){
    for(auto& n:files)if(ImGui::Selectable(n.c_str(),n==r.file)){r.file=n;changed=true;}
    ImGui::EndCombo();}
   Lemmylevni::UI::Tooltip("3D .cube files (2..65) from the LUTs folder beside the active host. Rescan after adding files. 1D and camera-log packs are unsupported.");
   changed|=ImGui::SliderFloat("Strength",&r.strength,0,1,"%.2f");
   Lemmylevni::UI::Tooltip("0 bypasses this LUT. 1 applies its full colour transform. Strong looks can alter skin tones and highlight detail.");
   const char* modes[]={"Image values (no conversion)","Linear Rec.709 picture / sRGB LUT"};
   changed|=ImGui::Combo("Input space",&r.input,modes,2);
   Lemmylevni::UI::Tooltip("Choose the actual picture/LUT encoding. Linear mode converts a linear SDR picture to sRGB for the LUT and back. No automatic HDR/PQ, ARRI LogC or colour gamut conversion.");
   bool remove=false;
   ImGui::BeginDisabled(i==0);if(ImGui::SmallButton("Up")){std::swap(editing.layers[i],editing.layers[i-1]);changed=true;}ImGui::EndDisabled();ImGui::SameLine();
   ImGui::BeginDisabled(i+1==editing.layers.size());if(ImGui::SmallButton("Down")){std::swap(editing.layers[i],editing.layers[i+1]);changed=true;}ImGui::EndDisabled();ImGui::SameLine();
   if(ImGui::SmallButton("Remove"))remove=true;
   ImGui::PopID();ImGui::Separator();
   if(remove){editing.layers.erase(editing.layers.begin()+i);changed=true;break;}
  }
  ImGui::BeginDisabled(editing.layers.size()>=4);
  if(ImGui::Button("Add LUT")){Request request;request.input=finalLinear?1:0;editing.layers.push_back(request);changed=true;}ImGui::EndDisabled();ImGui::SameLine();
  if(ImGui::Button("Rescan")){Scan();changed=true;}ImGui::SameLine();
  const bool save=ImGui::Button("Save LUT settings");
  // UI controls edit only this candidate. A missing/invalid file never publishes a partial stack.
  const bool ready=!changed||Publish(editing);
  if(save&&ready)Save();
  if(ImGui::Button("Film renk ve ton LUT’unu ekle")&&ready)ApplyFilm();
  ImGui::SameLine();if(ImGui::Button("Film eklemesini geri al")&&ready)UndoFilm();
  if(!error.empty())ImGui::TextWrapped("%s",error.c_str());
  std::string status;{std::lock_guard lock(mutex);status=gpu;}ImGui::TextWrapped("Status: %s",ImGui::TranslateTextFormat(status.c_str()));
  ImGui::TextWrapped("SDR colour grading. HDR and unbaked camera-log LUTs are not supported in this revision.");
  ImGui::TreePop();
 }
};
inline Control& Controls(){static auto* c=new Control(Util::DllPath().parent_path());return *c;}
}
