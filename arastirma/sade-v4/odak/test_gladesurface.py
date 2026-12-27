"""Glade kaydındaki sayımların, altı yaşın ve dondurulmuş denetimlerin bağımsız doğrulaması."""
import unittest
from math import isfinite
import numpy as np
import gladesurface as g


def check_capture(info):
    assert info['sources']==g.sources()
    old=g.read('freshgate')
    assert info['device']==g.DEVICE==old['device']
    assert info['binaries']==old['binaries']
    kernel=info['generated']
    for key in old['generated']:
        if '/'not in key and key!='fresh.cpp' or key.startswith('elm/'):
            assert kernel[key]==old['generated'][key],key
    assert set(info['files'])==set(g.NETS)
    for doc in info['files'].values():
        assert set(doc)=={'trace','log'} and all(len(h)==64 for h in doc.values())
    for name,row in g.read('parity_glade')['results'].items():
        assert kernel[name+'/v.comp']==row['clean']
    methods=(*g.NAMES[1:],'flag')
    for basename,h in info['binaries'].items():
        files=[kernel[n+'/'+basename]for n in methods]
        if basename in ('renodx_il_sade.spv','renodx_il_sade_ga.spv'):
            assert len(set(files))==6
        else:assert set(files)=={h}


def check_scores(case,local,record):
    n=g.SIZES[case]
    assert set(record['scores'])==set(g.NAMES)==set(record['peak'])
    def close(x,y):
        assert isfinite(x) and isfinite(y)and abs(x-y)<1.e-10,(x,y)
    for name,groups in record['scores'].items():
        assert tuple(groups)==g.GROUPS
        for group,fields in groups.items():
            assert set(fields)=={'absolute','squared','chroma','movement','common3','away'}
            assert all(c<=3*d for c,d in zip(fields['common3'],fields['movement'],strict=True))
            for k,a in fields.items():
                assert len(a)==(5 if k in ('movement','common3','away')else 6)
                assert all(type(v)==int and v>=0 for v in a)
                if not record['counts'][group]:assert not any(a)
        sums=groups['all']
        for total,x,y in [('all','on','off'),('on','open_on','gap_on'),('off','open_off','gap_off'),('off','later','never')]:
            for key in sums:
                assert [a+b for a,b in zip(groups[x][key],groups[y][key],strict=True)]==groups[total][key]
        values=g.means(sums,n)
        row=lambda key:list(map(float,local[case,name,key].split()[4:]))
        a,r,ages=row('AROW'),row('RROW'),row('AAGE')
        assert len(a)==len(r)==20 and len(ages)==6
        assert a[2]==n and a[8]==record['peak'][name]and r[0]==3*n
        for i,k in [(3,'first'),(4,'first3'),(5,'mae'),(6,'last3'),(7,'rms'),(11,'temporal'),(15,'chroma')]:
            close(a[i],values[k])
        close(a[19],max(ages))
        close(r[1],ages[0])
        close(r[2],ages[-1])
        close(r[6],values['away'])
        for x,y in zip(ages,values['ages'],strict=True):close(x,y)
        for x,y in zip(r[15:],sums['away'],strict=True):close(x,y/(3*n))


def check_energy(key,record,prior):
    counts=record['counts']
    n=g.SIZES[key.split('/',1)[1]]
    assert tuple(counts)==g.GROUPS and counts['all']==counts['on']+counts['off']==n
    assert counts['off']==counts['later']+counts['never']==counts['open_off']+counts['gap_off']
    assert counts['on']==counts['open_on']+counts['gap_on']
    assert all(0<=c<=n for c in counts.values())
    for i,(e,p) in enumerate(zip(record['energy'],prior['flags']['scene'],strict=True)):
        assert e['eligible_zero']==p['b0_nplus'][0]==e['definite_yes']+e['definite_no']+e['boundary']
        assert 0<=e['definite_yes']<=e['positive']<=e['definite_yes']+e['boundary']<=e['eligible_zero']<=n
        assert 0<=e['tiny']<=e['on']==sum(e['on_by_slot'])<=n
        assert e['positive']<=e['on']
        sx=e['slots_zero']
        assert len(sx)==2 and sum(row['positive']for row in sx)==e['positive']
        assert sum(row['n']for row in sx)==e['eligible_zero']
        for j,row in enumerate(sx):
            assert 0<=row['positive']<=min(row['n'],e['on_by_slot'][j])
            for k in ('threshold','f_energy','r_energy','k_codes'):
                q=row[k]
                assert len(q)==(3 if row['positive'if k=='k_codes'else'n']else 0)
                assert q==sorted(q)and all(map(isfinite,q))
        if not i:
            assert e['positive']==counts['open_on']and e['on']==counts['on']
            assert counts['open_on']+counts['open_off']==sum(p['b0_n0']+p['b0_nplus'])
        for label,total in [('threshold_p05_p50_p95',e['eligible_zero']),('k_codes_p05_p50_p95',e['on'])]:
            values=e[label]
            assert len(values)==(3 if total else 0)and all(map(isfinite,values))and values==sorted(values)
        assert all(0.<=x<=255. for x in e['k_codes_p05_p50_p95'])
    assert set(record['pairs'])=={b for a,b in g.PAIRS}
    for d in record['pairs'].values():
        assert d['control']==d['off']==0
        assert all(0<=c<=e['on']for c,e in zip(d['changed'],record['energy'],strict=True))


