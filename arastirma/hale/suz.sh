#!/bin/bash
# suz.sh FILTRE KUME HDR GIRIS CIKTI : (c9 altinda, .raw)
cd /home/claude/hale/c9; /home/claude/hale/src/$1 /dev/shm/$2.bin $4.raw $5.raw 640 384 $(($(stat -L -c %s $4.raw)/(640*384*3))) $3 || echo HATA $5
