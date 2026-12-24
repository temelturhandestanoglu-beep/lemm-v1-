#!/bin/bash
# kos.sh W TOHUM KARE DERINLIK [H] : karma uzun kosu uc kez: oldugu gibi (diske), V2 ile V3 yer degistirmis, V1 ile V2 yer degistirmis (boruyla karsilastirilir, bellek az)
. /home/claude/hiz/ortam.sh; export NR_RDX_DIRECT_READBACK=1 LP_NUM_THREADS=1; T=/dev/shm/karma; W=$1; t=$2; n=$3; d=$4; H=${5:-360}; S=/home/claude/son9/prog/urt3/spv; N=/home/claude/son9/prog/urt3/net.spv; k=$W-$t-$d
/home/claude/son9/uzun/kur.sh $W $H > /dev/null
kos() { $T/karma-$W $N $S $t $1 $n $d $2 $T/$1-$k.oz $T/resim.rgb 1600 900 2>&1 | grep "kare\|HATA\|BITTI\|rror\|VUID\|HAZARD" | sed "s/\. kare, bellek /:/" | tr '\n' ' '; echo; }
kos 00 $T/00-$k.rgb
for x in 23 12; do rm -f $T/boru; mkfifo $T/boru; (python3 /home/claude/son9/uzun/kiyas.py $k $n $W $H $x &); kos $x $T/boru; sleep 3; done; rm -f $T/boru $T/*-$k.rgb; date +%T
