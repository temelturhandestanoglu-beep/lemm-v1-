#!/usr/bin/env python3
"""Build a self-contained Turkish renderer report from restored and reverified 2.1 evidence."""
import argparse
import base64
from collections import Counter, defaultdict
from html import escape
import json
from pathlib import Path
import re
import statistics
import struct
import zlib

from verify import verify_trace

PRODUCTION = '8aea4106ee21eb35c82c2190b39242b0308ebc7a'
MODES = {'smoke': 'Kısa test (smoke)', 'soak': 'Süreklilik testi (soak)'}
CSS = """
:root{color-scheme:light;font-family:system-ui,sans-serif;background:#f5f7f8;color:#183042}
*{box-sizing:border-box}body{max-width:1080px;margin:0 auto;padding:2rem 1rem 5rem}
header,section{background:#fff;padding:clamp(1rem,4vw,2.4rem);border:1px solid #d9e2e6;margin:0 0 1.1rem}
h1,h2,h3{line-height:1.23;margin:0 0 .8rem}h1{font-size:clamp(1.8rem,5vw,3.2rem)}
h2{font-size:1.45rem}h3{font-size:1.06rem;margin-top:1.4rem}select{padding:.35rem .75rem;font:inherit;color:inherit;background:white;border:1px solid #75848a;border-radius:3px}p{line-height:1.6;max-width:84ch}
.scope{border-left:4px solid #00786c;padding-left:1rem}.scroll{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;font-size:.93rem}
th,td{text-align:left;padding:.56rem;border-bottom:1px solid #d8e1e6;vertical-align:top}
thead th{background:#eaf1f3}tbody th{font-weight:550}a{color:#005d68}
code{font-size:.86em;overflow-wrap:anywhere}.charts{max-width:900px}.chart{width:100%;height:auto}
figure{margin:0}figure img{display:block;width:100%;height:auto;image-rendering:pixelated}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:clamp(.25rem,2vw,1rem)}figcaption{font-size:.88rem;padding:.4rem 0}
.pairgroup{padding:.6rem 0 1rem;border-top:1px solid #d8e1e6}summary{cursor:pointer}
@media print{body{max-width:none;padding:0}header,section{border:none}#pair-switch{display:none}.pairgroup[hidden]{display:block}.pairgroup,.chart{break-inside:avoid}}
"""


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def e(value):
    return escape(str(value), quote=True)


def number(value, places=3):
    return f'{value:.{places}f}'.replace('.', ',')


def table(headers, rows):
    columns = ''.join(f'<th scope="col">{e(label)}</th>' for label in headers)
    body = []
    for first, *rest in rows:
        cells = ''.join(f'<td>{e(value)}</td>' for value in rest)
        body.append(f'<tr><th scope="row">{e(first)}</th>{cells}</tr>')
    return (f'<div class="scroll"><table><thead><tr>{columns}</tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table></div>')


def png_from_ppm(path, w, h):
    def chunk(kind, payload):
        return struct.pack('>I', len(payload)) + kind + payload + struct.pack('>I', zlib.crc32(kind + payload))
    scanlines = bytearray()
    with path.open('rb') as handle:
        require([handle.readline().strip() for _ in range(3)] == [b'P3', f'{w} {h}'.encode(), b'255'],
                'Unexpected capture header')
        for _ in range(h):
            row = bytes(map(int, handle.readline().split()))
            require(len(row) == w * 3, 'Incomplete capture row')
            scanlines.extend(b'\0' + row)
        require(not handle.read(), 'Unexpected trailing capture data')
    ihdr = struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)
    png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr) + chunk(b'IDAT', zlib.compress(scanlines, 9)) + chunk(b'IEND', b'')
    return base64.b64encode(png).decode('ascii')


def source_urls(build):
    require(build['serverUrl'] == 'https://github.com', 'Unexpected GitHub source')
    require(build['production'] == PRODUCTION and re.fullmatch(r'[a-f0-9]{40}', build['workflowCommit']),
            'Unexpected source identity')
    require(type(build['workflowRun']) is str and re.fullmatch(r'[1-9][0-9]*', build['workflowRun']),
            'Invalid workflow run')
    for key in ('repository', 'productionRepository'):
        require(re.fullmatch(r'[a-zA-Z0-9_-]+/[a-zA-Z0-9_.-]+', build[key])
                and build[key].split('/')[1] not in ('.', '..'), 'Invalid repository')
    base = build['serverUrl'] + '/'
    return (f"{base}{build['repository']}/actions/runs/{build['workflowRun']}",
            f"{base}{build['repository']}/commit/{build['workflowCommit']}",
            f"{base}{build['repository']}/blob/{build['workflowCommit']}/ci/game-simulation/source-manifest.json")


