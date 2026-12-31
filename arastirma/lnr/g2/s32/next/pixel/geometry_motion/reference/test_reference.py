"""Open schema tests. No authorized Silver frame is accessed."""
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from copy import deepcopy
import numpy as np
from reference import bridge,geometry,locks
from reference import rehearsal,record
from silver import r1pair as r,look


class Private(unittest.TestCase):
    def setUp(self):
        geometry.WORK.mkdir(parents=True,exist_ok=True)
        tmp=tempfile.TemporaryDirectory(dir=geometry.WORK)
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)

    def test_sequence_and_cuts(self):
        meta,data,header=rehearsal.sample(self.home)
        sequence=geometry.open_sequence(self.home,meta)
        def observer(m,x,d,v,prev=None,z=None):
            seen.append((np.ptp(d),np.isfinite(v).sum(),
                         prev is None,z is None))
            return x
        seen=[]
        y=bridge.player(None,sequence,meta,data['x'],'fp32',observer)
        for i in [2,3,5]:
            np.testing.assert_array_equal(y(data['x'][i:i+1]),data['x'][i:i+1])
        y.finish()
        self.assertEqual([x[2] for x in seen],[True,False,False,False,True,False])
        self.assertEqual([x[1]==0 for x in seen],[True,False,False,False,True,False])
        with self.assertRaises(ValueError):
            y(data['x'][0:1])
        with self.assertRaises(ValueError):
            bridge.player(None,sequence,meta,data['x'],'fp32',observer)(data['x'][2:3]+.001)

    def test_geometry_corrupt(self):
        meta,data,header=rehearsal.sample(self.home)
        for field,value in (('mv_direction','previous_to_current'),('units','uv'),('origin','lower-left'),
                            ('x_sha256','0'*64),('frames',header['frames'][:-1])):
            bad=dict(header,**{field:value})
            with self.subTest(field=field),self.assertRaises(ValueError):
                geometry.check(self.home,meta,bad)
        for field,value in (('time_us',1),('prev_id',100),('x','b'*64),('jitter_xy',[1.,1.]),
                            ('viewport',[0,0,8,8]),('camera',[0]*16)):
            bad=deepcopy(header)
            bad['frames'][1][field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):
                geometry.check(self.home,meta,bad)
        a=np.load(self.home/'v.npy')
        np.save(self.home/'v.npy',a[...,::-1].copy())
        header['sha256']['v.npy']=r.sha(self.home/'v.npy')
        with self.assertRaises(ValueError):
            geometry.check(self.home,meta,header)

    def test_bad_trade(self):
        meta,data,header=rehearsal.sample(self.home)
        x=data['x']
        data['mv'][...,0]=np.float32(.05)
        data['mv'][:,:,8:,0]=.5
        row=look.measure(data,meta,dict(S32=lambda x:x,G32=lambda x:x,Y=rehearsal.tint,P07m=lambda x:x),'fp32')
        self.assertEqual(row['groups']['Y']['static']['n'],384)
        info=bridge.summarize([row]*8,True)
        self.assertEqual((info['closer'],info['appearance']),(look.PASS,look.PASS))
        self.assertAlmostEqual(info['distance']['moving']['raw_error_closed_pct'],100.)
        self.assertEqual(bridge.summarize([row]*7,True)['closer'],look.UNKNOWN)
        self.assertEqual(bridge.summarize([row]*8,False)['appearance'],look.UNKNOWN)
        row['groups']['R2']['static']['mae']=.05
        self.assertEqual(bridge.summarize([row]*8,True)['closer'],look.UNKNOWN)

    def test_motion_landmarks(self):
        d=np.full((4,4),6.,'f')
        v=np.zeros((4,4,2),'f')
        v[...,0]=-.4
        z=np.full_like(d,8.)
        source=np.ones_like(d,dtype='u1')
        points=[[i,j,i-.4,j,6.,8.] for j in range(4) for i in range(4)]
        row=dict(prev_id=3,anchors=points)
        geometry.audit_motion(row,d,v,z,source)
        for bad in (v[...,::-1],-v,v*0):
            with self.assertRaises(ValueError):
                geometry.audit_motion(row,d,bad,z,source)
        with self.assertRaises(ValueError):
            geometry.audit_motion(row,d,v,d,source)

    def test_effective_telemetry(self):
        frame=dict(phase='steady',id=11)
        active=[376,1,7,0,1,1920,1080,75,1,1,0,0,1]
        self.assertTrue(record.telemetry(active,[1920,1080],frame)['history'])
        for i,n in enumerate([372,2,2,3,0,1280,720,0,0,0,1,1,0]):
            bad=active.copy()
            bad[i]=n
            with self.subTest(field=record.NAMES[i]),self.assertRaises(ValueError):
                record.telemetry(bad,[1920,1080],frame)
        with self.assertRaises(ValueError):
            record.telemetry(active,[1920,1080],dict(frame,phase='reset'))

    def test_controls(self):
        import struct
        data=bytearray(624)
        for k,val in {0:624,44:1,48:1,176:1,180:1,532:1,536:4,580:0,592:2,596:2,600:1,604:0,620:3}.items():
            struct.pack_into('<I',data,k,val)
        struct.pack_into('<f',data,616,2.)
        self.assertEqual(record.controls(data)['power'],2.)
        for off in [536,580,592,596,604,616,620]:
            bad=data.copy()
            struct.pack_into('<I',bad,off,1)
            with self.assertRaises(ValueError):
                record.controls(bad)

    def test_no_measurement(self):
        a=bridge.evaluate([],None)
        self.assertEqual((a['closer'],a['appearance']),(look.NONE,look.NONE))

    def test_double_playback(self):
        summary=rehearsal.run(self.home)
        self.assertTrue(summary['independent_processes'])
        self.assertTrue(summary['synthetic'])
        self.assertTrue(summary['rejected_as_silver'])
        self.assertEqual(summary['closer'],look.NONE)

    def test_two_locks_cannot_reconsume_one_family(self):
        self.enterContext(patch.object(locks,'LEDGER',self.home/'spent'))
        pins={k:r.digest(k) for k in locks.PINS}
        examples=[{k:r.digest(['synthetic',k,i]) for k in locks.FAMILY} for i in range(9)]
        def register(name):
            path=self.home/name
            code=locks.freeze(path,'silver',pins,examples[1:],examples[:1],['all'])
            return path,code
        path,seal=register('first')
        def measure(doc):
            self.assertTrue(path.with_name('first.spent').is_file())
            return dict(seal=seal,binding=pins,families=doc['families'],synthetic=True)
        self.assertTrue(locks.consume(path,seal,'silver',pins,True,measure)['synthetic'])
        second,code=register('second')
        with self.assertRaises(ValueError):
            locks.consume(second,code,'silver',pins,True,measure)

    def test_one_use(self):
        self.enterContext(patch.object(locks,"LEDGER",self.home/"spent"))
        for kind in locks.DOMAINS:
            p=self.home/(kind+'.lock')
            pin={k:r.digest(k) for k in locks.PINS}
            families=[{k:r.digest([k,i]) for k in locks.FAMILY} for i in range(8)]
            excluded=[{k:r.digest([k,-1]) for k in locks.FAMILY}]
            seal=locks.freeze(p,kind,pin,families,excluded,['all'])
            with self.assertRaises(ValueError):
                locks.consume(p,seal,kind,dict(pin,shader=r.digest('other')),True,lambda d:None)
            with self.assertRaises(ValueError):
                locks.consume(p,seal,kind,pin,False,lambda d:None)
            with self.assertRaises(InterruptedError):
                locks.consume(p,seal,kind,pin,True,lambda d:(_ for _ in ()).throw(InterruptedError()))
            with self.assertRaises(ValueError):
                locks.consume(p,seal,kind,pin,True,lambda d:{})
            with self.assertRaises(ValueError):
                locks.freeze(self.home/(kind+'-short'),kind,pin,families[:-1],excluded,['all'])
            with self.assertRaises(ValueError):
                locks.freeze(self.home/(kind+'-repeat'),kind,pin,families,excluded+families[:1],['all'])


if __name__=='__main__':
    unittest.main()
