#include "dlssnr/LemmyLutSettings.h"
#include "dlssnr/backend/MochizukiNamedProfiles.h"
#if __has_include("dlssnr/LemmyLutLooks.h")
#include "dlssnr/LemmyLutLooks.h"
#define HAVE_FILM_SESSION 1
#endif
#include <iostream>
#include <stdexcept>
static void Check(bool value,const char* text){if(!value)throw std::runtime_error(text);}
int main(){try{
 using namespace LemmyLut;
 const std::string film="@lemmylevni-film-v1";
 Settings source{false,{{"Kişisel.cube",.35f,1,false}}},back;
 Settings withFilm=source;withFilm.layers.push_back({film,.75f,0,true});
 std::string error;
 Check(!SerializeSettings(withFilm).empty(),"Yerleşik Film referansı ayar serileştirmesinde kabul edilmeli");
 Check(ParseSettings(SerializeSettings(withFilm),back,error)&&back==withFilm,"Yerleşik Film ayarları kaydet/yükle ile korunmalı");
 Check(!SafeCubeName(film),"Yerleşik referans dosya adı olmamalı");
 for(const auto* bad:{"@lemmylevni-film-v2","@LEMMYLEVNI-film-v1","@lemmylevni-film-v1/../x.cube","../@lemmylevni-film-v1","@lemmylevni-film-v1:stream","@lemmylevni-film-v1\\x.cube"}){
  auto invalid=withFilm;invalid.layers.back().file=bad;
  Check(!ValidSettings(invalid),"Benzer veya yol içeren yerleşik referans reddedilmeli");
  Check(!ParseSettings("[PostNRLUT]\nCount=1\nFile1="+std::string(bad)+"\n",back,error),"Zararlı referans ayrıştırılmamalı");
 }
 DlssNr::Appearance::Document document;document.name="Film testi";
 document.lut={{"Enabled","0"},{"Count","1"},{"File1",film},{"Strength1","0.75"},{"Input1","0"},{"LayerEnabled1","1"}};
 DlssNr::Appearance::Document decoded;
 Check(!DlssNr::Appearance::Serialize(document).empty()&&DlssNr::Appearance::Parse(DlssNr::Appearance::Serialize(document),decoded,error)&&decoded==document,"Adlandırılmış profil yerleşik Film referansını korumalı");
 for(const auto* bad:{"../@lemmylevni-film-v1","@lemmylevni-film-v1/../x.cube","@lemmylevni-film-v2"}){
  document.lut["File1"]=bad;Check(DlssNr::Appearance::Serialize(document).empty(),"Profil zararlı referansı reddetmeli");
 }
#ifndef HAVE_FILM_SESSION
 Check(false,"Film oturum davranışı eksik");
#else
 LookSession session;Settings next;
 Check(session.StageFilm(source,next,error),"Film katmanı hazırlanmalı");
 Check(next==withFilm&&source.layers.size()==1&&!next.enabled,"Yalnız sona katman eklenmeli, genel anahtar korunmalı");
 const auto applied=next;
 Check(!session.StageFilm(applied,next,error)&&next==applied,"Yinelenen Film eklenmemeli");
 Check(session.StageUndo(applied,next,error)&&next==source,"Sahip olunan katman geri alınmalı");
 Check(!session.StageUndo(next,back,error),"Geri alma yalnız bir kez yapılmalı");
 Settings full{true,{{"a.cube"},{"b.cube"},{"c.cube"},{"d.cube"}}};
 Check(!session.StageFilm(full,next,error)&&next==source,"Dolu yığına ekleme değişiklik yapmamalı");
 Settings empty;Check(session.StageFilm(empty,next,error)&&next.layers.size()==1&&!next.enabled,"Boş kapalı yığına Film eklenmeli");
 Check(session.StageUndo(next,back,error)&&back==empty,"Boş yığın geri alınmalı");
 Check(session.StageFilm(source,next,error),"Film yeniden hazırlanmalı");
 next.enabled=true;next.layers[0].strength=.9f;next.layers[0].enabled=true;
 const auto editedOther=next;session.Observe(next);
 Check(session.StageUndo(next,back,error)&&back.enabled&&back.layers.size()==1&&back.layers[0]==editedOther.layers[0],"Başka katman ve genel anahtar düzenlemesi korunmalı");
 for(int edit=0;edit<5;++edit){
  LookSession own;Settings current;Check(own.StageFilm(source,current,error),"Düzenleme senaryosu kurulmalı");
  const auto original=current;
  if(edit==0)current.layers.back().strength=.6f;
  if(edit==1)current.layers.back().input=1;
  if(edit==2)current.layers.back().enabled=false;
  if(edit==3)std::swap(current.layers[0],current.layers[1]);
  if(edit==4)current.layers.pop_back();
  own.Observe(current);own.Observe(original);back=current;
  Check(!own.StageUndo(original,back,error)&&back==current,"Kullanıcı düzenlemesinden sonra sahiplik geri gelmemeli");
 }
#endif
 std::cout<<"Film oturum, ayar ve profil davranışları geçti\n";return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}}
