import copy,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from localization_catalogue import load_entries,validate_entries,render_header,printf_signature,brace_signature
class CatalogueContracts(unittest.TestCase):
 def test_catalogue(self):
  entries=load_entries();self.assertGreater(len(entries),1500);validate_entries(entries)
 def test_printf_type(self):
  with self.assertRaises(ValueError):validate_entries([dict(source='Value %llu',translation='Değer %s',format_safe=True)])
 def test_printf_order(self):
  with self.assertRaises(ValueError):validate_entries([dict(source='%s %u',translation='%u %s',format_safe=True)])
 def test_no_writeback_format(self):
  with self.assertRaises(ValueError):printf_signature('%n')
 def test_braces(self):
  self.assertEqual(brace_signature('Kaynak {:X} {}'),['{:X}','{}'])
 def test_technical_names(self):
  by={x['source']:x['translation'] for x in load_entries()}
  for name in ('XeFG','Mochizuki','OptiScaler','DLSS','FSR'):
   if name in by:self.assertEqual(by[name],name)
if __name__=='__main__':unittest.main()
