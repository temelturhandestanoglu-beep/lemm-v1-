// hlsl.h : HLSL'in burada gereken kucuk parcasi (ayni kaynak islemcide kossun)
#pragma once
#include <cmath>
#include <algorithm>
#include <cstdint>
#include <cstdlib>
typedef unsigned uint;
struct float2{float x,y;float2(float a=0,float b=0):x(a),y(b){}};
struct int2{int x,y;int2(int a=0,int b=0):x(a),y(b){} explicit int2(float2 f):x(int(f.x)),y(int(f.y)){}};
struct float3{float x,y,z;float3(float a=0):x(a),y(a),z(a){}float3(float a,float b,float c):x(a),y(b),z(c){}};
struct int3{int x,y,z;int3(int2 p,int c):x(p.x),y(p.y),z(c){}int3(int a,int b,int c):x(a),y(b),z(c){}};
#define O2(T,U,op) inline T operator op(T a,T b){return T(a.x op b.x,a.y op b.y);} inline T operator op(T a,U b){return T(a.x op b,a.y op b);} inline T operator op(U a,T b){return T(a op b.x,a op b.y);}
O2(int2,int,+)O2(int2,int,-)O2(int2,int,*) O2(float2,float,+)O2(float2,float,-)O2(float2,float,*)
#define O3(op) inline float3 operator op(float3 a,float3 b){return float3(a.x op b.x,a.y op b.y,a.z op b.z);} inline float3 operator op(float3 a,float b){return float3(a.x op b,a.y op b,a.z op b);} inline float3 operator op(float a,float3 b){return float3(a op b.x,a op b.y,a op b.z);}
O3(+)O3(-)O3(*)O3(/)
inline float dot(float3 a,float3 b){return a.x*b.x+a.y*b.y+a.z*b.z;}
inline float max(float a,float b){return a>b?a:b;} inline float min(float a,float b){return a<b?a:b;} inline float max(double a,float b){return max(float(a),b);}
inline int max(int a,int b){return a>b?a:b;} inline int min(int a,int b){return a<b?a:b;}
inline float3 max(float3 a,float3 b){return float3(max(a.x,b.x),max(a.y,b.y),max(a.z,b.z));}
inline float saturate(float a){return a<0?0:a>1?1:a;} inline float clamp(float a,float l,float h){return a<l?l:a>h?h:a;}
inline int2 clamp(int2 a,int l,int2 h){return int2(std::clamp(a.x,l,h.x),std::clamp(a.y,l,h.y));}
inline float lerp(float a,float b,float t){return a+(b-a)*t;} inline float3 lerp(float3 a,float3 b,float t){return a+(b-a)*t;}
inline float smoothstep(float a,float b,float x){float t=saturate((x-a)/(b-a));return t*t*(3-2*t);}
inline float abs(float a){return std::fabs(a);} inline float round(float a){return std::nearbyint(a);} inline float2 round(float2 a){return float2(round(a.x),round(a.y));}
inline float step(float a,float b){return b>=a?1.f:0.f;} inline uint countbits(uint v){return __builtin_popcount(v);}
using std::sqrt;using std::log2;using std::exp2;using std::pow;
struct Tex{const float*d;int W,H;struct T4{float3 rgb;float a;};T4 Load(int3 p)const{const float*q=d+(size_t(p.y)*W+p.x)*3;return {float3(q[0],q[1],q[2]),1};}};
static Tex frame,answer;static uint w,h;
#define unroll
#define branch
