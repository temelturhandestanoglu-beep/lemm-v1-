#!/bin/bash
# agk.sh KUME SAHNE KARE GRUP ONEK KAYIT GIRDI GECMIS [SPV] : gercek ag, kayitli; tek kopya
. /home/claude/hiz/ortam.sh; unset DERINLIKSIZ KARA; [ -n "$ESKI" ] && export DERINLIKSIZ=1; [ "$6" != - ] && export KAYIT=$6; [ "$7" != - ] && export GIRYAZ=$7; [ "$8" != - ] && export GECMISYAZ=$8
SADE=${SADE:-3} nice /home/claude/iz/bench/urun.sh ${PROG:-/home/claude/hayalet/p-hl-640} /home/claude/iz/model/kok ${9:-/home/claude/son9/prog/urt3/spv} /dev/shm/$1.bin $2 $3 /dev/shm/h/$1-$5 $4 > /dev/shm/h/$1-$5.log 2>&1; echo "$1 $5 cikis=$? $(date +%T) $(tail -1 /dev/shm/h/$1-$5.log)" >> /dev/shm/h/durum.txt
