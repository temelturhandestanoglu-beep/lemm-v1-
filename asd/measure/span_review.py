"""Pool one run of completed LemmySpan v1 base windows without inferring causality."""
import json
import re
import sys

MARKER = re.compile(r'(?<!\w)LemmySpan(?=\s|$)')
CALLS = ('gfx', 'compute', 'stream', 'alloc', 'failed')
THREADS = ('localPso', 'localAlloc', 'workerPso', 'workerAlloc')
KEYS = {'tid','fps','n','us','slow','lost','stale',*CALLS,*THREADS}


def uint(value):
    if not (1 <= len(value) <= 20 and value.isascii() and value.isdecimal()):
        raise ValueError
    n = int(value)
    if n >= 1 << 64:
        raise ValueError
    return n


def decode(payload):
    fields = {}
    if len(payload) > 2048:
        raise ValueError
    for token in payload.split():
        key, sep, value = token.partition('=')
        if not sep or key in fields:
            raise ValueError
        fields[key] = value
    if fields.get('lane','').lower() in ('output','fg'):
        return None
    if fields.pop('v',None) != '1' or fields.keys() != KEYS | {'buckets'}:
        raise ValueError
    bins = tuple(map(uint,fields.pop('buckets').split(',')))
    data = {k:uint(v) for k,v in fields.items()}
    n, us = data['n'], data['us']
    if not (0 < data['tid'] < 1 << 32 and 10 <= data['fps'] <= 500 and 1 <= n <= 512
            and us and (n == 512 or us >= 10_000_000) and len(bins)==8
            and sum(bins)==n and sum(bins[4:])==data['slow']):
        raise ValueError
    # Each qualifying completion is assigned once. Multiple calls on one
    # frame are possible, including both local and worker completions.
    data['pso'] = data['gfx'] + data['compute'] + data['stream']
    for bit, suffix, name in ((1,'Pso','pso'),(2,'Alloc','alloc')):
        normal = bins[bit] + bins[3]
        slow = bins[4+bit] + bins[7]
        local, worker = data['local'+suffix], data['worker'+suffix]
        if (not max(local,worker) <= slow <= local+worker or
                data[name] < normal + local + worker or (data[name] and normal + slow == 0)):
            raise ValueError
    return data, bins


def percent(count, total):
    return 100 * count / total if total else None


def split(bins, masks):
    def group(indices):
        slow = sum(bins[i+4] for i in indices)
        n = slow + sum(bins[i] for i in indices)
        return dict(n=n, slow=slow, slowPct=percent(slow,n))
    yes = group(masks)
    return {'with':yes, 'without':group(set(range(4))-masks),
            'shareOfSlowPct':percent(yes['slow'],sum(bins[4:]))}


def summarize(lines):
    context = None
    totals = dict.fromkeys(('windows','n','us','slow',*CALLS,'pso',*THREADS),0)
    excluded = dict.fromkeys(('windows','n','us','lost','stale','failed'),0)
    bins = [0]*8
    for number,line in enumerate(lines,1):
        marker = MARKER.search(line)
        if not marker:
            continue
        try:
            item = decode(line[marker.end():])
        except ValueError:
            raise ValueError(f'{number}. satırda eksik veya tutarsız LemmySpan v1 ölçümü.') from None
        if item is None:
            continue
        d, row = item
        identity = d['tid'],d['fps']
        if context is not None and identity != context:
            raise ValueError('Tek koşuda bir temel kare iş parçacığı ve tek hedef FPS gerekli.')
        context = identity
        dest = excluded if d['lost'] or d['stale'] else totals
        d['windows'] = 1
        for key in dest:
            dest[key] += d[key]
        if dest is totals:
            bins = [a+b for a,b in zip(bins,row)]
    if context is None:
        raise ValueError('Temel karelere ait LemmySpan v1 ölçümü bulunamadı.')
    return dict(tid=context[0],fps=context[1],windows=totals['windows'],excluded=excluded,
                n=totals['n'], us=totals['us'], slow=totals['slow'],
                slowPct=percent(totals['slow'],totals['n']),buckets=bins,
                calls={k:totals[k] for k in (*CALLS,'pso')},
                slowOverlap={k:totals[k] for k in THREADS},
                pso=split(bins,{1,3}),alloc=split(bins,{2,3}),
                either=split(bins,{1,2,3}),both=split(bins,{3}))


def main(paths):
    if len(paths)!=1:
        raise ValueError('Tek koşu için python span_review.py ölçüm.log komutunu kullanın.')
    with open(paths[0],encoding='utf-8-sig',errors='replace') as stream:
        report = summarize(stream)
    report['notlar'] = [
        'Yalnız temel kare pencereleri. Kayıp veya geç olay içeren pencereler excluded altında ayrıldı.',
        'Başarılı ve en az 250 µs süren işlemler tamamlandıkları aralıkta sayılır. failed ayrı tutulur.',
        'local, temel kareyi sunan iş parçacığına, worker diğer iş parçacıklarına aittir. '
        'Aynı süreçteki farklı cihazların çağrıları da sayılabilir.',
        'with ve without gruplarındaki slowPct, o gruptaki yavaş kare yüzdesidir.',
        'shareOfSlowPct, tüm yavaş kareler içindeki payı gösterir. null, paydanın sıfır olduğunu belirtir.',
        'Aynı karede birden çok işlem görülebilir. Birlikte görülmeleri neden kanıtı sağlamaz.',
    ]
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
    try:
        main(sys.argv[1:])
    except OSError:
        sys.exit('Günlük açılamadı veya okunamadı.')
    except ValueError as error:
        sys.exit(str(error))
