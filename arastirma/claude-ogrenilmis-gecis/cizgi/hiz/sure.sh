#!/bin/bash
# sure.sh : 2560x1440, kaba vektorlu gercek resim (WaW yolu: SDR, derinliksiz); yazilim surucusunde kare basina sure. Ekstrapolasyon, ilk Sade, aksamki paket, son surum
cd /home/claude/leke; M=/home/claude/src112/external/FidelityFX-SDK-v2/docs/samples/media; export DERINLIKSIZ=1; B=/dev/shm/boy; Y=/home/claude/renk/spv9/y1; I=/home/claude/sade/yeni_spv
python3 /home/claude/hiz/pay/gercek_veri.py $M/${1:-contrast-adaptive-sharpening/cas-sample.png} /dev/shm/su kaba > /dev/null
ko() { rm -f /dev/shm/su-x*; OYNAT=/dev/shm/su.kayit LP_NUM_THREADS=2 /home/claude/iz/bench/urun.sh $2 /home/claude/iz/model/kok $3 /dev/shm/su.bin 1 7 /dev/shm/su-x $4 2>&1 | tail -1 | sed "s/^/$1 /"; }
for t in 1 2; do ko Ekstrapolasyon $B/e/hs2560 $I E2; ko IlkSade $B/e/hs2560 $I S2; ko Aksamki $B/e/hs2560 $Y S2; ko Son $B/y/hs2560 $PWD/spv/h29 S2; done; rm -f /dev/shm/su*
