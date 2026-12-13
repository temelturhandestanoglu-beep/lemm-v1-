"""Summarize only LemmySDR rows. No paths, user names or other entries are included in the output."""
import json
import math
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

STAGES = re.compile(r"^LemmySDR v=1 (.+?) in\[([^]]+)\] nr\[([^]]+)\] out\[([^]]+)\]$")
OBS = ('p0.1','p1','Y','C','dE','hue','dark','excess','step1')
FIELDS = ('engine','model','apply','optimized','size','foveated','style','styleGrade','styledPass',
          'preprocess','curve','passes','frameReuse','mode','cycle','anchor','late','stable',
          'tone','colour','hud','dither','temporal','shadow','halo','fine','runtimeSettings')


def parse(line):
    if 'LemmySDR v=' not in line:
        return None
    match = STAGES.fullmatch(line[line.index('LemmySDR v='):].strip())
    if not match:
        raise ValueError('bad or unsupported row')
    header, *measurements = match.groups()
    info = dict(item.split('=',1) for item in header.split())
    key = tuple((k,info[k]) for k in FIELDS if k in info)
    if not key or any(not re.fullmatch('[A-Za-z0-9.+-]+', v) for _, v in key):
        raise ValueError('invalid settings')
    frames = []
    for text in measurements:
        a = {k: float(v) for k,v in (item.split('=',1) for item in text.split())}
        if not all(math.isfinite(v) for v in a.values()) or not 0 < a['n'] <= 36864:
            raise ValueError('invalid histogram')
        if not (0 <= a['p0.1'] <= a['p1'] <= 255 and 0 <= a['Y'] <= 255):
            raise ValueError('out of range')
        for label,count in [('dark','darkN'),('excess','edgeN'),('step1','rampN')]:
            if not 0 <= a[count] <= a['n'] or (a[count] == 0) != (a[label] < 0):
                raise ValueError('invalid denominator')
        frames.append(a)
    for name in ('n','darkN','edgeN','rampN'):
        if len({a[name] for a in frames}) != 1:
            raise ValueError('inconsistent samples')
    result = {}
    for k in OBS:
        raw, nr, out = [a[k] for a in frames]
        if k in ('dE','hue'):
            if nr >= 0:
                result[k+'_nr_vs_in'] = nr
            if out >= 0:
                result[k+'_out_vs_in'] = out
        elif min(raw,nr,out) >= 0:
            result[k+'_nr_minus_in'] = nr-raw
            result[k+'_out_minus_nr'] = out-nr
            result[k+'_out_minus_in'] = out-raw
    return key, result


def review(lines):
    groups = defaultdict(list)
    bad = 0
    for line in lines:
        try:
            sample = parse(line)
        except (KeyError,ValueError):
            bad += 1
            continue
        if sample:
            groups[sample[0]].append(sample[1])
    out = []
    for key, samples in groups.items():
        summary = {}
        for metric in sorted(set().union(*samples)):
            data = [x[metric] for x in samples if metric in x]
            summary[metric] = {'n':len(data),'median':round(statistics.median(data),5)}
        out.append({'settings':dict(key),'frames':len(samples),'summary':summary})
    return {'invalid_rows':bad,'groups':out}


if __name__ == '__main__':
    for name in sys.argv[1:]:
        with Path(name).open(encoding='utf-8-sig',errors='replace') as stream:
            print(json.dumps(review(stream), indent=2))
