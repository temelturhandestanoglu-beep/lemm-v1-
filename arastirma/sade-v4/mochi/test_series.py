from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest
import series

class Pairs(unittest.TestCase):
    def fake(self,lab,model,method,scene,trial,frames,verify,power='3'):
        wd=lab/'large'/('wave-'+series.g.load(series.g.EVIDENCE/'wave40b.json')['driver_sha256'][:16])
        out=wd/f'{model}-{method}-{trial}'
        if not verify:
            out.mkdir(parents=True)
            (out/'colour.rgba').write_text(scene)
        return {'scene':scene,'trial':trial,'measurements':[]}

    def test_match_and_mismatch(self):
        with TemporaryDirectory() as root, patch.object(series.g,'run',self.fake):
            lab=Path(root)
            spec=series.process(lab,'small','v3',False)
            self.assertEqual(series.process(lab,'small','v3',True),spec)
            file=Path(spec[1])
            file.write_text('str1pe')
            with self.assertRaisesRegex(ValueError,'different repeat'):
                series.process(lab,'small','v3',True)

    def test_no_event(self):
        with TemporaryDirectory() as root, patch.object(series.g,'run',self.fake):
            lab=Path(root)
            first=series.process(lab,'silver','spar',False)
            for file in Path(first[1]).parents[1].glob('silver-spar-*/colour.rgba'):
                file.write_text('bare')
            with self.assertRaisesRegex(ValueError,'indistinguishable'):
                series.process(lab,'silver','spar',True)


class Powers(Pairs):
    def powered(self,lab,model,method,scene,trial,frames,verify,strength):
        label, power = series.labels(model, method, strength)
        self.fake(lab, label, method, scene, trial, frames, verify)
        return {'scene':scene,'trial':trial,'measurements':[[0,2,154,0,1,30,227]]}

    def test_tags(self):
        self.assertEqual(series.labels('small','chime','1'),('p1-small','1'))
        self.assertEqual(series.labels('silver','aralik','2'),('p2-silver','2'))
        self.assertEqual(series.labels('silver','pergel','3'),('silver','3'))
        self.assertEqual(series.schedule('aralik','2')[:2],(('stripe','power'),('stripe','powerrep')))
        self.assertRaises(ValueError,series.labels,'small','chime','2')
        self.assertRaises(ValueError,series.labels,'small','v3','1.25')

    def test_powered_pair(self):
        with TemporaryDirectory() as root, patch.object(series.g,'run',self.powered):
            lab=Path(root)
            spec=series.process(lab,'small','aralik',False,'2')
            self.assertIn('p2-small-aralik-power/',spec[1])
            self.assertEqual(series.process(lab,'small','aralik',True,'2'),spec)

    def test_different_measurements(self):
        def wrong(*args):
            row=self.powered(*args)
            if row['trial']=='twin2': row['measurements'][0][4]=3
            return row
        with TemporaryDirectory() as root, patch.object(series.g,'run',wrong):
            with self.assertRaisesRegex(ValueError,'counters'):
                series.process(Path(root),'small','chime',False,'1')

if __name__=='__main__':unittest.main()
