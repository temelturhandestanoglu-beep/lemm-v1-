#!/bin/bash
# topla6.sh KUME.. : bir kumenin iki kosusu da bitince olcer (olc6.py), sonucu yazar, buyuk dosyalari siler
cd /home/claude/hayalet/iz2; D=/home/claude/iz/dal/arastirma/2.1.19/hayalet/lab/derinliksiz/olcum; O=/dev/shm/h/olcu; mkdir -p $O
for s in "$@"; do until grep -q "^$s k3 cikis=0" /dev/shm/h/durum.txt && grep -q "^$s k3k cikis=0" /dev/shm/h/durum.txt; do sleep 5; done; sleep 2
  E=""; [ -e $D/$s-u1.json ] && E=$D/$s-u1.json
  if ESKIJSON=$E OMP_NUM_THREADS=1 choom -n 1000 -- python3 olc6.py $s k3 k3k > $O/$s.txt 2>&1; then rm -f /dev/shm/h/$s-*.raw /dev/shm/$s.bin*; echo "olculdu $s $(date +%T)" >> /dev/shm/h/durum.txt; else echo "OLCULEMEDI $s $(date +%T)" >> /dev/shm/h/durum.txt; fi
done
