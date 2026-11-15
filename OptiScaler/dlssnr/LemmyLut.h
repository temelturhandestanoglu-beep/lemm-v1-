#pragma once
#include <algorithm>
#include <array>
#include <bit>
#include <charconv>
#include <cmath>
#include <cstdint>
#include <istream>
#include <memory>
#include <sstream>
#include <stdexcept>
#include <utility>
#include <string>
#include <vector>

namespace LemmyLut {
inline bool Finite(float value){return (std::bit_cast<std::uint32_t>(value)&UINT32_C(0x7f800000))!=UINT32_C(0x7f800000);}
struct Cube {unsigned size=0;std::array<float,3> low{0,0,0},high{1,1,1};std::vector<std::array<float,3>> rgb;};
inline bool Float(const std::string& token,float& x){auto v=std::from_chars(token.data(),token.data()+token.size(),x);return v.ec==std::errc{}&&v.ptr==token.data()+token.size()&&Finite(x)&&std::abs(x)<=65504;}
inline bool Parse(std::istream& input,Cube& out,std::string& error){
 Cube c;std::string line;unsigned index=0;bool lo=false,hi=false;size_t bytes=0;
 auto fail=[&](const char* text){error=std::string(text)+" (satır "+std::to_string(index)+")";return false;};
 char bounded[4098];
 while(input.getline(bounded,sizeof(bounded)) || input.gcount()>0){
  if(input.fail()&&!input.eof())return fail("LUT satırı 4096 bayt sınırını aşıyor");
  line=bounded;
  ++index;bytes+=line.size()+1;if(bytes>32*1024*1024||line.size()>4096)return fail("LUT dosyası boyut sınırını aşıyor");
  if(index==1&&line.compare(0,3,"\xef\xbb\xbf")==0)line.erase(0,3);
  line=line.substr(0,line.find('#'));std::istringstream row(line);std::string key,a,b,d,extra;
  if(!(row>>key))continue;
  if(key=="TITLE")continue;
  if(key=="LUT_1D_SIZE")return fail("1D ve birleşik 1D/3D LUT desteklenmiyor");
  if(key=="LUT_3D_SIZE"){
   if(c.size||!(row>>a)||(row>>extra))return fail("LUT_3D_SIZE geçersiz veya birden fazla tanımlanmış");
   unsigned n=0;auto r=std::from_chars(a.data(),a.data()+a.size(),n);
   if(r.ec!=std::errc{}||r.ptr!=a.data()+a.size()||n<2||n>65)return fail("LUT_3D_SIZE 2–65 arasında olmalı");
   c.size=n;c.rgb.reserve(size_t(n)*n*n);continue;
  }
  bool domain=key=="DOMAIN_MIN"||key=="DOMAIN_MAX";
  std::array<float,3> value;
  if(domain){if(!(row>>a>>b>>d)||(row>>extra)||!Float(a,value[0])||!Float(b,value[1])||!Float(d,value[2]))return fail("LUT değer aralığı geçersiz");
   bool& seen=key=="DOMAIN_MIN"?lo:hi;if(seen||!c.rgb.empty())return fail("LUT değer aralığı yinelenmiş veya yanlış konumda");seen=true;
   (key=="DOMAIN_MIN"?c.low:c.high)=value;continue;
  }
  if(!c.size||!(row>>b>>d)||(row>>extra)||!Float(key,value[0])||!Float(b,value[1])||!Float(d,value[2]))return fail("Üç sonlu LUT değeri bekleniyor");
  if(c.rgb.size()>=size_t(c.size)*c.size*c.size)return fail("LUT örnek sayısı beklenenden fazla");
  c.rgb.push_back(value);
 }
 if(input.bad())return fail("LUT okunamadı");
 if(!c.size||c.rgb.size()!=size_t(c.size)*c.size*c.size)return fail("3D LUT verisi eksik");
 for(int j=0;j<3;++j)if(!(c.high[j]>c.low[j])||!Finite(c.high[j]-c.low[j]))return fail("LUT değer aralığının genişliği pozitif ve sonlu olmalı");
 out=std::move(c);error.clear();return true;
}
inline std::array<float,3> Sample(const Cube& c,std::array<float,3> v){
 unsigned low[3];float f[3];for(int j=0;j<3;++j){float t=std::clamp((v[j]-c.low[j])/(c.high[j]-c.low[j]),0.f,1.f)*float(c.size-1);low[j]=std::min(unsigned(t),c.size-2);f[j]=t-float(low[j]);}
 std::array<float,3> out{};for(unsigned b=0;b<2;++b)for(unsigned g=0;g<2;++g)for(unsigned r=0;r<2;++r){float w=(r?f[0]:1-f[0])*(g?f[1]:1-f[1])*(b?f[2]:1-f[2]);const auto& p=c.rgb[(low[2]+b)*c.size*c.size+(low[1]+g)*c.size+low[0]+r];for(int j=0;j<3;++j)out[j]+=w*p[j];}return out;
}
inline float ToSrgb(float v){return v<=.0031308f?12.92f*v:1.055f*std::pow(v,1.f/2.4f)-.055f;}
inline float ToLinear(float v){return v<=.04045f?v/12.92f:std::pow((v+.055f)/1.055f,2.4f);}
struct Layer{std::shared_ptr<const Cube> cube;float strength=1;int input=0;std::string file;bool enabled=true;};
struct Stack{bool enabled=false;std::vector<Layer> layers;};
inline bool Active(const Layer& layer){return layer.enabled&&layer.cube&&Finite(layer.strength)&&layer.strength>0;}
inline std::array<float,3> Apply(const Stack& s,std::array<float,3> v){
 if(!s.enabled)return v;
 for(const auto& l:s.layers){if(!Active(l))continue;auto a=v;if(l.input==1)for(float& x:a)x=ToSrgb(x);auto b=Sample(*l.cube,a);if(l.input==1)for(float& x:b)x=ToLinear(x);float k=std::clamp(l.strength,0.f,1.f);for(int j=0;j<3;++j)v[j]=v[j]+(b[j]-v[j])*k;}
 return v;
}
// A submitted slot is reusable only on its actual queue fence timeline. Zero/removed are never completion.
inline bool Reusable(bool pending,uint64_t target,uint64_t completed){return !pending&&target!=0&&completed!=UINT64_MAX&&completed>=target;}
struct Lease {
 bool recorded=false,reset=false,poisoned=false;
 uint64_t target=0;
 void Recorded(){recorded=true;reset=false;poisoned=false;target=0;}
 void Reset(bool succeeded){if(succeeded)reset=true;}
 void Signal(uint64_t value,bool succeeded){target=value;if(!succeeded)poisoned=true;}
 bool CanReuse(uint64_t completed)const{
  if(poisoned)return false;
  if(!recorded)return true;
  // A closed command list can be replayed: its resources stay owned until its recording is reset.
  if(!reset)return false;
  return target==0 || (completed!=UINT64_MAX && completed>=target);
 }
};
inline bool AdmitSdr(bool afterUpscale,bool haveFlags,bool inputHdr,bool outputKnown,bool outputSdr){
 return afterUpscale?(outputKnown&&outputSdr):(haveFlags&&!inputHdr&&(!outputKnown||outputSdr));
}
template<class Root,class Pipeline,class Create>
void BuildPair(Root& root,Pipeline& pipeline,Create create){
 Root nextRoot;Pipeline nextPipeline;create(nextRoot,nextPipeline);
 if(!nextRoot||!nextPipeline)throw std::runtime_error("Incomplete LUT pipeline");
 root=std::move(nextRoot);pipeline=std::move(nextPipeline);
}

}
