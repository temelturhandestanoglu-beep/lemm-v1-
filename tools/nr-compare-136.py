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
def image_metrics(a,b,texture):
 """Raw decoded RGBA values; UNORM is normalized, float/HDR is never clipped."""
 formats={2:('<4f',16),10:('<4e',8),28:('<4B',4),87:('<4B',4),24:('<I',4)}
 fmt=texture.get('format');w=texture.get('width');h=texture.get('height')
 require(fmt in formats,'Sayısal karşılaştırma için desteklenmeyen çıktı biçimi.')
 require(type(w) is int and type(h) is int and 0<w<=16384 and 0<h<=16384,'Çıktı boyutları geçersiz.')
 layout,size=formats[fmt];expected=w*h*size
 require(expected<=LIMIT and len(a)==len(b)==expected==texture.get('bytes'),'Çıktı uzunluğu doku biçimiyle eşleşmiyor.')
 sums=[0.,0.];squares=[0.,0.];maximum=[0.,0.];counts=[0,0]
 def decode(v):
  if fmt==24:
   n=v[0];return ((n&1023)/1023,((n>>10)&1023)/1023,((n>>20)&1023)/1023,(n>>30)/3)
  if fmt==87:return (v[2]/255,v[1]/255,v[0]/255,v[3]/255)
  if fmt==28:return tuple(x/255 for x in v)
  return v
 for x,y in zip(struct.iter_unpack(layout,a),struct.iter_unpack(layout,b)):
  for c,(u,v) in enumerate(zip(decode(x),decode(y))):
   require(math.isfinite(u) and math.isfinite(v),'Çıktı sonlu olmayan kanal içeriyor; hata ölçümü reddedildi.')
   k=int(c==3);d=abs(u-v);sums[k]+=d;squares[k]+=d*d;maximum[k]=max(maximum[k],d);counts[k]+=1
 result={'birim':'UNORM için 0..1; float için kırpılmamış yerel kanal değeri. Renk uzayı dönüşümü uygulanmadı.'}
 for k,name in enumerate(('rgb','alpha')):
  result[name]=dict(samples=counts[k],mae=sums[k]/counts[k],rmse=math.sqrt(squares[k]/counts[k]),max_abs=maximum[k])
 return result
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
  metrics=image_metrics(pa.read_bytes(),pb.read_bytes(),x['texture'])
  rows.append(dict(kare=i,bayt_esligi=identical,kanal_hatasi=metrics,A_islem_ms=x['cpu_wall_ms'],B_islem_ms=y['cpu_wall_ms'], A_Fast_istegi=x.get('fast_requested_settings','bilinmiyor'), B_Fast_istegi=y.get('fast_requested_settings','bilinmiyor')))
 return dict(kapsam='Aynı NR girdileri ve model çıktıları; oyun FPS, HUD/son kompozisyon veya fiziksel sunum testi değildir. A_Fast_istegi ve B_Fast_istegi, her tekrarın istenen Fast ayar anahtarını kayıtla karşılaştırır. Eşleşme aynı işlemenin kanıtı değildir.',ayni_girdiler=True,kareler=rows,tum_ciktilar_birebir=all(x['bayt_esligi'] for x in rows))
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--kayit',type=Path);p.add_argument('--a',type=Path);p.add_argument('--b',type=Path);p.add_argument('--rapor',type=Path);a=p.parse_args()
 if a.kayit:validate(a.kayit);print('Sekiz kayıt dosyasının biçimi, boyutu ve SHA-256 özeti doğrulandı. GPU testi yapılmadı.')
 elif a.a and a.b:
  result=compare(a.a,a.b);text=json.dumps(result,ensure_ascii=False,indent=2);print(text)
  if a.rapor:a.rapor.write_text(text+'\n',encoding='utf-8')
 else:p.error('--kayit veya --a ile --b gereklidir.')
if __name__=='__main__':main()
