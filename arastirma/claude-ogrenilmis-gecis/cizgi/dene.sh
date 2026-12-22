#!/bin/bash
# dene.sh AD... : kask sahneleri (3x14) + t3 (5x20), S2,S3 ; sonra iki olcu
cd /home/claude/sade/cizgi; L=14 KAY=/dev/shm/kask.kayit BIN=/dev/shm/kask.bin ./coklu.sh 3 S2,S3 "$@" > /dev/shm/d1.log;
  cd /home/claude/sade/kal; for v in "$@"; do KAY=t3.kayit BIN=t.bin L=20 ./oyna.sh ../cizgi/spv/$v /dev/shm/tw-$v 3 S2 > /dev/null; mv /dev/shm/tw-$v-S2.raw /dev/shm/tv-$v.raw; done
cd /home/claude/sade/cizgi; l=$(printf "%s.2," "$@"); python3 baski.py ${EK:-S2},${l%,}; k=$(printf "%s," "$@"); python3 kalite.py ${EK:-S2},${k%,}
