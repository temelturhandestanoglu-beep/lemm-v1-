#!/bin/bash
# harita_hepsi.sh AD : eski butun sahnelerde kuralin calistigi piksel sayisi (kare kare)
cd /home/claude/leke
bir(){ rm -f /dev/shm/hh*; GIRYAZ=/dev/shm/hh.gir nice ./oyn.sh $1 $PWD/spv/$2 /dev/shm/bos.kayit $3 $4 $5 /dev/shm/hh S2 > /dev/null; python3 say.py /dev/shm/hh.gir $3; rm -f /dev/shm/hh*; }
for k in ${KUME:-d e f h i}; do echo "=== $k"; ( cd /home/claude/sade/cizgi; [ -e /dev/shm/${k}1.bin ] && rm -f /dev/shm/$k[0-9]*; v=$(case $k in d) echo 2;; e) echo 3;; f) echo 4;; h) echo 5;; i) echo 6;; esac); python3 sinav${v}_veri.py /dev/shm/x.bin > /dev/null ); n=$(python3 -c "import json;j=json.load(open('/dev/shm/x.bin.json'));print(len(j['ad']),j['L'])"); [ -z "$n" ] && continue; bir s2 $1 /dev/shm/x.bin $n; rm -f /dev/shm/x.*; done
