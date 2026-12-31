"""Join only evidence from the same model. Keep unobserved results empty."""
from vault import HERE,read,sha,require
from pathlib import Path
import json,sys
from verdict import GROUPS
METRICS=(*GROUPS,'ghost1','reverse1','ghost2','reverse2','chroma','texture','flicker')
SERIES=[
 ('pilot',1,1,'S32','Ayrık parlaklık ve kroma','Nötr sapma ve iz','pilot'),
 ('c',2,4,'pilot','Geniş çevre ve kanal sayısı','Gri gölge ve ters hale','train'),
 ('c',5,8,'c3','Farklı ışık yönleri ve kanal sayısı','Koyu halka ve malzeme hatası','retrain'),
 ('d',9,11,'c7','Daha uzak renk dağılımı','Komşu renginin yüzeye taşınması','distribution'),
 ('a',13,13,'d9','İki uzman ve öğrenilmiş sahne ölçeri','Nesne çıkınca ölçer değişiyor','frame'),
 ('r',14,16,'a13','İkiz kaybı, ayrı yerel kol','Taş dokusu ile iz arasındaki kayıp','refine'),
 ('r',17,17,'r15','Nesneli ve nesnesiz ölçer eğitimi','Oyun tam karesinde yanlış uzman','calibrate'),
 ('r',18,21,'r17','Malzeme örneklemesi ve giriş sütunları','Doku geri gelirken iz artıyor','materials'),
 ('r',22,25,'r17','Örtücü renk ve boyutu, uzmanların yerel desteği','Karar kayması ve metal kaybı','robust'),
 ('r',26,27,'r17','Aynı parlaklıkta yedi renk','ray2 ikiz farkı arttı','chroma.fit'),
 ('r',28,30,'r17','Fiziksel çift farkı ve sahte ipucu','Oyun hâlâ birinci uzmanı seçiyor','intervention'),
 ('r',31,32,'r17/r25','Sentetik doygun yüzeyler','Metal, taş ve koyu iz','domain.fit'),
 ('r',33,34,'r17/r25','Ortak eşparlaklık müdahalesi','Oyun ikinci uzmanı kaybediyor','domain.joint'),
 ('r',35,36,'r32','Sabit öğretmenle örtücü eğitimi','Renkle karar değişimi sürdü','domain.retain'),
 ('r',37,39,'r32','Doğrudan kol değişimi ve düşük pozlama','Light32 hatası ve ikinci yaş','lowlight'),
 ('r',40,41,'r32','Işık yönü ve sıfır fark kaybı','Kenar hedefinden uzaklaşıyor','progress'),
 ('r',42,42,'r39','Doğrusal ve izdüşümsel renk uzayında ortak çevre desteği','Taş, Light32 ve tek ışıkta örnekleme hatası','chart'),
 ('r',43,43,'r42','Eşit malzeme gruplu doğrudan kol eğitimi','Genel ray2 kazanımı azaldı','balance'),
 ('r',44,44,'r42','En çok gerileyen malzeme grubunun kaybı','Taş ve metal kaybı','balance'),
 ('r',45,45,'r42','İki uzmanın kare başına T kaybıyla ölçer eğitimi','Ters iz alanı ve aynı oyun çıktısı','mixture'),
 ('r',46,46,'r42','Aynı radyometri kaybına örtücüsüz ikiz bağlama','Ters iz alanı ve aynı oyun çıktısı','mixture'),
 ('r',47,47,'r42','Film uzmanını gerçek dolgu ışığıyla güncelleme','Işıksız alanda gereksiz tepki','fill'),
 ('r',48,48,'r42','Aynı dolgu eğitimine değişmeyen yüzey kaybı ekleme','Tek lambada yüksek hata ve R47’ye gerileme','fill'),
 ('r',49,49,'r42','Tam karede 0,75 karar payı ve en yüksek altı kayıp','Taş, ikinci yaş ve oyunda değişmeyen çıktı','margin'),
 ('r',50,50,'r42','Aynı eğitimde en kötü 40 örneğe göre karar','Fence geçişi, taş ve Light32 ortalaması','margin'),
 ('r',51,51,'r49','Işın hedefi ve denetlenmiş S32 hata farkı','Hareket, taş ve prism-0 gerilemesi','tutor'),
 ('r',52,52,'r49','Aynı eğitimde yerel komşuluk ve gradyan','Hareket ve prism-0 geriledi, oyun kolu kapalı','tutor')]
