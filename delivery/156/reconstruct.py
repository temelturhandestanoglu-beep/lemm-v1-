#!/usr/bin/env python3
"""Restore exact approved delivery bytes; never rebuild or alter the product."""
import argparse,gzip,hashlib,json,struct,zipfile,zlib
from pathlib import Path

def sha(data):return hashlib.sha256(data).hexdigest()
def need(condition,message):
 if not condition:raise RuntimeError(message)
def join_chunks(root):
 for row in json.loads((root/'chunks.json').read_text()):
  data=bytearray()
  for part in row['parts']:
   path=Path(part['path']);need(not path.is_absolute() and '..'not in path.parts,'unsafe chunk path')
   piece=(root/path).read_bytes();need(len(piece)==part['bytes'] and sha(piece)==part['sha256'],'chunk mismatch '+str(path));data.extend(piece)
  need(len(data)==row['bytes'] and sha(data)==row['sha256'],'joined stream mismatch')
  (root/row['name']).write_bytes(data)

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--main',type=Path);p.add_argument('--source',type=Path);p.add_argument('--streamline',type=Path);p.add_argument('--out',type=Path);p.add_argument('--join-only',action='store_true');a=p.parse_args();join_chunks(a.root)
 if a.join_only:return
 need(all([a.main,a.source,a.streamline,a.out]),'missing inputs');need(not a.out.exists(),'output already exists');a.out.mkdir(parents=True)
 recipe=json.loads(gzip.decompress((a.root/'recipe.json.gz').read_bytes()));need(recipe['product_revision']=='d534b7083ad0b2836b5a7cc6d2436064376d9678','wrong product revision')
 payload_compressed=(a.root/'payload.zlib').read_bytes();need(sha(payload_compressed)==recipe['payload_zlib_sha256'],'payload stream mismatch');payload=zlib.decompress(payload_compressed);need(sha(payload)==recipe['payload_sha256'],'payload mismatch')
 sdk=a.streamline.read_bytes();need(sha(sdk)=='32041e51db0cab709a271b72a352281b690c2abbd669a827809401a5dd23956b','SDK archive mismatch')
 with zipfile.ZipFile(a.streamline)as z:sr=z.read('bin/x64/nvngx_dlss.dll')
 need(sha(sr)==recipe['sr_source_sha256'],'SR file mismatch');c=zlib.compressobj(6,zlib.DEFLATED,-15);sr=c.compress(sr)+c.flush()
 sources={'payload':payload,'main':a.main.read_bytes(),'source':a.source.read_bytes(),'sr':sr}
 results=[]
 for row in recipe['files']:
  need(sha(sources[row['role']])==row['baseline_sha256'],'baseline mismatch');need(Path(row['name']).name==row['name'],'unsafe output name');target=a.out/row['name'];digest=hashlib.sha256();total=0
  with target.open('xb')as f:
   for kind,offset,size,expected in row['operations']:
    need(kind in sources and offset>=0 and size>=0 and offset+size<=len(sources[kind]),'invalid segment')
    data=sources[kind][offset:offset+size];need(sha(data)==expected,'segment mismatch '+kind+'; zlib='+zlib.ZLIB_RUNTIME_VERSION);f.write(data);digest.update(data);total+=len(data)
  need(total==row['bytes'] and digest.hexdigest()==row['sha256'],'final ZIP mismatch')
  with zipfile.ZipFile(target)as z:need(z.testzip()is None,'ZIP CRC mismatch')
  results.append(dict(name=row['name'],sha256=digest.hexdigest(),bytes=total))
 (a.out/'GitHub-Aktarim-Dogrulamasi.json').write_text(json.dumps(dict(passed=True,source_revision=recipe['product_revision'],product_tree=recipe['product_tree'],byte_identical_to_chatgpt_delivery=True,zlib=zlib.ZLIB_RUNTIME_VERSION,files=results),indent=2)+'\n')
 print(json.dumps(results,indent=2))
if __name__=='__main__':main()
