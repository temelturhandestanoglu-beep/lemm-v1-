#!/bin/bash
# kuyruk.sh DOSYA : dosyadaki satirlari (bir satir = bir ag kosusu) sirayla, ayni anda en cok iki ag olacak sekilde baslatir
cd /home/claude/hayalet
while read -r satir; do [ -z "$satir" ] && continue
  while [ $(pgrep -fc "^(/home/claude/hayalet/[a-z]+-h[ls]-640|./tekag) /home/claude/iz/model/kok") -ge 2 ]; do sleep 2; done
  bash -c "$satir" > /dev/null 2>&1 & sleep 4
done < "$1"; wait; echo "kuyruk bitti $1 $(date +%T)" >> /dev/shm/h/durum.txt
