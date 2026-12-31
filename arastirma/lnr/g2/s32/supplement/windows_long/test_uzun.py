"""Synthetic telemetry only. No game, native process or hardware measurement."""
import csv
import io
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import uzun as u


def sample(mode='surekli', n=1885, error=None):
    on=False
    active=0
    first=None
    toggles=[]
    buf=io.StringIO()
    writer=csv.writer(buf)
    writer.writerow('frame,tick,w,h,play,on,applied,inputs,rssKiB,x,y,z,end,ms,cpu,copy,features,compose'.split(','))
    for i in range(1,n+1):
        switch=mode=='dongu'
        play=(i%50!=1) if switch else True
        actual_on=i>1 and (not switch or (i//20)%2==0)
        if error=='off' and i==65:actual_on=False
        if actual_on!=on:toggles.append(f'toggle {i-1} {int(actual_on)}')
        on=actual_on
        applied=play and on and not (error=='miss' and i==500)
        if applied and first is None:first=i
        if play:active+=1
        larger=switch and 48<=i<92 and error!='resize'
        row=[i,i*90,2560+64*larger,1440+36*larger,int(play),int(on),int(applied),2*i,
             10000+i//120,0,i%2,i%3,i,1000,0,-1,-1,-1]
        if error=='gap' and i==32:row[0]+=1
        if error=='resolution' and i==32:row[2]=1920
        if error=='frozen':row[1]=5
        if error=='nonfinite' and i==100:row[12]=float('nan')
        writer.writerow(row)
    buf.seek(0)
    sha=u.SHA if error!='model' else '0'*64
    lines=['GL synthetic / mock vsync 0',f'LNR loaded {sha} g32 32 10243',
           f'LNR evaluated {sha} {first}',*toggles,
           f'frames {n} play {active} seconds {active} tick {n*90} initMs 1 errors 0']
    if error=='gl':lines.append('G2 error: glTest')
    return buf,'\n'.join(lines)


class Sidecar(unittest.TestCase):
    def test_continuous(self):
        r=u.evaluate(*sample(), 'surekli')
        self.assertTrue(r['trace_checks'])
        self.assertGreaterEqual(r['credited'],1800)
        self.assertIsNone(r['native_acceptance'])
        self.assertIsNone(r['black_frames'])

    def test_switch(self):
        r=u.evaluate(*sample('dongu',1960),'dongu')
        self.assertTrue(r['trace_checks'])
        self.assertGreater(r['reentries'],1)
        self.assertEqual(r['resizes'],2)
        self.assertIsNone(r['menu_proof'])

    def test_short_restart_not_long(self):
        self.assertFalse(u.evaluate(*sample(n=12),'surekli')['trace_checks'])
        self.assertTrue(u.evaluate(*sample(n=12),'restart')['trace_checks'])
        self.assertFalse(u.evaluate(*sample('dongu',n=1850),'dongu')['trace_checks'])

    def test_idle_missed_unexpected_toggle(self):
        for error in ('off','frozen','miss','resolution','model','gl'):
            with self.subTest(error=error):
                self.assertFalse(u.evaluate(*sample(error=error),'surekli')['trace_checks'])
        self.assertFalse(u.evaluate(*sample('dongu',1950,'resize'),'dongu')['trace_checks'])

    def test_integrity(self):
        for error in ('gap','nonfinite'):
            with self.subTest(error=error):
                with self.assertRaises(ValueError):
                    u.evaluate(*sample(error=error),'surekli')

    def test_route(self):
        for mode,route in [('surekli','2'),('dongu','4'),('restart','2')]:
            config=u.environment(mode)
            self.assertEqual(config['G2_FULL'],'0')
            self.assertEqual(config['G2_CAPTURE'],'0')
            self.assertEqual(config['G2_TIMING'],'0')
            self.assertEqual(config['G2_ROUTE'],route)
            self.assertEqual(config['G2_MODEL'],'../active/weights.g2')
            if mode!='restart':
                self.assertGreater(int(config['G2_SECONDS']),1800)

    def test_binding(self):
        import hashlib
        root=Path(__file__).resolve().parent
        text=(root/'LNR-UZUN.ps1').read_text('ascii')
        self.assertIn(hashlib.sha256((root/'uzun.py').read_bytes()).hexdigest(),text)
        self.assertIn(u.PKG,text)
        self.assertIn('-Action Dogrula -Offline',text)

    def test_software_does_not_pass(self):
        stream,log=sample()
        result=u.evaluate(stream,log.replace('GL synthetic','GL llvmpipe'),'surekli')
        self.assertFalse(result['trace_checks'])

    def test_package_hash(self):
        self.assertEqual(len(u.PKG),64)
        self.assertEqual(len(u.SHA),64)
        with self.assertRaises(ValueError):
            u.verify_bytes(b'x', u.SHA)


if __name__=='__main__':
    unittest.main()
