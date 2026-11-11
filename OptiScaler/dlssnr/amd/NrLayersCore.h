#pragma once
#ifdef __cplusplus
#include <cstdint>
#include <atomic>
#include <cmath>
namespace Lemmylevni::NrLayers {
inline std::atomic<int> Status{0};
inline std::atomic<std::uint64_t> StatusAt{0};
struct Stamp {std::uintptr_t device=0,owner=0;std::uint64_t generation=0,frame=0;unsigned width=0,height=0,format=0;bool native=false;};
inline bool Matches(Stamp a,Stamp b){return a.device&&a.owner&&a.generation&&a.frame&&a.width&&a.height&&
 a.native&&b.native&&a.device==b.device&&a.owner==b.owner&&a.generation==b.generation&&a.frame==b.frame&&
 a.width==b.width&&a.height==b.height&&a.format==b.format;}
inline bool Finite(float x){return std::isfinite(x);}
inline float Abs(float x){return std::abs(x);}
#else
bool Finite(float x){return (asuint(x)&0x7f800000u)!=0x7f800000u;}
#define Abs abs
#endif
#ifdef __cplusplus
inline
#endif
float Compose(float original,float hudless,float model,bool proven){
 if(!proven)return model;
 if(!Finite(model)||!Finite(hudless)||Abs(original-hudless)>1.0/1024.0)return original;
 return model;
}
#ifdef __cplusplus
}
#endif
