#!/bin/bash
# sira.sh ADAY [parca..] : derinliksiz (Cronos'taki gibi) gelistirme sahneleri; yayimlanan Sade ve aday. parca a: h-sis h-ic, b: h-kumas h-duvar, e: eski oyun yolu (hepsi, yalniz aday)
cd /home/claude/hayalet; D=/dev/shm/h/durum.txt; P=/home/claude/hayalet; G=/tmp/yeni-sira.txt; A=$1; shift
say() { pgrep -fc "^(/home/claude/hayalet/[a-z]+-h[ls]-640|./tekag) /home/claude/iz/model/kok"; }
yaz() { echo "$(date +%T) $*" >> $G; }
bek() { while ! grep -q "^$1 cikis=" $D; do sleep 2; done; grep -q "^$1 cikis=0" $D || yaz "HATA $1"; }
az() { while [ "$(say)" -gt $1 ]; do sleep 2; done; }
kos() { az 1; bash -c "ESKI=1 PROG=$P/$1 ./agk.sh $2 $3 $4 $5 - - - $6" > /dev/null 2>&1 & sleep 5; }
for p in "$@"; do
  case $p in
    a|b) [ -s /dev/shm/n1$p.bin ] || { az 1; PARCA=$p nice python3 hayalet_veri.py /dev/shm/n1$p.bin h1 >> $G 2>&1; }
         [ -s /dev/shm/h/n1$p-V3-S3.raw ] || kos p-hl-640 n1$p "4 12" S2,S3 V3
         kos w-hl-640 n1$p "4 12" S2,S3 $A $P/spv/$A; bek "n1$p V3"; bek "n1$p $A"; OMP_NUM_THREADS=1 python3 sinav_h2.py n1$p $A $P/yeni/n1$p-$A.json >> $G 2>&1; yaz "olculdu n1$p $A";;
    e) [ -s /dev/shm/he.bin ] || { az 1; ESKI=1 nice python3 hayalet_veri.py /dev/shm/he.bin h1 >> $G 2>&1; }
       az 1; bash -c "ESKI=1 PROG=$P/w-hs-640 ./agk.sh he 8 12 S2,S3 $A - - - $P/spv/$A" > /dev/null 2>&1; yaz "bitti he $A";;
  esac
done; yaz "sira bitti $A $*"
