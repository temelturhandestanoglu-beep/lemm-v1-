"""Independent account of the first default-settings 30-minute WARP runs only.
Run python3 -B warp30.py evidence/2.1.23/omur [folder containing original job ZIPs].
"""
from pathlib import Path
from statistics import median
from zipfile import ZipFile
from hashlib import sha256
import re
import sys

root=Path(sys.argv[1])
runs={'off':'f2c71c441ae9bbfdcca6e620055593b332c8ab4382bb4cd195d98721661ab184',
      'installed':'ad7fb3472f679b57d093908adefe8227a9e65d219897f02fe035c711ed006754',
      'K2':'9c388c499cde563da6e3bebead3cf30e7f90ad75438d1db3adc19f992c19a9df'}


def load(tag,pin):
    txt=(root/f'variable-{tag}.txt').read_bytes()
    job=(root/f'variable-{tag}-job.txt').read_text()
    if sha256(txt).hexdigest()!=pin or '52610298122 job' not in job:
        raise ValueError('wrong session')
    if len(sys.argv)==3:
        ident,archpin=re.search(r'artifact (\d+) .+ sha256:([0-9a-f]+)',job).groups()
        archive=Path(sys.argv[2])/(ident+'.zip')
        if sha256(archive.read_bytes()).hexdigest()!=archpin:
            raise ValueError('job ZIP changed')
        with ZipFile(archive) as z:
            src=z.read('samples.txt')
            src=src.decode('utf-16' if src[:2] in (b'\xff\xfe',b'\xfe\xff') else 'utf-8-sig')
            if src[src.index('READY pid='):].strip().splitlines()!=txt.decode().strip().splitlines():
                raise ValueError('READY..PASS changed')
    lines=txt.decode().splitlines()
    end,n,cycles=map(int,re.fullmatch(r'PASS elapsed_ms=(\d+) frames=(\d+) ABA=(\d+)',lines[-1]).groups())
    rows=[tuple(map(int,line.split()[1:])) for line in lines[1:-1]]
    if not (end>=1800000 and n==rows[-1][1] and cycles>=100 and len(rows)==2*cycles+1):
        raise ValueError('incomplete process')
    prior=frames=0
    for i,(t,f,k,w,b,h,nt) in enumerate(rows):
        if f<=frames or (i<len(rows)-1 and t-prior<7500) or i!=k or w!=(2560 if k%2 else 1920):
            raise ValueError('clock or grid sequence')
        prior,frames=t,f
    return rows


def slope(s):
    # KiB per minute, all pairs, no interpolated samples
    return median((b[1]-a[1])*60000/(b[0]-a[0]) for i,a in enumerate(s) for b in s[i+1:])


for tag,pin in runs.items():
    x=load(tag,pin)
    print(tag,'last A after B: ms, frames, A-B KiB',x[-1][0]-x[-2][0],x[-1][1]-x[-2][1],(x[-1][4]-x[-2][4])/1024)
    pairs=[(a[0],(b[4]-a[4])/1024) for a,b in zip(x[:-1:2],x[1:-1:2]) if a[0]>=120000]
    print('B-A count,median KiB,slope KiB/min',len(pairs),median(v for t,v in pairs),slope(pairs))
    for w in (1920,2560):
        data=[(r[0],r[4]/1024) for r in x[:-1] if r[3]==w and r[0]>=120000]
        y=[v for t,v in data]
        q=len(y)//4
        quart=[median(z) for z in (y[:q],y[q:2*q],y[-2*q:-q],y[-q:])]
        print(w,'n,net KiB,span KiB,Sen MiB/min',len(y),y[-1]-y[0],max(y)-min(y),slope(data)/1024)
        print('medians KiB',quart,'last Q count,delta KiB,span KiB,Sen KiB/min',
              q,y[-1]-y[-q],max(y[-q:])-min(y[-q:]),slope(data[-q:]))
    print('handle/thread pairs after min 5',sorted(set(r[5:] for r in x[:-1] if r[0]>=300000)))
