"""On bir bankanın kaynaklarını, sırayı ve kayıpların toplama girdiğini doğrula."""
import hashlib
import json
import re
import unittest
import gladeparity as p
from gladeparity import crown,grove
import test_crownparity as prior
import test_spectrumparity as base
import numpy as np


def bank_hashes():
    result=prior.bank_hashes()
    rows=p.glade_samples()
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
    for key,bank in p.banks():
        entries=result[key]=[]
        for r in bank:
            b,n,usable=r[:,1,3],r[:,2,3],r[:,6,3]>=0.
            count=lambda cond:3*int(cond.sum())
            valid=((b==0.)&usable)
            early=(b==0.)&(n>0.)&~usable
            late=(b==0.)&(n>0.)&usable
            full=count((b==0.)&(n==0.))
            fixed=count(np.all(r[:,:3,:3]==r[:,:1,:3],axis=(1,2)))
            neutral=count((n==0.)|(b==1.))
            pairs=dict(gap0=count(b==0.),fresh=count(early|late),gap1=count(b==1.),
                       usable0=count(valid),early=count(early),late=count(late))
            assert pairs['gap0']==pairs['fresh']+full
            entries.append((fixed,full,neutral,pairs))
    return result


def verify(doc):
    assert doc["driver"]==p.DEVICE and doc["phase"]=="glade"
    assert doc["strength"]==3. and doc["grouped"] and doc["limit_rgb8"]==p.LIMIT==.0001
    previous=p.prior_record()
    for k,v in previous.items():
        if k not in ("phase","numpy","driver","compiler","sha256","results","summary"):assert doc[k]==v
    assert doc["glade_seed"]==p.GLADE_SEED and doc["glade_centres"]==p.COUNT
    assert doc["glade_gaps"]==p.GAPS.tolist() and doc["glade_ages"]==p.AGES.tolist()
    assert doc["glade_ratios"]==p.RATIOS.tolist() and doc["glade_changes"]==p.CHANGES.tolist()
    expected=masks()
    assert doc["sha256"]=={**p.inputs(),**bank_hashes()}
    assert tuple(doc["results"])==tuple(doc["summary"])==p.NAMES
    assert len({r["spirv"]for r in doc["results"].values()})==4
    for n,values in doc["results"].items():
        for label in ("clean","kernel","spirv"):
            assert re.fullmatch(r"[0-9a-f]{64}",values[label])
        for k in (*p.BANKS,p.EXTRA):
            pixels={"dark_motion":98304,p.spectrum.EXTRA:131072,p.support.EXTRA:131072,p.old.EXTRA:131072,grove.EXTRA:163840,crown.EXTRA:165888,p.EXTRA:165888}.get(k,222996)
            assert len(values[k])==2
            for slot,row in enumerate(values[k]):
                base.verify_slot(row,pixels)
                verify_witness(row)
                fixed,full,neutral,pair_counts=expected[k][slot]
                check=dict(identity_channels=fixed,identity_numpy=0,identity_vulkan=0)
                if k==grove.EXTRA:
                    check.update(no_trust_numpy=0,no_trust_vulkan=0)
                if k==p.EXTRA:
                    check.update(unused_channels=165888,unused_numpy=0,unused_vulkan=0)
                if k=="disabled":
                    prev=row["disabled"]
                    pin=neutral if n in p.NAMES[1::2]else row["channels"]
                    assert prev["fixed_channels"]==pin
                    assert prev["same_history"]["channels"]==row["channels"]
                    assert prev["same_history"]["different"]==0
                    other=prev["enabled_neutral"]
                    assert other["equal"]+other["different"]==other["channels"]==row["channels"]
                    assert other["equal"]>=pin
                if n in p.NAMES[1::2]:
                    check.update(full_channels=full,full_numpy=0,full_vulkan=0)
                    pairs=row["surface_pairs"]
                    assert set(pairs)==set(pair_counts)
                    check.update(gap1_numpy=0,gap1_vulkan=0,usable0_numpy=0,usable0_vulkan=0)
                    for label,count in pair_counts.items():
                        assert set(pairs[label])=={"numpy","vulkan"}
                        for path,rec in pairs[label].items():
                            assert rec["channels"]==count==rec["equal"]+rec["different"]
                            assert 0<=rec["rgb8"]<=rec["fp16"]<=rec["different"]<=count
                            assert 0.<=rec["raw_peak"]<=255. and 0<=rec["rgb8_peak"]<=255
                            if label in ("gap1","usable0","late"):assert rec["different"]==0
                            assert (rec["rgb8"]>0)==(rec["rgb8_peak"]>0)
                            assert (rec["different"]>0)==(rec["raw_peak"]>0)
                    for path in ("numpy","vulkan"):
                        for metric in ("different","raw_peak","fp16","rgb8","rgb8_peak"):
                            assert pairs["gap0"][path][metric]==pairs["fresh"][path][metric]==pairs["early"][path][metric]
                else:
                    assert "surface_pairs" not in row
                assert row["invariants"]==check
                if k=="dark_motion":
                    for tag,names in (("direction",p.band.DARK_GROUPS),("history",p.band.DARK_MODES)):
                        assert tuple(row[tag])==names
                        base.verify_totals(row[tag],row)
                if k in (p.spectrum.EXTRA,p.support.EXTRA,p.old.EXTRA,grove.EXTRA,crown.EXTRA,p.EXTRA):
                    parts={b.EXTRA:b for b in (p.spectrum,p.support,p.old,grove,crown,p)}[k].partitions()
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
        for k,num in (("all",5941728),("expanded",6728160),("micro_gap",786432),("combined",7514592),("lock_box",786432),("total",8301024),("grove",983040),("first_nine",9284064),("crown",995328),("first_ten",10279392),("glade",995328),("overall",11274720)):
            assert summary[k]["channels"]==num
        for field,total in summary["overall"].items():
            one,two=summary["first_ten"][field],summary[p.EXTRA][field]
            assert total==(max(one,two)if field in ("rgb8_max","max_rgb8")else one+two)
    return True


