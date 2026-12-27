"""Sekiz bankanın kaynaklarını, sırayı ve kayıpların toplama girdiğini doğrula."""
import hashlib
import json
import re
import unittest
import lockparity as p
import test_supportparity as prior
import test_spectrumparity as base
import numpy as np
from parity import half_round


def bank_hashes():
    result=prior.bank_hashes()
    rows=p.lock_samples()
    result[p.EXTRA]=hashlib.sha256(rows.tobytes()).hexdigest()
    assert tuple(result)==(*p.BANKS,p.EXTRA)
    assert result[p.EXTRA]==p.PIN
    prev=p.prior_record()
    for k in p.BANKS:
        assert result[k]==prev["sha256"][k],k
    return result


def verify(doc):
    assert doc["phase"]=="lock" and doc["grouped"] is True and doc["strength"]==3.
    assert doc["seed"]==p.SEED and doc["extra_seed"]==17753 and doc["limit_rgb8"]==p.LIMIT==.0001
    assert doc["dark_seed"]==p.old.old.band.DARK_SEED and tuple(doc["directions"])==p.old.old.band.DARK_GROUPS
    assert tuple(doc["histories"])==p.old.old.band.DARK_MODES
    assert doc["edge_seed"]==p.old.old.EDGE_SEED and doc["edge_centres"]==p.old.old.COUNT
    assert doc["edge_gaps"]==p.old.old.GAPS.tolist()
    assert doc["micro_seed"]==p.old.MICRO_SEED and doc["micro_centres"]==p.old.COUNT
    assert doc["micro_gaps"]==p.old.GAPS.tolist()
    assert doc["lock_gaps"]==p.GAPS.tolist() and doc["lock_seed"]==p.LOCK_SEED and doc["lock_centres"]==p.COUNT
    assert doc["sha256"]=={**p.inputs(),**bank_hashes()}
    assert tuple(doc["results"])==tuple(doc["summary"])==p.NAMES
    assert len({r["spirv"]for r in doc["results"].values()})==4
    for n,values in doc["results"].items():
        for label in ("clean","kernel","spirv"):
            assert re.fullmatch(r"[0-9a-f]{64}",values[label])
        for k in (*p.BANKS,p.EXTRA):
            pixels={"dark_motion":98304,p.old.old.EXTRA:131072,p.old.EXTRA:131072,p.EXTRA:131072}.get(k,222996)
            assert len(values[k])==2
            for row in values[k]:
                base.verify_slot(row,pixels)
                if k=="dark_motion":
                    for tag,names in (("direction",p.old.old.band.DARK_GROUPS),("history",p.old.old.band.DARK_MODES)):
                        assert tuple(row[tag])==names
                        base.verify_totals(row[tag],row)
                if k in (p.old.old.EXTRA,p.old.EXTRA,p.EXTRA):
                    parts={b.EXTRA:b for b in (p.old.old,p.old,p)}[k].partitions()
                    for tag,sets in parts.items():
                        assert set(sets)==set(row[tag])
                        for label,indices in sets.items():
                            s=row[tag][label]
                            assert s["channels"]==3*len(indices)
                            assert 0<=s["over_limit"]<=s["channels"]
                            assert (s["max_rgb8"]>p.LIMIT)==(s["over_limit"]>0)
                            assert 0<=s["rgb8_changed"]<=s["fp16_changed"]<=s["channels"]
                        base.verify_totals(row[tag],row)
        summary=doc["summary"][n]
        assert summary==p.summarize(values)
        for k,num in (("all",5941728),("expanded",6728160),("micro_gap",786432),("combined",7514592),("lock_box",786432),("total",8301024)):
            assert summary[k]["channels"]==num
        for field,total in summary["total"].items():
            one,two=summary["combined"][field],summary[p.EXTRA][field]
            assert total==(max(one,two)if field in ("rgb8_max","max_rgb8")else one+two)
    return True


class TestBanks(unittest.TestCase):
    def test_fixed(self):
        self.assertEqual(len(bank_hashes()),8)

    def test_lock(self):
        rows=p.lock_samples().reshape(2,p.COUNT,len(p.GAPS),2,8,4)
        self.assertTrue(np.isnan(rows[:,:,:,:,3]).all())
        self.assertTrue((rows[:,:,:,:,0,3]==np.arange(2)[:,None,None,None]).all())
        self.assertTrue((rows[:,:,:,:,1,3]==p.GAPS[None,None,:,None]).all())
        self.assertTrue((rows[:,:,:,:,6,3]==[-1.,1.]).all())
        self.assertEqual(len(np.unique(p.GAPS)),16)
        self.assertTrue((np.diff(p.GAPS)>0.).all())
        self.assertEqual((p.GAPS[0],p.GAPS[-1]),(0.,1.))
        rgb=rows[:,:,:,:,:3,:3]
        self.assertTrue((rgb==rgb[:1,:,:1,:1]).all())
        self.assertTrue(((rgb>=0.)&(rgb<=1.)).all())
        code,half,opposite,near=np.split(rgb[0,:,0,0],4)
        for a,levels in zip((code,half),(((np.arange(255)+.5)/255.).astype(p.F32),p.old.halfway()),strict=True):
            self.assertTrue((a[::4]==a[::4,2:3]).all())
            for j,target in enumerate((levels,np.nextafter(levels,p.F32(0.)),np.nextafter(levels,p.F32(1.)))):
                np.testing.assert_array_equal(a[255*j:255*(j+1),2,0],target)
        _,ties=half_round(half[:255,2])
        self.assertTrue(ties.all())
        self.assertTrue((opposite[:,2].min(1)==0.).all() and (opposite[:,2].max(1)==1.).all())
        # İlk iki kanal uçlara yakın, üçüncü kanal serbest. RGB permütasyonunu geri al.
        order=np.array([[0,1,2],[1,2,0],[2,0,1],[2,1,0],[1,0,2],[0,2,1]])
        q=np.take_along_axis(near[:,2],np.argsort(order,axis=1)[np.arange(len(near))%6],axis=1)*255.
        self.assertTrue(((q[:,0]>0.)&(q[:,0]<=7.5)).all())
        self.assertTrue(((q[:,1]<255.)&(q[:,1]>=247.5)).all())
        for v in (opposite,near):
            x,q=v[:,0],v[:,2]
            lo,hi=p.bounds(q)
            self.assertTrue(np.all((lo-(q-x)).max(1)>(hi-(q-x)).min(1)))
        for sub in p.partitions().values():
            np.testing.assert_array_equal(np.sort(np.concatenate(list(sub.values()))),np.arange(131072))

    def test_known_error(self):
        r=p.lock_samples()[0]
        a=r[:,2,:3].copy()
        b=a.copy()
        b[0,0]=1.-a[0,0]
        score=p.compare(r,a,b)
        p.annotate(p.EXTRA,r,a,b,score)
        base.verify_slot(score,len(r))
        for k in p.partitions():
            base.verify_totals(score[k],score)
        self.assertEqual(score["failed_channels"],[[0,0]])
        self.assertEqual(len(score["rounded_channels"]),1)
        for field in ("failed_channels","rounded_channels"):
            with self.assertRaises(AssertionError):
                base.verify_slot({**score,field:[]},len(r))
        with self.assertRaises(AssertionError):
            base.verify_slot({**score,"over_limit":0},len(r))


class TestRecord(unittest.TestCase):
    def test_record(self):
        self.assertTrue(verify(json.loads(p.OUT.read_text())))


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    unittest.main()
