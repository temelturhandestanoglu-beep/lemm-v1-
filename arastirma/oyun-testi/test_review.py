"""Fabricated values for the parser only. No capture, FPS or hardware result."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import sys
import json
import math
sys.path.insert(0,str(Path(__file__).resolve().parent))
import review


def fixture():
    rows=['LemmyTest start sid=42 version=2.1.3 order=CADBCADB gpu=synthetic']
    for i,m in enumerate('CADBCADB',1):
        label=f'sid=42 part={i} mode={m}'
        rows.append('LemmyTest begin '+label)
        rows.append('LemmyTest checkpoint '+label+' t_ms=15000 ms=10000 frames=500 shown=1000')
        if i==8:
            rows.append('LemmyTest model_request '+label+' t_ms=0 model=SmallFp8 passes=1 optimized=0')
            rows.append('LemmyTest checkpoint '+label+' t_ms=30000 ms=25000 frames=1250 shown=2500 hud_frames=1210 sdr_read=1')
            rows.append('LemmyTest mark '+label+' t_ms=39000 fast=1 reverse=0 valid=1 hud_applied=1 edge_applied=0 blocked=0')
            break
        if i==5: rows.append('LemmyTest edit '+label)
        for j in range(6):
            data=f'LemmySDR v=1 tone=0.75 sid=42 part={i} trial_mode={m} t_ms={5001+j*30000} mode=2'
            for stage,delta in zip(('in','nr','out'),(0,12,3)):
                data+=f' {stage}[n=500 p0.1={delta} p1={delta+1} Y=90 C=0.12 dE={delta/100} hue=-1 dark={delta+2} darkN=200 mid={delta+88} midN=200 bright={delta+215} brightN=100]'
            rows.append(data)
        frames=9600 if m=='A' else 8000
        rows.append(f'LemmyTest summary {label} frames={frames} shown={frames*2} ms=160000 marks=4 '
                    f'fast_ms=30000 fast_marks=2 reverse_ms=0 low1=48 low01=34 max_ms=66 stalls=1 '
                    f'hud_frames=7900 hud_tagged=8000 hud_avg_ms=0.25 hud_bytes=32 moving=0.05 moving_n=4000 '
                    f'edge_frames=7900 edge_tagged=8000 edge_avg_ms=0.22 blocked=0 edited=0 resets=0')
    return '\n'.join('12:30:01.003 [I] '+r for r in rows)


def test(work):
    log=work/'OptiScaler.log'
    log.write_text(fixture(),encoding='utf-8')
    z=work/'Lemmylevni-Test-Sonucu-sentetik.zip'
    with ZipFile(z,'w') as out:
        out.write(log,'Oturumlar/OptiScaler-1.log')
        out.writestr('other.log','LemmyTest start sid=000')
        out.writestr('OptiScaler.ini','')
    plain=review.review(log)
    report=review.review(z)
    assert report==plain
    assert [r['part'] for r in report['invalid']]==[5,8]
    assert not report['bad_rows'] and not report['incomplete_sdr']
    assert len(report['partial'])==1
    partial=report['partial'][0]
    assert partial['part']==8 and partial['checkpoint']['frames']==1250 and partial['checkpoint']['hud_frames']==1210
    assert report['events'][0]['model']=='SmallFp8'
    assert report['events'][1]['fast']==1 and report['events'][1]['edge_applied']==0
    assert report['events'][1]['hud_applied']==1 and report['events'][1]['part']==8
    modes=report['sessions']['42']['modes']
    assert modes['A']['parts']==2 and modes['C']['parts']==1 and modes['B']['parts']==1
    assert modes['C']['delta_A']['real_fps']==-10 and modes['A']['shown_fps']==120
    assert modes['B']['hud_avg_ms']==.25 and modes['D']['edge_active']==1
    assert modes['D']['fast_marks_min']==4 and modes['D']['marks_min']==1.5
    assert modes['A']['reverse_marks_min'] is None
    c=modes['B']['colour']
    assert c['p0.1']['nr_minus_in']==12 and c['p0.1']['out_minus_nr']==-9
    assert c['dark']['guard']=='azaldı' and math.isclose(c['bright']['out_abs'],3)
    assert c['mid']['out']==91 and 'hue' not in c
    print('PASS synthetic log == ZIP | 4 modes | 6 valid | excluded 5,8 | black 0 -> 12 -> 3 | B-A -10 fps | 1.5 marks/min | 4 per fast minute')
    broken=work/'partial.log'
    broken.write_text(fixture().replace('tone=0.75','tone=0').replace('part=1 trial_mode=C','part=0 trial_mode=C').replace('part=4 mode=B frames=8000','part=4 mode=B frames=0'),encoding='utf-8')
    r=review.review(broken)
    assert r['bad_rows']==6 and r['incomplete_sdr'][0]['part']==1 and r['invalid'][0]['part']==4
    assert r['sessions']['42']['modes']['A']['colour']['dark']['guard']=='kapalı'
    bad_band=work/'damaged-bands.log'
    bad_band.write_text(fixture().replace('dark=14 darkN=200','dark=1400 darkN=2'),encoding='utf-8')
    damaged=review.review(bad_band)
    assert damaged['bad_rows']==42 and not damaged['sessions']['42']['modes']['B']['colour']
    json.dumps(report,allow_nan=False)
    print('PASS partial input, bad sample, disabled guard and no valid denominator')


if __name__=='__main__':
    if len(sys.argv)>1:
        test(Path(sys.argv[1]))
    else:
        with TemporaryDirectory() as folder: test(Path(folder))
