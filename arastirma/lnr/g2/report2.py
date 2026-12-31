"""Build the human-readable result only from the versioned numerical records."""
import gzip
import json
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent
EVIDENCE = ROOT / "evidence"

def read(name):
    p = EVIDENCE / name
    return json.loads(gzip.decompress(p.read_bytes()) if p.suffix == ".gz" else p.read_bytes())

def num(x, digits=6):
    if x is None:
        return "—"
    if isinstance(x, float):
        return f"{x:.{digits}f}".replace(".", ",")
    return str(x)

def verify_timings(perf, traces):
    """Rebuild gameplay statistics from the public, pixel-free trace."""
    import math
    import numpy as np
    from game.proof import stats

    keys = {f'{w}-{i}-{state}' for w in (1920, 2560) for i in (1, 2, 3) for state in ('off', 'on')}
    fields = 'frame tick w h play on applied end ms cpu copy features compose rssKiB'.split()
    if set(perf) != keys or set(traces['traces']) != keys or traces['fields'] != fields:
        raise ValueError('incomplete paired trial')

    for key, run in perf.items():
        records = np.array(traces['traces'][key], dtype=float)
        if records.ndim != 2 or records.shape[1] != len(fields) or not np.isfinite(records).all():
            raise ValueError('invalid trace '+key)
        data = dict(zip(fields,records.T,strict=True))
        play = data['play'] == 1
        w = int(key.split('-')[0])
        if (not np.array_equal(data['frame'],np.arange(1,len(records)+1))
                or np.any(np.diff(data['tick'])<0) or np.any(np.diff(data['end'])<0)
                or np.any(data['ms']<0) or np.any(data['w']!=w) or np.any(data['h']!=w*9//16)
                or np.any(data['on'][play]!=data['applied'][play])
                or np.any(data['applied'][play][120:]!=int(key.endswith('-on')))
                or run['errors'] or run['counts']['missed'] or run['run']['capture']):
            raise ValueError('inconsistent trial '+key)
        active = {k: v[play][120:] for k,v in data.items()}
        delta = active['ms']
        seconds = float(delta.sum()/1000)
        ticks = len(np.unique(active['tick'][active['tick']>0]))
        if seconds < 120 or ticks < 1000 or not run['sufficient']:
            raise ValueError('insufficient gameplay '+key)
        over = delta>16.667
        changes = np.flatnonzero(np.diff(np.r_[0,over,0]))
        lengths = changes[1::2]-changes[::2]
        stats_ms = stats(delta)
        durations = {k:stats(active[k][active[k]>=0]) for k in ('cpu','copy','features','compose')}
        actual = run['steady']
        if (not math.isclose(actual['seconds'],seconds,rel_tol=1e-12)
                or not math.isclose(actual['fps'],ticks/seconds,rel_tol=1e-12)
                or actual['unique']!=ticks or actual['frames']!=len(delta)
                or actual['frame_ms']!=stats_ms or actual['stage_ms']!=durations
                or actual['clusters']!=len(lengths) or actual['over']!=int(over.sum())
                or actual['longest']!=int(lengths.max(initial=0))
                or run['speed_ok']!=(ticks/seconds>=60 and stats_ms['p99']<=16.667)):
            raise ValueError('summary disagrees with trace '+key)


def render():
    lines = []
    def title(t):
        lines.extend(["## " + t, ""])
    def table(headers, rows, digits=6):
        def row(cells):
            return "| " + " | ".join(num(v, digits) for v in cells) + " |"
        lines.extend([row(headers), row(["---"] * len(headers))])
        for r in rows:
            if len(r) != len(headers):
                raise ValueError(headers)
            lines.append(row(r))
        lines.append("")
    def values(d, names):
        return [d.get(v) for v in names.split()]
    g = read("exam-game.json.gz")
    s = read("exam/summary.json.gz")
    scenes = read("exam/rows.json.gz")
    p = read("exam/paired.json.gz")
    if not g["valid"] or g["evaluated"] != "live" or len(g["per_level"]) != 8 or len(scenes) != 8:
        raise ValueError("Eksik veya yanlış seçim")
    lines.extend(["# G2 sonuç tabloları", "",
        "Ondalık ayırıcı virgüldür. Çizgi, ölçümün bulunmadığını gösterir. "
        "Fark sütunlarında pozitif işaret seçilen modelin hata azalmasını gösterir. "
        "Ön kayıt ve sınav kilidi geçerlidir. Oyun örneklemesi ve fiziksel aydınlatma iki ayrı hedeftir.", ""])
    title("Neverball, eşlenmiş 2×2 çizim")
    lines.extend(["Sekiz ayrı bölüm ve her birinde üç fizik anı. Aynı oyundan çıkan bölümler farklı oyun sayılamaz. "
        "Bölüm başına eşit ağırlık. X ham kare, live sunuma giden G2-F, game_ öneki oyun verisiyle eğitilen denetimler. "
        "Kırpma kanal oranıdır. Sayılar doğrusal SDR uzayındadır.", ""])
    table(["Yol","MAE","Kenar","Düz","Işık","Doku","Kroma","Kırpma"],
          ([k]+values(v,"mae edges flat luma texture chroma clip") for k,v in g["mean"].items()))
    table(["Bölüm","X","G2-F","X−F","Renk−F","A1 yeni−F","Piksel−F","Kenar n","En çok kod farkı"],
          ([k,r['X']['mae'],r['live']['mae']]+[r[m]['mae']-r['live']['mae'] for m in ('X','game_color','game_refit','game_pixel')]+
           [sum(f['edge_n'] for f in g['levels'][k]),max(f['expected_max'] for f in g['levels'][k])]
           for k,r in g['per_level'].items()),8)
    title("Oyun hatası için %95 eşli güven aralığı")
    table(["Denetim","n","Alt","Üst","En kötü bölüm","En düşük fark","Gerileyen ölçüler"],
          ([k,v['mae']['n'],*v['mae']['ci'],v['mae']['worst'],min(v['mae']['delta'].values()),
           ', '.join(m for m,q in v.items() if not q['no_regression']) or 'yok']
           for k,v in g['paired_vs_selected'].items() if k!='live'),8)
    for width in (1920,2560):
        path=f"resolution-{width}.json.gz"
        if not (EVIDENCE/path).exists():
            continue
        record=read(path)
        pairs=record['paired']
        count=len(record['valid_levels'])
        title(f"Aynı sekiz bölümde ölçek tanısı, {width}×{width*9//16}")
        lines.extend([f"{count}/8 geçerli bölüm. Önceden görülmüş oyun bölümlerinin farklı oturumlarıdır. "
                      "Yeni bir kör sınav sayılmaz. Eksik bölümler ortalamaya girmez.", ""])
        table(["Bölüm","Geçerli","Kenar n","Ham","Canlı","Fark","Kenar farkı","Azami kod"],
              ([m['level'],'evet',sum(f['edge_n'] for f in m['frames']),m['mean']['X']['mae'],
                m['mean']['live']['mae'],m['mean']['X']['mae']-m['mean']['live']['mae'],
                m['mean']['X']['edges']-m['mean']['live']['edges'],max(f['expected_max'] for f in m['frames'])]
               if m['valid'] else [m['level'],'hayır']+[None]*6 for m in record['levels']),8)
        table(["Yol","MAE","Alt %95","Üst %95","En kötü fark","Kenar","Düz","Doku","Kırpma"],
              ([k,v['mae']['mean'],*v['mae']['ci'],v['mae']['min']]+
               [v[m]['mean'] for m in ('edges','flat','texture','clip')] for k,v in pairs.items()),8)
    title("Fiziksel hedef, 8 aile × 24 kare")
    lines.extend(["G2-S32 fiziksel ana adaydır. F satırı, oyundaki G2-F ağırlıklarının bu hedefe aktarım tanısıdır. "
        "Kare ve piksel sayıları bağımsız aile sayısını artırmaz. Tam maske sayıları ve kapsam oranları exam/rows.json.gz içindedir. "
        "Aile başına 64 piksel ve 8 aile koşulu sağlanmayan satırlar tanı olarak kalır.", ""])
    table(["Yol","MAE","Doku","Parlaklık","Kroma","Gölge","Titreşim","Koyu titreşim","Kırpma artışı"],
          ([k]+values(v,"mae texture luma chroma shadow flicker dark_flicker extra_clip_x") for k,v in s.items()))
    table(["Aile","Ham","A1","Renk","A1 yeni","Piksel","S32","A1 yeni−S32","Piksel−S32","F"],
          ([k]+[r[m]['mae'] for m in ('raw','A1','color','refit','pixel','s32')]+
           [r[m]['mae']-r['s32']['mae'] for m in ('refit','pixel')]+[r['F']['mae']] for k,r in scenes.items()))
    table(["Denetim","Aile","Alt %95","Üst %95","En kötü aile","En düşük fark","Gerileme sınırı"],
          ([k,v['mae']['families'],*v['mae']['ci'],v['mae']['worst'],min(v['mae']['deltas'].values()),
            "GEÇTİ" if v['mae']['no_regression'] else "KALDI"] for k,v in p.items()))
    title("Malzeme ve hareket")
    labels = ["Ten benzeri","Saç","Kumaş","Metal","Taş","Bitki"]
    models = ("raw","A1","color","refit","pixel","s32","T-learned-true","F")
    for i, name in enumerate(labels,1):
        prefix = f"mat{i}_"
        counts = [v['s32'][prefix+'n'] for v in scenes.values()]
        lines.extend([f"### {name}", "", f"Toplam {sum(counts)} konum, en küçük aile {min(counts)} konum. "
                       f"64 piksele ulaşan aile sayısı {sum(n>=64 for n in counts)}/8.", ""])
        table(["Yol","MAE","Doku","Kroma","Gradyan","Titreşim","Kazanç","Enerji"],
              ([k]+[s[k][prefix+m] for m in ('mae','texture','chroma','gradient','flicker','gain','energy')] for k in models))
    for model in ("s32","F"):
        title(f"Hedefe göre etki, {model}")
        groups=['static','moving','slow','fast','new','dark','contrast','xpos','xneg','ypos','yneg']
        groups += [f"phase{x}{y}" for x in range(4) for y in range(4)]
        table(["Bölge","Etkin n","64+ aile","Kazanç","Enerji","Kosinüs","Dik hata","Zayıf bölge"],
              ([k,sum(v[model][k+'_effect_n'] for v in scenes.values()),
                sum(v[model][k+'_effect_n']>=64 for v in scenes.values())]+
               [s[model].get(k+'_'+m) for m in ('gain','energy','cos','orthogonal','protect')] for k in groups))
    title("Hizalama ve çift yönlü kenar artığı")
    diag=read("spatial.json.gz")
    diag["F"]=read("fast-diagnostics.json.gz")
    table(["Yol","Faz tepe","Tam dönem","Parlak","Koyu"],
          ([k]+values(v["shift"],"phase_max period_max bright_peak dark_peak") for k,v in diag.items()))
    title("Yüzey ve arayüz")
    table(["Yol","Dizi 2→3","Yüzey 2→3","RGB","Kroma","Geçerli n","64+ aile","Siyah sapma"],
          ([k]+values(v,"sequence_jump23 surface_jump23 surface_jump23_rgb surface_jump23_chroma")+
           [sum(r[k]['surface_jump23_n'] for r in scenes.values()),sum(r[k]['surface_jump23_n']>=64 for r in scenes.values()),
            v['black_shift']] for k,v in s.items()))
    table(["Yol","Maskesiz","Tam maske","Otomatik","Yanlış koruma","Kaçırma","Çevre","Dış bölge"],
          ([k]+values(s[k],"hud_mae hud_masked_mae hud_auto_mae hud_false_positive hud_miss hud_ring_mae hud_auto_outside_mae") for k in models))
    for age in ('1','2','3_6','7p'):
        title("Yeniden görünme yaşı "+{'3_6':'3–6','7p':'7+'}.get(age,age))
        table(["Yol","Geçerli n","64+ aile","İz","p95","Alan","Ters","Ters p95","Ters alan","Arka plan"],
              ([k,sum(r[k]['ghost'+age+'_n'] for r in scenes.values()),sum(r[k]['ghost'+age+'_n']>=64 for r in scenes.values())]+
               [v[m+age+t] for m in ('ghost','reverse') for t in ('','_p95','_area')]+[v['background'+age]] for k,v in s.items()))
    title("Eğitim ve geliştirme")
    for label,path in [('ray2','training.json'),('Oyun','game-training.json')]:
        table([label,"Etkin değer","Tohum","Adım","Piksel","Seçim","Dev MAE","Süre sn","RSS KiB"],
             ([k]+values(v,"params seed steps pixels chosen dev seconds rss_kib") for k,v in read(path).items()))
    if (EVIDENCE/'performance.json').exists():
        perf=read('performance.json')
        verify_timings(perf,read('performance.frames.gz'))
        title("Oyun, 120 ısınma sonrasında etkin oynanış")
        lines.extend(["Mesa llvmpipe, Xvfb, vSync kapalı. Her fizik adımı en fazla bir kez sayıldı. "
            "CPU paylaşımı ve farklı simülasyon adımları nedeniyle bu bir donanım kıyası değildir. "
            "Süreler ms, süre sınırı 16,667 ms. VRAM ve fiziksel gecikme ölçülmedi.", ""])
        table(["Koşu","İlk ms","Isınma sn","Oyun sn","Farklı","Gerçek FPS","Sunum/s","p50","p95","p99","En uzun","Aşım","Küme","En uzun küme"],
              ([k,r['init_ms'],r['warmup']['seconds']]+values(r['steady'],'seconds unique fps swaps_per_s')+
               values(r['steady']['frame_ms'],'p50 p95 p99 max')+values(r['steady'],'over clusters longest') for k,r in perf.items()),3)
        table(["Koşu","RSS ilk","Ortanca","Tepe","Son KiB","İşlenen","Kapalı","Atlama","Hata","Girdi","Geçiş kareleri"],
              ([k,*r['rss_KiB'],*values(r['counts'],'on off missed'),r['errors'],r['inputs'],r['counts']['transition']] for k,r in perf.items()))
        lines.extend(["G2-F açıkken CPU tarafındaki çağrı ve gecikmeli GL zaman damgaları, ms. "
                      "Tek geçişte özellikler, model ve bileşim birlikte. Geçmiş kullanılmıyor. "
                      "Kopyadan sonraki iki ardışık damga ayrı bir özellik katmanı ölçmez. "
                      "Yazılım sürücüsünün çizim aralığı çok küçük, tek başına model süresi sayılamaz. "
                      "Çağrı süresi ve damga aralıkları birbiriyle örtüşür, toplanmaz. "
                      "Ayrı bir bekleme süresi veya fiziksel ekranda giriş gecikmesi ölçülmedi.", ""])
        table(["Koşu","Ölçüm","n","p50","p95","p99","En uzun"],
              ([k,label]+values(r['steady']['stage_ms'][stage],'n p50 p95 p99 max')
               for k,r in perf.items() if k.endswith('-on')
               for stage,label in (('cpu','CPU çağrısı'),('copy','GL kopya'),('compose','GL çizim'))))
        table(["Genişlik","Durum","Tekrar","Ortanca gerçek FPS","Ortanca p99 ms"],
              ([w,label,len(runs),median(r['steady']['fps'] for r in runs),median(r['steady']['frame_ms']['p99'] for r in runs)]
                for w in (1920,2560) for label in ('off','on')
                for runs in [[r for k,r in perf.items() if k.startswith(str(w)+'-') and k.endswith('-'+label)]]),3)
    title("Uzun oyun oturumları")
    soaks={}
    for key in ('s8','fast'):
        path=f'soak-{key}.json'
        if (EVIDENCE/path).exists():soaks[key]=read(path)
    table(["Model","Etkin sn","Açık sn","Kapalı sn","Oyun sunumu","Açık","Geçiş","Yeniden giriş","Boyut değişimi","Atlama","Hata","Yeni oturum ekran farkı"],
          ([k,r['all_play']['seconds'],r['play_ranges']['on']['seconds'],r['play_ranges']['off']['seconds'],r['all_play']['frames'],
           *values(r['counts'],'on toggles reentries resizes missed'),r['errors'],r['reopen']['screen_max']] for k,r in soaks.items()),3)
    return '\n'.join(lines)

def make(out=None):
    content=render()
    if out is None:
        out=ROOT/'.work/tablolar.md'
    if out.exists() and out.read_text()!=content:
        raise FileExistsError("Yeni rapor için farklı bir --out kullanın")
    out.write_text(content)
    return {"rapor":str(out.relative_to(ROOT)),"bayt":len(content.encode())}
