#if __has_include("dlssnr/backend/MochizukiNamedProfiles.h")
#include "dlssnr/backend/MochizukiNamedProfiles.h"
#define HAVE_PROFILES 1
#endif
#include <iostream>
#include <stdexcept>
static void Check(bool v,const char* msg){if(!v)throw std::runtime_error(msg);}
int main(){try{
#ifndef HAVE_PROFILES
 Check(false,"İzin listeli adlandırılmış Mochizuki profili uygulanmalı");
#else
 using namespace DlssNr::Appearance;
 Check(!SafeName("COM¹")&&!SafeName("LPT³.ini")&&!SafeName("CONIN$"),"Windows aygıt adları profil olamaz");
 const std::string text="[Profile]\nSchema=1\nName=Doğal [gece]\nGame=game.exe\n[DlssNr]\nMochizukiTemporal=false\nMochizukiRenoIntensity=0.75\nNrFoveation=2\nNativeDepthFinder=true\nNativeMotion=game\nNativeInput=foo\nNativeUpscaler=bar\nNativeFrameGenerationOnly=true\nMochizukiRenoMVecScaleX=-1\nMochizukiRenoSourceEncoding=3\nMainDllPath=C:\\untrusted.dll\n[Network]\nModel=CC_SMALL_FP8\nFast Passes=1\nFast Strength=2\n[PostNRLUT]\nEnabled=1\nCount=1\nFile1=İzmir [01].cube\nLayerEnabled1=0\nStrength1=0.35\nInput1=1\n";
 Document d;std::string error;Check(Parse(text,d,error),"Türkçe profil okunmalı");
 Check(d.host.size()==3 && !d.host.contains("NativeMotion") && !d.host.contains("MochizukiRenoMVecScaleX") && !d.host.contains("MainDllPath"),"Çalışma yolu ve oyun kalibrasyonu profil kapsamına alınmamalı");
 Document back;Check(Parse(Serialize(d),back,error)&&back==d,"Bütün izinli alanlar kaydet/yükle korunmalı");
 const auto before=back;
 Check(!Parse("[Profile]\nSchema=2\nName=Future\n",back,error)&&back==before,"Gelecek şema kalıcı ayarı değiştirmemeli");
 Check(!Parse("[Profile]\nSchema=1\nName=Bad\n[DlssNr]\nMochizukiRenoIntensity=nan\n",back,error),"NaN reddi");
 Check(!Parse("[Profile]\nSchema=1\nName=Bad\n[DlssNr]\nMochizukiTemporal=maybe\n",back,error),"Bozuk bool reddi");
 Check(!Parse("[Profile]\nSchema=1\nName=Bad\n[PostNRLUT]\nFile1=../bad.cube\n",back,error),"Profil LUT traversal reddi");
 Check(!Parse(text+"File1=second.cube\n",back,error),"Yinelenen anahtar reddi");
 Check(!Parse(std::string(256*1024+1,'x'),back,error),"Profil boyut sınırı");
 Check(SafeName("Öğle ışığı [A]")&&!SafeName("../x")&&!SafeName("CON")&&!SafeName("x:ads")&&!SafeName(std::string("x\0y",3)),"Windows ve Türkçe adlar");
 Check(!SafeName(std::string("\xc0\xaf",2)),"Geçersiz UTF-8 reddi");
 Document current=d;current.host["MochizukiRenoIntensity"]="1.25";current.network["Fast Match Passes"]="0";
 Document partial;Check(Parse("[Profile]\nSchema=1\nName=Kısmi\nGame=other.exe\n[DlssNr]\nMochizukiHistoryStrength=0.5\nMochizukiRenoMVecScaleY=-1\n",partial,error),"Başka oyun profili okunmalı");
 const auto merged=Merge(current,partial);
 Check(merged.host.at("MochizukiRenoIntensity")=="1.25" && merged.host.at("MochizukiHistoryStrength")=="0.5" && merged.network.at("Fast Match Passes")=="0" && !merged.host.contains("MochizukiRenoMVecScaleY"),"Kısmi profil yalnız kendi izinli anahtarlarını değiştirmeli");
 const std::string sourceDetail="[Profile]\nSchema=1\nName=Kaynak ayrıntısı\n[DlssNr]\nNrSourceDetail=true\nNrSourceDetailStrength=0.75\nPresentWithoutUpscaler=true\nDlssNrPresent=true\nNativeFrameGenerationOnly=true\n";
 Document detail;Check(Parse(sourceDetail,detail,error),"Kaynak ayrıntısı profili okunmalı");
 Check(detail.host==Values{{"NrSourceDetail","true"},{"NrSourceDetailStrength","0.75"}},"Kaynak ayrıntısı alanları korunmalı, çalışma yolunu açan alanlar dışlanmalı");
 Document detailBack;Check(Parse(Serialize(detail),detailBack,error)&&detailBack==detail,"Kaynak ayrıntısı aç/kapat ve güç değeri kaydet/yükle korunmalı");
 for(const auto* strength:{"0","1","0.125","auto"}) {
  const auto valid="[Profile]\nSchema=1\nName=Geçerli\n[DlssNr]\nNrSourceDetail=auto\nNrSourceDetailStrength="+std::string(strength)+"\n";
  Check(Parse(valid,detailBack,error)&&detailBack.host.at("NrSourceDetailStrength")==strength&&detailBack.host.at("NrSourceDetail")=="auto","Sınırlar ve varsayılana dönüş profil boyunca korunmalı");
 }
 for(const auto* strength:{"-0.01","1.01","nan","inf","-inf","1e309","0.5extra"}) {
  const auto beforeInvalid=detailBack;
  const auto invalid="[Profile]\nSchema=1\nName=Bozuk\n[DlssNr]\nNrSourceDetail=true\nNrSourceDetailStrength="+std::string(strength)+"\n";
  Check(!Parse(invalid,detailBack,error)&&detailBack==beforeInvalid,"Geçersiz kaynak ayrıntısı gücü önceki profili değiştirmemeli");
 }
 const auto beforeInvalidBool=detailBack;
 Check(!Parse("[Profile]\nSchema=1\nName=Bozuk\n[DlssNr]\nNrSourceDetail=maybe\n",detailBack,error)&&detailBack==beforeInvalidBool,"Geçersiz kaynak ayrıntısı anahtarı reddedilmeli");
 const auto withUnrelatedProfile=Merge(detail,partial);
 Check(withUnrelatedProfile.host.at("NrSourceDetail")=="true"&&withUnrelatedProfile.host.at("NrSourceDetailStrength")=="0.75","Eski veya kısmi profil yeni ayarları örtük olarak sıfırlamamalı");
#endif
 std::cout<<"Adlandırılmış profil davranışları geçti\n";return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}}