COMMANDS={'frame':'python3 s32/next/experts.py && python3 s32/next/photometry.py && python3 s32/next/frame.py',
          'progress':'python3 s32/next/lnr.py continue','robust':'python3 s32/next/robust.py'}
def ledger():
    records=[]
    for prefix,low,high,parent,variable,reason,recipe in SERIES:
        for n in range(low,high+1):
            k='pilot' if n==1 else prefix+str(n)
            if k in ('r31','r33'):base='r17'
            elif k in ('r32','r34'):base='r25'
            elif k in ('r23','r24','r25'):base='r22' if k=='r23' else 'r23'
            else:base=parent
            path=HERE/'models'/(k+'.lnr')
            data=HERE/'evidence'/(k+'.json')
            command=COMMANDS.get(recipe,'python3 -m '+recipe+' .work/new-'+recipe if '.' in recipe else
                                  'python3 s32/next/'+recipe+'.py')
            parent_path=HERE.parents[1]/'models/s32.g2' if base=='S32' else HERE/'models'/(base+'.lnr')
            detail=read(data)
            cfg=detail.get('config',detail) if isinstance(detail,dict) else {}
            params={a:cfg[a] for a in ('v','version','steps','seed','trace','weights','columns','bound','penalty',
                   'tag','replace','columns','safe_n','data','inputs','train','parent','point','teacher') if a in cfg and not isinstance(cfg[a],dict)}
            records.append(dict(id=k,goal='Işık yönünü ve altı malzeme kazanımını koruyarak izi azalt',
                 comparison=base,comparison_sha=sha(parent_path),variable=variable,parameters=params,
                 target='A−B ≥ 0, en kötü kayıp ≤0,001, her iki iz G32 sınırında, çizgi ≤0,1 px',
                 requires='CPU, Python 3.12, NumPy, PyTorch, ilgili train ve dev',input_record=sha(data),
                 output=sha(path),command=command,state='tanı',failure=reason,record=str(data.relative_to(HERE))))
    for i,q in enumerate(records):
        q['next']=records[i+1]['id'] if i+1<len(records) else 'Bağımsız R/R2 ve fiziksel çalışma zamanı ölçümü'
    return records

def frontier():
    rows=[]
    for p in sorted((HERE/'benefit').glob('*.json.gz')):
        name=p.name.split('.')[0]
        model=HERE/'models'/(name+'.lnr')
        d=read(p)
        require(d['model']==sha(model),'benefit model')
        geo=HERE/'geometry/evidence'/(name+'-geometry.json.gz')
        if not geo.exists():geo=geo.with_name(name+'.json.gz')
        geometry=read(geo) if geo.exists() else None
        if geometry:require(geometry['sha256']==d['model'],'shape pin')
        q=HERE/'evidence'/(name+'-play.json')
        if name in ('r17','r32','r42'):q=HERE/'evidence'/(name+'-cycle.json')
        sessions=[]
        if q.exists():
            trace=read(q)
            sessions=trace.get('play',[trace])
            require(all(t['evaluated']==d['model'] for t in sessions),'live pin')
        time=[dict(level=t['run']['level'],resolution=t['resolution'],cpu=t['all_play']['stage_ms']['cpu'],
                    rss_KiB=t['rss_KiB'],gpu_ms=None,vram=None) for t in sessions]
        for k,b in d['sets'].items():
            mode=k.split('_')[1]
            g=geometry['summary'][mode] if geometry else None
            y=b['summary']['Y']
            rows.append(dict(model=name,sha256=d['model'],set=k,bytes=model.stat().st_size,
                        mae={u:y['values'][u]['mean'] for u in METRICS},g=y['direction']['all']['gain']['mean'],
                        K={u:b['paired']['Y'][u]['K'] for u in GROUPS},strength_matched=b['same_power'],
                        halo=g['legacy_peaks'] if g else None,lines=g['ordered'] if g else None,
                        linux_diagnostics=time))
    return rows

if __name__=='__main__':
    with Path(sys.argv[1]).open('x') as f:
        json.dump(dict(ledger=ledger(),frontier=frontier()),f,ensure_ascii=False,indent=2,allow_nan=False)
