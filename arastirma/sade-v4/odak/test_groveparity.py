"""Dokuz bankanın kaynaklarını, sırayı ve kayıpların toplama girdiğini doğrula."""
import hashlib
import json
import re
import unittest
import groveparity as p
import test_lockparity as prior
import test_spectrumparity as base
import numpy as np
from parity import half_round


def bank_hashes():
    result=prior.bank_hashes()
    rows=p.grove_samples()
    result[p.EXTRA]=hashlib.sha256(rows.tobytes()).hexdigest()
    assert tuple(result)==(*p.BANKS,p.EXTRA)
    assert result[p.EXTRA]==p.PIN
    prev=p.prior_record()
    for k in p.BANKS:
        assert result[k]==prev["sha256"][k],k
    return result


def verify_witness(row):
    for key,records in (("first_error","failed_channels"),("first_rounded","rounded_channels")):
        w=row[key]
        if not row[records]:
            assert w is None
            continue
        index,channel=row[records][0][:2]
        assert w["index"]==index and w["channel"]=="RGB"[channel]
        assert abs(w["numpy"]-w["vulkan"])*255.==w["error"]<=row["max_rgb8"]
        if key=="first_error":
            assert w["error"]>p.LIMIT
        else:
            for tag,k in (("numpy",2),("vulkan",3)):
                assert np.rint(255.*float(np.float16(w[tag])))==row[records][0][k]


def masks():
    result={}
    for key,rows in p.banks():
        result[key]=[(3*int(np.all(r[:,:3,:3]==r[:,:1,:3],axis=(1,2)).sum()),
                      3*int((r[:,1,3]==0.).sum())) for r in rows]
    return result


def verify(doc):
    assert doc["phase"]=="grove" and doc["grouped"] is True and doc["strength"]==3.
    assert doc["seed"]==p.SEED and doc["extra_seed"]==17753 and doc["limit_rgb8"]==p.LIMIT==.0001
    assert doc["dark_seed"]==p.band.DARK_SEED and tuple(doc["directions"])==p.band.DARK_GROUPS
    assert tuple(doc["histories"])==p.band.DARK_MODES
    assert doc["edge_seed"]==p.spectrum.EDGE_SEED and doc["edge_centres"]==p.spectrum.COUNT
    assert doc["edge_gaps"]==p.spectrum.GAPS.tolist()
    assert doc["micro_seed"]==p.support.MICRO_SEED and doc["micro_centres"]==p.support.COUNT
    assert doc["micro_gaps"]==p.support.GAPS.tolist()
    assert doc["lock_gaps"]==p.old.GAPS.tolist() and doc["lock_seed"]==p.old.LOCK_SEED and doc["lock_centres"]==p.old.COUNT
    assert doc["grove_gaps"]==p.GAPS.tolist() and doc["grove_seed"]==p.GROVE_SEED and doc["grove_centres"]==p.COUNT
    expected=masks()
    assert doc["sha256"]=={**p.inputs(),**bank_hashes()}
    assert tuple(doc["results"])==tuple(doc["summary"])==p.NAMES
    assert len({r["spirv"]for r in doc["results"].values()})==4
    for n,values in doc["results"].items():
        for label in ("clean","kernel","spirv"):
            assert re.fullmatch(r"[0-9a-f]{64}",values[label])
        for k in (*p.BANKS,p.EXTRA):
            pixels={"dark_motion":98304,p.spectrum.EXTRA:131072,p.support.EXTRA:131072,p.old.EXTRA:131072,p.EXTRA:163840}.get(k,222996)
            assert len(values[k])==2
            for slot,row in enumerate(values[k]):
                base.verify_slot(row,pixels)
                verify_witness(row)
                fixed,full=expected[k][slot]
                check=dict(identity_channels=fixed,identity_numpy=0,identity_vulkan=0)
                if k==p.EXTRA:
                    check.update(no_trust_numpy=0,no_trust_vulkan=0)
                if n in p.NAMES[1::2]:
                    check.update(full_channels=full,full_numpy=0,full_vulkan=0)
                assert row["invariants"]==check
                if k=="dark_motion":
                    for tag,names in (("direction",p.band.DARK_GROUPS),("history",p.band.DARK_MODES)):
                        assert tuple(row[tag])==names
                        base.verify_totals(row[tag],row)
                if k in (p.spectrum.EXTRA,p.support.EXTRA,p.old.EXTRA,p.EXTRA):
                    parts={b.EXTRA:b for b in (p.spectrum,p.support,p.old,p)}[k].partitions()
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
        for k,num in (("all",5941728),("expanded",6728160),("micro_gap",786432),("combined",7514592),("lock_box",786432),("total",8301024),("grove",983040),("overall",9284064)):
            assert summary[k]["channels"]==num
        for field,total in summary["overall"].items():
            one,two=summary["total"][field],summary[p.EXTRA][field]
            assert total==(max(one,two)if field in ("rgb8_max","max_rgb8")else one+two)
    return True


class TestBanks(unittest.TestCase):
    def test_fixed(self):
        self.assertEqual(len(bank_hashes()),9)

    def test_grove(self):
        rows=p.grove_samples().reshape(2,p.COUNT,len(p.GAPS),2,8,4)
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
        root,clip,median,transport,micro=np.split(rgb[0,:,0,0],5)
        for i in (0,1):
            z=root[:,2]-root[:,i]
            self.assertTrue({-1.,-.25,0.,.25,1.}<=set(z.ravel()))
        levels=p.support.neighbours(1./64.)
        self.assertEqual(set(abs(clip[:,2]-clip[:,0]).ravel()),set(levels))
        a,b,c=np.sort(median[:,2]-median[:,0],axis=1).T
        self.assertTrue(((a==b)|(b==c)).all())
        self.assertTrue((a==b).any() and (b==c).any())
        self.assertTrue((np.ptp(abs(median[:,2]-median[:,1]),axis=1)==0.).all())
        t,u,v=transport.transpose(1,0,2)
        self.assertTrue(np.all((u-t)*(v-u)<0.))
        self.assertTrue(np.all((u-t).min(1)<0.) and np.all((u-t).max(1)>0.))
        self.assertTrue((micro[::4,:2]==micro[::4,2:3]).all())
        _,ties=half_round(micro[:,2])
        self.assertTrue(ties.all())
        self.assertLessEqual(abs(micro[:,:2]-micro[:,2:3]).max(),2.**-10)
        np.testing.assert_array_equal(p.GAPS[:4],[0.,2.**-24,2.**-20,2.**-14])
        for sub in p.partitions().values():
            np.testing.assert_array_equal(np.sort(np.concatenate(list(sub.values()))),np.arange(163840))

    def test_known_error(self):
        r=p.grove_samples()[0]
        a=r[:,2,:3].copy()
        b=a.copy()
        b[0,0]=1.-a[0,0]
        score=p.compare(r,a,b)
        p.annotate(p.EXTRA,r,a,b,score)
        base.verify_slot(score,len(r))
        verify_witness(score)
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
