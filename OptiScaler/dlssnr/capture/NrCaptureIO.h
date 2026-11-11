#pragma once
#include "NrCaptureFormat.h"
#include <windows.h>
#include <bcrypt.h>
#include <filesystem>
#include <fstream>
#include <array>
#include <vector>
#include <stdexcept>
#pragma comment(lib,"bcrypt.lib")
namespace Lemmylevni::NrCapture {
inline void Require(bool ok,const char* why){if(!ok)throw std::runtime_error(why);}
inline std::string Sha256File(const std::filesystem::path& path){
 BCRYPT_ALG_HANDLE algorithm=nullptr;BCRYPT_HASH_HANDLE hash=nullptr;
 struct Cleanup {BCRYPT_ALG_HANDLE& a;BCRYPT_HASH_HANDLE& h;~Cleanup(){if(h)BCryptDestroyHash(h);if(a)BCryptCloseAlgorithmProvider(a,0);}} cleanup{algorithm,hash};
 Require(BCryptOpenAlgorithmProvider(&algorithm,BCRYPT_SHA256_ALGORITHM,nullptr,0)>=0,"SHA-256 sağlayıcısı açılamadı");
 Require(BCryptCreateHash(algorithm,&hash,nullptr,0,nullptr,0,0)>=0,"SHA-256 başlatılamadı");
 std::ifstream in(path,std::ios::binary);Require(bool(in),"Özetlenecek dosya açılamadı");std::array<char,65536> data{};
 while(in){in.read(data.data(),data.size());auto count=in.gcount();if(count)Require(BCryptHashData(hash,reinterpret_cast<PUCHAR>(data.data()),ULONG(count),0)>=0,"SHA-256 verisi işlenemedi");}
 Require(in.eof(),"Dosya okunamadı");std::array<unsigned char,32> result{};
 Require(BCryptFinishHash(hash,result.data(),ULONG(result.size()),0)>=0,"SHA-256 tamamlanamadı");
 constexpr char hex[]="0123456789abcdef";std::string out;for(auto b:result){out+=hex[b>>4];out+=hex[b&15];}return out;
}
inline std::string FrameName(unsigned i){return "kare-"+std::to_string(i)+".lmr";}
}