def case(root, mode):
    directory = root / mode
    trace_path = directory / f'{mode}.jsonl'
    verified = read_json(directory / 'verification.json')
    checked = verify_trace(trace_path, directory, mode)
    # Normalize JSON integer histogram keys. Canonical text comparison distinguishes bool from int.
    require(json.dumps(verified, sort_keys=True) == json.dumps(json.loads(json.dumps(checked)), sort_keys=True),
            f'{mode}: runner verification differs from replay')
    proc = read_json(directory / 'process.json')
    for key, value in {'mode': mode, 'pid': verified['pid'], 'schema': 1, 'exit': 0, 'timeout': False,
                       'realWindows': True, 'warp': True, 'privateHost': False,
                       'actualGame': False, 'physicalGpu': False}.items():
        require(type(proc[key]) is type(value) and proc[key] == value, f'{mode}: process {key}')
    require(type(proc['elapsedMs']) is int and type(proc['limitMs']) is int and
            verified['elapsedMs'] <= proc['elapsedMs'] <= proc['limitMs'], f'{mode}: process duration')
    require(proc['limitMs'] == (180000 if mode == 'smoke' else 420000), f'{mode}: wrong process cap')
    groups, events, sizes, captures = [], [], Counter(), defaultdict(dict)
    epochs, generation, current_image = {}, {}, None
    cycle = None
    completed_group_work = 0
    with trace_path.open(encoding='utf-8') as trace:
        for line in trace:
            row = json.loads(line)
            kind, label = row['event'], row.get('chain')
            if kind == 'cycle_begin':
                cycle = row['cycle']
            elif kind == 'cycle_end':
                cycle = None
            elif kind == 'incarnation':
                epochs[label] = row['epoch']
                generation[label] = 1
                events.append((cycle, 'Açılış', label, epochs[label], generation[label], row['lastFrame']))
            elif kind == 'resize':
                generation[label] = row['gen']
                dimensions = f"{row['w']} × {row['h']}"
                sizes[label, dimensions] += 1
                events.append((cycle, 'Boyut değişimi', label, epochs[label], row['gen'], dimensions))
            elif kind == 'destroyed':
                events.append((cycle, 'Nesne yıkımı', label, row['epoch'], generation[label], row['lastFrame']))
            elif kind == 'survivor':
                events.append((cycle, 'A yıkımından sonra sunum', label, row['epoch'], generation[label], row['frame']))
            elif kind == 'group':
                groups.append(row['workUs'])
                if cycle > 1:
                    completed_group_work += row['workUs']
            elif kind == 'image':
                current_image = row
            elif kind == 'capture':
                require(current_image and all(current_image[k] == row[k] for k in
                        ('chain', 'frame', 'gen', 'mult', 'slot', 'buffer', 'fence')), 'Capture identity')
                ident = (row['mult'], label, epochs[label], row['gen'], row['frame'], cycle)
                name = row['file']
                require(Path(name).name == name and name in verified['captures'], 'Capture filename')
                captures[ident][row['slot']] = (name, current_image['w'], current_image['h'])
    require(verified['groupWorkUs'] == sum(groups) and verified['completedGroupWorkUs'] == completed_group_work,
            'Oracle group work differs from raw groups')
    require(mode != 'soak' or completed_group_work >= 300_000_000, 'Insufficient group work after first cycle')
    return dict(v=verified, proc=proc, groups=groups, completed_group_work=completed_group_work, events=events, sizes=sizes,
                captures=captures, directory=directory)