def check_contrasts(case,record):
    xyz=g.coordinates(case)
    n=len(xyz)
    centres={(int(x),int(y)):int(t)for x,y,t in xyz}
    assert n==len(centres)==g.SIZES[case]
    assert set(record['contrasts'])=={a+'/'+b for a in g.NAMES[:2]for b in g.NAMES[2:]}|{a+'/'+b for a,b in g.PAIRS}
    for names,c in record['contrasts'].items():
        a,b=names.split('/')
        for name in ('worst','worst_step'):
            assert set(c[name])=={'pixel','patch'}
            for k,p in c[name].items():
                x,y=p['x'],p['y']
                t=p['frame']+1-p['age']
                assert (1 if name=='worst' else 2)<=p['age']<=6 and 0<=p['frame']<12 and centres[x,y]==t
                if k=='patch':
                    assert all(centres[u,v]==t for u in range(x-2,x+3)for v in range(y-2,y+3))
                    assert p['delta']<=25*c[name]['pixel']['delta']
        assert set(c['split'])=={'absolute','chroma','movement','common3','away'}
        for k,stats in c['split'].items():
            transitions=k in ('movement','common3','away')
            length=5 if transitions else 6
            active=[e['on']for e in record['energy']]
            tags=['00','01','10','11']if transitions else ['current_on','current_off']
            first=['first_on','first_off']
            assert set(stats)==set(first+tags)
            for group,f in stats.items():
                assert set(f)=={'n','positive','negative','worse','better'}
                assert all(len(z)==length and all(type(w)==int and w>=0 for w in z)for z in f.values())
                for i in range(length):
                    assert f['worse'][i]+f['better'][i]<=f['n'][i]
                    for v,w in [('positive','worse'),('negative','better')]:
                        assert f[v][i]>=f[w][i]and bool(f[v][i])==bool(f[w][i])
                if (a,b)in g.PAIRS and group in ('00','current_off'):
                    assert not any(f['positive']+f['negative'])
            for i in range(length):
                sel=lambda field,names:sum(stats[group][field][i]for group in names)
                for field in stats[first[0]]:assert sel(field,tags)==sel(field,first)
                assert sel('n',tags)==n
                if transitions:
                    assert sel('n',('10','11'))==active[i]
                    assert sel('n',('01','11'))==active[i+1]
                else:assert stats['current_on']['n'][i]==active[i]
                for label,names in [('all',tags),('on',first[:1]),('off',first[1:])]:
                    assert sel('n',names)==record['counts'][label]
                    amount=lambda name:record['scores'][name][label][k][i]
                    assert sel('positive',names)-sel('negative',names)==amount(b)-amount(a)


def verify(doc):
    assert doc['frames']==g.FRAMES==1344 and doc['strength']==3. and doc['sources']==g.provenance()
    check_capture(doc['capture'])
    assert set(doc['log'])==set(g.NETS)==set(doc['matched'])
    assert tuple(doc['records'])==tuple(n+'/'+case for n in g.NETS for case in g.CASES)
    old=g.read('onsettrace')['records']
    for net,lines in doc['log'].items():
        assert len(lines)==72
        assert g.match(net,lines)==doc['matched'][net]=={'crown':24,'glade':60}
        rows=g.selected(lines,g.NAMES)
        for case in g.CASES:
            key=net+'/'+case
            record=doc['records'][key]
            check_scores(case,rows,record)
            check_energy(key,record,old[key])
            check_contrasts(case,record)
    return True


class Surface(unittest.TestCase):
    def test_signed(self):
        y=np.zeros((2,6,1,3),np.uint8)
        y[0,:,0,0]=[3,0,0,1,1,255]
        y[1,:,0,0]=[0,2,0,0,0,0]
        f=g.errors(y)
        self.assertEqual(f['away'].ravel().tolist(),[2,0,1,0,254])
        self.assertEqual(f['movement'].ravel().tolist(),[25,4,1,0,254**2])
        self.assertEqual(f['chroma'].ravel().tolist(),[9,4,0,1,1,255**2])

    def test_regions(self):
        on=np.array([[0,1,0],[1,0,0],[0,0,0]],bool)
        subset=g.groups(on,np.ones_like(on))
        self.assertEqual(subset['later'].tolist(),[True,False,False])
        self.assertEqual(subset['never'].tolist(),[False,False,True])
        xy=np.indices((5,10)).reshape((2,-1)).T[:,::-1]
        xyz=np.column_stack((xy,1+xy[:,0]//5))
        diff=np.zeros((6,50),int)
        diff[5,xy[:,0]==4]=6
        diff[5,xy[:,0]==5]=7
        w=g.worst(diff,xyz)
        self.assertEqual(w['patch'],dict(x=7,y=2,frame=7,age=6,delta=35))
        self.assertEqual(w['pixel']['delta'],7)

    def test_cross_check(self):
        flags=np.zeros((2,6,3,6),bool)
        flags[0,:,:,0]=True
        flags[:,:,:,2]=True
        values=np.zeros((2,6,3,6))
        values[0,:,:,0]=[3.,g.FLOOR[0]**.5,6.]
        active=values[0,:,:,0]>5.
        for row in g.explain(flags,values,active,np.zeros_like(active,dtype=np.uint8)):
            self.assertEqual((row['definite_no'],row['boundary'],row['definite_yes'],row['tiny']),(1,1,1,1))
        with self.assertRaises(AssertionError):
            g.explain(flags,values,~active,np.zeros_like(active,dtype=np.uint8))

    def test_stored(self):
        doc=g.read('gladesurface')
        self.assertTrue(verify(doc))
        lines=doc['log']['alt']
        lines[0]+='0'
        with self.assertRaises(AssertionError):g.match('alt',lines)
        key='base/flat/walk30'
        row=doc['records'][key]
        row['contrasts']['V3/ash']['split']['absolute']['first_off']['positive'][0]+=1
        with self.assertRaises(AssertionError):check_contrasts('flat/walk30',row)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    unittest.main()
