#!/bin/bash
# [IKINCI=B'nin oynatma programlarinin klasoru] ayni.sh A B [SAHNE..] : iki golgelendirici surumu bit bit ayni mi (goruntu ve ag girdisi)
cd /home/claude/leke; A=$1; B=$2; shift 2; [ $# = 0 ] && set -- hp gp ga
ko() { GIRYAZ=/dev/shm/ay-$1.gir OYNAT=/dev/shm/$3.kayit LP_NUM_THREADS=2 /home/claude/iz/bench/urun.sh $2 /home/claude/iz/model/kok $PWD/spv/$1 /dev/shm/$3.bin $4 $5 /dev/shm/ay-$1 S2,S3 2>&1 | tail -1 | grep -v BITTI; }
for s in "$@"; do case $s in hp) k="/home/claude/iz/bench/hs 3 10 1";; gp) k="/home/claude/iz/bench/hl 3 12 0";; ga) k="/dev/shm/boy/y/hs1728 1 7 0";; c5|gy) k="/home/claude/iz/bench/hl 5 12 0";; c7) k="/home/claude/iz/bench/hl 10 12 0";; hy) k="/home/claude/iz/bench/hs 2 10 1";; esac
set -- $k; [ $4 = 1 ] && export DERINLIKSIZ=1 || unset DERINLIKSIZ; rm -f /dev/shm/ay-*; ko $A $1 $s $2 $3; ko $B ${IKINCI:+$IKINCI/}$( [ -n "$IKINCI" ] && basename $1 || echo $1 ) $s $2 $3
cmp /dev/shm/ay-$A.gir /dev/shm/ay-$B.gir && echo "$s ag girdisi ayni ($(stat -c %s /dev/shm/ay-$A.gir) bayt)"
for g in S2 S3; do if cmp -s /dev/shm/ay-$A-$g.raw /dev/shm/ay-$B-$g.raw; then echo "$s $g goruntu bit bit ayni"; else python3 - $s $g $A $B <<'PY'
import sys,numpy as np
s,g,A,B=sys.argv[1:]; a,b=(np.fromfile(f'/dev/shm/ay-{v}-{g}.raw','u1').astype('i2') for v in (A,B)); e=np.abs(a-b); print(s,g,'FARKLI: sayi %d (%%%.4f) en cok %d >1: %d'%((e>0).sum(),100*(e>0).mean(),e.max(),(e>1).sum()))
PY
fi; done; done; rm -f /dev/shm/ay-*; date +%T
