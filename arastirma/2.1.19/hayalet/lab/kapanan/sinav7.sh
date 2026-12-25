#!/bin/bash
# sinav6.sh KUME=h5:a .. : cizer (en cok bir ag kosarken, bellek icin), k3 ve k3k'yi kosar; olcum olc6.py ile
cd /home/claude/hayalet; P=/home/claude/hayalet; mkdir -p /dev/shm/h
while [ ! -e /dev/shm/h/h5b-k3k.log ]; do sleep 3; done; sleep 8
say() { pgrep -fc "^(/home/claude/hayalet/[a-z]+-h[ls]-640) /home/claude/iz/model/kok"; }
for z in "$@"; do A=${z#*@}; z=${z%%@*}; ad=${z%%=*}; k=${z#*=}; kume=${k%%:*}; parca=${k#*:}
  while [ "$(say)" -ge 2 ]; do sleep 2; done
  if [ ! -s /dev/shm/$ad.bin.json ]; then ESKI= PARCA=$parca choom -n 1000 -- python3 hayalet_veri.py /dev/shm/$ad.bin $kume > /dev/shm/h/$ad-ciz.log 2>&1 || { echo "CIZILEMEDI $ad $(date +%T)" >> /dev/shm/h/durum.txt; exit 1; }; echo "cizildi $ad $(date +%T)" >> /dev/shm/h/durum.txt; fi
  for a in ${A//+/ }; do while [ "$(say)" -ge 2 ]; do sleep 2; done
    bash -c "ESKI=1 PROG=$P/w-hl-640 choom -n 300 -- ./agk.sh $ad ${BOY:-6 12} S2,S3 $a - - - $P/spv/$a" > /dev/null 2>&1 & sleep 6; done
done; wait; echo "sinav7 bitti $* $(date +%T)" >> /dev/shm/h/durum.txt
