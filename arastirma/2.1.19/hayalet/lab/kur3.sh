#!/bin/bash
# kur3.sh AD KOK : hayalet.cpp + KOK'un motoru -> AD-hl-640 (Cronos yolu, fp16) ve AD-hs-640 (eski oyun yolu, 8 bit)
set -e; . /home/claude/hiz/ortam.sh; K=/home/claude/hayalet; KOK=${2:-/home/claude/sade/kaynak}; C=$KOK/third_party/mochizuki/windows/src/core; T=/home/claude/iz/src/v22r/tests; R=/home/claude/iz/rt
b() { nice g++ -std=c++20 -O2 -w -pthread $(cat $R/defs) $2 -DNR_INT4=1 -DSADE_VAR=1 -DW_=640 -DH_=384 -I$R -I/home/claude/vkh/include -I$T -I$C $K/hayalet.cpp $C/nr_renodx.cpp $R/nr_runtime.o $R/plan.o $3 -l:libvulkan.so.1 -ldl -o $K/$AD-$1-640; }
AD=$1; b hl -DHALF -Wl,--wrap=_ZNSt6chrono3_V212steady_clock3nowEv; b hs "" ""; ls -la $K/$AD-h?-640 | awk '{print $5,$9}'
