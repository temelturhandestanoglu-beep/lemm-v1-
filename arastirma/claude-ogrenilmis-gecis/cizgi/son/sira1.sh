#!/bin/bash
# sira1.sh : islemcinin bos cekirdeginde sirayla: kimlik (V3, Ortak, Ekstra 128x72), karma uzun kosu, kimlik buyuk boylar; sonuclar /home/claude/son9/sonuc
S=/home/claude/son9/sonuc; mkdir -p $S; cd /home/claude/son9
[ -e $S/karma-2412.txt ] || ./uzun/kos.sh 640 2412 900 1 > $S/karma-2412.txt 2>&1
[ -e $S/kimlik-128.txt ] || ATLA="V1 V2" ./kimlik/kos.sh 128 > $S/kimlik-128.txt 2>&1
for b in "704 400" "1472 480"; do set -- $b; [ -e $S/kimlik-$1.txt ] && continue; ./kimlik/kur.sh $1 $2 > /dev/null 2>&1; ./kimlik/kos.sh $1 az > $S/kimlik-$1.txt 2>&1; done
[ -e $S/karma-77.txt ] || ./uzun/kos.sh 640 77 600 0 > $S/karma-77.txt 2>&1
echo BITTI > $S/sira1.txt
