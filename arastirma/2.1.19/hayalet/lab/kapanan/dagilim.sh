#!/bin/bash
cd /home/claude/hayalet; P=/home/claude/hayalet; D=/dev/shm/h/durum.txt
choom -n 1000 -- python3 iz2/dagilim.py /dev/shm/dl.bin h5 b r-lamba 2 > /dev/shm/h/dl-ciz.log 2>&1 || { echo "CIZILEMEDI dl" >> $D; exit 1; }
for a in k9 k3k; do bash -c "ESKI=1 PROG=$P/w-hl-640 choom -n 300 -- ./agk.sh dl 4 12 S2,S3 $a - - - $P/spv/$a" > /dev/null 2>&1 & sleep 5; done; wait; echo "dagilim bitti $(date +%T)" >> $D
