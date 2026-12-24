#!/bin/bash
# ayniozet.sh GENISLIK YUKSEKLIK RESIM KUCUK DERINLIK : ayniboy.sh gibi, ama ciktiyi ozetle karsilastirir (az bellek)
cd /home/claude/leke; W=$1; H=$2; r=$3; ku=$4; de=$5; B=/dev/shm/boy; k=ao
[ -e $B/y32/hs$W ] || CIK=$B/y32 /home/claude/hiz/hkur.sh $W $H
[ $de = 1 ] && unset DERINLIKSIZ || export DERINLIKSIZ=1
BOY="$W $H" KUCUK=$ku python3 /home/claude/hiz/pay/gercek_veri2.py $r /dev/shm/$k kaba > /dev/null || exit 1; ls -la /dev/shm/$k* | awk '{print $5,$9}'
oz() { GIRYAZ=$4 OYNAT=/dev/shm/$k.kayit LP_NUM_THREADS=2 /home/claude/iz/bench/urun.sh $1 /home/claude/iz/model/kok $PWD/spv/$2 /dev/shm/$k.bin 1 7 /dev/shm/$k-c $3 > /tmp/ao.txt 2>&1; echo "$(sha256sum < /dev/shm/$k-c-$3.raw | cut -c1-20) $(stat -c %s /dev/shm/$k-c-$3.raw)"; rm -f /dev/shm/$k-c*; }
for g in S2 S3; do for v in "$B/y/hs$W h29" "$B/y32/hs$W h32"; do set -- $v; echo "$g $2 $(oz $1 $2 $g)"; done; done; rm -f /dev/shm/$k*; date +%T
