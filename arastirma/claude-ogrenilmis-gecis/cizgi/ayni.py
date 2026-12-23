"""ayni.py AD ON SAHNE.. : kayitli ag cevabiyla paketteki kural (y1) ile yeni kurali (AD) oynatir; ag girdisi ve ekran bit bit ayni mi? /dev/shm/ON<s>.bin/.kayit"""
import sys,os,subprocess,json,numpy as np
ad,on=sys.argv[1:3]; W,H=640,384; Y='/home/claude/renk/spv9/y1'; N='/home/claude/leke/spv/'+ad; ek=dict(DERINLIKSIZ='1') if os.environ.get('DSIZ') else {}
def kos(prog,spv,s,leke,o):
    e=dict(os.environ,**ek,OYNAT=f'/dev/shm/{on}{s}.kayit',GIRYAZ=f'/dev/shm/{o}.gir'); e.pop('LEKE',None)
    if leke: e['LEKE']='2'
    for g in 'SS': pass
    for g in '23':
        f=f'/dev/shm/{o}-S{g}.raw'
        if os.path.exists(f): os.remove(f)
    L=json.load(open(f'/dev/shm/{on}{s}.bin.json'))['L']; n=len(json.load(open(f'/dev/shm/{on}{s}.bin.json'))['ad'])
    r=subprocess.run(['/home/claude/iz/bench/urun.sh','/home/claude/iz/bench/'+prog,'/home/claude/iz/model/kok',spv,f'/dev/shm/{on}{s}.bin',str(n),str(L),f'/dev/shm/{o}','S2,S3'],env=e,capture_output=True,text=True); assert 'BITTI' in r.stdout,r.stdout[-300:]+r.stderr[-300:]
    return L*n
P=os.environ.get('PRG','l0,l2').split(','); top=[0,0,0,0]
for s in sys.argv[3:]:
    n=kos(P[0],Y,s,False,'aa'); kos(P[1],N,s,True,'bb'); q=[]
    for f in ('.gir','-S2.raw','-S3.raw'):
        a=np.fromfile('/dev/shm/aa'+f,'<u2' if f=='.gir' else 'u1'); b=np.fromfile('/dev/shm/bb'+f,'<u2' if f=='.gir' else 'u1'); d=(a!=b); c=4 if f=='.gir' else 3; q.append(int(d.reshape(-1,c).any(1).sum())); q.append(int(np.abs(a.astype('i4')-b.astype('i4')).max()) if f!='.gir' else 0)
    top[0]+=n; top[1]+=q[0]; top[2]+=q[2]; top[3]+=q[4]; print(f"{on}{s} {json.load(open(f'/dev/shm/{on}{s}.bin.json'))['ad'][0]:14s} kare {n}: ag girdisinde farkli piksel {q[0]}, ekranda 2,00 {q[2]} (en cok {q[3]} kod), 3,00 {q[4]} (en cok {q[5]} kod)",flush=True)
print('TOPLAM kare',top[0],'girdi',top[1],'2,00',top[2],'3,00',top[3])
