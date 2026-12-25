#!/bin/bash
# sira4.sh : Ek 5'in adayi (spv/u2), derinliksiz: h1 (n1a, n1b), h2 (n2a, n2b), uc zorunlu sinir. Yayimlanan Sade'nin satirlari onceki json'lardan (sahneler ayni)
cd /home/claude/hayalet; D=/dev/shm/h/durum.txt; P=/home/claude/hayalet; G=/tmp/yeni-sira4.txt; Y=$P/spv/u2
say() { pgrep -fc "^(/home/claude/hayalet/[a-z]+-h[ls]-640|./tekag) /home/claude/iz/model/kok"; }
yaz() { echo "$(date +%T) $*" >> $G; }
bek() { while ! grep -q "^$1 cikis=" $D; do sleep 2; done; grep -q "^$1 cikis=0" $D || yaz "HATA $1"; }
kos() { bash -c "ESKI=1 PROG=$P/w-hl-640 ./agk.sh $1 $2 $3 u2 - - - $Y" > /dev/null 2>&1 & sleep 4; }
olc() { bek "$1 u2"; OMP_NUM_THREADS=1 python3 sinav_h2.py $1 u2 $P/yeni/$1-u2.json >> $G 2>&1; yaz "olculdu $1"; rm -f /dev/shm/$1.bin /dev/shm/$1.bin.* /dev/shm/h/$1-u2-*.raw; }
PARCA=b nice python3 hayalet_veri.py /dev/shm/n1b.bin h1 >> $G 2>&1; PARCA=a nice python3 hayalet_veri.py /dev/shm/n2a.bin h2 >> $G 2>&1; PARCA=b nice python3 hayalet_veri.py /dev/shm/n2b.bin h2 >> $G 2>&1; PARCA=a nice python3 hayalet_veri.py /dev/shm/n1a.bin h1 >> $G 2>&1; yaz cizildi
( kos n2b "6 12" S2,S3; olc n2b; kos n2a "6 12" S2,S3; olc n2a ) & B1=$!
( sleep 6; kos n1b "4 12" S2,S3; olc n1b; kos n1a "4 12" S2,S3; olc n1a; nice python3 /home/claude/iz/dal/arastirma/claude-ogrenilmis-gecis/cizgi/sinav3_veri.py /dev/shm/yeni3.bin >> $G 2>&1; kos yeni3 "10 10" S2,S3; bek "yeni3 u2"; python3 zorunlu.py V3 u1 u2 > /tmp/zorunlu2.txt 2>&1; yaz "zorunlu bitti"; rm -f /dev/shm/yeni3.bin /dev/shm/yeni3.bin.* ) & B2=$!
wait $B1 $B2; yaz bitti
