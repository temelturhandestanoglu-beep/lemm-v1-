"""Fail on measured regressions, separately from parse/checksum integrity. A clean screen is not product approval."""
import sys
from results import load,report
def screen():
    z=report()
    still=[t for row in load('still').values()for t in row.values()]
    boundary=load('boundary')
    tests=[('dark','trail'),('dark','fluct'),('dark','control'),('dark_walk','first6'),
           ('dark_walk','temporal'),('dark_walk','away'),('tint_walk','first6'),
           ('light18','first6'),('light18','age2'),('flash5','age3'),('effects','near2'),
           ('pan','temporal'),('pan','stop'),('spill','rmse'),('intact','control')]
    seq=load('transitions')
    spectrum=load('spectrum')
    extra=load('extra')
    exposure=load('exposure')
    failures={}
    fil={suite+'/'+k:v for suite in ('filament','transverse')for k,v in load(suite)['groups'].items()}
    by_path=load('moves')
    rails=load('rails')['summary']
    for m in list(z['dark'])[1:]:
        errs=[]
        u=load('extremes')[m]
        if u['turn']:errs.append('neutral sign flip')
        if max(u['cross'],u['cross_gap'])>1e-10:errs.append('cross-channel jump')
        if u['clip_change']>1e-10:errs.append('raw history mismatch')
        if u['white8']==255:errs.append('FP16 white')
        if m in rails['grey']:
            if any(val[m].get('new_both',0) for val in rails.values()):errs.append('new cross-channel step')
            if rails['grey'][m]['backsteps']:errs.append('grey reversal')
        i=seq['names'].index(m)
        for label,group in fil.items():
            for met in ('step_worse','new_over1'):
                count=group['fp16_rgb8']['hue'][met][i]
                if count:errs.append(f'wire/{label}/{met} {count}')
        for surface in ('dark','hue'):
            for axis in ('growth','flip'):
                n=by_path[surface][m][axis]['worse']
                if n:errs.append(f'{surface}/{axis} {n}/8')
        for g,k in tests:
            rec=z[g][m][k]
            worse=rec['V3']['worse']
            if worse:errs.append(f'{g}/{k} {worse}/{rec["n"]}')
        if m in z['hue']:
            for key in ('trail','fluct','chroma','control'):
                worse=z['hue'][m][key]['V3']['worse']
                if worse:errs.append(f'hue/{key} {worse}/8')
        for met in ['N3','dark','color','horizontal','edge']:
            n=sum(t[m][met]>t['V3'][met]+1.e-10 for t in still)
            if n:errs.append(f'still/{met} {n}/12')
        if sum(t[m]['N3']**2 for t in still)>=sum(t['V3']['N3']**2 for t in still):errs.append('N3 no overall gain')
        if any(t[m]['clip8'] for t in still):errs.append('new clipping')
        for mode,v in boundary.items():
            if v[m]['tint']:errs.append(f'{mode} grey {v[m]["tint"]}/{v[m]["n"]}')
        i=seq['names'].index(m)
        for key in ('rms','color','old','overshoot','step','color_step','away','edge','interior'):
            n=exposure['worse']['raw'][key][i]
            if n:errs.append(f'exposure/{key} {n}/96')
        for label,rows in [('spectrum',spectrum['worse']['raw']),('extra',extra['worse'])]:
            for key in ('old','overshoot','rms','away'):
                if rows[key][i]:errs.append(f'{label}/{key} {rows[key][i]}')
        for key in ('rms','step','away'):
            values=[v['raw']['pair'][key]for by in seq['cases'].values()for v in by.values()]
            worse=sum(v[i]>v[0]+1e-10 for v in values)
            if worse:errs.append(f'paired/{key} {worse}/36')
        failures[m]=errs
    return failures
if __name__=='__main__':
    d=screen()
    for m,e in d.items():print(m,' | '.join(e) if e else 'no failure on this subset')
    print('Candidates with regression:',sum(bool(e) for e in d.values()),'of',len(d))
    print('No physical GPU or independent motion reference. No authorization for release.')
    if '--require-clean' in sys.argv and all(d.values()):raise SystemExit(1)
