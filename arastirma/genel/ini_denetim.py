"""ini_denetim.py : eski surumlerin paket ini'leri: taninmayan anahtar, auto disinda deger ve simdikinden farki; ayar alanlarinin varsayilani surumler arasinda degisti mi"""
import re,subprocess
K='/home/claude/sade/kaynak'; g=lambda r,p:subprocess.run(['git','show',f'{r}:{p}'],cwd=K,capture_output=True).stdout.decode('utf-8-sig','replace').replace('\r\n','\n')
def ini(s):
    b=None;o={}
    for l in s.split('\n'):
        l=l.strip()
        if l.startswith('['): b=l[1:l.index(']')]
        elif l and l[0] not in ';#' and '=' in l: k,v=l.split('=',1); o[b,k.strip()]=v.split(';')[0].strip()
    return o
cfg=g('HEAD','OptiScaler/Config.cpp'); oku=set(re.findall(r'read\w+(?:<\w+>)?\(\s*"([^"]+)"\s*,\s*"([^"]+)"',cfg))|{('DlssNr',k) for k in re.findall(r'^MZR_[FUB]\((\w+)',g('HEAD','OptiScaler/dlssnr/backend/MochizukiRenoKeys.inc'),re.M)}
def alan(r): return dict(re.findall(r'CustomOptional<[^;]*?>\s+(\w+)\s*\{\s*([^}]*?)\s*\}\s*;',g(r,'OptiScaler/Config.h')))
now=ini(g('HEAD','OptiScaler.ini')); an=alan('HEAD'); print('simdi',len(now),'anahtar; okunmayan:',[k for k in now if k not in oku])
import sys
for r in sys.argv[1:]:
    o=ini(g(r,'OptiScaler.ini'))
    if not o: print(r,'ini yok'); continue
    a=alan(r); print(f'== {r}: {len(o)} anahtar'); print('  simdi okunmayan:',[f'{k}={v}' for k,v in o.items() if k not in oku]); print('  auto disi ve farkli:',[f'{k[1]}={v} (simdi {now.get(k)})' for k,v in o.items() if v.lower()!='auto' and now.get(k)!=v]); print('  varsayilani degisen alan:',[f'{k}: {a[k]} -> {an[k]}' for k in a if k in an and a[k]!=an[k]]); print('  kalkan alan:',[k for k in a if k not in an],' yeni alan:',[f'{k}={an[k]}' for k in an if k not in a])
