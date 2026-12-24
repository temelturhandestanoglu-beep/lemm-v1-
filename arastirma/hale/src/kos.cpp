// kos.cpp KUME.bin NR.raw CIKTI.raw W H N HDR : 8 bit kareler (kume dosyasinda kare basina dort 4 baytlik duzlem). HDR=1: ayni kareler dogrusal isikta (2,2) suzulur
#include "hlsl.h"
#include FILTRE
#include <cstdio>
#include <vector>
#include <fstream>
int main(int c,char**v){int W=atoi(v[4]),H=atoi(v[5]),N=atoi(v[6]);bool hdr=atoi(v[7]);float olc=c>8?atof(v[8]):1;size_t P=size_t(W)*H,n=P*3;std::vector<uint8_t>F8(P*16),A8(n),O8(n);std::vector<float>f(n),a(n);std::ifstream F(v[1],std::ios::binary),A(v[2],std::ios::binary);std::ofstream O(v[3],std::ios::binary);w=W;h=H;
 auto L=[&](float q){q/=255;return hdr?olc*std::pow(q,2.2f):q;};auto G=[&](float q){if(hdr)q=std::pow(std::max(q/olc,0.f),1/2.2f);return uint8_t(std::lround(std::clamp(q,0.f,1.f)*255));};
 for(int t=0;t<N;++t){if(!F.read((char*)F8.data(),P*16)||!A.read((char*)A8.data(),n))return 1;for(size_t i=0;i<P;++i)for(int k=0;k<3;++k){f[i*3+k]=L(F8[i*4+k]);a[i*3+k]=L(A8[i*3+k]);}frame={f.data(),W,H};answer={a.data(),W,H};
#pragma omp parallel for
  for(int y=0;y<H;++y)for(int x=0;x<W;++x){size_t k=(size_t(y)*W+x)*3;float3 r=ReduceHalo(int2(x,y),float3(f[k],f[k+1],f[k+2]),float3(a[k],a[k+1],a[k+2]),hdr);O8[k]=G(r.x);O8[k+1]=G(r.y);O8[k+2]=G(r.z);}
  O.write((char*)O8.data(),n);}return 0;}
