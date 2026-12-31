import unittest
import numpy as np

import lifecycle32 as lc


class LifecycleTests(unittest.TestCase):
    def trace(self):
        columns = "frame play tick w h on applied".split()
        data = np.zeros(80,dtype=[(name,int) for name in columns])
        data["frame"]=1+np.arange(80)
        data["w"],data["h"]=320,180
        data["w"][12:48],data["h"][12:48]=384,216
        data["play"][5:19]=data["play"][30:51]=data["play"][66:]=1
        data["tick"]=data["play"].cumsum()
        data["on"][5:]=1
        data["on"][21:23]=data["on"][25:28]=0
        data["on"][54:56]=data["on"][60:63]=0
        data["applied"]=data["on"]*data["play"]
        return data,[(5,1),(21,0),(23,1),(25,0),(28,1),(54,0),(56,1),(60,0),(63,1)]

    def test_session(self):
        t,s=self.trace()
        result=lc.inspect(t,s,[19,51])
        self.assertEqual(result["pauses"],[7,9])
        self.assertGreater(result["final_play"],0)

    def test_reject_missing_evidence(self):
        for key,k,num in [("frame",3,8),("play",24,1),("applied",75,0),("w",49,384)]:
            t,s=self.trace()
            t[key][k]=num
            with self.subTest(key=key),self.assertRaises(ValueError):
                lc.inspect(t,s,[19,51])
        t,s=self.trace()
        for sig in (s[:7],s[::-1]):
            with self.assertRaises(ValueError):
                lc.inspect(t,sig,[19,51])
        with self.assertRaises(ValueError):
            lc.inspect(t,s,[19,50])


if __name__=="__main__":
    unittest.main()
