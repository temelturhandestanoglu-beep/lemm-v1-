#!/bin/bash
# karsi.sh KUME SAHNE KARE hs|hl : V1 (o aksamki motor) = V1 (yeni motor) mu; V2, V3 ve Ortak Hizli ayni kayitla; ag girdisi hepsinde ayni mi
. /home/claude/hiz/ortam.sh; K=/home/claude/son9/prog/kal; k=$1; n=$2; L=$3; y=$4; Y=/home/claude/son9/prog/urt3/spv; c=/dev/shm/c9; [ $y = hs ] && export DERINLIKSIZ=1 || unset DERINLIKSIZ
o() { GIRYAZ=$c/$4.gir OYNAT=/dev/shm/$k.kayit SADE=$2 /home/claude/iz/bench/urun.sh $K/$1-$y-640 /home/claude/iz/model/kok $3 /dev/shm/$k.bin $n $L $c/$4 $5 > /tmp/karsi-$4.log 2>&1 || echo "$4 HATA $(tail -1 /tmp/karsi-$4.log)"; sha256sum < $c/$4.gir | cut -c1-16 > $c/$4.girozet; rm -f $c/$4.gir; }
o e1 1 /home/claude/son9/prog/kim/s-e1 $k-eski S2,S3; o y 1 $Y $k-V1 S2,S3; o y 2 $Y $k-V2 S2,S3; o y 3 $Y $k-V3 S2,S3; o y 0 $Y $k-O O2,O3
for g in 2 3; do cmp -s $c/$k-eski-S$g.raw $c/$k-V1-S$g.raw && echo "$k V1 $g,00: yeni paket = 23 Aralik aksami paketi, bit bit" || echo "$k V1 $g,00 FARKLI"; [ -e $c/$k-ag-S$g.raw ] && { cmp -s $c/$k-ag-S$g.raw $c/$k-V1-S$g.raw && echo "$k V1 $g,00: gercek ag kosusu = kayittan oynatma" || echo "$k V1 $g,00 ag kosusundan FARKLI"; }
cmp -s $c/$k-V2-S$g.raw $c/$k-V3-S$g.raw && echo "$k $g,00: V3 = V2 bit bit" || echo "$k $g,00: V3, V2'den FARKLI"; done
echo "ag girdisi: $(for a in eski V1 V2 V3 O; do echo "$a=$(cat $c/$k-$a.girozet)"; done | tr '\n' ' ')"; rm -f $c/$k-eski-S?.raw; date +%T
