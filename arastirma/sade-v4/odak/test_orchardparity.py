"""On üç bankanın kaynaklarını, sırayı ve kayıpların toplama girdiğini doğrula."""
import hashlib
import json
import re
import unittest
import orchardparity as p
from orchardparity import bough,glade,crown,grove
import test_boughparity as prior
import test_spectrumparity as base
import numpy as np


def bank_hashes():
    result=prior.bank_hashes()
    rows=p.orchard_samples()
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
                       usable0=count(valid),early=count(early),late=count(late),age0=count(n==0.),usable=count(usable))
            assert pairs['gap0']==pairs['fresh']+full
            entries.append((fixed,full,neutral,pairs))
    return result


def verify(doc):
    assert doc["driver"]==p.DEVICE and doc["phase"]=="orchard"
    assert doc["strength"]==3. and doc["grouped"] and doc["limit_rgb8"]==p.LIMIT==.0001
    previous=p.prior_record()
    for k,v in previous.items():
        if k not in ("phase","numpy","driver","compiler","sha256","results","summary"):assert doc[k]==v
    assert doc["orchard_seed"]==p.ORCHARD_SEED and doc["orchard_centres"]==p.COUNT
    assert doc["orchard_states"]==p.STATES.tolist()
    assert doc["orchard_offsets"]==p.OFFSETS.tolist() and doc["orchard_knots"]==p.KNOTS.tolist()
    assert doc["orchard_directions"]==p.DIRECTIONS.tolist()
    expected=masks()
    assert doc["sha256"]=={**p.inputs(),**bank_hashes()}
    assert tuple(doc["results"])==tuple(doc["summary"])==p.NAMES
    assert len({r["spirv"]for r in doc["results"].values()})==4
    for n,values in doc["results"].items():
        for label in ("clean","kernel","spirv"):
            assert re.fullmatch(r"[0-9a-f]{64}",values[label])
        for k in (*p.BANKS,p.EXTRA):
            pixels={"dark_motion":98304,p.spectrum.EXTRA:131072,p.support.EXTRA:131072,p.old.EXTRA:131072,grove.EXTRA:163840,crown.EXTRA:165888,glade.EXTRA:165888,bough.EXTRA:158760,p.EXTRA:172800}.get(k,222996)
            assert len(values[k])==2
            for slot,row in enumerate(values[k]):
                base.verify_slot(row,pixels)
                verify_witness(row)
                fixed,full,neutral,pair_counts=expected[k][slot]
                check=dict(identity_channels=fixed,identity_numpy=0,identity_vulkan=0)
                if k==grove.EXTRA:
                    check.update(no_trust_numpy=0,no_trust_vulkan=0)
                if k in (glade.EXTRA,bough.EXTRA,p.EXTRA):
                    unused={glade.EXTRA:165888,bough.EXTRA:136080,p.EXTRA:194400}[k]
                    check.update(unused_channels=unused,unused_numpy=0,unused_vulkan=0)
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
                    check.update(gap1_numpy=0,gap1_vulkan=0,usable0_numpy=0,usable0_vulkan=0,
                                 age0_numpy=0,age0_vulkan=0,usable_numpy=0,usable_vulkan=0)
                    for label,count in pair_counts.items():
                        assert set(pairs[label])=={"numpy","vulkan"}
                        for path,rec in pairs[label].items():
                            assert rec["channels"]==count==rec["equal"]+rec["different"]
                            assert 0<=rec["rgb8"]<=rec["fp16"]<=rec["different"]<=count
                            assert 0.<=rec["raw_peak"]<=255. and 0<=rec["rgb8_peak"]<=255
                            if label in ("gap1","usable0","late","age0","usable"):assert rec["different"]==0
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
                if k in (p.spectrum.EXTRA,p.support.EXTRA,p.old.EXTRA,grove.EXTRA,crown.EXTRA,glade.EXTRA,bough.EXTRA,p.EXTRA):
                    parts={b.EXTRA:b for b in (p.spectrum,p.support,p.old,grove,crown,glade,bough,p)}[k].partitions()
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
        for k,num in (("all",5941728),("expanded",6728160),("micro_gap",786432),("combined",7514592),("lock_box",786432),("total",8301024),("grove",983040),("first_nine",9284064),("crown",995328),("first_ten",10279392),("glade",995328),("first_eleven",11274720),("bough",952560),("first_twelve",12227280),("orchard",1036800),("overall",13264080)):
            assert summary[k]["channels"]==num
        for field,total in summary["overall"].items():
            one,two=summary["first_twelve"][field],summary[p.EXTRA][field]
            assert total==(max(one,two)if field in ("rgb8_max","max_rgb8")else one+two)
    return True


