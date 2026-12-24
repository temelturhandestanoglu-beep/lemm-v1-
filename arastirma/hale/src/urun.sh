#!/bin/bash
# urun.sh KAYNAK_AGACI CIKTI : urunun kendi HLSL metnini (EdgeLine) islemcide derler
cd /home/claude/hale/src; python3 - $1 <<'P'
import re,sys
s=open(sys.argv[1]+'/OptiScaler/dlssnr/amd/GoruntuKoruma.h',encoding='utf-8').read(); t=s[s.index('// EDGELINE_BEGIN'):s.index('// EDGELINE_END')]
t=re.sub(r'\[(unroll|branch)\]','',t).replace('float gap=hi-lo,near=0,far=0;','float gap=hi-lo,near_=0,far_=0;').replace('near+=','near_+=').replace('near<3.','near_<3.').replace('far+=','far_+=').replace('3.,near)','3.,near_)').replace('3.4,far)','3.4,far_)')
open('urun.inc','w').write('inline float max(float a,double b){return max(a,float(b));}inline float max(double a,double b){return max(float(a),float(b));}\n'+t+'\nfloat3 ReduceHalo(int2 p,float3 f,float3 e,bool hdr){return EdgeLine(p,f,e,hdr);}\n')
P
g++ -std=c++17 -O3 -march=native -fopenmp -w '-DFILTRE="urun.inc"' kos.cpp -o $2
