"""On bankanın kaynaklarını, sırayı ve kayıpların toplama girdiğini doğrula."""
import hashlib
import json
import re
import unittest
import crownparity as p
from crownparity import grove
import test_groveparity as prior
import test_spectrumparity as base
import numpy as np


def bank_hashes():
    result=prior.bank_hashes()
    rows=p.crown_samples()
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
                      3*int(((r[:,1,3]==0.)&(r[:,2,3]==0.)).sum()),
                      3*int((r[:,1,3]==0.).sum()),3*int((r[:,1,3]==1.).sum())) for r in rows]
    return result


def verify(doc):
    assert doc["driver"]==p.DEVICE
    assert doc["phase"]=="crown" and doc["grouped"] is True and doc["strength"]==3.
    assert doc["seed"]==p.SEED and doc["extra_seed"]==17753 and doc["limit_rgb8"]==p.LIMIT==.0001
    assert doc["dark_seed"]==p.band.DARK_SEED and tuple(doc["directions"])==p.band.DARK_GROUPS
    assert tuple(doc["histories"])==p.band.DARK_MODES
    assert doc["edge_seed"]==p.spectrum.EDGE_SEED and doc["edge_centres"]==p.spectrum.COUNT
    assert doc["edge_gaps"]==p.spectrum.GAPS.tolist()
    assert doc["micro_seed"]==p.support.MICRO_SEED and doc["micro_centres"]==p.support.COUNT
    assert doc["micro_gaps"]==p.support.GAPS.tolist()
    assert doc["lock_gaps"]==p.old.GAPS.tolist() and doc["lock_seed"]==p.old.LOCK_SEED and doc["lock_centres"]==p.old.COUNT
    assert doc["grove_gaps"]==grove.GAPS.tolist() and doc["grove_seed"]==grove.GROVE_SEED and doc["grove_centres"]==grove.COUNT
    assert doc["crown_seed"]==p.CROWN_SEED and doc["crown_centres"]==p.COUNT
    assert doc["crown_levels"]==list(p.LEVELS) and doc["crown_ages"]==p.AGES.tolist()
    assert doc["crown_changes"]==p.CHANGES.tolist()
    expected=masks()
    assert doc["sha256"]=={**p.inputs(),**bank_hashes()}
    assert tuple(doc["results"])==tuple(doc["summary"])==p.NAMES
    assert len({r["spirv"]for r in doc["results"].values()})==4
    for n,values in doc["results"].items():
        for label in ("clean","kernel","spirv"):
            assert re.fullmatch(r"[0-9a-f]{64}",values[label])
        for k in (*p.BANKS,p.EXTRA):
            pixels={"dark_motion":98304,p.spectrum.EXTRA:131072,p.support.EXTRA:131072,p.old.EXTRA:131072,grove.EXTRA:163840,p.EXTRA:165888}.get(k,222996)
            assert len(values[k])==2
            for slot,row in enumerate(values[k]):
                base.verify_slot(row,pixels)
                verify_witness(row)
                fixed,full,gap0,gap1=expected[k][slot]
                check=dict(identity_channels=fixed,identity_numpy=0,identity_vulkan=0)
                if k==grove.EXTRA:
                    check.update(no_trust_numpy=0,no_trust_vulkan=0)
                if n in p.NAMES[1::2]:
                    check.update(full_channels=full,full_numpy=0,full_vulkan=0)
                    pairs=row["surface_pairs"]
                    assert set(pairs)=={"gap0","fresh","gap1"}
                    for label,count in (("gap0",gap0),("fresh",gap0-full),("gap1",gap1)):
                        assert set(pairs[label])=={"numpy","vulkan"}
                        for path,rec in pairs[label].items():
                            assert rec["channels"]==count==rec["equal"]+rec["different"]
                            assert 0<=rec["rgb8"]<=rec["fp16"]<=rec["different"]<=count
                            assert 0.<=rec["raw_peak"]<=255. and 0<=rec["rgb8_peak"]<=255
                            assert (rec["rgb8"]>0)==(rec["rgb8_peak"]>0)
                            assert (rec["different"]>0)==(rec["raw_peak"]>0)
                    for path in ("numpy","vulkan"):
                        for metric in ("different","raw_peak","fp16","rgb8","rgb8_peak"):
                            assert pairs["gap0"][path][metric]==pairs["fresh"][path][metric]
                else:
                    assert "surface_pairs" not in row
                assert row["invariants"]==check
                if k=="dark_motion":
                    for tag,names in (("direction",p.band.DARK_GROUPS),("history",p.band.DARK_MODES)):
                        assert tuple(row[tag])==names
                        base.verify_totals(row[tag],row)
                if k in (p.spectrum.EXTRA,p.support.EXTRA,p.old.EXTRA,grove.EXTRA,p.EXTRA):
                    parts={b.EXTRA:b for b in (p.spectrum,p.support,p.old,grove,p)}[k].partitions()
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
        for k,num in (("all",5941728),("expanded",6728160),("micro_gap",786432),("combined",7514592),("lock_box",786432),("total",8301024),("grove",983040),("first_nine",9284064),("crown",995328),("overall",10279392)):
            assert summary[k]["channels"]==num
        for field,total in summary["overall"].items():
            one,two=summary["first_nine"][field],summary[p.EXTRA][field]
            assert total==(max(one,two)if field in ("rgb8_max","max_rgb8")else one+two)
    return True


class TestBanks(unittest.TestCase):
    def test_fixed(self):
        self.assertEqual(len(bank_hashes()),10)

    def test_crown(self):
        rows=p.crown_samples().reshape(2,p.COUNT,len(p.AGES),len(p.CHANGES),2,8,4)
        assert np.isnan(rows[...,3,:]).all()
        assert (rows[...,0,3]==np.arange(2)[:,None,None,None,None]).all()
        assert (rows[...,1,3]==0.).all()
        assert (rows[...,2,3]==p.AGES[None,None,:,None,None]).all()
        assert (rows[...,6,3]==[-1.,1.]).all()
        assert (rows[...,7,0]==p.CHANGES[None,None,None,:,None]).all()
        assert (np.diff(p.CHANGES)>0.).all()
        assert tuple(p.AGES)==(0.,.5,1.) and p.CHANGES[0]==-1.
        rgb=rows[...,:3,:3]
        assert (rgb==rgb[:1,:,:1,:1,:1]).all() and rgb.min()>=0. and rgb.max()<=1.
        x,y,z=rgb[0,:,0,0,0].transpose(1,0,2)
        a,b=y-x,z-y
        assert ((a*b).sum(-1)<0.).all()
        target=np.array([3,9,24,56])[:,None]+np.array([-.0625,0.,.0625])
        peak=lambda u:(255.*np.max(abs(u),axis=-1)).reshape(4,3,256)
        assert np.max(abs(peak(a-b)-target[:,:,None]))<.0001
        for slot in (0,1):
            pair=rows[slot,:,0,0,0,4:6,:3]
            now,past=pair.transpose(1,0,2)
            np.testing.assert_array_equal(now,(a,b)[slot].astype(np.float16))
            np.testing.assert_array_equal(past,(b,a)[slot].astype(np.float16))
            assert np.max(abs(peak(now-past)-target[:,:,None]))<.04
        for sub in p.partitions().values():
            np.testing.assert_array_equal(np.sort(np.concatenate(list(sub.values()))),np.arange(165888))

    def test_known_error(self):
        r=p.crown_samples()[0]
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
