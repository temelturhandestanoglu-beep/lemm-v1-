"""LemmyHitch v1. Her dosya aynı rotada tek koşu içermeli. Yalnız tamamlanan pencereler ölçülür."""
import json
import sys


COMMON = set('tid n us p99us maxus'.split())
BASE = set('fps events slow ge100ms excessus slowNRus slowLemmyPSOus slowAllocUs slowHandoffUs '
           'sdkSamples queued sdkNonNominal'.split())
CALLS = {'nrCalls': 'slowNRus', 'psoCalls': 'slowLemmyPSOus',
         'allocCalls': 'slowAllocUs', 'handoffCalls': 'slowHandoffUs'}


def decode(payload):
    fields = {}
    for token in payload.split():
        key, eq, value = token.partition('=')
        if not eq or key in fields:
            raise ValueError
        fields[key] = value
    lane = fields.pop('lane', None)
    if fields.pop('v', None) != '1' or lane not in ('base', 'output'):
        raise ValueError
    required = COMMON | BASE if lane == 'base' else COMMON
    allowed = required | CALLS.keys() if lane == 'base' else required
    if not required <= fields.keys() <= allowed:
        raise ValueError
    if any(not (v.isascii() and v.isdecimal() and len(v) <= 20) for v in fields.values()):
        raise ValueError
    d = {k: int(v) for k, v in fields.items()}
    n, us = d['n'], d['us']
    if not (d['tid'] and 1 <= n <= 512 and 0 < d['p99us'] <= d['maxus'] <= us <= n * d['maxus']):
        raise ValueError
    if n < 512 and us < 10_000_000:
        raise ValueError
    if lane == 'base':
        if not (10 <= d['fps'] <= 500 and max(d['events'], d['ge100ms']) <= d['slow'] <= n
                and d['slow'] <= d['excessus'] <= us and d['sdkNonNominal'] <= d['sdkSamples']):
            raise ValueError
        if any(d.get(k) == 0 and d[span] for k, span in CALLS.items()):
            raise ValueError
    return lane, d


def summarize(lines):
    groups = {}
    for number, line in enumerate(lines, 1):
        _, marker, payload = line.partition('LemmyHitch ')
        if not marker:
            continue
        try:
            lane, d = decode(payload)
        except ValueError:
            raise ValueError(f'{number}. satırda eksik veya geçersiz LemmyHitch v1 verisi.') from None
        key = lane, d.get('fps'), d['tid']
        g = groups.setdefault(key, dict(tid=d['tid'], windows=0, highestWindowP99us=0, maxus=0))
        g['windows'] += 1
        g['highestWindowP99us'] = max(g['highestWindowP99us'], d.pop('p99us'))
        g['maxus'] = max(g['maxus'], d.pop('maxus'))
        del d['tid']
        if lane == 'base':
            g['fps'] = d.pop('fps')
            # Missing instrumentation in even one window makes a complete count unknown.
            for name in CALLS:
                count = d.pop(name, None)
                if count is None or g.get(name, 0) is None:
                    g[name] = None
                else:
                    g[name] = g.get(name, 0) + count
        for name, value in d.items():
            g[name] = g.get(name, 0) + value
    if not groups:
        raise ValueError('LemmyHitch v1 ölçümü bulunamadı.')
    result = {'base': [], 'output': []}
    for (lane, _, _), g in sorted(groups.items()):
        if lane == 'base':
            g['eventsPerMinute'] = 60_000_000 * g['events'] / g['us']
            g['excessMsPerMinute'] = 60_000 * g['excessus'] / g['us']
        result[lane].append(g)
    return result


def compare(before, after):
    if len(before['base']) != 1 or len(after['base']) != 1:
        raise ValueError('Her koşuda tek hedef FPS ve tek base iş parçacığı gerekli.')
    a, b = before['base'][0], after['base'][0]
    if a['fps'] != b['fps']:
        raise ValueError('Hedef FPS değerleri farklı.')
    # Descriptive guard, not a significance test. At A's rate both durations must cover ten events.
    if min(a['us'], b['us']) * a['events'] < 10 * a['us']:
        return dict(eventRateChangePct=None, excessRateChangePct=None,
                    warning='A hızında kısa koşu 10 olayı karşılamıyor. Yüzde değişimi gösterilmedi.')

    def change(name):
        return round(100 * (b[name] / a[name] - 1), 3)

    return dict(eventRateChangePct=change('eventsPerMinute'), excessRateChangePct=change('excessMsPerMinute'))


def main(paths):
    if len(paths) not in (1, 2):
        raise ValueError('Kullanım: python review.py önce.log [sonra.log]')
    report = {'notlar': [
        'CPU Present girişleri ölçüldü. Çıkış çağrıları üretilmiş kare içerebilir. Ekran zamanları ölçülmedi.',
        'highestWindowP99us en yüksek pencere p99 değeridir. Tüm koşunun p99 değeri bilinmiyor.',
        'slow süreleri örtüşebilir. Toplanamaz ve takılma nedenini kanıtlamaz. PSO ölçümü modun üç noktasını kapsar.',
        'Calls sayaçları tüm aralıkları kapsar. null eksik ölçümdür. Karşılaştırma tek koşu çiftiyle sınırlıdır.',
    ]}
    for label, path in zip(('A', 'B'), paths):
        with open(path, encoding='utf-8-sig', errors='replace') as log:
            report[label] = summarize(log)
    if 'B' in report:
        report['B_vs_A'] = compare(report['A'], report['B'])
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
    try:
        main(sys.argv[1:])
    except OSError:
        sys.exit('Günlük açılamadı veya okunamadı.')
    except ValueError as error:
        sys.exit(str(error))
