#!/bin/bash
# ayniboy.sh GENISLIK YUKSEKLIK RESIM KUCUK DERINLIK : gercek resimde h29 (eski motor) ile h32 (yeni motor) bit bit ayni mi
cd /home/claude/leke; W=$1; H=$2; r=$3; ku=$4; de=$5; B=/dev/shm/boy; k=ab$$
[ -e $B/y32/hs$W ] || CIK=$B/y32 /home/claude/hiz/hkur.sh $W $H
[ $de = 1 ] && unset DERINLIKSIZ || export DERINLIKSIZ=1
BOY="$W $H" KUCUK=$ku python3 /home/claude/hiz/pay/gercek_veri2.py $r /dev/shm/$k kaba > /dev/null || exit 1
ko() { GIRYAZ=/dev/shm/$k-$3.gir OYNAT=/dev/shm/$k.kayit LP_NUM_THREADS=2 /home/claude/iz/bench/urun.sh $1 /home/claude/iz/model/kok $PWD/spv/$2 /dev/shm/$k.bin 1 7 /dev/shm/$k-$3 $4 2>&1 | grep -v "^ag\|BITTI\|^\[nr\]" | tail -2; }
for g in S2 S3; do ko $B/y/hs$W h29 a $g; ko $B/y32/hs$W h32 b $g
echo "$W x $H kucuk=$ku derinlik=$de $g: goruntu $(cmp -s /dev/shm/$k-a-$g.raw /dev/shm/$k-b-$g.raw && echo ayni || echo FARKLI) ($(stat -c %s /dev/shm/$k-a-$g.raw)), ag girdisi $(cmp -s /dev/shm/$k-a.gir /dev/shm/$k-b.gir && echo ayni || echo FARKLI) ($(stat -c %s /dev/shm/$k-a.gir))"; rm -f /dev/shm/$k-a* /dev/shm/$k-b*; done; rm -f /dev/shm/$k*
