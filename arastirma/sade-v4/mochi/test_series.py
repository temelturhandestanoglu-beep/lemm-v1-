from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest
import series

class Pairs(unittest.TestCase):
    def fake(self,lab,model,method,scene,trial,frames,verify):
        wd=lab/'large'/('wave-'+series.g.load(series.g.EVIDENCE/'wave40b.json')['driver_sha256'][:16])
        out=wd/f'{model}-{method}-{trial}'
        if not verify:
            out.mkdir(parents=True)
            (out/'colour.rgba').write_text(scene)
        return {'scene':scene,'trial':trial}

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

if __name__=='__main__':unittest.main()
