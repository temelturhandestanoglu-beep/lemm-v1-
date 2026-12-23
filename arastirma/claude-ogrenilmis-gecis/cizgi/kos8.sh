#!/bin/bash
# kos8.sh A|B : sekizinci sinavin ag kosulari, iki kolda. gr: Cronos yolu isikli (8x12), gd: Cronos yolu isigi sabit (2x12), hr: eski oyun isikli (4x10), hd: isigi sabit (1x10)
# "simdiki" = ea986d71 paketinin golgelendiricisi (y1) + degismemis cekirdek; yeni = urun agacindaki cekirdek (lu, su) + urun golgelendiricisi (spv/urun)
cd /home/claude/leke; Y=/home/claude/renk/spv9/y1; U=$PWD/spv/urun; B=/dev/shm; unset LEKE KAYIT GIRYAZ
k() { local ad=$1; shift; if "$@" > /tmp/k8-$ad.log 2>&1; then echo "$ad tamam $(date +%T)"; else echo "$ad HATA $? $(date +%T)"; fi >> /tmp/k8.txt; }
if [ $1 = A ]; then
 k gr-G2 ./ag.sh l0 $Y $B/gr.bin 8 12 $B/c8/gr G2
 k gr-y1 ./ag.sh l0 $Y $B/gr.bin 8 12 $B/c8/gr-y1 S2,S3
 KAYIT=$B/gd.kayit k gd-y1 ./ag.sh l0 $Y $B/gd.bin 2 12 $B/c8/gd-y1 S2,S3
 DERINLIKSIZ=1 k hr-E ./ag.sh s2 $Y $B/hr.bin 4 10 $B/c8/hr E2,E3
else
 DERINLIKSIZ=1 k hr-yeni ./ag.sh su $U $B/hr.bin 4 10 $B/c8/hr-yeni S2,S3
 DERINLIKSIZ=1 k hr-y1 ./ag.sh s2 $Y $B/hr.bin 4 10 $B/c8/hr-y1 S2,S3
 DERINLIKSIZ=1 k hr-G2 ./ag.sh s2 $Y $B/hr.bin 4 10 $B/c8/hr G2
 k gr-yeni ./ag.sh lu $U $B/gr.bin 8 12 $B/c8/gr-yeni S2,S3
 DERINLIKSIZ=1 KAYIT=$B/hd.kayit k hd-y1 ./ag.sh s2 $Y $B/hd.bin 1 10 $B/c8/hd-y1 S2,S3
 k gr-E ./ag.sh l0 $Y $B/gr.bin 8 12 $B/c8/gr E2,E3
fi
