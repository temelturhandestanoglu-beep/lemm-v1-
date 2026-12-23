#!/bin/bash
# harita360.sh ADg : onceki sinavlarin (2-6) 50 sahnesi 640x360'a kirpilmis (360, 64'e tam bolunmez; 1440 ve 1080 gibi). Kuralin dokundugu piksel sayisi, sahne sahne
cd /home/claude/leke; for q in d:2 e:3 f:4 h:5 i:6; do k=${q%:*}; v=${q#*:}; ( cd /home/claude/sade/cizgi; python3 sinav${v}_veri.py /dev/shm/x.bin > /dev/null ); python3 - <<'PY'
import json,numpy as np
j=json.load(open('/dev/shm/x.bin.json')); L=j['L']; n=len(j['ad']); m=np.memmap('/dev/shm/x.bin','u1','r').reshape(n,L,4,384,640,4); o=open('/dev/shm/y.bin','wb')
for i in range(n):
    for t in range(L): o.write(np.ascontiguousarray(m[i,t,:,12:372]).tobytes())
json.dump(dict(j,H=360),open('/dev/shm/y.bin.json','w'))
PY
 rm -f /dev/shm/x.*; n=$(python3 -c "import json;j=json.load(open('/dev/shm/y.bin.json'));print(len(j['ad']),j['L'])"); GIRYAZ=/dev/shm/hh.gir nice ./oyn.sh s360 $PWD/spv/$1 /dev/shm/bos.kayit /dev/shm/y.bin $n /dev/shm/hh S2 > /dev/null; H=360 python3 say2.py /dev/shm/hh.gir /dev/shm/y.bin; rm -f /dev/shm/hh* /dev/shm/y.*
done
