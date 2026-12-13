"""Build draft notes from the scored XeFG intermediate frames, without shipping lab files."""
import json
from pathlib import Path
import sys

root=Path(sys.argv[1])
engines={'ffx':'FidelityFX','f5':'F5','ffx64':'FFX64 laboratuvar kontrolü'}
labels={'entering':'Ekran dışından giriş','revealed':'Yeni açılan yüzey','moving_edge':'Hareketli kenar',
        'HUD':'HUD','thin':'İnce şerit','trail':'İz bölgesi','all':'Tüm görüntü'}
notes=['','### XeFG 2× ve WARP sonuçları','',
       'Malzeme sahnesinde 2560×1440 çözünürlükte sekiz ara kare, aynı andaki referans görüntülerle karşılaştırıldı. '
       'Sayılar 0–255 ölçeğinde ortalama mutlak hatayı gösterir. Düşük değer daha iyidir. '
       'FFX64, WARP için ayrı bir uyumluluk kontrolüdür ve pakette yer almaz.','']
rows={}
for key,title in engines.items():
    data=json.loads((root/'scores'/('edge-scores-'+key)/'edge-scores.json').read_text())[key]
    counts=data['changed']
    assert len(counts)==9 and counts[0]==0
    assert (sum(counts)==0)==(data['source']==data['guide'])
    rows[key]=data['regions']
    assert rows[key]['all']['n']==8*2560*1440
    notes.append(f"- {title} ile {sum(counts):,} vektör örneği değişti.".replace(',','.'))
    print('Measured changes',key,counts)
notes.extend(['','| Bölge | FidelityFX ham → açık | F5 ham → açık | FFX64 ham → açık |','|---|---:|---:|---:|'])
for name,title in labels.items():
    scores=[rows[k][name] for k in engines]
    assert all(r['n']==scores[0]['n']>0 for r in scores)
    notes.append('| '+title+' | '+' | '.join(f"{r['raw']:.6f} → {r['corrected']:.6f}".replace('.',',') for r in scores)+' |')
notes.append('| İz eşiğini aşan piksel | '+' | '.join(f"{rows[k]['trail']['raw_hits']} → {rows[k]['trail']['corrected_hits']}" for k in engines)+' |')
notes.extend(['','İz göstergesi, düz yüzeylerdeki hatanın eski yüksek kontrastlı katmana doğru farkın en az yarısına ulaştığı örnekleri sayar. '
              'Sabit HUD vektörlerine dokunulmadı. Ara kareler çevredeki hareketlerden etkilenebilir. '
              'Deneyde GPU süre koruması devre dışıydı. Oyunda açıktır.',''])
(root/'results.md').write_text('\n'.join(notes),encoding='utf-8')
