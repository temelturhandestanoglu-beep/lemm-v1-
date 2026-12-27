"""Küçük uydurma JSON parçaları. Üretici, yakalama, gerçek puanlar ve çalıştırılabilir dosya yok."""
from copy import deepcopy
from unittest import TestCase, main
from unittest.mock import patch

import prismread38 as p

NAMES = ["V3", "mast", "mock"]
TAG = "alt/30/mirror/bgr/spill"
HASH = "0"*64


def line_cell(n, m):
    if not n:
        return dict(pairs=0, sums=None)
    sums = {}
    for i, name in enumerate(m):
        f = {k: [0]*6 for k in p.DETAIL}
        # Kırmızı çizgi, yöntem başına genlik 2, 1, 0.
        for k, v in dict(input_sq=4, output_sq=(2-i)**2, dot=2*(2-i), error_sq=i*i,
                         weaker=int(i>0), erased=int(i==2), rg=2, rg_abs=2, rg_clean=2-i,
                         rg_clean_abs=2-i, rg_lower=int(i>0)).items():
            f[k] = [v*n]*6
        sums[name] = f
    return dict(pairs=n, sums=sums)


def fake_cpp(n=25):
    data = {}
    names = NAMES[:1]
    # V3 artıklarında bütün ilk yaşı 1 kod kırmızı, sonra sıfır al.
    series = {k: [0]*(6 if j < 3 else 5) for j, k in enumerate(p.FIELDS)}
    for k in ("absolute", "squared", "chroma", "movement", "tv", "common3", "toward"):
        series[k][0] = n
    means = dict(mae=1/18, rms=(1/18)**.5, chroma=(1/12)**.5, temporal=(1/15)**.5, away=0.)
    j = dict(stable=[n]*5, new=[0]*5, worst=None)
    masks = {kind: dict(step=j, colour=j) for kind in ("scene", "control", "paired")}
    halo = dict(added=[0]*6, stable=[9]*6, over1=[0]*6, worst_added=None)
    data.update(n=n, jumps={"V3": masks}, scores={"V3": {"all": series}}, means={"V3": means},
                peaks={"V3": {"worst_step": {"pixel": {"delta": 1}}}},
                halo=dict(patches=9, unit=10000, stats={"V3": halo}))
    fields = list(series.values()) + [j["stable"], j["new"], halo["stable"], halo["added"]]
    log = ["PC37", 0, n, 9, 1]
    for i, a in enumerate(fields):
        log.extend(([0] if 3 <= i <= 10 else [])+a)
    log.extend(means.values())
    return data, names, dict(n=n, max_abs=0., log=[" ".join(map(str, log))])


def fake_chain():
    rows = [dict(name=k, source_sha256=str(i)*64, spv_sha256={"a": HASH}) for i, k in enumerate(NAMES)]
    src = dict.fromkeys((*p.SCORER, *p.CPP, p.SELECT), HASH)
    src["PRISM37-PLAN.md"] = p.PLAN
    src[p.CONTROL] = "375d8e84cb87de3959007d392b816d0ff151ee853568d4ce2d12ac1cff9940fb"
    sel = dict(selected="mock", selected_row=rows[-1], selected_program=rows[-1], strength=3.,
               methods={r["name"]: r for r in rows}, order=["mock"], ranking={"mock": [1, 1, 1, 1]})
    lock = dict(methods=rows, candidate="mock", names=NAMES, sources=src, version=3, frames=3648, calls=3840,
                strength=3., rates=[30, 60], cases=p.CASES, size=[368, 208], selection_sha256=HASH)
    prep = dict(lock, manifest_sha256=HASH, input={})
    blk = dict(trace=HASH, log=HASH, cases={q: dict.fromkeys(NAMES, HASH) for q in p.CASES})
    run = dict(prep, prepared_sha256=HASH, files={k: dict.fromkeys(p.LENGTH, blk) for k in ("base", "alt")})
    doc = dict(run, scope="PRISM37", record_sha256=HASH, records=dict.fromkeys(p.TAGS),
               sources={k: src[k] for k in p.SCORER})
    audit = dict(names=NAMES, records=dict.fromkeys(p.TAGS), executable=HASH,
                 sources={k: src[k] for k in p.CPP}, record_sha256=HASH, prepared_sha256=HASH)
    return lock, prep, run, doc, audit, sel, rows[:2]


