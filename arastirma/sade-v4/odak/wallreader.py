"""Independent NumPy-only replay of paired RGB8 wall errors, without a GPU or game files."""
import csv
import hashlib
import json
from pathlib import Path
import sys
import numpy as np

CASES={'flat/walk30':11172,'dark/rise':77044,'flat/walk60':4746,'dark/walk30':11172}
ARMS={
    'surface_orchard':('V3','aspen','olive','cherry','plum','quince','flag'),
    'wallcontrast':('plum','plain','full','phase'),
    'earlycontrast':('plum','fresh','other','whole'),
    'centerstats':('plum','sum','balance','coupled'),
    'weightstats':('plum','constant','residual','variance')
}
NETS=('base','alt')


def digest(buf):
    return hashlib.sha256(buf).hexdigest()


def checked(data,expected):
    if digest(data)!=expected:raise ValueError('SHA-256 uyuşmuyor')
    return data


def blocks(data,m):
    if len(data)!=m*36*sum(CASES.values()):raise ValueError('Eksik veya fazla ham bayt')
    pos=0
    for k,n in CASES.items():
        length=m*36*n
        rows=np.frombuffer(data,dtype=np.uint8,count=length,offset=pos)
        yield k,rows.reshape(m,2,6,n,3)
        pos+=length


def measure(y):
    e=y[0].astype(np.int64)-y[1]
    values={'absolute':abs(e),'squared':e*e,'movement':np.diff(e,axis=0)**2,
            'chroma':(e[:,:,[0,2]]-e[:,:,1:2])**2}
    return {k:v.sum((1,2)).tolist()for k,v in values.items()}


def stats(y,stored):
    rec=measure(y)
    for k,v in rec.items():
        if v!=stored[k]:raise ValueError('Yaş toplamı farklı '+k)
    n=y.shape[2]
    return [n,sum(rec['absolute'])/(n*18),(sum(rec['movement'])/(n*15))**.5,
            (sum(rec['chroma'])/(n*12))**.5,(sum(rec['squared'])/(n*18))**.5,
            *[v/(3*n)for v in rec['absolute']]]


def collect(root):
    rows={}
    controls={}
    for job,methods in ARMS.items():
        doc=json.loads((root/'evidence'/(job+'.json')).read_text(encoding='utf8'))
        for net in NETS:
            record=doc['capture']['files'][net]
            raw=checked((root/'samples'/job/(net+'.bin')).read_bytes(),record['trace'])
            for case,batch in blocks(raw,len(methods)):
                label=net+'/'+case
                r=doc['records'][label]
                for method,y in zip(methods,batch,strict=True):
                    if method=='flag':continue
                    checked(y.tobytes(),r['sha'][method])
                    key=(net,case,method)
                    values=stats(y,r['scores'][method]['all'])
                    if method=='plum':
                        if job=='surface_orchard':controls[label]=y.copy()
                        if not np.array_equal(controls[label],y):raise ValueError('Plum tekrarı farklı')
                    elif job!='surface_orchard' and not np.array_equal(controls[label][1],y[1]):
                        raise ValueError('Olaysız eş farklı')
                    if key in rows and rows[key]!=values:raise ValueError('Kontrol özeti farklı')
                    rows[key]=values
    if len(rows)!=144:raise ValueError('Koşul sayısı farklı')
    return rows


def main():
    root=Path(__file__).resolve().parent
    rows=collect(root)
    out=csv.writer(sys.stdout,lineterminator='\n')
    out.writerow(['network','scene','method','centres','trail','temporal_rms','chroma_rms',
                  'rgb_rms',*['age_'+str(i) for i in range(6)]])
    for key,v in sorted(rows.items()):
        out.writerow([*key,*v])


if __name__=='__main__':
    main()
