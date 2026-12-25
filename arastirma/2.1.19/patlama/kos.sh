#!/bin/bash
# kos.sh KUME SAHNE KARE GRUP
. /home/claude/hiz/ortam.sh; export DERINLIKSIZ=1 SADE=3; unset KARA
nice /home/claude/iz/bench/urun.sh /home/claude/hayalet/p-hs-640 /home/claude/iz/model/kok /home/claude/son9/prog/urt3/spv /dev/shm/$1.bin $2 $3 /dev/shm/h/$1 $4 > /dev/shm/h/$1-$4.log 2>&1; echo "$1 $4 cikis=$? $(date +%T)" >> /dev/shm/h/durum.txt
