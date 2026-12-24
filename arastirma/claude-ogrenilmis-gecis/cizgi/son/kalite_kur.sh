#!/bin/bash
# kalite_kur.sh AD KOK [W H] : gercek agin kayitli cevaplariyla oynatma programlari (hs 8 bit, hl HDR), Sade surumu SADE=1|2|3 cevresinden
set -e; . /home/claude/hiz/ortam.sh; K=/dev/shm/kal; mkdir -p $K; a=$1; C=$2/third_party/mochizuki/windows/src/core; T=/home/claude/iz/src/v22r/tests; R=/home/claude/iz/rt; W=${3:-640}; H=${4:-384}
sed "s/s\.fast_sade=q\.y=='S';/s.fast_sade=q.y=='S'?(std::getenv(\"SADE\")?std::atoi(std::getenv(\"SADE\")):1):0;/" /home/claude/renk/kalite_g2.cpp > $K/kalite_v.cpp; grep -q 'getenv("SADE")' $K/kalite_v.cpp
b() { g++ -std=c++20 -O2 -w -pthread $(cat $R/defs) $2 -DNR_INT4=1 -DSADE_VAR=1 -DW_=$W -DH_=$H -I$R -I/home/claude/vkh/include -I$T -I$C $K/kalite_v.cpp $C/nr_renodx.cpp $R/nr_runtime.o $R/plan.o $3 -l:libvulkan.so.1 -ldl -o $K/$a-$1-$W; }
b hs "" ""; b hl -DHALF -Wl,--wrap=_ZNSt6chrono3_V212steady_clock3nowEv; ls $K | tr '\n' ' '
