from unittest import TestCase
import copy
import gate32 as g,bench32 as b,package32 as p
from identity import EV,read
class Protocol(TestCase):
    def test_bad_lock(self):
        v=dict(candidate={'sha256':'a'*64},split='exam',files={'measure':'1'})
        g.validate(v,v)
        for bad in (None,{},dict(v,split='dev'),dict(v,candidate=None),dict(v,files={'measure':'2'})):
            with self.assertRaises(ValueError):g.validate(bad,v)
    def test_active(self):
        with p.lock(False,'unit'):
            with self.assertRaises(BlockingIOError):
                with p.lock(True,'unit'):self.fail()
    def test_stability(self):
        v=dict(frame_ids_ok=True,errors=0,resolution=[2560,1440],minute_rss_KiB=[321000]*30,
               counts=dict(off=1,on=20000,resizes=0,toggles=1,reentries=2,missed=0),
               all_play=dict(seconds=1801),enabled=dict(seconds=1800),after_enable_off=0)
        self.assertTrue(b.durable(v,5))
        self.assertFalse(b.durable(v,4))
        self.assertFalse(b.durable(dict(v,enabled=dict(seconds=1799.99)),5))
        self.assertFalse(b.durable(dict(v,after_enable_off=1),5))
