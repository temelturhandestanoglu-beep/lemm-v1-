import unittest
import cutfix35 as F

class Log(unittest.TestCase):
    def setUp(self):
        self.device='llvmpipe'
        self.names=['V3','pinion','heddle','pawl']
        lines=[self.device,'maintenance4=1 storageExtendedFormats=1 storageReadWithoutFormat=1 storageWriteWithoutFormat=1']
        for name in self.names:
            for message in F.STAGE:
                message=message or 'fast first use 224x128: pipelines 234.777 ms, images+barriers 1.234 ms (CPU)'
                lines.append('[nr] RenoDX '+message)
            lines.append('CUTARM '+name+' cold 128 129')
            lines.extend(f'CUTARM {name} {a} 160 161' for a in ('a','b','join','repeat_a'))
        self.log='\n'.join(lines+['CUTDONE 3072 3092'])+'\n'

    def test_only_extended_form(self):
        with self.assertRaisesRegex(ValueError,'method, arm, frame'):
            F.ORIGINAL(self.log,self.device,self.names)
        F.full_log(self.log,self.device,self.names)

    def test_protocol(self):
        for src,dst in [('3092','3093'),('128 129','128 128'),('pawl','heddle'),
                        (' b 160',' a 160'),('WriteWithoutFormat=1','WriteWithoutFormat=0'),
                        ('llvmpipe','GPU'),('3072','0'),('repeat_a','a')]:
            with self.subTest(src=src),self.assertRaises(ValueError):
                F.full_log(self.log.replace(src,dst,1),self.device,self.names)

    def test_startup(self):
        for src,dst in [('234.777','inf'), ('224x128','224x126'), ('Sade','some'),
                        ('RenoDX','ERROR'), ('layout 1','layout 0'), ('1.234','1.234\nVUID-'),
                        ('[nr]',''),('motion','depth')]:
            with self.subTest(src=src),self.assertRaises(ValueError):
                F.full_log(self.log.replace(src,dst,1),self.device,self.names)
        lines=self.log.splitlines()
        lines[3],lines[4]=lines[4],lines[3]
        with self.assertRaises(ValueError):
            F.full_log('\n'.join(lines),self.device,self.names)
