import importlib.util,json,struct,tempfile,hashlib,unittest
from pathlib import Path
p=Path(__file__).resolve().parents[1]/'tools/nr-compare-136.py'
s=importlib.util.spec_from_file_location('capture_files',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
class CaptureFiles(unittest.TestCase):
 def fixture(self,root,info_bytes=616,body_bytes=None):
  if body_bytes is None:body_bytes=info_bytes
  files=[]
  for i in range(8):
   base=struct.pack('<8s7IfQ4I',b'LMVNR136',1,160,152,524,info_bytes,i,1,1.,0,0x1002,0x7550,0,0)
   tex=struct.pack('<4IQ',1,1,28,4,4);empty=bytes(24)
   data=base+tex+empty+empty+tex+struct.pack('<I',152)+bytes(148)+struct.pack('<I',524)+bytes(520)+struct.pack('<I',body_bytes)+bytes(body_bytes-4)+b'abcdabcd'
   path=root/f'kare-{i}.lmr';path.write_bytes(data);files.append(dict(name=path.name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest()))
  manifest=dict(schema=1,product_version='1.3.6',complete=True,frames=8,history_reset_first=True,files=files,runtime_sha256='a'*64)
  (root/'manifest.json').write_text(json.dumps(manifest));return manifest
 def test_complete_and_hash(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);self.fixture(root);self.assertEqual(len(m.validate(root)['files']),8)
   with (root/'kare-0.lmr').open('ab') as f:f.write(b'x')
   with self.assertRaises(ValueError):m.validate(root)
 def test_known_telemetry_layouts(self):
  for size in (616,624,728,840,856):
   with self.subTest(size=size),tempfile.TemporaryDirectory() as t:
    root=Path(t);self.fixture(root,size);self.assertEqual(len(m.validate(root)['files']),8)
 def test_unknown_and_mismatched_layouts(self):
  for declared,body in ((352,352),(392,392),(608,608),(615,615),(617,617),(620,620),(625,625),(632,632),(616,624),(624,616),(736,736),(800,800),(839,839),(841,841),(728,840),(840,728)):
   with self.subTest(declared=declared,body=body),tempfile.TemporaryDirectory() as t:
    root=Path(t);self.fixture(root,declared,body)
    with self.assertRaises(ValueError):m.validate(root)
 def test_body_size_and_truncation_with_valid_hash(self):
  for size in (616,624,728,840,856):
   for change in ('body_size','truncated_info','truncated_payload','extra_byte'):
    with self.subTest(size=size,change=change),tempfile.TemporaryDirectory() as t:
     root=Path(t);v=self.fixture(root,size);p=root/'kare-0.lmr';b=bytearray(p.read_bytes())
     if change=='body_size':struct.pack_into('<I',b,160+152+524,624 if size==616 else 616)
     elif change=='truncated_info':b=b[:160+152+524+size-1]
     elif change=='truncated_payload':b=b[:-1]
     else:b+=b'x'
     p.write_bytes(b);v['files'][0].update(bytes=len(b),sha256=hashlib.sha256(b).hexdigest());(root/'manifest.json').write_text(json.dumps(v))
     with self.assertRaises(ValueError):m.validate(root)
 def test_hash_mismatch_without_size_change(self):
  for size in (616,624,728,840,856):
   with self.subTest(size=size),tempfile.TemporaryDirectory() as t:
    root=Path(t);self.fixture(root,size);p=root/'kare-0.lmr';b=bytearray(p.read_bytes());b[-1]^=1;p.write_bytes(b)
    with self.assertRaisesRegex(ValueError,'SHA-256'):m.validate(root)
 def test_partial_duplicate_and_traversal(self):
  for change in [lambda x:x.update(complete=False),lambda x:x['files'].pop(),lambda x:x['files'][0].update(name='../outside'),lambda x:x['files'].__setitem__(1,x['files'][0])]:
   with tempfile.TemporaryDirectory() as t:
    root=Path(t);v=self.fixture(root);change(v);(root/'manifest.json').write_text(json.dumps(v))
    with self.assertRaises(ValueError):m.validate(root)
 def test_invalid_format_and_dimensions(self):
  for offset,value in [(72,999),(64,0xffffffff),(12,159),(36,0x7fc00000)]:
   with tempfile.TemporaryDirectory() as t:
    root=Path(t);v=self.fixture(root);p=root/'kare-0.lmr';b=bytearray(p.read_bytes());struct.pack_into('<I',b,offset,value);p.write_bytes(b)
    v['files'][0]['sha256']=hashlib.sha256(b).hexdigest();(root/'manifest.json').write_text(json.dumps(v))
    with self.assertRaises(ValueError):m.validate(root)
 def test_comparison_rejects_different_inputs(self):
  a=dict(capture_sha256='a'*64,gpu_executed=True,frames=[dict(input_sha256='b'*64)]*8)
  b=dict(a);b['capture_sha256']='c'*64
  with self.assertRaises(ValueError):m.match(a,b)
if __name__=='__main__':unittest.main()
