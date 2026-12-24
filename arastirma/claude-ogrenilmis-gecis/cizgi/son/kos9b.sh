#!/bin/bash
# kos9b.sh : B kolu bitince Cronos yolunun kalan kosulari, tek tek (bellek iki aga yetmiyor)
while pgrep -f "kos9.sh B" > /dev/null; do sleep 3; done
cd /home/claude/leke; Y=/home/claude/renk/spv9/y1; B=/dev/shm; unset LEKE KAYIT GIRYAZ DERINLIKSIZ
k() { local ad=$1; shift; if "$@" > /tmp/k9-$ad.log 2>&1; then echo "$ad tamam $(date +%T)"; else echo "$ad HATA $? $(date +%T)"; fi >> /tmp/k9.txt; }
KAYIT=$B/jr.kayit k jr-V2 ./ag.sh l0 $Y $B/jr.bin 6 12 $B/c9/jr-V2 S2,S3
k jr-G2 ./ag.sh l0 $Y $B/jr.bin 6 12 $B/c9/jr G2
