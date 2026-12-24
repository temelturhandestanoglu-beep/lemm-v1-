#!/bin/bash
# kos9.sh A|B : son sinavin gercek ag kosulari (bir kez), iki kolda. jr: Cronos yolu 6x12, kr: eski oyun yolu 4x10
# Gercek 2 (basvuru), Sade V2 = ea986d71 paketinin golgelendiricisi (y1; agin cevabi kaydedilir), Ekstrapolasyon
cd /home/claude/leke; Y=/home/claude/renk/spv9/y1; B=/dev/shm; unset LEKE KAYIT GIRYAZ DERINLIKSIZ
bos() { while :; do local a=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo); [ $a -gt 3600 ] && { sleep 8; a=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo); [ $a -gt 3600 ] && return; }; sleep 5; done; }
k() { bos; local ad=$1; shift; if "$@" > /tmp/k9-$ad.log 2>&1; then echo "$ad tamam $(date +%T)"; else echo "$ad HATA $? $(date +%T)"; fi >> /tmp/k9.txt; }
if [ $1 = A ]; then
 KAYIT=$B/jr.kayit k jr-V2 ./ag.sh l0 $Y $B/jr.bin 6 12 $B/c9/jr-V2 S2,S3
 k jr-G2 ./ag.sh l0 $Y $B/jr.bin 6 12 $B/c9/jr G2
else
 DERINLIKSIZ=1 KAYIT=$B/kr.kayit k kr-V2 ./ag.sh s2 $Y $B/kr.bin 4 10 $B/c9/kr-V2 S2,S3
 DERINLIKSIZ=1 k kr-G2 ./ag.sh s2 $Y $B/kr.bin 4 10 $B/c9/kr G2
 DERINLIKSIZ=1 k kr-E ./ag.sh s2 $Y $B/kr.bin 4 10 $B/c9/kr E2,E3
 k jr-E ./ag.sh l0 $Y $B/jr.bin 6 12 $B/c9/jr E2,E3
fi
