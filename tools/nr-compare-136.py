#!/usr/bin/env python3
"""Lemmylevni 1.4.0: kayıt bütünlüğü ve aynı girdilerle iki gerçek NR tekrarını karşılaştırır."""
import argparse,hashlib,json,math,struct
from pathlib import Path
LIMIT=512*1024*1024
INFO_BYTES=(616,624,728) # Published identity, colour and completed timing layouts.
PIXEL={28:4,87:4,24:4,41:4,34:4,10:8,16:8,2:16,54:2}
def require(ok,message):
 if not ok:raise ValueError(message)
def sha(path):
 with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def validate(root):
 root=Path(root);p=root/'manifest.json';require(p.is_file() and not p.is_symlink() and p.stat().st_size<65536,'Tamamlanmış kayıt bildirimi yok.')
 v=json.loads(p.read_text(encoding='utf-8'));require(v.get('schema')==1 and v.get('complete') is True and v.get('frames')==8 and v.get('history_reset_first') is True,'Kayıt tamamlanmamış veya sürümü farklı.')
 require(isinstance(v.get('files'),list) and len(v['files'])==8,'Sekiz kare gereklidir.')
 total=0
 for i,row in enumerate(v['files']):
  name=f'kare-{i}.lmr';require(row.get('name')==name,'Kare adı veya sırası geçersiz.');p=root/name
  require(p.is_file() and not p.is_symlink(),'Kare dosyası eksik.');size=p.stat().st_size
  require(160+152+524+616<=size<=LIMIT and size==row.get('bytes') and sha(p)==row.get('sha256'),'Kare boyutu veya SHA-256 eşleşmiyor.')
  with p.open('rb') as f:b=f.read(160)
  h=struct.unpack_from('<8s7IfQ4I',b);require(h[:5]==(b'LMVNR136',1,160,152,524) and h[5] in INFO_BYTES and h[6]==i and not h[7]&~3 and math.isfinite(h[8]) and h[8]>0 and h[12:]==(0,0),'Kare başlığı geçersiz.')
  payload=0
  for j in range(4):
   w,ht,fmt,stride,n=struct.unpack_from('<4IQ',b,64+j*24)
   require((not n and (w,ht,fmt,stride)==(0,0,0,0)) or (0<w<=16384 and 0<ht<=16384 and fmt in PIXEL and stride==w*PIXEL[fmt] and n==stride*ht and n<=LIMIT),'Doku biçimi veya boyutu geçersiz.')
   require(j not in (0,3) or n>0,'Renk veya çıktı eksik.');payload+=n
  require(size==160+152+524+h[5]+payload,'Kare uzunluğu eşleşmiyor.');total+=payload
  with p.open('rb') as f:
   f.seek(160+152+524);info=f.read(h[5])
  require(len(info)==h[5] and struct.unpack_from('<I',info)[0]==h[5],'Kayıt bilgi bloğu başlıkla eşleşmiyor.')
  require(total<=LIMIT,'Kayıt 512 MiB sınırını aşıyor.')
 return v
def match(a,b):
 require(a.get('gpu_executed') is True and b.get('gpu_executed') is True,'İki sonuçta da gerçek GPU tekrarı gereklidir.')
 require(a.get('capture_sha256')==b.get('capture_sha256') and isinstance(a.get('capture_sha256'),str),'Kayıt kimlikleri farklı.')
 require(len(a.get('frames',[]))==len(b.get('frames',[]))==8,'Sekiz sonuç gereklidir.')
 for x,y in zip(a['frames'],b['frames']):require(x.get('input_sha256')==y.get('input_sha256') and x.get('input_sha256'),'Aynı girdi koşulu sağlanmadı.')
def compare(a_dir,b_dir):
 a_dir,b_dir=Path(a_dir),Path(b_dir);a=json.loads((a_dir/'sonuc.json').read_text(encoding='utf-8'));b=json.loads((b_dir/'sonuc.json').read_text(encoding='utf-8'));match(a,b)
 rows=[]
 for i,(x,y) in enumerate(zip(a['frames'],b['frames'])):
  pa,pb=a_dir/f'cikti-{i}.bin',b_dir/f'cikti-{i}.bin'
  require(pa.is_file() and pb.is_file() and not pa.is_symlink() and not pb.is_symlink(),'Çıktı eksik veya bağlantı içeriyor.')
  require(pa.stat().st_size==pb.stat().st_size and pa.stat().st_size<=LIMIT,'Çıktı boyutları farklı.')
  require(sha(pa)==x['output_sha256'] and sha(pb)==y['output_sha256'],'Çıktı SHA-256 eşleşmiyor.')
  require(x['texture']==y['texture'],'Çıktı biçimleri farklı.');identical=x['output_sha256']==y['output_sha256']
  rows.append(dict(kare=i,bayt_esligi=identical,A_islem_ms=x['cpu_wall_ms'],B_islem_ms=y['cpu_wall_ms'], A_Fast_istegi=x.get('fast_requested_settings','bilinmiyor'), B_Fast_istegi=y.get('fast_requested_settings','bilinmiyor')))
 return dict(kapsam='Aynı NR girdileri ve model çıktıları; oyun FPS, HUD/son kompozisyon veya fiziksel sunum testi değildir. A_Fast_istegi ve B_Fast_istegi, her tekrarın istenen Fast ayar anahtarını kayıtla karşılaştırır. Eşleşme aynı işlemenin kanıtı değildir.',ayni_girdiler=True,kareler=rows,tum_ciktilar_birebir=all(x['bayt_esligi'] for x in rows))
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--kayit',type=Path);p.add_argument('--a',type=Path);p.add_argument('--b',type=Path);p.add_argument('--rapor',type=Path);a=p.parse_args()
 if a.kayit:validate(a.kayit);print('Sekiz kayıt dosyasının biçimi, boyutu ve SHA-256 özeti doğrulandı. GPU testi yapılmadı.')
 elif a.a and a.b:
  result=compare(a.a,a.b);text=json.dumps(result,ensure_ascii=False,indent=2);print(text)
  if a.rapor:a.rapor.write_text(text+'\n',encoding='utf-8')
 else:p.error('--kayit veya --a ile --b gereklidir.')
if __name__=='__main__':main()
