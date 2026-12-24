#!/bin/bash
# uzun.sh TOHUM KARE DERINLIK : karma kosu iki kez (ayni tohum), kare kare ozet ayni mi, hata/uyari var mi, bellek buyuyor mu
. /home/claude/hiz/ortam.sh; export NR_RDX_DIRECT_READBACK=1 LP_NUM_THREADS=1; T=/dev/shm/karma; S=/home/claude/son9/prog/urt3/spv; N=/home/claude/son9/prog/urt3/net.spv
for r in 1 2; do $T/karma-640 $N $S $1 00 $2 $3 /dev/null $T/u$r-$1.oz $T/resim.rgb 1600 900 > /tmp/uz-$1-$r.log 2>&1 || echo "CIKIS $?"; done
echo "tohum $1, $2 kare, derinlik $3: iki kosu $(cmp -s $T/u1-$1.oz $T/u2-$1.oz && echo 'kare kare ayni' || echo FARKLI) ($(wc -l < $T/u1-$1.oz) satir) | $(grep -ci 'hata\|error\|VUID\|hazard' /tmp/uz-$1-1.log) uyari | $(grep 'bellek' /tmp/uz-$1-1.log | sed -n '1p;$p' | tr '\n' ' ') | $(date +%T)"
