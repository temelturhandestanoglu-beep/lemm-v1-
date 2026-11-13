#include "dlssnr/backend/MochizukiNamedProfiles.h"
#include <iostream>
#include <stdexcept>
using DlssNr::Appearance::Document;
static void Check(bool v,const char* why){if(!v)throw std::runtime_error(why);}
struct Disk {
 std::string live="önceki",temporary;
 bool locked=false,failStage=false,failPublish=false;
 bool Lock(){locked=true;return true;} void Unlock(){locked=false;}
 bool Read(std::string& value,bool& missing){value=live;missing=false;return true;}
 bool Stage(const std::string& text){temporary=text.substr(0,failStage?2:text.size());return !failStage;}
 bool Publish(){if(failPublish)return false;live=temporary;temporary.clear();return true;}
 void Discard(){temporary.clear();}
};
template<class Doc,class Ops>void Atomic(Doc doc,Ops& disk){
 if constexpr(requires{SaveDocument(doc,disk);}){
  disk.failStage=true;Check(!SaveDocument(doc,disk)&&disk.live=="önceki"&&disk.temporary.empty()&&!disk.locked,"Yarım yazım önceki dosyayı korumalı");
  disk.failStage=false;disk.failPublish=true;Check(!SaveDocument(doc,disk)&&disk.live=="önceki"&&disk.temporary.empty()&&!disk.locked,"Atomik yeniden adlandırma başarısızlığı önceki dosyayı korumalı");
  disk.failPublish=false;Check(SaveDocument(doc,disk)&&disk.live.find("Name=Deneme")!=std::string::npos&&!disk.locked,"Başarılı profil tek doküman halinde yazılmalı");
  Document loaded;std::string error;Check(DlssNr::Appearance::Parse(disk.live,loaded,error)&&loaded==doc,"Diskteki profil kaynak ayrıntısı dahil eksiksiz geri okunmalı");
  const auto saved=disk.live;auto changed=doc;changed.host["NrSourceDetail"]="false";changed.host["NrSourceDetailStrength"]="0.25";
  disk.failPublish=true;Check(!SaveDocument(changed,disk)&&disk.live==saved&&!disk.locked,"Yeni ayrıntı ayarları yayımlanamazsa önceki profil bütünüyle korunmalı");
 }else Check(false,"Atomik profil kayıt işlemi eksik");
}
struct Adapter {
 Document current;bool missingModel=false,failWrite=false;unsigned writes=0,commits=0;
 Document Capture(){return current;}
 bool Prepare(const Document&,std::string& error){if(missingModel){error="Model bulunamadı";return false;}return true;}
 bool PersistNetwork(const Document&){++writes;return !failWrite;}
 void Commit(const Document& value){current=value;++commits;}
};
template<class Doc,class A>void ApplyTransaction(Doc target,A& adapter){
 std::optional<Doc> undo;std::string error;const auto before=adapter.current;
 if constexpr(requires{ApplyDocument(target,adapter,undo,error);}){
  adapter.missingModel=true;Check(!ApplyDocument(target,adapter,undo,error)&&adapter.current==before&&adapter.writes==0&&!undo,"Eksik model kullanıcı seçimini değiştirmemeli");
  adapter.missingModel=false;adapter.failWrite=true;Check(!ApplyDocument(target,adapter,undo,error)&&adapter.current==before&&adapter.commits==0&&!undo,"Runtime yazma hatası host/LUT ayarını değiştirmemeli");
  adapter.failWrite=false;Check(ApplyDocument(target,adapter,undo,error)&&undo&&*undo==before&&adapter.current.host.at("NrFoveation")=="2","Başarılı yükleme önceki seçimi saklamalı");
  Check(adapter.current.host.at("NrSourceDetail")=="true"&&adapter.current.host.at("NrSourceDetailStrength")=="0.75","Başarılı işlem kaynak ayrıntısı ayarlarını birlikte uygulamalı");
  const auto previous=*undo;Check(ApplyDocument(previous,adapter,undo,error)&&adapter.current.host==before.host,"Geri dönüş önceki ayarı uygulamalı");
 }else Check(false,"Güvenli profil uygulama işlemi eksik");
}
int main(){try{Document target;target.name="Deneme";target.game="game.exe";target.host={{"NrFoveation","2"},{"NrSourceDetail","true"},{"NrSourceDetailStrength","0.75"}};Disk disk;Atomic(target,disk);
 Adapter adapter;adapter.current.name="Önceki";adapter.current.game="game.exe";adapter.current.host={{"NrFoveation","0"},{"NrSourceDetail","false"},{"NrSourceDetailStrength","0.25"}};ApplyTransaction(target,adapter);
 std::cout<<"Profil atomik kayıt ve uygulama davranışları geçti\n";return 0;
}catch(const std::exception&e){std::cerr<<e.what()<<'\n';return 1;}}
