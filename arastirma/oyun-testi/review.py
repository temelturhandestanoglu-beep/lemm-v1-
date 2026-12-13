"""Offline analysis of a 2.1.3 collector ZIP or a plain UTF-8 log. No member is extracted."""
import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import re
from zipfile import ZipFile, is_zipfile

STAGES = ('in', 'nr', 'out')
BANDS = ('p0.1', 'p1', 'dark', 'mid', 'bright', 'Y', 'C', 'dE', 'hue')
GUARDS = ('tone','colour','hud','dither','temporal','shadow','halo','fine','adaptiveBlack','lightColour')
TOKEN = re.compile(r'([a-zA-Z0-9_.]+)=([^\s\]]+)')
EVENT = re.compile(r'Lemmy(Test|SDR) (.*)')
LABELS = {'A':'kapalı', 'B':'HUD', 'C':'hareket', 'D':'birlikte'}


def read_lines(path):
    if is_zipfile(path):
        with ZipFile(path) as z:
            for item in z.infolist():
                if re.search(r'(^|/)OptiScaler[^/]*\.log(?:\.\d+)?$',item.filename,re.I):
                    with z.open(item) as f:
                        yield from f
    else:
        with open(path,'rb') as f:
            yield from f


def number(value):
    x=float(value)
    if not math.isfinite(x):
        raise ValueError('non-finite')
    return x


def divide(x,y):
    return x/y if y>0 else None


def colours(samples):
    out={}
    def active(v):
        return any(v.get(k)=='true' or (v.get(k)!='false' and number(v.get(k,0))>0) for k in GUARDS)
    enabled={active(v) for v,_ in samples}
    for k in BANDS:
        triples=[]
        for cfg,stages in samples:
            try:
                row=[number(stages[s][k]) for s in STAGES]
                weight=number(stages['in'][k+'N' if k in ('dark','mid','bright') else 'n'])
                if min(row)>=0 and weight>0:
                    triples.append((row,weight))
            except (ValueError,KeyError):
                continue
        if not triples:
            continue
        total=sum(w for _,w in triples)
        values=[sum(t[i]*w for t,w in triples)/total for i in range(3)]
        a,b,c=values
        before,after=[sum(abs(t[i]-t[0])*w for t,w in triples)/total for i in (1,2)]
        status=('karışık' if len(enabled)>1 else 'kapalı' if True not in enabled else
                'azaldı' if after+1e-6<before else 'arttı' if after>before+1e-6 else 'aynı')
        out[k]={**dict(zip(STAGES,values)), 'nr_minus_in':b-a, 'out_minus_nr':c-b,
                'nr_abs':before,'out_abs':after,'guard':status,'samples':len(triples)}
    return out


def combine(mode, rows):
    stats=[x['summary'] for x in rows]
    def total(k): return sum(s.get(k,0) for s in stats)
    def peak(k): return max(s.get(k,0) for s in stats)
    def weighted(k,n):
        pairs=[(s[k],s[n]) for s in stats if s.get(k,-1)>=0 and s.get(n,0)>0]
        return divide(sum(v*w for v,w in pairs),sum(w for v,w in pairs))
    ms=total('ms')
    out=dict(parts=len(rows),minutes=ms/60000,real_fps=total('frames')*1000/ms,
             shown_fps=total('shown')*1000/ms,mean_ms=ms/total('frames'),
             low1=weighted('low1','frames'),low01=weighted('low01','frames'),
             max_ms=peak('max_ms'),transition_ms=peak('transition_ms'),
             stalls_min=total('stalls')*60000/ms,marks_min=total('marks')*60000/ms,
             fast_marks_min=divide(total('fast_marks')*60000,total('fast_ms')),
             reverse_marks_min=divide(total('reverse_marks')*60000,total('reverse_ms')),
             speed=weighted('speed','ms'))
    for k in ('frames','marks','fast','fast_ms','reverse','reverse_ms','fast_marks','reverse_marks',
              'warnings','errors','stalls','gaps','drops','conflict','unavailable','late','resets'):
        out[k]=total(k)
    out['fast_share']=out['fast_ms']/ms
    out['reverse_share']=out['reverse_ms']/ms
    out['fast_mark_share']=divide(out['fast_marks'],out['marks'])
    out['reverse_mark_share']=divide(out['reverse_marks'],out['marks'])
    if mode in 'BD':
        out.update(hud_samples=total('hud_frames'),hud_active=total('hud_tagged')/total('frames'),
                   stationary=weighted('stationary','still_n'),moving=weighted('moving','moving_n'),
                   flips=total('flips'),flips_s=total('flips')*1000/ms,flip_ratio=weighted('flip_ratio','hud_frames'),
                   hud_avg_ms=weighted('hud_avg_ms','hud_frames'),hud_max_ms=peak('hud_max_ms'),
                   hud_bytes=peak('hud_bytes'))
    if mode in 'CD':
        out.update(edge_samples=total('edge_frames'),edge_active=total('edge_tagged')/total('frames'),
                   pixels=total('edge_pixels'),edge_avg_ms=weighted('edge_avg_ms','edge_frames'),
                   edge_max_ms=peak('edge_max_ms'))
    samples=[sample for x in rows for sample in x['samples']]
    out['colour']=colours(samples)
    out['sdr_samples']=len(samples)
    return out


