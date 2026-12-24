"""tur.py DOKUM [N] : makine kodundaki islem turleri, en cok gecenler"""
import re,sys
from collections import Counter
L=open(sys.argv[1],errors='replace').read().split('disasm:\n')[-1].splitlines(); c=Counter()
for l in L:
    m=re.match(r'^\s+([a-z][a-z0-9_]+)',l)
    if m:
        o=m[1]; c[o]+=1
        if o.startswith('v_dual'):   # ikinci yari
            m2=re.search(r'::\s+(v_dual_[a-z0-9_]+)',l)
            if m2: c['(2. yari) '+m2[1]]+=1
v=sum(n for o,n in c.items() if o.startswith('v_')); print('valu satiri',v,'cift',sum(n for o,n in c.items() if o.startswith('v_dual')))
print(' '.join(f'{o}:{n}' for o,n in c.most_common(int(sys.argv[2]) if len(sys.argv)>2 else 60)))
