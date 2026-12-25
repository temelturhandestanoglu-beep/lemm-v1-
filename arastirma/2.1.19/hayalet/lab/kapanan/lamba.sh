#!/bin/bash
# lamba.sh : h5b'nin sahneleri 2,00'de, k9 ve kapali hali; iz nerede yukseldi sorusu icin (Ek 7'den sonra, teshis)
cd /home/claude/hayalet; P=/home/claude/hayalet; D=/dev/shm/h/durum.txt
ESKI= PARCA=b choom -n 1000 -- python3 hayalet_veri.py /dev/shm/h5b.bin h5 > /dev/shm/h/h5b-ciz.log 2>&1 || { echo "CIZILEMEDI lamba" >> $D; exit 1; }
sed -i '/^h5b k9 cikis/d;/^h5b k3k cikis/d' $D
for a in k9 k3k; do bash -c "ESKI=1 PROG=$P/w-hl-640 choom -n 300 -- ./agk.sh h5b 6 12 S2 $a - - - $P/spv/$a" > /dev/null 2>&1 & sleep 5; done; wait; echo "lamba bitti $(date +%T)" >> $D
