#!/bin/bash
# sinav8.sh A-listesi -- B-listesi : zorunlu uc sinir (yeni3) ve acilan sahnelerin ikinci kosusu (Ek 6). sinav7 bitince baslar.
cd /home/claude/hayalet; P=/home/claude/hayalet; D=/dev/shm/h/durum.txt
say() { pgrep -fc "^(/home/claude/hayalet/[a-z]+-h[ls]-640) /home/claude/iz/model/kok"; }
yaz() { echo "$* $(date +%T)" >> $D; }
kos() { while [ "$(say)" -ge 2 ]; do sleep 2; done; bash -c "ESKI=1 PROG=$P/w-hl-640 choom -n 300 -- ./agk.sh $1 $2 $3 $4 - - - $P/spv/$4" > /dev/null 2>&1 & sleep 6; }
A=(); B=(); h=A; for x in "$@"; do if [ "$x" = -- ]; then h=B; elif [ $h = A ]; then A+=("$x"); else B+=("$x"); fi; done
until grep -q "^sinav7 bitti" $D; do sleep 3; done
choom -n 1000 -- python3 /home/claude/iz/dal/arastirma/claude-ogrenilmis-gecis/cizgi/sinav3_veri.py /dev/shm/yeni3.bin > /dev/shm/h/yeni3-ciz.log 2>&1 && yaz "cizildi yeni3" || yaz "CIZILEMEDI yeni3"
kos yeni3 "10 10" S2,S3 k3
for k in ia ib; do [ $k = ia ] && L=("${A[@]}") || L=("${B[@]}"); while [ "$(say)" -ge 2 ]; do sleep 2; done
  choom -n 1000 -- python3 iz2/ikinci.py /dev/shm/$k.bin "${L[@]}" > /dev/shm/h/$k-ciz.log 2>&1 && yaz "cizildi $k" || { yaz "CIZILEMEDI $k"; continue; }
  N=$(python3 -c "import json;print(len(json.load(open('/dev/shm/$k.bin.json'))['ad']))"); kos $k "$N 12" S2,S3 k3; kos $k "$N 12" S2,S3 k3k
done; wait; yaz "sinav8 bitti"
