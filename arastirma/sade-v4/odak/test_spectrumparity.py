"""Uç örneklerini ve parite kaydının kanal, yuvarlama ve özetlerini doğrula."""
import hashlib
import json
import re
import unittest
import spectrumparity as p
import numpy as np


def bank_hashes():
    expected=p.prior_record()["sha256"]
    result={}
    for key,data in p.banks():
        assert data.dtype==np.float32
        assert data.shape[0]==2 and data.shape[2:]==(8,4)
        assert np.isnan(data[:,:,3]).all()
        assert np.all(data[:,:,0,3]==np.array([0.,1.])[:,None])
        h=result[key]=hashlib.sha256(data.tobytes()).hexdigest()
        assert h==(p.PIN if key==p.EXTRA else expected[key])
    assert tuple(result)==(*p.BANKS,p.EXTRA)
    return result


def verify_totals(sub,score):
    rows=list(sub.values())
    for k,n in p.band.subtotals([score]).items():
        values=[r[k]for r in rows]
        total=max(values) if k in ("rgb8_max","max_rgb8") else sum(values)
        assert n==total,k


def verify_slot(row,pixels):
    assert row["pixels"]==pixels and row["channels"]==3*pixels
    worst=row["worst"]
    assert 0<=worst["index"]<pixels and worst["channel"] in ("R","G","B")
    assert row["max_rgb8"]==abs(worst["numpy"]-worst["vulkan"])*255.
    assert 0.<=row["max_rgb8"]<=255.
    assert (row["over_limit"]>0)==(row["max_rgb8"]>p.LIMIT)
    coords=[tuple(v)for v in row["failed_channels"]]
    assert len(coords)==row["over_limit"]==len(set(coords))
    assert all(0<=j<pixels and 0<=k<3 for j,k in coords)
    if coords:
        assert (worst["index"],"RGB".index(worst["channel"])) in coords
    q=row["fp16"]
    events=row["rounded_channels"]
    assert 0<=q["changed_at_tie"]<=q["changed"]<=row["channels"]
    assert len(events)==q["rounded_rgb8_changed"]<=q["changed"]
    assert len({(i,k)for i,k,a,b in events})==len(events)
    assert all(0<=i<pixels and 0<=k<3 and a!=b and 0<=a<=255 and 0<=b<=255 for i,k,a,b in events)
    assert max((abs(a-b)for i,k,a,b in events),default=0)==q["rounded_rgb8_max"]


def verify(doc):
    assert doc["phase"]=="spectrum" and doc["strength"]==3. and doc["grouped"] is True
    assert doc["limit_rgb8"]==p.LIMIT==.0001
    assert doc["seed"]==p.SEED and doc["extra_seed"]==17753 and doc["dark_seed"]==p.band.DARK_SEED
    assert doc["edge_seed"]==p.EDGE_SEED and doc["edge_centres"]==p.COUNT
    assert doc["edge_gaps"]==p.GAPS.tolist()
    assert doc["sha256"]=={**p.inputs(),**bank_hashes()}
    assert tuple(doc["results"])==tuple(doc["summary"])==p.NAMES
    assert len({row["spirv"]for row in doc["results"].values()})==4
    for name,values in doc["results"].items():
        for key in ("clean","kernel","spirv"):
            assert re.fullmatch(r"[0-9a-f]{64}",values[key])
        for key in (*p.BANKS,p.EXTRA):
            pixels={"dark_motion":98304,p.EXTRA:131072}.get(key,222996)
            assert len(values[key])==2
            for score in values[key]:
                verify_slot(score,pixels)
                if key=="dark_motion":
                    for tag,levels in (("direction",p.band.DARK_GROUPS),("history",p.band.DARK_MODES)):
                        assert tuple(score[tag])==levels
                        verify_totals(score[tag],score)
                if key==p.EXTRA:
                    for tag,sets in p.partitions().items():
                        assert set(score[tag])==set(sets)
                        assert all(score[tag][k]["channels"]==3*len(v)for k,v in sets.items())
                        verify_totals(score[tag],score)
        summary=doc["summary"][name]
        assert summary==p.summarize(values)
        assert summary["all"]["channels"]==5941728
        assert summary["edge_gap"]["channels"]==786432
        assert summary["expanded"]["channels"]==6728160
    return True


class TestBanks(unittest.TestCase):
    def test_fixed(self):
        self.assertEqual(len(bank_hashes()),6)

    def test_deliberate_error(self):
        # Tek kontrollü farkı kaybetmek veya sayacı silmek denetimi bozmalı.
        r=p.edge_samples()[0]
        a=r[:,2,:3].copy()
        b=a.copy()
        b[0,0]=.125
        score=p.compare(r,a,b)
        p.annotate(p.EXTRA,r,a,b,score)
        verify_slot(score,len(r))
        for k in p.partitions():
            verify_totals(score[k],score)
        self.assertEqual(score["failed_channels"],[[0,0]])
        self.assertEqual(score["rounded_channels"],[[0,0,0,32]])
        for field in ("failed_channels","rounded_channels"):
            with self.assertRaises(AssertionError):
                verify_slot({**score,field:[]},len(r))
        with self.assertRaises(AssertionError):
            verify_slot({**score,"over_limit":0},len(r))

    def test_edge(self):
        rows=p.edge_samples().reshape(2,p.COUNT,len(p.GAPS),2,8,4)
        self.assertTrue((rows[:,:,:,:,1,3]==p.GAPS[None,None,:,None]).all())
        self.assertTrue((rows[:,:,:,:,6,3]==[-1.,1.]).all())
        rgb=rows[:,:,:,:,:3,:3]
        self.assertTrue((rgb==rgb[:1,:,:1,:1]).all())
        self.assertTrue(np.all((rgb>=0.)&(rgb<=1.)))
        j=np.arange(p.COUNT)
        v=rgb[0,j,0,0,2,j%3]
        endpoint,margin,cap,near=np.split(v,4)
        self.assertEqual(set(endpoint),{0.,1.})
        for a,code in ((margin,.6),(cap,14.)):
            desired=set()
            for f in (np.float32(code)/np.float32(255.),np.float32(255.-code)/np.float32(255.)):
                desired.update((f,np.nextafter(f,np.float32(0.)),np.nextafter(f,np.float32(1.))))
            self.assertEqual(set(a),desired)
        self.assertLess(float(np.minimum(near,1.-near).max()*255.),.126)
        for columns in p.partitions().values():
            np.testing.assert_array_equal(np.sort(np.concatenate(list(columns.values()))),np.arange(131072))


class TestRecord(unittest.TestCase):
    def test_record(self):
        self.assertTrue(verify(json.loads(p.OUT.read_text())))


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    unittest.main()