class Reader(TestCase):
    def test_json_identity(self):
        with patch.object(p.Path, "read_bytes", return_value=b'{"a":0,"a":1}') as raw:
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                p.load("unread", HASH)
            with self.assertRaisesRegex(ValueError, "yinelenen"):
                p.load("unread", p.sha256(raw.return_value).hexdigest())
        chain = fake_chain()
        self.assertEqual(p.identities(*chain), NAMES)
        for pos, k in [(1, "input"), (2, "prepared_sha256"), (3, "strength"), (4, "record_sha256"),
                       (5, "selected")]:
            bad = list(chain)
            bad[pos] = dict(bad[pos], **{k: -1})
            with self.assertRaises(ValueError):
                p.identities(*bad)

    def test_replay_cpp(self):
        row, names, log = fake_cpp()
        self.assertEqual(p.verify_cpp(row, names, log), 0.)
        q = deepcopy(log)
        q["log"][0] = q["log"][0].replace("PC37 0", "PC37 1")
        with self.assertRaises(ValueError):
            p.verify_cpp(row, names, q)
        q = deepcopy(log)
        q["log"][0] = q["log"][0].rsplit(" ", 1)[0]+" 1e-10"
        with self.assertRaises(ValueError):
            p.verify_cpp(row, names, q)
        row["scores"]["V3"]["all"]["away"][1] = 1
        with self.assertRaises(ValueError):
            p.verify_cpp(row, names, log)

    def test_weights_and_losses(self):
        def make(n, samples):
            return dict(n=n, values={name: dict(sums=dict(zip(p.METRICS, nums)), stable=dict(halo=6),
                                                 new=dict(halo=i))
                                     for i, (name, nums) in enumerate(zip(NAMES, samples))})
        out = p.aggregate(dict(a=make(1, [(9, 0, 0), (18, 0, 0), (18, 15, 0)]),
                               b=make(3, [(45, 30, 30), (18, 0, 0), (0, 0, 24)])), NAMES)
        self.assertEqual(out["methods"]["mock"]["means"]["mae"], .25)
        self.assertEqual(out["methods"]["mock"]["means"]["temporal"], .5)
        self.assertEqual(out["methods"]["mock"]["means"]["chroma"], .5**.5)
        self.assertEqual(out["methods"]["mock"]["new"]["halo"], 4)
        self.assertEqual(out["comparisons"]["V3/mock"]["loss_cases"], ["a"])
        self.assertEqual(out["comparisons"]["mast/mock"]["losses"], 2)
        self.assertIsNone(p.subgroup(dict(x=dict(n=0, sums=None, means=None, colour=None)), NAMES)["methods"])

    def test_locations(self):
        v = {"V3": [[1, 2, 1]]+[[0, 0, 0]]*5, "mock": [[-2, 0, 0]]+[[1, 0, 0]]*5}
        row = dict(starts=[25]+[0]*11, scores=dict.fromkeys(v), spots={"16/8": dict(start=1, signed=v)})
        hit = dict(x=16, y=8, age=2, frame=2, scores={"V3": 6, "mock": 9}, delta=3)
        self.assertEqual(p.local(hit, TAG, row, "temporal", "pixel", "mock", "V3")["screen_x"], 355)
        self.assertEqual(p.pixel(v["V3"], 1, "chroma"), 2)
        with self.assertRaisesRegex(ValueError, "piksel"):
            p.local(dict(hit, scores={"V3": 1, "mock": 4}), TAG, row, "temporal", "pixel", "mock", "V3")
        p.local(dict(hit, mean=3/25, count=25), TAG, row, "temporal", "frame", "mock", "V3")
        with self.assertRaisesRegex(ValueError, "payda"):
            p.local(dict(hit, mean=3/24, count=24), TAG, row, "temporal", "frame", "mock", "V3")

    def test_rank(self):
        def row(v, n):
            f = dict(delta=v, count=n)
            return dict(worst=dict(mock=dict(x=dict(frame=f, patch=f, pixel=f))))
        w = p.worst(dict(a=row(18, 8), b=row(12, 5), c=row(24, 10)))
        self.assertEqual(w["mock"]["x"]["frame"]["delta"], 12)

    def test_detail(self):
        z = line_cell(2, NAMES)
        r = p.line([z, line_cell(0, NAMES)], NAMES)
        self.assertEqual(r["observations"], 12)
        self.assertEqual(r["methods"]["mock"]["erased"], 12)
        self.assertEqual(r["methods"]["mast"]["norm_ratio"], .5)
        self.assertIsNone(p.line([line_cell(0, NAMES)], NAMES)["methods"])
        z["sums"]["mock"]["error_sq"][0] += 1
        with self.assertRaisesRegex(ValueError, "kontrast"):
            p.line([z], NAMES)

    def test_time(self):
        z = dict(n=3, transitions=0, absolute=9, squared=9, chroma=0, movement=0)
        z.update(p.time_means(z))
        self.assertIsNone(p.combine_time([z])["temporal"])
        t = dict(n=6, transitions=1, absolute=0, squared=0, chroma=0, movement=3)
        t.update(p.time_means(t))
        self.assertEqual(p.combine_time([z, t])["temporal"], 1.)
        self.assertEqual(p.combine_time([z, t])["mae"], 1/3)

    def test_small_row(self):
        row, names, cpp = fake_cpp()
        v = {"V3": [[1, 0, 0]] + [[0, 0, 0]]*5}
        row.update(starts=[25]+[0]*11, patches=1, spots={"16/8": dict(start=1, signed=v)},
                   address_sha256=HASH, game_sha256=HASH, screen_sha256=HASH, sha={"V3": HASH},
                   masks_sha256=dict.fromkeys(p.MASKS, HASH),
                   groups={k: dict(n=25 if k in ("even", "fixed", "phase1") else 0) for k in p.MASKS},
                   detail={k: dict(line=line_cell(0, names)) for k in ("x", "y")})
        reg = {k+"_"+s: 0 for k in ("scene", "control", "paired") for s in ("step", "colour")}
        row["regressions"] = {"V3": dict(new=dict(reg, halo=0), higher=[])}
        for key, (_, _, marker, _) in p.METRICS.items():
            t = 2 if key == "temporal" else 1
            spot = dict(x=16, y=8, age=t, frame=t, delta=1, scores={"V3": 1})
            row["peaks"]["V3"][marker] = dict(pixel=spot, patch=dict(spot, delta=25, scores={"V3": 25}),
                frame=dict(frame=t, count=25, mean=1., delta=25, scores={"V3": 25}))
        out = p.row_summary(TAG, row, names, cpp)
        self.assertEqual(out["worst"]["V3"]["worst_step"]["patch"]["delta"], 25)
        self.assertEqual(out["values"]["V3"]["sums"]["mae"], 25)
        self.assertEqual(out["cpp_error"], 0.)

    def test_factor_coverage(self):
        def time(n, nt):
            z = dict(n=n, transitions=nt, absolute=0, squared=0, chroma=0, movement=0)
            return dict(**z, **p.time_means(z))
        cases = {k: dict(n=1) for k in p.TAGS}
        common = {k.split("/")[0]+"/"+k.split("/", 2)[2]: dict(n=1, transitions=0, ticks=[1]+[0]*24,
                  sha256=HASH, scores={"mock": dict.fromkeys(("30", "60", "60-30"), time(1, 0))}) for k in cases}
        axes = {k+"/"+a: dict(n=1, swap_rb=(a=="bgr"), methods={"mock": dict(residual_difference=time(6, 5))})
                for k in cases for a, before in (("mirror", "normal"), ("bgr", "rgb")) if before in k.split("/")}
        periods = dict(all=time(6, 5), moving=time(3, 2), entry=time(1, 1), still=time(2, 2))
        twins = {k.rsplit("/", 1)[0]: {"mock": dict.fromkeys(("event", "bare", "residual"), periods)}
                 for k in cases}
        doc = dict(records=cases, twins=twins, axes=axes, matched=common)
        out = p.matched(doc, ["mock"])
        self.assertEqual(out["matched"]["mock"]["60-30"]["n"], 16)
        self.assertEqual(out["guide_difference"]["30"]["mock"]["residual"]["entry"]["transitions"], 8)
        periods["entry"] = time(1, 0)
        with self.assertRaisesRegex(ValueError, "ayrım"):
            p.matched(doc, ["mock"])

    def test_events(self):
        row, _, _ = fake_cpp()
        reg = {k+"_"+s: 0 for k in ("scene", "control", "paired") for s in ("step", "colour")}
        row["regressions"] = {"V3": dict(new=dict(reg, halo=0))}
        self.assertEqual(p.events(row, "V3")["stable"]["halo"], 54)
        row["halo"]["stats"]["V3"]["added"][1] = 1
        with self.assertRaises(ValueError):
            p.events(row, "V3")


if __name__ == "__main__":
    main()
