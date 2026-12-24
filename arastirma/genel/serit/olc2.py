"""olc2.py KUME AD .. : V3 cesitlerinin genel sinav olculeriyle karsilastirmasi (S2, S3). AD: c9/KUME-AD-S2.raw; hazir: genel-KUME.json'dan V3, E, O"""
import sys,os,json,numpy as np
KM=sys.argv[1]; adlar=sys.argv[2:]; src=open('/home/claude/genel/genel_olc.py').read().split('"""',2)[2].split("if __name__=='__main__':")[0]; sys.argv=['x',KM]; exec(src)
YOL_.update({f'{a}:{g}':C+f'{KM}-{a}-S{g}.raw' for a in adlar for g in '23'})
if __name__=='__main__':
    np.seterr(all='ignore'); warnings.simplefilter('ignore'); G=json.load(open(f'/home/claude/genel/genel-{KM}.json')) if os.path.exists(f'/home/claude/genel/genel-{KM}.json') else {'r':{}}; R={}; P={}
    with get_context('fork').Pool(2) as p:
        for a,i,r,py,ke in p.imap_unordered(is_,[(f'{a}:{g}',i) for a in adlar for g in '23' if os.path.exists(YOL_[f'{a}:{g}']) for i in range(n)],chunksize=1): R[f'{a}|{AD[i]}']=r; P[f'{a}|{AD[i]}']=py
    for k,r in G['r'].items(): R.setdefault(k,{q:[np.nan if x is None else x for x in w] for q,w in r.items()}); P.setdefault(k,G['pay'].get(k) or np.nan)
    f={'hat':lambda z:np.sqrt(np.nanmean(z**2)),'leke':np.nanmax,'lekeort':np.nanmean,'bmax':np.nanmax,'dE':np.nanmean,'uzak':lambda z:np.sqrt(np.nanmean(z**2)),'ince':lambda z:np.sqrt(np.nanmean(z**2)),'titre':np.nanmean}
    for g in '23':
        A=[a for a in ['V3',*adlar,'E','O'] if f'{a}:{g}|{AD[0]}' in R]; print(f'--- {g},00  '+' '.join(f'{a:>7s}' for a in A))
        for q in (f if CIZ else ('bmax','dE','ince','titre')):
            for i in range(n): print('%-8s %-9s'%(q if i==0 else '',AD[i]),' '.join('%7.2f'%f[q](np.array(R[f'{a}:{g}|{AD[i]}'][q.replace('ort','')],'f8')) for a in A))
        if not CIZ: [print('%-8s %-9s'%('pay' if i==0 else '',AD[i]),' '.join('%7.3f'%P[f'{a}:{g}|{AD[i]}'] for a in A)) for i in range(n)]
