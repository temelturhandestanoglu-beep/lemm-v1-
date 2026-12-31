"""Recompute the small public trace counters, without regenerating or sharing game frames."""
from pathlib import Path
import copy,json,unittest
from audit.windows_audit import Period
from . import runner as e
HERE=Path(__file__).resolve().parent

def read(file):return json.loads((HERE/file).read_bytes())
def need(ok):
    if not ok:raise ValueError('trace identity')

def check_game(r):
    spec,files,run=r['spec'],r['files'],r['run']
    need(r['package']==e.digest(e.encode([spec,files])))
    need(spec['sha256']==files['weights.lnr']==run['model'])
    need(files['neverball']==run['binary'] and run['route']==3 and run['key']=='F3')
    need(r['functional_only'] and (run['width'],run['height'])==(320,180))
    periods=[]
    previous=None
    play=[]
    for i,row in enumerate(r['trace'],1):
        frame,tick,game,on,applied,inputs,ns=row
        need(frame==i and applied==game*on and ns>=0)
        if game:play.append(row)
        if not applied:
            previous=None
            continue
        if previous is None or tick<previous or ns>10**9:
            periods.append(Period())
        else:periods[-1].add(i,ns,tick-previous)
        previous=tick
    need([p.result(len(r['trace'])) for p in periods]==r['active'])
    need(len(play)==r['played']==168 and sum(u[4] for u in play)==150)
    transitions=[i for i in range(2,169)if play[i-2][3]!=play[i-1][3]]
    need(transitions==[7,41,53])
    need([u['ordinal']for u in r['samples']]==[1,2,3,7,24,41,53,60,160,168])
    for u in r['samples']:
        frame,tick,_,_,on,_,_=play[u['ordinal']-1]
        need((frame,tick,on)==(u['frame'],u['tick'],u['active']))
        need(u['checks']['alpha'] and u['checks']['presentation_rgb'] and u['checks']['lit'])
        need(0<=max(u['max_rgb8'].values())<=1)
        if on and not r['zero']:need(u['visible_center']>=64)
        else:need(u['rgba']['X']==u['rgba']['Y'] and u['modified']==0)
        if u['ordinal'] in (24,60,160):
            h=u['rgba']
            need(h['X']==h['D']==h['B'] and h['T']==h['U'])

class Stored(unittest.TestCase):
    def test_gameplay(self):
        for f in sorted(HERE.glob('p*-live.json')):
            record=read(f)
            check_game(record)
            record['samples'][3]['frame']+=1
            with self.assertRaises(ValueError):check_game(record)
    def test_lifecycle(self):
        root=Path('p07m-cycle')
        base=read('p07m-live.json')
        for k in ('0-easy','1-fence','2-easy','3-maze','zero','restart'):
            row=read(root/(k+'.json'))
            check_game(row)
            self.assertEqual(row['zero'],k=='zero')
            if not row['zero']:self.assertEqual(row['package'],base['package'])
        neg=read(root/'negative.json')
        self.assertEqual(len(neg['cases']),7)
        for row in neg['cases'].values():
            self.assertTrue(row['unchanged'] and row['zp_rgb'] and len(row['off'])>=9)
        after=read(root/'reinstall.json')
        self.assertTrue(after['offline'] and after['blocked_while_locked'] and after['same_files'])
        self.assertEqual(after['reinstalled'],base['package'])
        self.assertEqual(len(set(read(root/'stock.json')['frames'])),2)
    def test_high(self):
        root=Path('p07m-high')
        for w in (1920,2560):
            r=read(root/f'recover{w}.json')
            self.assertTrue(r['all_checked'])
            self.assertLessEqual(r['samples'][2]['cpu_max_code']['all'],1)
            r=read(root/f'safe{w}.json')
            self.assertEqual(r['first_resumed'],r['samples'][5]['frame'])
            self.assertTrue(r['all_checked'])
        skew=read(root/'late2560.json')
        self.assertFalse(skew['all_checked'])
        self.assertIsNone(skew['samples'][3]['zp_rgb_max'])
        self.assertFalse(read(root/'skip2560.json')['all_checked'])
    def test_windows(self):
        row=read('p07m-windows.json')
        game=read('p07m-live.json')
        high=read('p07m-high/probe.json')
        self.assertEqual(high['package'],game['package'])
        self.assertEqual(row['model'],game['spec']['sha256'])
        self.assertEqual(row['cross']['archive'],row['archive'])
        self.assertEqual(row['cross']['package'],row['package'])
        self.assertEqual(row['cross']['files']['neverball.exe']['sha256'],row['local_files']['neverball.exe'])
        for name in ('game/filter.h','game/pin.h','runtime/model.h'):
            self.assertEqual(row['files'][name],game['spec']['source'][name])
        self.assertIsNone(row['windows_runtime'])
        self.assertEqual(row['files']['pixel_audit.py'],e.sha(HERE/'pixel_audit.py'))
