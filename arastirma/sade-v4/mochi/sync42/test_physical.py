from unittest import TestCase
import physical as p

def logs(n=77):
    out=[]
    for mode in [0,0,1,1,2,2]*3:
        for j in range(9):
            t=max(0,j-1)
            slot=(0,1,1,0,1,0,1,0,1)[j]
            counter=(0,0,1,1,2,2,3,3,4)[j]
            before=counter if mode!=2 else t
            after=counter if mode==0 else t
            feature=1 if mode==2 else slot+1
            out.append(f'ROUTE mode={mode} frame={t} pass={slot} feature={feature} pushes={n} original={before} sent={after} noise={0 if t else 87}')
    return out

class Cases(TestCase):
    def test_models(self):
        for model,n in [('small',77),('silver',153)]:
            x=p.audit(logs(n),model)
            self.assertEqual(len(x),18)
            self.assertEqual(x['aralik_physical_stripe'][3][5:],[1,2,0])
            self.assertEqual(x['tekakis_shared_bare'][3][5:],[2,2,0])
            self.assertEqual(x['spar_stock_stripe'][3][5:],[1,1,0])
    def test_errors(self):
        for i,old,new in [(21,'sent=2','sent=1'),(21,'noise=0','noise=8'),(2,'feature=2','feature=1'),
                          (0,'noise=87','noise=0'),(36,'mode=2','mode=0'),(73,'noise=87','noise=92')]:
            lines=logs()
            self.assertIn(old,lines[i])
            lines[i]=lines[i].replace(old,new)
            with self.assertRaises(ValueError):p.audit(lines,'small')
        for l in (logs()[1:],logs()+logs()[0:1],logs(153)):
            with self.assertRaises(ValueError):p.audit(l,'small')
    def test_private_control(self):
        src=p.bs.source()
        self.assertEqual(src.count('rt.record_engine('),1)
        self.assertIn('if(nm.history.image) e.history=nm.history;',src)
        self.assertEqual(set(k[0] for k in p.JOBS),{'spar','aralik','tekakis'})
        p.s.configure()
        self.assertEqual(len(p.o.base.jobs_checked(p.JOBS)),18)
        for model in ('small','silver'):
            for method,power in p.METHODS[:2]:
                prior=p.overview.read(f'{model}-{power}-v3-{method}-event')
                records=prior['methods'][method]['records']
                digest=p.overview.check_runs(records,model,int(power),method,'stripe')
                p.check_control(model,power,method,{method+'_stock_stripe':{'rgba_sha256':digest}})
                with self.assertRaises(ValueError):
                    p.check_control(model,power,method,{method+'_stock_stripe':{'rgba_sha256':'0'*64}})

    def test_measurements(self):
        import compare_clock as cc
        a=cc.np.zeros((8,320,320,3),dtype='i4')
        z=a.copy()
        self.assertIsNone(cc.difference(a,z)['first'])
        z[3,100,42,[0,1]]=255
        v=cc.difference(a,z)
        self.assertEqual(v['worst_t_y_x_channel'],[3,100,42,0])
        self.assertEqual(v['changed'],[0,0,0,1,0,0,0,0])
        self.assertEqual(v['first'],3)
        self.assertEqual(v['peak'],255)
