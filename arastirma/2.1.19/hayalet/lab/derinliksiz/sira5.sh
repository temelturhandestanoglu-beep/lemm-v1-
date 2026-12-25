#!/bin/bash
# sira5.sh : sira4'te bellek yuzunden olen n2b ve n1b, sirayla; sira4'un iki kolu yaslaninca
cd /home/claude/hayalet; D=/dev/shm/h/durum.txt; P=/home/claude/hayalet; G=/tmp/yeni-sira4.txt; Y=$P/spv/u2
say() { pgrep -fc "^(/home/claude/hayalet/[a-z]+-h[ls]-640|./tekag) /home/claude/iz/model/kok"; }
yaz() { echo "$(date +%T) $*" >> $G; }
bek() { while ! grep -q "^$1 cikis=" $D; do sleep 2; done; grep -q "^$1 cikis=0" $D || yaz "HATA $1"; }
kos() { bash -c "ESKI=1 PROG=$P/w-hl-640 ./agk.sh $1 $2 $3 u2 - - - $Y" > /dev/null 2>&1 & sleep 4; }
while ! grep -q "olculdu n2a" $G; do sleep 2; done
sed -i '/^n2b u2 cikis=/d;/^n1b u2 cikis=/d' $D
PARCA=b nice python3 hayalet_veri.py /dev/shm/n2b.bin h2 >> $G 2>&1; kos n2b "6 12" S2,S3; bek "n2b u2"; OMP_NUM_THREADS=1 python3 sinav_h2.py n2b u2 $P/yeni/n2b-u2.json >> $G 2>&1; yaz "olculdu2 n2b"; rm -f /dev/shm/n2b.bin /dev/shm/n2b.bin.* /dev/shm/h/n2b-u2-*.raw
PARCA=b nice python3 hayalet_veri.py /dev/shm/n1b.bin h1 >> $G 2>&1; kos n1b "4 12" S2,S3; bek "n1b u2"; OMP_NUM_THREADS=1 python3 sinav_h2.py n1b u2 $P/yeni/n1b-u2.json >> $G 2>&1; yaz "olculdu2 n1b"; rm -f /dev/shm/n1b.bin /dev/shm/n1b.bin.* /dev/shm/h/n1b-u2-*.raw; yaz "sira5 bitti"