def graph(mode, durations):
    # The x coordinate is the native group index. No smoothing or downsampling.
    n, peak = len(durations), max(durations)
    left, top, width, height = 76, 18, 750, 170
    points = ' '.join(f'{left+width*i/(n-1):.3f},{top+height*(1-v/peak):.3f}' for i, v in enumerate(durations))
    levels = []
    for fraction in (1, .5, 0):
        y = top + height*(1-fraction)
        levels.append(f'<line x1="{left}" x2="{left+width}" y1="{y}" y2="{y}" stroke="#d5dfe1"/>'
                      f'<text x="{left-7}" y="{y+4}" text-anchor="end">{number(peak*fraction/1000, 2)}</text>')
    svg = (f'<svg class="chart" viewBox="0 0 850 227" role="img" aria-labelledby="{mode}-title">'
           f'<title id="{mode}-title">{MODES[mode]} · sırayla {n} grubun ölçülen süresi</title>'
           f'<g font-family="system-ui,sans-serif" font-size="12" fill="#324c59">{"".join(levels)}'
           f'<text x="12" y="13">ms</text><text x="{left}" y="211">1</text>'
           f'<text x="{left+width}" y="211" text-anchor="end">{n}</text>'
           '<text x="450" y="219" text-anchor="middle">İzdeki grup sırası</text></g>'
           f'<polyline points="{points}" fill="none" stroke="#007a70" stroke-width="1.4"/></svg>')
    p95 = sorted(durations)[(95*n+99)//100 - 1]
    return (f'<h3>{MODES[mode]}</h3>{svg}<p>Medyan {number(statistics.median(durations)/1000)} ms · '
            f'P95 {number(p95/1000)} ms · En uzun {number(peak/1000)} ms</p>')


def gallery(smoke):
    pairs = smoke['captures']
    require(sorted(key[0] for key in pairs) == [2, 3, 4, 5, 6], 'Missing multiplier capture')
    items = []
    for (mult, label, epoch, gen, frame, cycle), slots in sorted(pairs.items()):
        require(set(slots) == {-1, 0}, 'Missing paired capture')
        require(slots[-1][1:] == slots[0][1:], 'Capture dimensions differ')
        ident = f'{label} zinciri · örnek {epoch} · nesil {gen} · kare {frame}'
        figures = []
        for slot, role in ((-1, 'Kaynak'), (0, 'İlk sentetik')):
            name, w, h = slots[slot]
            data = png_from_ppm(smoke['directory']/name, w, h)
            caption = f'{role} · {ident}'
            figures.append(f'<figure><img loading="lazy" width="{w}" height="{h}" '
                           f'alt="{e(caption)}" src="data:image/png;base64,{data}">'
                           f'<figcaption>{e(caption)}</figcaption></figure>')
        items.append(f'<div class="pairgroup" data-mult="{mult}"><h3>{mult}× · çevrim {cycle} · {w} × {h} piksel</h3>'
                     f'<div class="pair">{"".join(figures)}</div></div>')
    options = ''.join(f'<option value="{key[0]}">{key[0]}×</option>' for key in sorted(pairs))
    return (f'<p id="pair-switch" hidden><label for="multiplier">Görüntü çifti </label>'
            f'<select id="multiplier" aria-controls="captures">{options}'
            '<option value="all">Tümü</option></select></p>'
            f'<div id="captures">{"".join(items)}</div>' + """
<script>
const picker = document.getElementById('multiplier');
const pairs = document.querySelectorAll('#captures [data-mult]');
function showPairs() {
  for (const pair of pairs) {
    pair.hidden = picker.value !== 'all' && pair.dataset.mult !== picker.value;
  }
}
picker.addEventListener('change', showPairs);
document.getElementById('pair-switch').hidden = false;
showPairs();
</script>""")


def counter_note(mode, diagnostics):
    require(diagnostics['postDeviceSnapshotOnly'] is True, 'Missing post-device snapshot boundary')
    before, after = diagnostics['debug'], diagnostics['postDestroyDxgi']
    pairs = [('kabul edilen', before['dxgiAllowed'], after['allowed']),
             ('filtre dışı', before['dxgiDenied'], after['denied'])]
    drops = [f'{name} {old} → {new}' for name, old, new in pairs if new < old]
    require(diagnostics['counterDecreaseObserved'] is bool(drops), 'DXGI counter observation mismatch')
    note = ('DXGI sayaçlarında düşüş görüldü (' + ', '.join(drops) + '). Düşüşün nedeni ölçülmedi.'
            if drops else 'DXGI kabul edilen ve filtre dışı sayaçlarında düşüş görülmedi.')
    return f'<p><strong>{MODES[mode]}</strong> · {e(note)}</p>'


def diagnostic_rows(v):
    d = v['diagnostics']
    before, live, after = d['debug'], d['d3d12'], d['postDestroyDxgi']
    return [
        ('D3D12 · zincirler yıkıldı, cihaz etkin', live['stored'], live['retrieved'], live['allowed'],
         live['denied'], live['discarded'], live['liveSerious']),
        ('DXGI · cihazın yıkımından önce', before['dxgiStored'], before['dxgiMessages'], before['dxgiAllowed'],
         before['dxgiDenied'], before['dxgiDiscarded'], before['dxgiErrors']),
        ('DXGI · cihaz bırakıldıktan sonra, kalan kuyruk', after['stored'], after['retrieved'], after['allowed'],
         after['denied'], after['discarded'], after['errors']),
    ]


def render(root):
    for name in ('caller-build-command.json', 'caller-build.log', 'driver-build-command.json',
                 'driver-build.log', 'binary-receipts.json',
                 *(f'{mode}/{mode}.{kind}.log' for mode in MODES for kind in ('stderr', 'stdout'))):
        require((root/name).is_file(), f'Missing run evidence: {name}')
    build = read_json(root/'build.json')
    source = read_json(root/'production-manifest.json')
    pin = read_json(root/'source-pin.json')
    require(build['privateHost'] is False and build['physicalGpu'] is False, 'Build scope mismatch')
    require(source['revision'] == pin['production'] == build['production'] and
            source['tree'] == 'f24d7558254d22d5cd42b5d397fbf3e179b2e543', 'Production manifest mismatch')
    run_url, ci_url, source_url = source_urls(build)
    cases = {mode: case(root, mode) for mode in MODES}
    headings = ['Ölçüm', *MODES.values()]
    def summary(label, fn):
        return (label, *(fn(c) for c in cases.values()))
    totals = [summary(label, lambda c, k=k: c['v'][k]) for label, k in (
        ('Tamamlanan çevrim', 'cycles'), ('Kaynak kare / grup', 'groups'), ('Üretilen kare', 'generated'),
        ('Okunan toplam görüntü', 'images'), ('Yerel Present çağrısı (TEST dâhil)', 'nativePresents'),
        ('Kabul edilen TEST dışı sunum', 'acceptedNonTest'), ('TEST çağrısı', 'testProbes'),
        ('Meşgulken geri çevrilen çağrı', 'lockRefusals'), ('A yıkımından sonra B devamı', 'destroyedInstanceContinuations'))]
    totals.extend((
        summary('İlk ve son tamamlanan çevrim arası (s)', lambda c: number(c['v']['completedSpanUs']/1e6)),
        summary('Bütün gruplarda ölçülen toplam iş (s)', lambda c: number(sum(c['groups'])/1e6)),
        summary('İlk çevrimden sonraki gruplarda ölçülen iş (s)', lambda c: number(c['completed_group_work']/1e6)),
        summary('Çevrimler arası toplam boşluk (ms)', lambda c: number(c['v']['pacing']['totalIdleUs']/1000)),
        summary('Windows süreç süresi (s)', lambda c: number(c['proc']['elapsedMs']/1000)),
        summary('Süreç kimliği (PID)', lambda c: c['proc']['pid']),
        summary('Süreç çıkış kodu', lambda c: c['proc']['exit']),
    ))
    lifecycle, multipliers, diagnostics, details = [], [], [], []
    for mode, c in cases.items():
        v = c['v']
        for label in ('A', 'B'):
            ended = sum(row[1:3] == ('Nesne yıkımı', label) for row in c['events'])
            sizes = ', '.join(f'{dims} ({count})' for (chain, dims), count in sorted(c['sizes'].items()) if chain == label)
            lifecycle.append((MODES[mode], label, v['instances'][label], ended, v['groupsByChain'][label],
                              v['resizes'][label], sizes))
        multipliers.append((MODES[mode], *(v['groupCounts'][str(m)] for m in range(2, 7))))
        diagnostics.extend((MODES[mode], *r) for r in diagnostic_rows(v))
        rows = [('Çevrim dışı' if cycle is None else cycle, *fields) for cycle, *fields in c['events']]
        details.append(f'<details><summary>{MODES[mode]} · olay sırası</summary>' +
                       table(['Çevrim', 'Olay', 'Zincir', 'Örnek', 'Nesil', 'Kare / yeni boyut'], rows) + '</details>')
    provenance = table(['Çalıştırma ortamı', 'Kaydedilen değer'], [
        ('Windows', build['os']), ('Derleyici', build['compilerVersion']), ('Windows SDK', build['sdk']),
        ('Kısa test izi · SHA256', cases['smoke']['v']['traceSha256']),
        ('Süreklilik testi izi · SHA256', cases['soak']['v']['traceSha256'])])
    return f"""<!doctype html>
<html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Lemmylevni 2.1 · Daniel zincir ömrü testi</title><style>{CSS}</style><main>
<header><h1>Daniel zincir ömrü testi</h1><p class="scope"><strong>Windows WARP ve deterministik NGX test arka ucu.</strong>
Test sürücüsü sabitlenen Daniel koduyla iki DXGI sunum zinciri çalıştırdı. Özel NeuralHub modeli, AMD donanımı,
gerçek oyun ve fiziksel ekran gözlemi bu ölçümün kapsamı dışındadır.</p>
<p>Her iki sürecin izi ve kısa testin tam piksel kayıtları yeniden doğrulandı.</p></header>
<section><h2>Çalıştırma sonuçları</h2>{table(headings, totals)}
<h3>Çarpana göre kaynak kare grupları</h3>{table(['Test', '2×', '3×', '4×', '5×', '6×'], multipliers)}</section>
<section><h2>Zincirlerin yaşam döngüsü</h2>
<p>A zincirinin nesnesi yıkıldığında B aynı kuyrukla bir grup daha sundu. Ardından A yeni bir örnekle açıldı.
Her örnekte boyut değişimi nesil sayacını ilerletti. Yıkım sayıları son kapatmayı da içerir.</p>
{table(['Test','Zincir','Açılan örnek','Yıkılan örnek','Grup','Boyut değişimi','Hedef boyut (adet)'], lifecycle)}
{''.join(details)}</section>
<section><h2>Kaynak ve ilk sentetik kare</h2><p>Her çift kısa testte aynı kaynak kareye aittir. Görüntüler sunum öncesinde geri okunan
tam PPM kayıtlarından kayıpsız dönüştürüldü. Kaynak işareti ile sentetik arka ucun eklediği işaret ayrı ayrı görülebilir.</p>
{gallery(cases['smoke'])}</section>
<section class="charts"><h2>Kare grubu işleme süresi</h2><p>Her nokta, ham izdeki bir <code>group.workUs</code> ölçümüdür.
Bir grup bir kaynak kareyi ve o çarpanın bütün sentetik karelerini kapsar. Ölçülen süre kopyalama, geri okuma, bekleme,
Present ve varsa görüntü dosyası yazımını içerir. Eksenler her test için ayrı ölçeklidir.
Bu ölçümden oyun FPS’i veya monitördeki kare aralığı çıkarılamaz.</p>
{''.join(graph(mode, c['groups']) for mode, c in cases.items())}</section>
<section><h2>D3D12 ve DXGI tanı kayıtları</h2><p>D3D12 canlı geri çağrısı bütün zincirlerin yıkımı boyunca etkindi.
Son zincir yıkıldıktan sonra, cihaz hâlâ etkinken, bilgi kuyruğunun kayıp sayacı ile canlı geri çağrının ciddi hata sayacı okundu.
Depolama filtresi hata ve bozulma iletilerini seçti. «Filtre dışı» bu filtrenin dışarıda bıraktığı iletileri,
«Kayıp» kuyruk kapasitesi nedeniyle atılan iletileri sayar.</p>
{table(['Test','Denetim anı','Saklanan','Okunabilir','Kabul edilen','Filtre dışı','Kayıp','Ciddi hata'], diagnostics)}
<h3>Cihaz bırakıldıktan sonra görülebilenler</h3><p>Son DXGI okuması, cihaz bırakıldıktan sonra kalan kuyruğun o andaki durumunu gösterir.
Bu okumadan cihazın önceki D3D12 ileti geçmişi yeniden kurulamaz. Cihazın son referansı bırakılırken D3D12 hatası oluşup oluşmadığı
bu ölçümle belirlenemez.</p>
{''.join(counter_note(mode, c['v']['diagnostics']) for mode, c in cases.items())}</section>
<section><h2>Kaynak ve koşu kimliği</h2><p><a href="{e(run_url)}">GitHub Actions koşusu {e(build['workflowRun'])}</a></p>
<p>Test kodu <a href="{e(ci_url)}"><code>{e(build['workflowCommit'])}</code></a><br>
Üretim kaynak kimliği <code>{e(build['production'])}</code> · <a href="{e(source_url)}">çalıştırılan kaynak manifesti</a><br>
Üretim kaynak ağacı <code>{e(source['tree'])}</code></p>{provenance}</section>
</main></html>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    document = render(args.evidence)
    with args.out.open('x', encoding='utf-8') as output:
        output.write(document)


if __name__ == '__main__':
    main()
