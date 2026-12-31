"""Render only from per-family and game measurements. Intermediate rounding is forbidden."""
import gzip,json
from pathlib import Path
from statistics import mean
from integrity import HERE,sha,read,must
from sealed import digest

def gz(p):
    return json.loads(gzip.decompress(p.read_bytes()))
def num(x):
    return '—' if x is None else ('%.8f'%x).replace('.',',')
def table(headers,rows):
    return ['| '+' | '.join(headers)+' |','|'+'|'.join(['---']+['---:']*(len(headers)-1))+'|',
            *['| '+' | '.join(str(x) if isinstance(x,(int,str)) else num(x) for x in r)+' |' for r in rows],'']

def game_table(k):
    z=gz(HERE/'screen'/(k+'.json.gz'))
    must(z['meta']['models']['Y']==sha(HERE/'models'/(k+'.lnr')),'paired game')
    a,b=z['summary']['single'],z['summary']['normal']
    labels=['X','s32','g32','r42','r50','r52','F','mean','Y']
    rows=[[k.upper() if j=='Y' else j.upper(),a[j+'_T'],a[j+'_L'],b[j+'_T'],a[j+'_T_inside'],a[j+'_T_neutral'],b[j+'_edges']] for j in labels]
    return table(['Yöntem','T','L','Taa','İç T','Nötr T','Normal kenar'],rows)
def report():
    root=HERE/'assess/results'
    labels=['X','S32','G32','R42','R50','R52']
    jobs=[k for k in ('p01','p02','p05c','p06','p07m','p09','p12','p13n','p14q','p17','p18','p18f')
          if (root/(k+'.json.gz')).exists()]
    data={k:gz(root/(k+'.json.gz')) for k in jobs}
    for k in jobs:must(data[k]['model']==sha(HERE/'models'/(k+'.lnr')),'test model')
    wide=gz(HERE/'wide/p20-open.json.gz')
    must(wide['gate']==sha(HERE/'wide/gate.json') and wide['trunk']==sha(HERE/'models/p17.lnr'),'P20 data')
    data['p20']=wide
    jobs.append('p20')
    lines=['# Aynı girdi üzerinde sonuçlar','',
      'Tüm hata ve iz tablolarında düşük değer daha iyi. Eşit aile ağırlığı. FP32 ve sRGB8 ayrı. X, S32, G32, R42, R50 ve R52 aynı aile satırlarından hesaplandı. Öğrenciler kendi Y sütunundan okunuyor. Eski alanlar açık gerileme testleri. Silver R ve R2 eksik, bu tablolarda Silver puanı yok.','']
    for sig in ('fp32','srgb8'):
        def get(j,domain,metric):
            ref='Y' if j in data else j
            block=domain+'_'+sig
            r=data.get(j,data['p07m'])['sets'][block]['summary'][ref]['values'][metric]['mean']
            if j not in data:
                must(all(v['sets'][block]['summary'][ref]['values'][metric]['mean']==r for v in data.values()),'control drift')
            return r
        lines+=['## '+sig,'','### Doğrusal RGB mutlak hata','']
        lines+=table(['Yöntem','ray2','Hareket','Sabit','Metal','Taş','Gölge','Kroma','Light32'],
            [[j.upper(),*(get(j,'ray2',g) for g in ('all','moving','static','mat4','mat5','shadow','chroma')),
              get(j,'light32','all')] for j in labels+jobs])
        for name,sign in [('Düz','ghost'),('Ters','reverse')]:
            lines+=['### Light32 '+name.lower()+' iz','']
            lines+=table(['Yöntem','1','2','3–6','7+','2 p95','2 alan'],
               [[j.upper(),*(get(j,'light32',sign+age) for age in ('1','2','3_6','7p','2_p95','2_area'))] for j in labels+jobs])
    lines+=['## Neverball','',
      'Her aday ayrı oturuma ait. Aynı satır grubunda dokuz tek ışık ve dokuz normal oyun anı karşılaştırıldı. T iki ışıklı hedef, L doğrusal ışık farkı, Taa normal oyunun yüksek örnekli hedefi. F klasik kontrol, MEAN piksel kararının aynı karede ortalaması. Ek rotalar ana ortalamaya katılmadı.','']
    for k in ['p01','p06','p07m','p12','p13n','p17']:
        if (HERE/'screen'/(k+'.json.gz')).exists():
            lines+=['### '+k.upper(),'']+game_table(k)
    v=gz(HERE/'wide/paired_game.json.gz')
    a,b=v['summary']['single'],v['summary']['normal']
    lines+=['### P20 yeniden oynatma','',
            'Bu 18 anda P17 canlı, P20 aynı kayıpsız X üzerinde CPU hesabı. P20 canlı oturumu ayrıdır. MEAN aynı kararı kare ortalamasına sabitler, FULL geniş aydınlatmayı daima açık tutar.','']
    lines+=table(['Yöntem','T','L','Taa'],[[k.upper(),a[k+'_T'],a[k+'_L'],b[k+'_T']]
                     for k in ('X','F','p17','p20','mean','full')])
    lines+=['## Gerçek oyun, yazılım çizicisi','',
       '320×180, Mesa llvmpipe, tanı açık. Her ilk koşunun en uzun kesintisiz etkin bölümünde FPS ve %1 düşük için yüksek, p99 için düşük daha iyi. İşlemci eşzamanlı araştırma yükü altında. Donanım kıyası veya performans kabulü için kullanılamaz.','']
    rows=[]
    for f in [*sorted((HERE/'engine').glob('p*-live.json')),HERE/'stride/p17d3-live.json',HERE/'wide/p20-live.json']:
        r=read(f);k=r['spec']['name']
        x=max(r['active'],key=lambda v:v['credited_s'])
        rows.append([k.upper(),x['credited_s'],x['fps'],x['p99_ms'],x['low1'],r['summary']['counts']['missed'],
                     min(y['visible_center'] for y in r['samples'] if y['active'])])
    lines+=table(['Yöntem','Kesintisiz s','FPS','p99 ms','%1 düşük','Atlama','Merkez en az'],rows)
    lines+=['## Geliştirme ikizleri','',
         'Düşük daha iyi. İlk iki sütun iki ışık durumu arasındaki tahmin edilen farkın fiziksel farktan sapması. Üçüncü, birebir aynı X altındaki iki farklı T için tek tahminin ortalama L1 alt sınırı. Bu örnekler eğitime girmedi.','']
    rows=[]
    for k in ['p07m','p16','p16d','p17','p18','p18f']:
        if k=='p07m':
            d=gz(HERE/'evidence/diag1.json.gz')['lights']
            vals=[mean(q[k]['signed_error'] for q in d[g]) for g in ('cue','decoy')]
            bound=mean(q['lower_bound'] for q in d['hidden'])
        else:
            d=read('evidence/'+k+'-decision.json')['development']
            vals=[mean(q['signed_error'] for q in d[g]) for g in ('cue','decoy')]
            bound=mean(q['bound'] for q in d['hidden'])
        rows.append([k.upper(),*vals,bound])
    lines+=table(['Yöntem','Görünür kaynak','Kapalı kaynak','Gizli alt sınır'],rows)
    return '\n'.join(lines)
if __name__=='__main__':(HERE/'OLCUMLER.md').write_text(report())
