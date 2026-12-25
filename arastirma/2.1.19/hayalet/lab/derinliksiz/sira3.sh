#!/bin/bash
# sira3.sh : eski oyun yolunda figurun ayrintisi neden azaliyor? 8 bit yol mu, titretme yoklugu mu. h-kumas ve h-duvar, 3,00, derinliksiz
cd /home/claude/hayalet; D=/dev/shm/h/durum.txt; P=/home/claude/hayalet; G=/tmp/yeni-sira3.txt; Y=$P/spv/u1
yaz() { echo "$(date +%T) $*" >> $G; }
bek() { while ! grep -q "^$1 cikis=" $D; do sleep 2; done; grep -q "^$1 cikis=0" $D || yaz "HATA $1"; }
kos() { bash -c "ESKI=1 PROG=$P/$1 ./agk.sh $2 $3 $4 $5 - - - $6" > /dev/null 2>&1 & sleep 5; }
PARCA=b nice python3 hayalet_veri.py /dev/shm/hj.bin h1 >> $G 2>&1   # titretmeli, 8 bit yol
kos p-hs-640 hj "4 12" S3 V3; kos w-hs-640 hj "4 12" S3 u1 $Y; bek "hj V3"; bek "hj u1"; yaz "== 8 bit yol, titretmeli"; python3 yeni/eski3.py hj u1 >> $G 2>&1; rm -f /dev/shm/hj.bin /dev/shm/hj.bin.* /dev/shm/h/hj-*.raw
ESKI=1 PARCA=b nice python3 hayalet_veri.py /dev/shm/hn.bin h1 >> $G 2>&1   # titretmesiz, fp16 yol
kos p-hl-640 hn "4 12" S3 V3; kos w-hl-640 hn "4 12" S3 u1 $Y; bek "hn V3"; bek "hn u1"; yaz "== fp16 yol, titretmesiz"; python3 yeni/eski3.py hn u1 >> $G 2>&1; rm -f /dev/shm/hn.bin /dev/shm/hn.bin.* /dev/shm/h/hn-*.raw
yaz bitti
