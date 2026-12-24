#!/bin/bash
# sira2.sh : oteki cekirdekte 1472x480 kimligi (V3'un genis resimdeki ayri yolu 1440'tan baslar), sonra karma-77
S=/home/claude/son9/sonuc; cd /home/claude/son9
./kimlik/kur.sh 1472 480 > /tmp/kur-1472.txt 2>&1; ./kimlik/kos.sh 1472 az > $S/kimlik-1472.txt 2>&1
[ -e $S/karma-77.txt ] || ./uzun/kos.sh 640 77 600 0 > $S/karma-77.txt 2>&1
echo BITTI > $S/sira2.txt