class TestBanks(unittest.TestCase):
    def test_fixed(self):
        self.assertEqual(len(bank_hashes()),11)

    def test_glade(self):
        rows=p.glade_samples().reshape(2,*p.SHAPE,8,4)
        assert np.isnan(rows[...,3,:]).all() and np.isfinite(rows[...,:3,:]).all()
        assert (rows[...,0,3]==np.arange(2)[:,None,None,None,None,None,None]).all()
        assert (rows[...,1,3]==p.GAPS[None,None,:,None,None,None,None]).all()
        assert (rows[...,2,3]==p.AGES[None,None,None,:,None,None,None]).all()
        assert (rows[...,6,3]==np.array([-1.,1.])[:,None]).all()
        assert (rows[...,7,0]==p.CHANGES[None,None,None,None,:,None,None]).all()
        assert tuple(p.AGES)==tuple(p.GAPS)==(0.,.5,1.)
        assert p.RATIOS.tolist()==[-1.,-.5,-.25,0.,.25,.5,.75,1.]
        rgb=rows[...,:3,:3]
        assert (rgb==rgb[:,:,:1,:1,:1,:1,:1]).all() and rgb.min()>=0. and rgb.max()<=1.
        assert (rows[...,:,0,4,:3]==rows[...,:,0,5,:3]).all()
        assert (rows[...,:,1,4,:3]!=rows[...,:,1,5,:3]).any(axis=-1).all()
        assert (rgb.sum(-1)==rgb.sum(-1)[...,:1]).all()
        for slot in range(2):
            point=rows[slot,:,0,0,0,0,0]
            x,y,z=point[:,:3,:3].transpose(1,0,2)
            f,r=(y-x,z-y)if slot==0 else(z-y,y-x)
            ratio=p.RATIOS[np.arange(len(x))%8]
            np.testing.assert_array_equal(f,point[:,4,:3])
            np.testing.assert_array_equal(r,f*ratio[:,None])
            assert ((f*r).sum(1)[ratio<0.]<0.).all()
        for sub in p.partitions().values():
            np.testing.assert_array_equal(np.sort(np.concatenate(list(sub.values()))),np.arange(165888))

    def test_known_error(self):
        r=p.glade_samples()[0]
        a=r[:,2,:3].copy()
        b=a.copy()
        b[0,0]=1.-a[0,0]
        score=crown.compare(r,a,b)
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
