"""Counterfactual separation and finite replacement minimizers."""
import unittest,copy
from vault import HERE,sha,read
from factor.cause42 import summary,verify,KEYS
from margin import adverse
import torch,radiance

class FactorTests(unittest.TestCase):
    def test_bounds_and_direction(self):
        x=torch.tensor([[7.,3.,-4.,5.,1.,-2.],[.5,.5,.5,.5,.5,.5]])
        x=torch.cat((x[:,:4].repeat(1,256),x[:,4:]),1)
        for sign in [-1,1]:
            s=torch.full((2,),float(sign))
            for n in [0,1,2,40]:
                got=adverse(x,s,n)
                self.assertEqual(got[1].item(),.5*sign)
                # The first four distinct values are repeated, more often than n.
                z=x[0,:4]*sign
                best=min(0.,float((x[0,1024:]*sign).min()-z.max()))
                self.assertAlmostEqual(float(got[0]),float(z.mean())+best*n/1024.)

    def test_twin_identity(self):
        data=read('factor/cause42.json.gz')
        ref=read('benefit/r42.json.gz')
        self.assertEqual(data['model'],sha(HERE/'models/r42.lnr'))
        self.assertEqual(data['base'],sha(HERE/'benefit/r42.json.gz'))
        self.assertEqual(data['source'],sha(HERE/'factor/cause42.py'))
        self.assertTrue(data['uses_counterfactual'] and data['regression_only'])
        self.assertEqual(set(data['sets']),set(ref['sets']))
        for key,table in data['sets'].items():
            self.assertEqual(len(table['rows']),8)
            self.assertEqual(summary(table['rows']),table['summary'])
            for name,scene in table['rows'].items():
                native=scene['results']['native']
                original=ref['sets'][key]['rows'][name]['Y']
                verify(native,original)
                bad=copy.deepcopy(native)
                bad['ghost2']['n']+=1
                with self.assertRaises(ValueError):verify(bad,original)
                for k in KEYS:
                    for case in ('both_X','both_X0'):
                        out=scene['results'][case][k]
                        self.assertEqual(native[k]['n'],out['n'])
                        if out['n']:self.assertLessEqual(out['value'],1e-7)

    def test_frozen_experts(self):
        parent=radiance.load(HERE/'models/r42.lnr')
        records=[]
        for name in ('r49','r50'):
            file=HERE/('models/'+name+'.lnr')
            row=read('evidence/'+name+'.json')
            self.assertEqual(row['sha256'],sha(file))
            cfg=row['config']
            self.assertEqual(cfg['parent'],sha(HERE/'models/r42.lnr'))
            self.assertEqual(cfg['source'],sha(HERE/'margin.py'))
            model=radiance.load(file)
            for (a,p),(b,q) in zip(parent.named_parameters(),model.named_parameters()):
                self.assertEqual(a,b)
                if not a.startswith('measure.'):self.assertTrue(torch.equal(p,q))
            self.assertFalse(torch.equal(parent.measure.proj.weight,model.measure.proj.weight))
            records.append(cfg)
        self.assertEqual([row.pop('replace') for row in records],[0,40])
        self.assertEqual(*records)

