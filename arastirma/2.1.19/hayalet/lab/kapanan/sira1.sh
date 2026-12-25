#!/bin/bash
# sira1.sh KUME YONTEM.. : gercek ag, ayni anda en cok iki; V3 = yayimlanan Sade (p-hl-640), digerleri secenek motoru (w-hl-640) + spv/AD
cd /home/claude/hayalet; P=/home/claude/hayalet; KM=$1; shift; mkdir -p /dev/shm/h
say() { pgrep -fc "^(/home/claude/hayalet/[a-z]+-h[ls]-640|./tekag) /home/claude/iz/model/kok"; }
for a in "$@"; do while [ "$(say)" -ge 2 ]; do sleep 2; done
  sed -i "/^$KM $a cikis=/d" /dev/shm/h/durum.txt 2>/dev/null
  if [ $a = V3 ]; then bash -c "ESKI=1 PROG=$P/p-hl-640 choom -n 300 -- ./agk.sh $KM ${BOY:-6 12} S2,S3 $a - - -" > /dev/null 2>&1 & else bash -c "ESKI=1 PROG=$P/w-hl-640 choom -n 300 -- ./agk.sh $KM ${BOY:-6 12} S2,S3 $a - - - $P/spv/$a" > /dev/null 2>&1 & fi; sleep 6; done
wait; echo "sira bitti $KM $* $(date +%T)" >> /dev/shm/h/durum.txt
