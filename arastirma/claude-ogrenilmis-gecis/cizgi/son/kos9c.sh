#!/bin/bash
# kos9c.sh A|B : yeniden baslamadan sonra: Cronos yolu sahnelerinin gercek ag kosulari (kayit ve basvurular diske, /home/claude/son9/veri). kr'nin puanlamasi bitti, yalniz gozle bakis icin kaydi
cd /home/claude/leke; Y=/home/claude/renk/spv9/y1; B=/dev/shm; V=/home/claude/son9/veri; unset LEKE KAYIT GIRYAZ DERINLIKSIZ
k() { local ad=$1; shift; [ -e $V/$ad.tamam ] && return; if "$@" > /tmp/k9-$ad.log 2>&1; then touch $V/$ad.tamam; echo "$ad tamam $(date +%T)"; else echo "$ad HATA $? $(date +%T)"; fi >> /tmp/k9c.txt; }
if [ $1 = A ]; then
 KAYIT=$V/jr.kayit k jr-ag ./ag.sh l0 $Y $B/jr.bin 6 12 $B/c9/jr-ag S2,S3
 k jr-E ./ag.sh l0 $Y $B/jr.bin 6 12 $V/jr E2,E3
else
 while [ ! -e $V/jr-ag.tamam ] && [ $(stat -c %s $V/jr.kayit 2>/dev/null || echo 0) -lt 1000000 ]; do sleep 3; done   # ilk derleme bitsin (bellek)
 k jr-G2 ./ag.sh l0 $Y $B/jr.bin 6 12 $V/jr G2
 DERINLIKSIZ=1 KAYIT=$V/kr.kayit k kr-ag ./ag.sh s2 $Y $B/kr.bin 4 10 $B/c9/kr-ag S2,S3
fi
