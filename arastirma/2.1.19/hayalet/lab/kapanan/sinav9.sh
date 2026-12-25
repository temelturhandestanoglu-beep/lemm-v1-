#!/bin/bash
# sinav9.sh AD KUME=h2:a[+k3k] .. : aday once yeni3'ten (uc zorunlu sinir), sonra kumelerden gecer; en cok iki ag, cizim en cok bir ag kosarken. Olcum bitince buyuk dosyalar silinir
cd /home/claude/hayalet; P=/home/claude/hayalet; D=/dev/shm/h/durum.txt; O=/dev/shm/h/olcu; Y=$1; shift
say() { pgrep -fc "^(/home/claude/hayalet/[a-z]+-h[ls]-640) /home/claude/iz/model/kok"; }
yaz() { echo "$* $(date +%T)" >> $D; }
kos() { while [ "$(say)" -ge 2 ]; do sleep 2; done; bash -c "ESKI=1 PROG=$P/w-hl-640 choom -n 300 -- ./agk.sh $1 $2 $3 $4 - - - $P/spv/$4" > /dev/null 2>&1 & sleep 5; }
olc() { ( for a in $2; do until grep -q "^$1 $a cikis=0" $D; do sleep 4; done; done; sleep 1; OMP_NUM_THREADS=1 choom -n 1000 -- python3 iz2/olc9.py $1 $Y > $O/$1-$Y.txt 2>&1 && yaz "olculdu $1 $Y" || yaz "OLCULEMEDI $1 $Y"; rm -f /dev/shm/h/$1-*.raw /dev/shm/$1.bin* ) & }
[ -s /dev/shm/yeni3.bin ] || python3 /home/claude/iz/dal/arastirma/claude-ogrenilmis-gecis/cizgi/sinav3_veri.py /dev/shm/yeni3.bin > /dev/null 2>&1
kos yeni3 "10 10" S2,S3 $Y; ( until grep -q "^yeni3 $Y cikis=0" $D; do sleep 4; done; cd /home/claude/iz/dal/arastirma/2.1.19/hayalet/lab; OMP_NUM_THREADS=1 choom -n 1000 -- python3 zorunlu.py $Y > $O/yeni3-$Y.txt 2>&1; yaz "olculdu yeni3 $Y"; rm -f /dev/shm/h/yeni3-*.raw ) &
for z in "$@"; do k3k=""; [ "${z%+k3k}" != "$z" ] && k3k=k3k; z=${z%+k3k}; ad=${z%%=*}; k=${z#*=}; while [ "$(say)" -ge 2 ]; do sleep 2; done
  ESKI= PARCA=${k#*:} choom -n 1000 -- python3 hayalet_veri.py /dev/shm/$ad.bin ${k%%:*} > /dev/shm/h/$ad-ciz.log 2>&1 && yaz "cizildi $ad" || { yaz "CIZILEMEDI $ad"; continue; }
  for a in $Y $k3k; do kos $ad "6 12" S2,S3 $a; done; olc $ad "$Y $k3k"; done; wait; yaz "sinav9 bitti $Y"
