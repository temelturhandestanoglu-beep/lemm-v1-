#!/usr/bin/env python3
"""Film LUT üretim oturum/ayar/profil ve gerçek Control gövdesi CPU sınamaları."""
import argparse, hashlib, json, subprocess, sys
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',required=True,type=Path);a=p.parse_args()
repo=Path(__file__).resolve().parents[1];out=a.out.resolve()
if out.exists() and any(out.iterdir()):p.error('Yeni veya boş kanıt klasörü gerekli.')
out.mkdir(parents=True,exist_ok=True);records=[]
control=(repo/'OptiScaler/dlssnr/LemmyLutControl.h').read_text()
body=control[control.index('namespace LemmyLut {'):]
preamble=r"""
#include "dlssnr/LemmyLutSettings.h"
#if __has_include("dlssnr/LemmyLutLooks.h")
#include "dlssnr/LemmyLutLooks.h"
#endif
#if __has_include("dlssnr/LemmyFilmLutData.h")
#include "dlssnr/LemmyFilmLutData.h"
#endif
#include <filesystem>
#include <fstream>
#include <iostream>
#include <map>
#include <mutex>
#include <cctype>
#include <stdexcept>
#include <cstdlib>
#include <new>
static int failAllocation=-1;
void* operator new(std::size_t size){if(failAllocation==0){failAllocation=-1;throw std::bad_alloc();}if(failAllocation>0)--failAllocation;if(auto p=std::malloc(size?size:1))return p;throw std::bad_alloc();}
[[gnu::noinline]] void operator delete(void* pointer) noexcept {std::free(pointer);}
[[gnu::noinline]] void operator delete(void* pointer,std::size_t) noexcept {std::free(pointer);}
using DWORD=unsigned long;
constexpr DWORD INVALID_FILE_ATTRIBUTES=~DWORD(0),FILE_ATTRIBUTE_REPARSE_POINT=1024;
static int diskReads=0,storeWrites=0;
template<class C> DWORD GetFileAttributesW(const C* path){++diskReads;return std::filesystem::exists(std::filesystem::path(path))?0:INVALID_FILE_ATTRIBUTES;}
namespace lemmy::store {
inline bool ReadText(const std::filesystem::path&,std::string& text,bool& missing){text.clear();missing=true;return true;}
struct WindowsOps {
 explicit WindowsOps(const std::filesystem::path&){}
 bool Lock(){++storeWrites;return true;}
 bool Read(std::string&,bool&){return true;}
 bool Stage(const std::string&){return true;}
 bool Publish(){return true;}
};
}
namespace Util {inline std::filesystem::path DllPath(){return "/unused/host.dll";}}
namespace Lemmylevni::UI {inline void Tooltip(const char*){}}
namespace ImGui {
inline std::string press;
inline bool TreeNode(const char*){return true;}
inline void TreePop(){}
inline bool Checkbox(const char* text,bool* value){if(press==text){press.clear();*value=!*value;return true;}return false;}
inline void TextWrapped(const char*,...){}
inline void PushID(int){}
inline void PopID(){}
inline bool BeginCombo(const char*,const char*){return false;}
inline void EndCombo(){}
inline bool Selectable(const char*,bool){return false;}
inline bool SliderFloat(const char*,float*,float,float,const char*){return false;}
inline bool Combo(const char*,int*,const char* const*,int){return false;}
inline void BeginDisabled(bool){}
inline void EndDisabled(){}
inline bool Button(const char* text){if(press==text){press.clear();return true;}return false;}
inline bool SmallButton(const char* text){return Button(text);}
inline void SameLine(){}
inline void Separator(){}
inline const char* TranslateTextFormat(const char* text){return text;}
}
static void Check(bool value,const char* what){if(!value)throw std::runtime_error(what);}
"""
checks=r"""
template<class Control> void Run(const std::filesystem::path& root){
 using namespace LemmyLut;
 Control control(root);std::string error;
 std::filesystem::create_directories(root/"LUTs");
 {std::ofstream f(root/"LUTs"/"base.cube");f<<"LUT_3D_SIZE 2\n";for(int i=0;i<8;++i)f<<"0.2 0.4 0.6\n";}
 Settings initial{true,{{"base.cube",.35f,1,true}}};
 Check(control.SetSettings(initial),"Gerçek kullanıcı LUT dosyası hazırlanmalı");
 const auto snapshot=control.Snapshot();
 std::filesystem::remove(root/"LUTs"/"base.cube");
 ImGui::press="Rescan";control.Draw();
 Check(control.Snapshot()==snapshot&&control.CurrentSettings()==initial,"Başarısız hazırlık boş veya kısmi yığın yayımlamamalı");
 if constexpr(!requires(Control& c){c.ApplyFilm();c.UndoFilm();}){
  Check(false,"Control Film uygulama ve geri alma yolu eksik");
 }else{
  // Empty disabled state has no user-file I/O; Film uses the immutable embedded cube.
  Check(control.SetSettings({false,{}}),"Boş yığına geçilmeli");
  const int reads=diskReads,writes=storeWrites;
  Check(control.ApplyFilm(),"Yerleşik Film uygulanmalı");
  Check(diskReads==reads&&storeWrites==writes,"Film uygulama dosya erişimi veya ayar yazımı yapmamalı");
  const auto film=control.CurrentSettings();
  Check(!film.enabled&&film.layers.size()==1&&film.layers[0].file==FilmReference&&film.layers[0].input==0&&film.layers[0].strength==.75f,"Film ayarları, kapalı genel anahtar ve sRGB varsayılanı korunmalı");
  auto first=control.Snapshot();
  Check(!control.ApplyFilm()&&control.Snapshot()==first,"Yinelenen uygulama durumu yayımlamamalı");
  // Fail each allocation through CurrentSettings, session staging and stack preparation.
  for(int allocation=0;allocation<5;++allocation){
   const auto held=control.Snapshot();failAllocation=allocation;bool rejected=false;
   try{control.UndoFilm();}catch(const std::bad_alloc&){rejected=true;}
   failAllocation=-1;
   Check(rejected&&control.Snapshot()==held&&control.CurrentSettings()==film,"Ayırma hatası canlı ayarı ve sahipliği değiştirmemeli");
   Check(control.UndoFilm()&&control.CurrentSettings()==Settings{},"Oturumun kendi Film katmanı geri alınmalı");
   if(allocation<4)Check(control.ApplyFilm(),"Sonraki ayırma hatası senaryosu hazırlanmalı");
  }
  Check(control.ApplyFilm(),"Katman düzenleme testi hazırlanmalı");
  ImGui::press="Katman açık";control.Draw();
  ImGui::press="Katman açık";control.Draw();
  const auto toggled=control.CurrentSettings();
  Check(toggled.layers[0].enabled&&!control.UndoFilm()&&control.CurrentSettings()==toggled,"Kontrollerde A/B yapıp geri dönmek sahipliği canlandırmamalı");
  Check(control.SetSettings({false,{}}),"Yeni oturum temizlenmeli");
  Check(control.ApplyFilm(),"İkinci Film uygulaması başarılı olmalı");
  auto own=control.CurrentSettings();
  Check(control.SetSettings(own),"Tam profil aynı ayarla uygulanabilmeli");
  Check(!control.UndoFilm()&&control.CurrentSettings()==own,"Tam profil uygulaması eski oturum sahipliğini bırakmalı");
  Check(control.SetSettings({false,{{"a.cube"},{"b.cube"},{"c.cube"},{"d.cube"}}}),"Dört kapalı kullanıcı katmanı korunmalı");
  const auto full=control.CurrentSettings();const auto fullStack=control.Snapshot();
  Check(!control.ApplyFilm()&&control.CurrentSettings()==full&&control.Snapshot()==fullStack,"Dolu yığın hiçbir değeri değiştirmemeli");
  Check(control.SetSettings({true,{}})&&control.ApplyFilm(),"Etkin Film hazırlanmalı");
  auto active=control.Snapshot();Check(active->layers.size()==1&&active->layers[0].cube&&active->layers[0].cube->size==33,"Gömülü 33 küp gerçek yığına yüklenmeli");
  const auto cube=active->layers[0].cube;
  Check(control.SetSettings({true,{}})&&control.ApplyFilm()&&control.Snapshot()->layers[0].cube==cube,"Gömülü tablo bir kez hazırlanıp önbellekten kullanılmalı");
  Check(control.SetSettings({false,{{"missing.cube",.2f,1,true}}}),"Kapalı yığın eksik dosya ayarını korumalı");
  const auto disabled=control.Snapshot();const auto settings=control.CurrentSettings();
  auto failing=settings;failing.enabled=true;PreparedSettings prepared;
  Check(!control.PrepareSettings(failing,prepared)&&control.Snapshot()==disabled&&control.CurrentSettings()==settings,"Prepare hatası canlı yığını değiştirmemeli");
  Check(control.ApplyFilm(),"Genel anahtar kapalıyken dosya okunmadan Film eklenebilmeli");
  const auto held=control.Snapshot();const auto heldSettings=control.CurrentSettings();
  auto missingActive=heldSettings;missingActive.enabled=true;
  Check(!control.SetSettings(missingActive)&&control.Snapshot()==held&&control.CurrentSettings()==heldSettings,"Eksik etkin dosya bütün işlemi reddetmeli");
  Check(control.UndoFilm()&&control.CurrentSettings()==settings,"Başarısız profil hazırlığı geri alma kaydını bozmamalı");
  // Enabled missing files can originate at startup; adding Film must not publish a partial stack.
  {std::ofstream f(root/"LUTs"/"base.cube");f<<"LUT_3D_SIZE 2\n";for(int i=0;i<8;++i)f<<"0.2 0.4 0.6\n";}
  Check(control.SetSettings(initial),"Kullanıcı dosyası yeniden yüklenmeli");
  std::filesystem::remove(root/"LUTs"/"base.cube");ImGui::press="Rescan";control.Draw();
  const auto before=control.Snapshot();
  Check(!control.ApplyFilm()&&control.Snapshot()==before&&control.CurrentSettings()==initial,"Eksik etkin dosya Film eklemede kısmi uygulamaya yol açmamalı");
  // Both incomplete and malformed existing files must reach real Parse, not a missing-path double.
  for(const auto* corrupt:{"LUT_3D_SIZE 2\n0.2 0.4 0.6\n","LUT_3D_SIZE 2\nbozuk satır\n"}){
   auto restore=[&]{std::ofstream f(root/"LUTs"/"base.cube");f<<"LUT_3D_SIZE 2\n";for(int i=0;i<8;++i)f<<"0.2 0.4 0.6\n";};
   auto damage=[&]{std::ofstream f(root/"LUTs"/"base.cube");f<<corrupt;};
   restore();ImGui::press="Rescan";control.Draw();
   Check(control.SetSettings(initial),"Bozuk veri senaryosunda etkin kullanıcı dosyası kurulmalı");
   const auto pristine=control.Snapshot();damage();ImGui::press="Rescan";control.Draw();
   Check(control.Snapshot()==pristine&&control.CurrentSettings()==initial,"Mevcut bozuk kullanıcı dosyası Rescan sırasında yığını veya ayarları değiştirmemeli");
   PreparedSettings rejected;
   Check(!control.PrepareSettings(initial,rejected)&&!rejected.stack&&rejected.error.find("(satır ")!=std::string::npos,"Var olan bozuk dosya gerçek Parse tanısıyla ve yığın üretmeden reddedilmeli");
   Check(!control.ApplyFilm()&&control.Snapshot()==pristine&&control.CurrentSettings()==initial,"Parse-false Film ekleme hazırlığı önceki yığını ve ayarları korumalı");
   restore();ImGui::press="Rescan";control.Draw();
   Check(control.ApplyFilm(),"Onarılan kullanıcı dosyası üzerinde Film sahipliği kurulmalı");
   const auto ownedStack=control.Snapshot();const auto ownedSettings=control.CurrentSettings();
   damage();ImGui::press="Rescan";control.Draw();
   Check(control.Snapshot()==ownedStack&&control.CurrentSettings()==ownedSettings,"Sahip olunan Film varken bozuk dosya yeniden taraması canlı durumu korumalı");
   Check(!control.PrepareSettings(ownedSettings,rejected)&&!rejected.stack&&rejected.error.find("(satır ")!=std::string::npos,"Film içeren yığın da gerçek bozuk dosya ayrıştırmasında reddedilmeli");
   Check(!control.ApplyFilm()&&!control.UndoFilm()&&control.Snapshot()==ownedStack&&control.CurrentSettings()==ownedSettings,"Bozuk kullanıcı dosyasında reddedilen Film ve geri alma işlemleri sahipliği veya canlı durumu değiştirmemeli");
   restore();ImGui::press="Rescan";control.Draw();
   Check(control.CurrentSettings()==ownedSettings&&control.Snapshot()->layers.size()==2,"Dosya onarıldığında Rescan Film katmanını ve ayarları korumalı");
   Check(control.UndoFilm()&&control.CurrentSettings()==initial&&control.Snapshot()->layers.size()==1,"Bozuk dosya hataları ve onarım sonrası gerçek Undo önceki sahipliğin korunduğunu kanıtlamalı");
  }
 }
}
int main(int argc,char** argv){try{Check(argc==2,"Geçici klasör gerekli");Run<LemmyLut::Control>(argv[1]);std::cout<<"Gerçek Control hazırlama/yayın/geri alma davranışları geçti\n";return 0;}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}}
"""
unit=out/'lut_control.cpp';unit.write_text(preamble+body+checks)
for mode,flags in [('ubsan',['-O1','-g','-fsanitize=undefined','-fno-sanitize-recover=all']),('fast',['-O2','-ffast-math'])]:
 for name in ['lut_look_session','lut_control']:
  binary=out/(name+'-'+mode)
  for step,cmd in [('compile',['c++','-std=c++20','-Wall','-Wextra','-Werror','-Wno-deprecated-declarations',*flags,'-I'+str(repo/'OptiScaler'),str(unit if name=='lut_control' else repo/'tests'/(name+'.cpp')),'-o',str(binary)]),('run',[str(binary),str(out/('files-'+mode))] if name=='lut_control' else [str(binary)])]:
   r=subprocess.run(cmd,capture_output=True,text=True,cwd=repo);label=name+'-'+mode+'-'+step
   (out/(label+'.log')).write_text(r.stdout+r.stderr);records.append({'name':label,'command':cmd,'exit_code':r.returncode});print(label,r.returncode,flush=True)
   if r.returncode:break
sources=['OptiScaler/dlssnr/LemmyLutSettings.h','OptiScaler/dlssnr/backend/MochizukiNamedProfiles.h','OptiScaler/dlssnr/LemmyLutControl.h','OptiScaler/dlssnr/LemmyLutLooks.h','OptiScaler/dlssnr/LemmyFilmLutData.h','tests/lut_look_session.cpp','tests/test_lut_looks.py']
(out/'results.json').write_text(json.dumps({'commands':records,'source_sha256':{s:hashlib.sha256((repo/s).read_bytes()).hexdigest() for s in sources},'windows_executed':False,'gpu_executed':False,'scope':'Oturum/ayar/profil başlıkları ve Control namespace gövdesi aynen derlenir. Win32 öznitelik, WindowsOps ve ImGui sınırları taşınabilir çiftlerdir; gerçek .cube dosyası Parse ile yüklenir. UI ve gerçek GPU doğrulaması değildir.'},ensure_ascii=False,indent=2)+'\n')
sys.exit(int(any(r['exit_code'] for r in records)))
