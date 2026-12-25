#!/bin/bash
# sira2.sh : h2, hicbir yonteme derinlik verilmeden (Ek 3): yayimlanan Sade ve secenek; sonra uc zorunlu sinirin sahneleri ve eski oyun yolu
cd /home/claude/hayalet; D=/dev/shm/h/durum.txt; P=/home/claude/hayalet; G=/tmp/yeni-sira2.txt; Y=$P/spv/u1
say() { pgrep -fc "^(/home/claude/hayalet/[a-z]+-h[ls]-640|./tekag) /home/claude/iz/model/kok"; }
yaz() { echo "$(date +%T) $*" >> $G; }
bek() { while ! grep -q "^$1 cikis=" $D; do sleep 2; done; grep -q "^$1 cikis=0" $D || yaz "HATA $1"; }
az() { while [ "$(say)" -gt $1 ]; do sleep 2; done; }
kos() { az 1; bash -c "ESKI=1 PROG=$P/$1 ./agk.sh $2 $3 $4 $5 - - - $6" > /dev/null 2>&1 & sleep 5; }
while ! grep -q "sira bitti c3" /tmp/yeni-sira.txt; do sleep 2; done
rm -f /dev/shm/n1?.bin /dev/shm/n1?.bin.* /dev/shm/h/n1?-*.raw
for p in a b; do az 0; PARCA=$p nice python3 hayalet_veri.py /dev/shm/n2$p.bin h2 >> $G 2>&1; kos p-hl-640 n2$p "6 12" S2,S3 V3; kos w-hl-640 n2$p "6 12" S2,S3 u1 $Y
  bek "n2$p V3"; bek "n2$p u1"; OMP_NUM_THREADS=1 python3 sinav_h2.py n2$p u1 $P/yeni/n2$p-u1.json >> $G 2>&1; yaz "olculdu n2$p"; rm -f /dev/shm/n2$p.bin /dev/shm/n2$p.bin.* /dev/shm/h/n2$p-*.raw; done
nice python3 /home/claude/iz/dal/arastirma/claude-ogrenilmis-gecis/cizgi/sinav3_veri.py /dev/shm/yeni3.bin >> $G 2>&1
kos p-hl-640 yeni3 "10 10" S2,S3 V3; kos w-hl-640 yeni3 "10 10" S2,S3 u1 $Y; bek "yeni3 V3"; bek "yeni3 u1"; python3 zorunlu.py V3 u1 > /tmp/zorunlu.txt 2>&1; yaz "zorunlu bitti"; rm -f /dev/shm/yeni3.bin /dev/shm/yeni3.bin.*
az 0; ESKI=1 nice python3 hayalet_veri.py /dev/shm/he.bin h1 >> $G 2>&1; bash -c "ESKI=1 PROG=$P/w-hs-640 ./agk.sh he 8 12 S2,S3 u1 - - - $Y" > /dev/null 2>&1; yaz "bitti he u1"