class TestBanks(unittest.TestCase):
    def test_fixed(self):
        self.assertEqual(len(bank_hashes()),13)

    def test_orchard(self):
        rows=p.orchard_samples()
        assert rows.shape==(2,172800,8,4)
        assert np.isnan(rows[...,3,:]).all() and np.isfinite(rows[...,:3,:]).all()
        assert 0.<rows[:,:,:3,:3].min() and rows[:,:,:3,:3].max()<1.
        assert p.KNOTS.tolist()==[-24.,-6.,0.,6.,24.]
        assert tuple(p.OFFSETS)==(-2.,-1.,-2.**-13,-2.**-24,0.,2.**-24,2.**-13,.5)
        assert tuple(p.DIRECTIONS)==(-32.,32.)
        k,l,ch,adj,side,direction,off,state,past=np.indices(p.SHAPE).reshape(len(p.SHAPE),-1)
        gap,age,used=p.STATES[state].T
        for s,r in enumerate(rows):
            assert (r[:,0,3]==s).all()
            assert (r[:,1,3]==gap).all()
            assert (r[:,2,3]==age).all()
            assert (r[:,6,3]==2*used-1).all()
            x,y,z=r[:,:3,:3].transpose(1,0,2)
            a,b=y-x,z-y
            v=a+(z-x)
            f,h=(b,a)if s else(a,b)
            np.testing.assert_array_equal(f,r[:,4,:3])
            assert np.all(np.all(r[:,5,:3]==f,axis=-1)==(past==0))
            np.testing.assert_array_equal(r[::2,:5],r[1::2,:5])
            np.testing.assert_array_equal(r[::2,6:],r[1::2,6:])
            i=np.arange(len(k))
            j=(ch+1)%3
            assert np.all(b[i,ch]==0.) and np.all(a[i,j]==0.)
            assert np.all(np.sign(a[i,ch]-p.KNOTS[k]/255.)==adj-1)
            assert np.all(np.sign(v[i,j]-p.KNOTS[l]/255.)==side-1)
            for val,axis,kn in [(y,ch,k),(z,j,l)]:
                t=p.KNOTS[kn]/255.
                assert np.all(np.nextafter(val[i,axis],t+x[i,axis])-x[i,axis]==t)
            np.testing.assert_allclose(255.*f[i,(ch+2)%3],p.DIRECTIONS[direction],rtol=0.,atol=.00002)
            coeff=r[:,1,3:4]
            dot=(((h-.6*coeff*f)-(1.-coeff)*f)*f).sum(1)
            d=p.OFFSETS[off]
            easy=abs(d)>=2.**-13
            assert np.all(np.sign(dot[easy])==np.sign(d[easy]))
            np.testing.assert_allclose(dot,d*(32./255.)**2,rtol=0.,atol=3.e-8)
            for v in (-2.**-24,0.,2.**-24):
                assert set(np.sign(dot[d==v]))=={-1.,0.,1.}
        for sub in p.partitions().values():
            np.testing.assert_array_equal(np.sort(np.concatenate(list(sub.values()))),np.arange(p.COUNT))

    def test_known_error(self):
        r=p.orchard_samples()[0]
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
