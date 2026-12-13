"""A broken shadow denominator must not produce out-of-range luminance."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import review


def test():
    prefix='LemmySDR v=1 engine=synthetic '
    common='n=400 p0.1=4 p1=5 C=0.1 dE=0 hue=0 excess=-1 edgeN=0 step1=-1 rampN=0 mid=60 midN=99 bright=200 brightN=1'
    source=common+' dark=10 darkN=300 Y=22.85'
    outcome=common+' dark=1200 darkN=5 Y=30.35'
    line=f'{prefix}in[{source}] nr[{outcome}] out[{outcome}]'
    assert review.review([line])['invalid_rows']==1
    r=review.review([line],recover_shadows=True)
    assert r['invalid_rows']==0 and r['recovered_rows']==1
    assert r['groups'][0]['summary']['dark_nr_minus_in']['median']==10
    assert r['groups'][0]['settings']['recovered']=='shadow'
    good=line.replace('dark=1200 darkN=5','dark=20 darkN=300')
    assert review.review([good])['invalid_rows']==0
    assert len(review.review([good,line],recover_shadows=True)['groups'])==2
    for damage in (line.replace('Y=30.35','Y=32'), line.replace('dark=1200','dark=99999'),
                   line.replace('darkN=300','darkN=299'),line.replace('midN=99','midN=97',1),
                   line.replace('darkN=5','darkN=0'),line.replace('bright=200','bright=260')):
        assert review.review([damage],recover_shadows=True)['invalid_rows']==1
    print('PASS shared band counts, validated legacy estimates, inconsistent and corrupt samples excluded')


if __name__=='__main__': test()
