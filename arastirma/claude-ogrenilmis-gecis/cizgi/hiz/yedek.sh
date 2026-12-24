#!/bin/bash
# yedek.sh AD : karenin resmi yerinde kalamadigi durumdaki yedek yol (motor: in_range zorla kapali) ile normal yol; ag girdisi ayni, 16'lik blokta goruntu ayni olmali
K=/dev/shm/boy/ky; a=$1; mkdir -p $K/third_party/mochizuki/windows/src; cp -r /home/claude/sade/kaynak/third_party/mochizuki/windows/src/core $K/third_party/mochizuki/windows/src/; f=$K/third_party/mochizuki/windows/src/core/nr_renodx.cpp
sed -i 's/const bool in_range = !m.prep_on/const bool in_range = false \&\& !m.prep_on/' $f; grep -c "in_range = false" $f; mkdir -p /dev/shm/boy/yy; KOK=$K CIK=/dev/shm/boy/yy /home/claude/hiz/hkur.sh; KOK=$K CIK=/dev/shm/boy/yy /home/claude/hiz/hkur.sh 1728 972
cd /home/claude/leke; ko() { GIRYAZ=/dev/shm/ye-$1.gir OYNAT=/dev/shm/$3.kayit LP_NUM_THREADS=2 /home/claude/iz/bench/urun.sh $2 /home/claude/iz/model/kok $PWD/spv/$a /dev/shm/$3.bin $4 $5 /dev/shm/ye-$1 S2,S3 2>&1 | tail -1 | grep -v BITTI; }
for k in "hp hs 3 10 1 /home/claude/iz/bench/hs /dev/shm/boy/yy/hs" "gp hl 3 12 0 /home/claude/iz/bench/hl /dev/shm/boy/yy/hl" "ga hs 1 7 0 /dev/shm/boy/y/hs1728 /dev/shm/boy/yy/hs1728"; do set -- $k; [ $5 = 1 ] && export DERINLIKSIZ=1 || unset DERINLIKSIZ; rm -f /dev/shm/ye-*; ko n $6 $1 $3 $4; ko y $7 $1 $3 $4; cmp /dev/shm/ye-n.gir /dev/shm/ye-y.gir && echo "$1 ag girdisi ayni"
python3 - $1 <<'PY'
import sys,numpy as np
for g in('S2','S3'):
    a,b=(np.fromfile(f'/dev/shm/ye-{v}-{g}.raw','u1').astype('i2') for v in 'ny'); e=np.abs(a-b); print(sys.argv[1],g,'yedek yol farki: ort %.4f  >2 %%%.4f en cok %d'%(e.mean(),100*(e>2).mean(),e.max()))
PY
done; rm -f /dev/shm/ye-*; date +%T