class Limits(unittest.TestCase):
    def test_envelope_vs_parameter_scan(self):
        import numpy as np
        from factor.limit import lower
        rng=np.random.default_rng(391)
        for i in range(12):
            a,b=rng.uniform(-.2,1.2,(2,7,3))
            t=rng.uniform(0,1,(7,3))
            a[0]=b[0]
            t[1]=0.
            t[2]=1.
            row=lower(a,b,t)
            u=np.linspace(0,1,2049)[:,None,None]
            err=np.abs((a+u*(b-a)).clip(0,1)-t).mean(-1)
            for k,approx in [('frame',err.mean(1).min()),('pixel',err.min(0).mean())]:
                self.assertGreaterEqual(approx+1e-12,row[k])
                self.assertLess(approx-row[k],1.4/2048)

    def test_actual_limit(self):
        import numpy as np
        x=read('factor/limit.json.gz')
        self.assertEqual(x['source'],sha(HERE/'factor/limit.py'))
        self.assertEqual(x['model'],sha(HERE/'models/r42.lnr'))
        self.assertTrue(x['uses_target'] and x['regression_only'])
        self.assertEqual(len(x['rows']),8)
        for group in ('mat4','mat5'):
            for scene in x['rows'].values():
                v=scene[group]
                self.assertLessEqual(v['pixel'],v['frame']+1e-8)
                self.assertLessEqual(v['frame'],v['r42']+1e-6)
                self.assertAlmostEqual(v['frame'],sum(f['frame']*f['n'] for f in v['frames'])/v['n'])
            for key,v in x['summary'][group].items():
                self.assertAlmostEqual(v,np.mean([z[group][key] for z in x['rows'].values()]))
        stone=x['summary']['mat5']
        self.assertGreater(stone['frame'],stone['s32']+.001)
        self.assertEqual(sum(z['mat5']['pixel']>z['mat5']['s32']+.001 for z in x['rows'].values()),4)

    def test_teacher_screen(self):
        from tutor import safe
        x=torch.full((6,3),.25)
        t=x+.30
        t[4]=.1
        t[5]=1.
        a=torch.tensor([.43,.2,.60,.25,.40,1.1])[:,None].expand(-1,3)
        self.assertEqual(safe(x,t,a).tolist(),[True,False,False,False,False,False])

    def test_direct_only_and_training_identity(self):
        parent=radiance.load(HERE/'models/r49.lnr')
        data=[]
        for name,columns in [('r51',6),('r52',12)]:
            p=HERE/('models/'+name+'.lnr')
            row=read('evidence/'+name+'.json')
            self.assertEqual(sha(p),row['sha256'])
            cfg=row['config']
            self.assertEqual(cfg['source'],sha(HERE/'tutor.py'))
            self.assertEqual(cfg['parent'],sha(HERE/'models/r49.lnr'))
            self.assertEqual(cfg['teacher'],sha(HERE.parents[1]/'models/s32.g2'))
            self.assertEqual(cfg.pop('columns'),columns)
            self.assertTrue(all(0<n<cfg['group_n'] for n in cfg['safe_n']))
            net=radiance.load(p)
            for key,v in parent.state_dict().items():
                if not key.startswith('direct.'):self.assertTrue(torch.equal(v,net.state_dict()[key]))
            self.assertEqual(int(net.direct.a.weight[:,columns:].count_nonzero()),0)
            self.assertGreater(int(net.direct.a.weight[:,columns-3:columns].count_nonzero()),0)
            data.append(cfg)
        self.assertEqual(*data)

class Resume(unittest.TestCase):
    def test_resume_signatures(self):
        from factor.resume import JOBS
        trace=read('factor/restart.json')
        self.assertEqual(trace['script'],sha(HERE/'factor/resume.py'))
        self.assertEqual([x['restored'] for x in trace['rows']],[['r50'],['r52'],[]])
        for key,entry in trace['entries'].items():
            self.assertIn(key,JOBS)
            self.assertEqual(entry['step'],400)
            self.assertEqual(entry['restored'],entry['reference'])
            self.assertEqual(entry['restored'],sha(HERE/'models'/(key+'.lnr')))

    def test_absent_jobs_and_corruption(self):
        import tempfile,json
        from pathlib import Path
        from factor.resume import advance
        with tempfile.TemporaryDirectory() as folder:
            work=Path(folder)
            self.assertEqual(advance(work)['restored'],[])
            job=work/'factor/r52'
            job.mkdir(parents=True)
            for digest in ['../invalid','0'*64]:
                (job/'resume.json').write_text(json.dumps(dict(step=400,digest=digest)))
                (job/('0'*64+'.pt')).write_bytes(b'bad')
                with self.assertRaises(ValueError):advance(work)
