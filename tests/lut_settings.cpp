#if __has_include("dlssnr/LemmyLutSettings.h")
#include "dlssnr/LemmyLutSettings.h"
#define HAVE_LUT_SETTINGS 1
#endif
#include <iostream>
#include <stdexcept>
#include <limits>
static void Check(bool v,const char* msg){if(!v)throw std::runtime_error(msg);}
int main(){try{
#ifndef HAVE_LUT_SETTINGS
 Check(false,"Katman durumunun gerçek INI kaydet/yükle sözleşmesi eksik");
#else
 using namespace LemmyLut;
 Settings s;std::string error;
 Check(ParseSettings("[PostNRLUT]\nEnabled=1\nCount=2\nFile1=Doğal [gece].cube\nStrength1=0.25\nInput1=1\nFile2=Gündüz.cube\nStrength2=0.75\n",s,error),"Eski INI okunmalı");
 Check(s.layers.size()==2 && s.layers[0].enabled && s.layers[1].enabled,"Eski katman varsayılan açık");
 s.layers[0].enabled=false;s.enabled=false;const auto before=s;
 Settings back;Check(ParseSettings(SerializeSettings(s),back,error),"INI yeniden okunmalı");
 Check(back==before,"Kuvvet/dosya/sıra/genel anahtar/katman anahtarı korunmalı");
 Check(!ParseSettings("[PostNRLUT]\nCount=1\nFile1=../outside.cube\n",back,error) && back==before,"Traversal reddi mevcut ayarı değiştirmemeli");
 Check(!ParseSettings("[PostNRLUT]\nCount=1\nFile1=C:outside.cube\n",back,error),"Windows sürücü göreli yolu reddi");
 Check(!ParseSettings("[PostNRLUT]\nCount=1\nStrength1=nan\n",back,error),"NaN reddi");
 Check(!ParseSettings("[PostNRLUT]\nCount=5\n",back,error),"Fazla katman reddi");
 Check(!ParseSettings("[PostNRLUT]\nCount=1\nLayerEnabled1=maybe\n",back,error),"Bozuk anahtar reddi");
 Check(!ParseSettings(std::string(65537,'x'),back,error),"Boyut sınırı");
 Check(!SafeCubeName("CON.cube")&&!SafeCubeName("x.cube:stream")&&SafeCubeName("İzmir [01].CUBE"),"Güvenli Windows dosya adı");
 Check(!SafeCubeName("COM¹.cube")&&!SafeCubeName("lpt².cube")&&!SafeCubeName("CONOUT$.cube"),"Unicode Windows aygıt adları reddedilmeli");
 Settings bad=before;bad.layers[0].strength=std::numeric_limits<float>::quiet_NaN();
 Check(!ValidSettings(bad)&&SerializeSettings(bad).empty(),"Hızlı matematik derlemesinde NaN ayarı reddedilmeli");
 std::istringstream invalid("LUT_3D_SIZE 2\n0 0 0\n");Cube cube;
 Check(!Parse(invalid,cube,error),"Eksik LUT reddi");
#endif
 std::cout<<"LUT ayar davranışları geçti\n";return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}}