def review(path):
    groups=defaultdict(lambda:dict(samples=[],issues=[]))
    meta={}
    events=[]
    bad=0
    for raw in read_lines(path):
        m=EVENT.search(raw.decode('utf-8','replace'))
        if not m: continue
        kind,line=m.groups()
        cfg=dict(TOKEN.findall(line.split(' in[')[0]))
        if 'sid' not in cfg: continue
        sid=cfg['sid']
        event=line.split(' ',1)[0]
        if event=='start':
            meta[sid]={k:cfg[k] for k in ('order','version','gpu','driver','size','multiplier','engine') if k in cfg}
            continue
        if 'part' not in cfg: continue
        try:
            i=int(cfg['part'])
            if not 1<=i<=8: raise ValueError()
            mode=cfg.get('trial_mode') or cfg['mode']
            if mode not in LABELS: raise ValueError()
            group=groups[sid,i]
            if group.setdefault('mode',mode)!=mode: group['issues'].append('yapılandırma uyuşmuyor')
            if event=='edit': group['issues'].append('menü değişikliği')
            if event in ('mark','model_request','sdr_unavailable','engine_change'):
                fields=('t_ms','fast','reverse','valid','hud_applied','edge_applied','blocked',
                        'passes','optimized','retry_ms','value')
                detail={k:number(cfg[k]) for k in fields if k in cfg}
                if event=='model_request':
                    detail['model']=cfg.get('model','?')
                events.append(dict(sid=sid,part=i,mode=mode,event=event,**detail))
            if event in ('summary','checkpoint'):
                stats={k:number(v) for k,v in cfg.items() if k not in ('mode','sid','part')}
                if event=='checkpoint':
                    if stats['t_ms']>group.get('checkpoint',{}).get('t_ms',0):
                        group['checkpoint']=stats
                    continue
                if 'summary' in group and group['summary']!=stats: group['issues'].append('çelişen özetler')
                group['summary']=stats
            if kind=='SDR':
                stages={a:dict(TOKEN.findall(b)) for a,b in re.findall(r'(in|nr|out)\[([^\]]+)\]',line)}
                if not all(s in stages and number(stages[s]['n'])>0 for s in STAGES): raise ValueError()
                if not 5000<=number(cfg['t_ms'])<=165500: continue
                # Membership comes from the input, even if the neural output is much brighter.
                for band in ('dark','mid','bright'):
                    counts=[number(stages[s][band+'N']) for s in STAGES]
                    if len(set(counts))!=1 or counts[0]<0 or not counts[0].is_integer(): raise ValueError()
                    for s in STAGES:
                        value=number(stages[s][band])
                        if not (0<=value<=255 if counts[0] else value==-1): raise ValueError()
                for s in STAGES:
                    if sum(number(stages[s][b+'N']) for b in ('dark','mid','bright'))!=number(stages[s]['n']):
                        raise ValueError()
                for k in GUARDS:
                    if k in cfg and cfg[k] not in ('true','false'): number(cfg[k])
                group['samples'].append((cfg,stages))
        except (ValueError,KeyError,OverflowError):
            bad+=1
    report={'sessions':{},'invalid':[],'incomplete_sdr':[],'partial':[],'events':events,'bad_rows':bad}
    for sid in sorted(set(meta)|{s for s,i in groups}):
        info=meta.get(sid,{})
        order=info.get('order','')
        by_mode=defaultdict(list)
        for (owner,i),group in sorted(groups.items()):
            if owner!=sid: continue
            m=group['mode']
            reasons=group['issues']
            if len(order)!=8 or sorted(order)!=list('AABBCCDD') or order[i-1]!=m: reasons.append('sıra kaydı eksik veya hatalı')
            s=group.get('summary')
            if not s: reasons.append('özet yok')
            else:
                if not 159000<=s.get('ms',0)<=161000 or s.get('frames',0)<=0 or s.get('shown',0)<s.get('frames',0)*2:
                    reasons.append('geçersiz süre veya kare sayısı')
                if s.get('edited'): reasons.append('menü değişikliği')
                if s.get('resets'): reasons.append('XeFG bağlam değişimi')
                for modes,key in [('BD','hud'),('CD','edge')]:
                    if m not in modes: continue
                    if not s.get(key+'_frames',0) or s.get(key+'_avg_ms',0)<=0:
                        reasons.append(key+' ölçümü yok')
                    if s.get(key+'_tagged',0)<.95*s.get('frames',0):
                        reasons.append(key+' etkinliği %95 altında')
                if m in 'CD' and s.get('blocked'): reasons.append('hareket koruması devrede')
            row={'sid':sid,'part':i,'mode':m}
            if not s and 'checkpoint' in group:
                report['partial'].append(dict(row,checkpoint=group['checkpoint'],colour=colours(group['samples']),
                                              sdr_samples=len(group['samples'])))
            if reasons:
                report['invalid'].append(dict(row,reasons=sorted(set(reasons)),summary=s))
                continue
            if len(group['samples'])<6:
                report['incomplete_sdr'].append(dict(row,samples=len(group['samples'])))
            by_mode[m].append(group)
        modes={m:combine(m,by_mode[m]) for m in LABELS if by_mode[m]}
        for m,r in modes.items():
            a=modes.get('A',{})
            r['delta_A']={k:r[k]-a[k] for k in ('real_fps','shown_fps','mean_ms','low1','low01','max_ms',
                'stalls_min','marks_min','fast_marks_min') if r.get(k) is not None and a.get(k) is not None}
        report['sessions'][sid]={'info':info,'modes':modes}
    return report


