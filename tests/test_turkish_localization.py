import copy,sys,unittest,importlib.util,json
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
 def test_daniel_dynamic_status_inventory(self):
  path=Path(__file__).resolve().parents[1]/'tools/check-turkish-coverage.py'
  spec=importlib.util.spec_from_file_location('turkish_coverage',path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
  inventory=module.inventory()
  expected={
   'Daniel: başlatılmadı; GPU/kare üretimi doğrulanmadı':'DanielRuntime.cpp',
   'HostStart başlangıcı reddetti; yeniden başlatma gerekli':'DanielRuntime.cpp',
   'NGX oturumu kapandı; yeniden başlatmak için oyunu yeniden açın.':'Nvngx_Daniel.cpp',
   'Daniel MFG Evaluate kabul edildi. Bu dönüş, ekranda sunulan kare sayısı değildir.':'Nvngx_Daniel.cpp'}
  for text,source in expected.items():
   self.assertTrue(text in inventory, 'Dinamik durum envanterinde eksik: '+text)
   self.assertTrue(any(item['path'].endswith('/'+source) and item['kind']=='runtime-message' for item in inventory[text]))
 def test_daniel_menu_catalogue(self):
  by={item['source']:item['translation'] for item in load_entries()}
  self.assertEqual(by.get('RuntimePath'),'Çalışma zamanı yolu')
  self.assertEqual(by.get('DataPath'),'Veri yolu')
  self.assertEqual(by.get('Daniel DLSS MFG: %s'),'Daniel DLSS MFG: %s')
  self.assertEqual(by.get('Unsupported API (D3D9: ANR / Daniel DLSS MFG only)'),'Desteklenmeyen API (D3D9: yalnız ANR / Daniel DLSS MFG)')
 def test_streamline_input_status_catalogue(self):
  by={item['source']:item['translation'] for item in load_entries()}
  for source,translation in {'Modern Streamline input state:':'Modern Streamline girdi durumu:','Input received':'Girdi alındı','Input prepared':'Girdi hazırlandı','Waiting for input':'Girdi bekleniyor','Input status does not prove displayed frame generation.':'Girdi durumu, üretilen karenin ekranda gösterildiğini kanıtlamaz.'}.items():
   self.assertEqual(by.get(source),translation)
if __name__=='__main__':unittest.main()
