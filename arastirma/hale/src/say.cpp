// say.cpp : yeni suzgecin piksel basina okuma sayisi
#include "hlsl.h"
static thread_local int N;
struct Tx{Tex t;Tex::T4 Load(int3 p){++N;return t.Load(p);}};
static thread_local Tx F_,A_;
#define frame F_
#define answer A_
#include FILTRE
#undef frame
#undef answer
#include <cstdio>
#include <vector>
#include <fstream>
int main(int c,char**v){int W=atoi(v[3]),H=atoi(v[4]),M=atoi(v[5]);size_t P=size_t(W)*H,n=P*3;std::vector<uint8_t>F8(P*16),A8(n);std::vector<float>f(n),a(n);std::ifstream F(v[1],std::ios::binary),A(v[2],std::ios::binary);w=W;h=H;double top=0,agir=0,px=0;
 for(int t=0;t<M;++t){F.read((char*)F8.data(),P*16);A.read((char*)A8.data(),n);for(size_t i=0;i<P;++i)for(int k=0;k<3;++k){f[i*3+k]=F8[i*4+k]/255.f;a[i*3+k]=A8[i*3+k]/255.f;}F_.t={f.data(),W,H};A_.t={a.data(),W,H};
  for(int y=0;y<H;++y)for(int x=0;x<W;++x){size_t k=(size_t(y)*W+x)*3;N=0;ReduceHalo(int2(x,y),float3(f[k],f[k+1],f[k+2]),float3(a[k],a[k+1],a[k+2]),false);top+=N;agir+=N>8;++px;}}
 printf("piksel basina ek okuma %.1f, agir yol %%%.1f\n",top/px,100*agir/px);}
