#!/bin/bash
# kask.sh AD.. : yalniz kask-karsi sahnesi (yeni3'un ilk dizisi, 10 kare), ikiserli; V3 = yayimlanan. Cikti yeni3 adiyla ama kisa: /dev/shm/h/kk-AD-S3.raw
cd /home/claude/hayalet; P=/home/claude/hayalet; for e in "" .json .kat; do ln -sf /dev/shm/yeni3.bin$e /dev/shm/kk.bin$e; done
say() { pgrep -fc "^(/home/claude/hayalet/[a-z]+-h[ls]-640) /home/claude/iz/model/kok"; }
for a in "$@"; do while [ "$(say)" -ge 2 ]; do sleep 1; done
  if [ $a = V3 ]; then bash -c "ESKI=1 PROG=$P/p-hl-640 choom -n 300 -- ./agk.sh kk 1 10 S2,S3 $a - - -" > /dev/null 2>&1 & else bash -c "ESKI=1 PROG=$P/w-hl-640 choom -n 300 -- ./agk.sh kk 1 10 S2,S3 $a - - - $P/spv/$a" > /dev/null 2>&1 & fi; sleep 4; done; wait
