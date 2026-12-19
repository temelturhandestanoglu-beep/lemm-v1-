"""Summarize only LemmySDR rows. No paths, user names or other entries are included in the output."""
import json
import math
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

STAGES = re.compile(r"^LemmySDR v=1 (.+?) in\[([^]]+)\] nr\[([^]]+)\] out\[([^]]+)\]$")
OBS = ('p0.1','p1','Y','C','dE','hue','dark','mid','bright','excess','step1')
FIELDS = ('engine','bits','model','apply','optimized','size','foveated','style','styleGrade','styledPass',
          'preprocess','curve','passes','frameReuse','mode','cycle','anchor','late','stable',
          'tone','colour','hud','dither','temporal','shadow','halo','fine','adaptiveBlack','lightColour','levelMatch',
          'runtimeSettings')


def validate_bands(frames, recover):
    # Older samples only contain the shadow band. They cannot be reconstructed.
    if not any('midN' in a or 'brightN' in a for a in frames):
        if any(a['dark']>255 for a in frames):
            raise ValueError('invalid shadow')
        return False
    ref=frames[0]
    recovered=False
    for a in frames:
        for k in ('n','darkN','midN','brightN'):
            if not 0<=a[k]<=a['n'] or not a[k].is_integer():
                raise ValueError('invalid count')
        for k in ('n','midN','brightN'):
            if a[k]!=ref[k]:
                raise ValueError('different sampling grid')
        if a['darkN']!=ref['darkN']:
            # Admit a legacy estimate only when the original count is complete and
            # the weighted band sums corroborate the independently logged mean.
            if not recover or not a['darkN'] or not ref['darkN'] or a['dark']<=255:
                raise ValueError('ambiguous shadow')
            a['dark']=a['dark']*a['darkN']/ref['darkN']
            a['darkN']=ref['darkN']
            recovered=True
        if a['darkN']+a['midN']+a['brightN']!=a['n']:
            raise ValueError('incomplete bands')
        total=0.
        for name in ('dark','mid','bright'):
            n=a[name+'N']
            if (n and not 0<=a[name]<=255) or (not n and a[name]!=-1):
                raise ValueError('invalid band')
            total+=a[name]*n
        if abs(total/a['n']-a['Y'])>0.00002:
            raise ValueError('inconsistent luminance')
    return recovered


def parse(line,recover_shadows=False):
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
    if validate_bands(frames,recover_shadows):
        key+=(('recovered','shadow'),)
    for name in ('n','darkN','edgeN','rampN'):
        if len({a[name] for a in frames}) != 1:
            raise ValueError('inconsistent samples')
    result = {}
    for k in OBS:
        if k in ('mid','bright') and any(k not in a for a in frames):
            continue  # Legacy samples have no midtone or highlight bands.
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


def review(lines,recover_shadows=False):
    groups = defaultdict(list)
    bad = recovered = 0
    for line in lines:
        try:
            sample = parse(line,recover_shadows)
        except (KeyError,ValueError):
            bad += 1
            continue
        if sample:
            groups[sample[0]].append(sample[1])
            recovered+=('recovered','shadow') in sample[0]
    out = []
    for key, samples in groups.items():
        summary = {}
        for metric in sorted(set().union(*samples)):
            data = [x[metric] for x in samples if metric in x]
            summary[metric] = {'n':len(data),'median':round(statistics.median(data),5)}
        out.append({'settings':dict(key),'frames':len(samples),'summary':summary})
    return {'invalid_rows':bad,'recovered_rows':recovered,'groups':out}


if __name__ == '__main__':
    recover='--recover-shadows' in sys.argv[1:]
    for name in sys.argv[1:]:
        if name=='--recover-shadows': continue
        with Path(name).open(encoding='utf-8-sig',errors='replace') as stream:
            print(json.dumps(review(stream,recover), indent=2))
