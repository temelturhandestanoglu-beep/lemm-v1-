"""Independent seed sensitivity, twin metric only. No comparison to quality targets."""
import csv,sys
from measure import sources,KEYS,stable,CACHE,twin,extrapolate,np
def main():
    w=csv.writer(sys.stdout,lineterminator='\n')
    w.writerow(['scene','method','seed','early','power','all'])
    for k in KEYS:
        c,e,m=sources(k)
        same=stable(c)
        def load(src,p):
            with np.load(CACHE/f'{p}{k}.npz') as z:
                a,b=z['p1'].astype('f'),z['r1'].astype('f')
            return dict(Extra=np.stack([extrapolate(x,y.clip(0,1)) for x,y in zip(src['x'],a)]),Gercek2=b)
        a,b=load(c,'ref'),load(m,'ref_twin')
        for method in a:
            points=twin(c,a[method],b[method],same)
            w.writerow([k,method,1009,np.mean([v['toward'] for v in points[:2]]),np.mean([v['power'] for v in points[:2]]),np.mean([v['toward'] for v in points])])
if __name__=='__main__':main()
