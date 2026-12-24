#!/bin/bash
# kos.sh A|B : genel sinavin gercek ag kosulari, iki kolda. Kayitlar ve basvurular diske (/home/claude/genel/veri)
cd /home/claude/leke; Y=/home/claude/renk/spv9/y1; B=/dev/shm; V=/home/claude/genel/veri; mkdir -p $V; unset LEKE KAYIT GIRYAZ DERINLIKSIZ
k() { local ad=$1; shift; [ -e $V/$ad.tamam ] && return; if "$@" > /tmp/g-$ad.log 2>&1; then touch $V/$ad.tamam; echo "$ad tamam $(date +%T)"; else echo "$ad HATA $? $(date +%T)"; fi >> $V/durum.txt; }
if [ $1 = A ]; then
 KAYIT=$V/vr.kayit k vr-ag ./ag.sh l0 $Y $B/vr.bin 6 12 $V/vr-ag S2,S3; rm -f $V/vr-ag-S*.raw
 k vr-E ./ag.sh l0 $Y $B/vr.bin 6 12 $V/vr E2,E3
 k vr-G2 ./ag.sh l0 $Y $B/vr.bin 6 12 $V/vr G2
else
 while [ $(stat -c %s $V/vr.kayit 2>/dev/null || echo 0) -lt 2000000 ]; do sleep 3; done   # ilk derleme bitsin (bellek)
 export DERINLIKSIZ=1
 KAYIT=$V/vg.kayit k vg-ag ./ag.sh s2 $Y $B/vg.bin 8 8 $V/vg-ag S2,S3; rm -f $V/vg-ag-S*.raw
 KAYIT=$V/vs.kayit k vs-ag ./ag.sh s2 $Y $B/vs.bin 4 10 $V/vs-ag S2,S3; rm -f $V/vs-ag-S*.raw
 k vs-E ./ag.sh s2 $Y $B/vs.bin 4 10 $V/vs E2,E3
 k vs-G2 ./ag.sh s2 $Y $B/vs.bin 4 10 $V/vs G2
 k vg-E ./ag.sh s2 $Y $B/vg.bin 8 8 $V/vg E2,E3
 k vg-G2 ./ag.sh s2 $Y $B/vg.bin 8 8 $V/vg G2
fi
echo "$1 BITTI $(date +%T)" >> $V/durum.txt
