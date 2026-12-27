"""Join short, repeated, trained-model measurements without substituting missing cells."""
from pathlib import Path
import argparse
import graph as g

ROOT=Path(__file__).resolve().parent
DATA=ROOT/'evidence/real'
PAIRS={1:['chime','lilt','swell'],2:['aralik','rota'],3:['spar','pergel','simetri']}
def read(stem):return g.load(DATA/(stem+'.json'))
def delta(base,value):return 100*(value/base-1) if base else None

def check_runs(records,model,power,method,scene):
    g.require(len(records)==2,'two runs required')
    name,weight=g.build.MODEL[model]
    if method in g.EXTRA:
        g.require(g.EXTRA[method]['strength']==str(power),'strength mismatch')
        shaders=g.EXTRA[method]['bindings']
    else:
        shaders=dict(zip(g.build.PAIR,g.build.PAIRS[method][1:]))
    files={name:weight,'trained':g.load(ROOT/'batch'/'build.json')['inputs']['trained'],**shaders}
    for r in records:
        g.require((r['model'],r['strength'],r['method'],r['scene'],r['frames'],r['size'])==
                  (model,power,method,scene,8,[320,320]),'mixed runs')
        g.require(r['driver']==g.load(g.EVIDENCE/'wave40b.json')['driver_sha256'] and
                  r['env']==g.w.MODEL_ENV and r['files']==files,'identity changed')
        n=g.MODELS[model][1]+1
        g.require([m[:4] for m in r['measurements']]==[[0,2,2*n,0]]+[[i,1,n,i] for i in range(1,8)],
                  'calls or counters')
        g.require(len(r['frame_sha256'])==8 and len(r['rgba_sha256'])==64,'hash missing')
    a,b=({k:v for k,v in x.items() if k!='log_sha256'} for x in records)
    g.require(a==b,'repeat failed')
    return a['rgba_sha256']

def validate(row,base,model,power,key):
    g.require((row['model'],row['strength'],row['input'],row['frames'])==(model,power,'stripe',8),'wrong cell')
    g.require(row['methods']['v3']==base['methods']['v3'],'different V3')
    for name in {'v3',key}:
        check_runs(row['methods'][name]['records'],model,power,name,'stripe')
    return row['methods'][key]['metrics']

def verify_pair(row,twin,model,power,key):
    g.require((twin['model'],twin.get('strength',3),twin['frames'])==(model,power,8),'wrong twin')
    for name in {'v3',key}:
        r=twin['methods'][name]
        record=read(f'{model}-{power}-{name}')
        trials=['c' if name=='v3' else 'event','repeat'] if power==3 else ['power','powerrep']
        g.require([record[t] for t in trials]==row['methods'][name]['records'],'unmatched trial')
        event=row['methods'][name]['records'][0]['rgba_sha256']
        bare=check_runs([record[t] for t in ('twin','twin2')],model,power,name,'bare')
        g.require(bare!=event and (event,bare)==tuple(r['files'][k]['sha256'] for k in ('event','bare')),'different pair')
        g.require((r['summary']['n'],r['summary']['steps'])==(58104,43040),'changed regions')

def num(v):return f'{v:.4f}'.replace('.',',')
def diff(base,v):
    d=delta(base,v)
    return '—' if d is None else f'{d:+.2f}%'.replace('.',',')