def fmt(v):
    return 'bilinmiyor' if v is None else f'{v:.5g}'


def show(report):
    for sid,sess in report['sessions'].items():
        print('Oturum',sid,*[f'{k}={v}' for k,v in sess['info'].items()])
        for mode,r in sess['modes'].items():
            print('\n',mode,LABELS[mode],r['parts'],'bölüm')
            print('  ',*[f'{k}={fmt(v)}' for k,v in r.items() if not isinstance(v,dict)])
            print('  A farkı',*[f'{k}={fmt(v)}' for k,v in r['delta_A'].items()] or ['bilinmiyor'])
            for key,v in r['colour'].items():
                print('  ',key,' → '.join(fmt(v[k]) for k in STAGES),
                      'NR−giriş',fmt(v['nr_minus_in']),'çıkış−NR',fmt(v['out_minus_nr']),'koruma sonrası sapma' if v['guard']!='kapalı' else 'koruma',v['guard'])
    for entry in report['events']:
        print(entry['event'],entry['sid'],entry['part'],entry['mode'],
              *[f'{k}={v}' for k,v in entry.items() if k not in ('sid','part','mode','event')])
    for row in report['partial']:
        stats=row['checkpoint']
        print('Son ara kayıt (karşılaştırma dışı)',row['sid'],row['part'],row['mode'],
              *[f'{k}={fmt(stats[k])}' for k in ('t_ms','frames','hud_frames','edge_frames','sdr_read',
                                                'sdr_retries','hud_ok','edge_ok') if k in stats])
    for k,title in [('invalid','Geçersiz bölüm'),('incomplete_sdr','Eksik renk ölçümü')]:
        for r in report[k]:
            print(title,r['sid'],r['part'],r['mode'],', '.join(r['reasons']) if 'reasons' in r else r['samples'])
    if not report['sessions']: print('Test kaydı bulunamadı.')
    print('Okunamayan satır',report['bad_rows'])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('path',type=Path)
    p.add_argument('--json',action='store_true')
    a=p.parse_args()
    report=review(a.path)
    if a.json: print(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False))
    else: show(report)