def write_report():
    text=['# Üç güç ve iki ağda kısa şerit deneyi','',
          'Aynı ağ, güç ve girişte iki sekiz karelik tekrar eşleşmeden satır oluşmaz. Her satır ayrı bir yöntemdir. Eksik eş için sonuç çıkarılmaz. Yüzdeler aynı satırdaki V3 değerine göredir.','',
          '## Hiç örtülmeyen yüzey','',
          '| Ağ | Güç | Aday | RGB adımı, V3 → aday | Değişim | Renk adımı | Kaynağa uzaklık | Yeni renk adımı / sabit V3 | En büyük yeni adım, kare ve (x, y) |',
          '|---|---:|---|---:|---:|---:|---:|---:|---|']
    extra=[];other=[];statuses=[]
    for power,methods in PAIRS.items():
        for model in ('small','silver'):
            label=model.title()
            prefix=f'{model}-{power}-v3'
            ref=read(prefix+'-event')
            v=validate(ref,ref,model,power,'v3')
            valid=[]
            for key in methods:
                stem=prefix+('-spar' if key=='pergel' else '')+'-'+key
                if not (DATA/(stem+'-event.json')).is_file():continue
                e=read(stem+'-event')
                a=validate(e,ref,model,power,key)
                name='Aralık' if key=='aralik' else key.title()
                def ratio(k):return diff(v[k]['wall_rms_step'],a[k]['wall_rms_step'])
                b=a['colour'];u=b['new_peak']
                loc=f"{u['code']} · {u['t']} ({u['x']}, {u['y']})" if u else '—'
                text.append(f"| {label} | {power},00 | [{name}](evidence/real/{stem}-event.json) | {num(v['rgb']['wall_rms_step'])} → {num(a['rgb']['wall_rms_step'])} | {ratio('rgb')} | {ratio('colour')} | {diff(v['wall_rgb_rms'],a['wall_rgb_rms'])} | {b['new']} / {b['stable']} | {loc} |")
                if key=='pergel':
                    prev=validate(e,ref,model,power,'spar')
                    other.append(f"{label} 3,00 için Pergel'in Spar'a göre sabit yüzey RGB adımı {diff(prev['rgb']['wall_rms_step'],a['rgb']['wall_rms_step'])}, kaynağa uzaklığı {diff(prev['wall_rgb_rms'],a['wall_rgb_rms'])}.")
                paired=(DATA/(stem+'-stripe.json')).is_file()
                valid.append(name+(' ve ikizi' if paired else ' yalnız şerit'))
                if paired:
                    s=read(stem+'-stripe')
                    verify_pair(e,s,model,power,key)
                    left=s['methods']['v3']['summary'];right=s['methods'][key]['summary']
                    z=s['methods'][key]['peaks']['absolute_loss']
                    metrics=' | '.join(diff(left[k],right[k]) for k in ('mae','trail','reverse','temporal_rms','halos'))
                    worst=f"{z['value']} · {z['frame']} ({z['x']}, {z['y']})" if z else '—'
                    extra.append(f"| {label} | {power},00 | [{name}](evidence/real/{stem}-stripe.json) | {metrics} | {right['new_colour']} / {right['stable_colour']} | {right['new_halo']} | {worst} |")
            statuses.append(f"* [{label} {power},00](evidence/real/{prefix}-event.json) için V3 doğrulandı. "+(', '.join(valid)+' ölçüldü.' if valid else 'Henüz tekrarı doğrulanmış V4 sonucu yok.'))
    text+=['','RGB ve renk adımı ardışık karelerin RMS farkıdır. Renk hesabı R−G ve B−G farklarını kullanır. Yeni adım, V3 sabitken bu farklardan birinin bir koddan fazla değişmesidir. Kaynağa uzaklık girişe göre RGB RMS farkının değişimidir. Azalması işlem etkisinin zayıfladığına işaret edebilir. Tek başına iyileşme sayılmaz.','',*other,'','## Şeridin arkasında yeni açılan yüzey','',
        '| Ağ | Güç | Aday | Ortalama mutlak hata | Yönlü iz | Ters iz | Dalgalanma | Hale göstergesi | Yeni renk / sabit V3 | Yeni hale | En büyük kayıp, kare ve (x, y) |',
        '|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|',*extra,'',
        'Her yöntem kendi şeritsiz ikiziyle eşlenir. 58.104 piksel-kare ve 43.040 ardışık adım kullanılır. En büyük kayıp V3’e göre ek mutlak RGB farkı toplamıdır. Hale göstergesi, ikizin 3 × 3 parlaklık aralığından bir kodu aşan taşmayı sayar. Kareler sıfırdan başlar. [Tanımlar](STRIPE.md) ve [ilk açılma analizi](three/COHORTS.md).','','## Doğrulanan kayıtlar','',*statuses,'',
        'Sahne 320 × 320 yapay hareketli şerittir. İki tekrarda değişmeyen örnekler iki kez sayılmaz. Bu sonuçlardan bağımsız oyun kalitesi, NVIDIA üstünlüğü, gerçek ekran kartı performansı veya üretilen karelerin kalitesi çıkarılamaz. [Kapsam ve eksik ölçümler](MATRIX.md).','']
    return '\n'.join(text)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--verify',action='store_true')
    path=ROOT/'TABLO-41.md'
    if parser.parse_args().verify:g.require(path.read_text()==write_report(),'regenerate table')
    else:path.write_text(write_report())
