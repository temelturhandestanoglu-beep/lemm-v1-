"""Persisted evidence only. These tests do not accept image quality or hardware."""
from pathlib import Path
import json,sys,unittest,zipfile
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import check_game as c

class SelectedGame(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.main=c.read(HERE/'D16.json.gz')
        cls.weights=HERE.parent/'models/D16.lnr'
        cls.shader=c.bind(cls.main,cls.weights.read_bytes())

    def linked(self,suffix):
        d=c.read(HERE/('D16'+suffix+'.json.gz'))
        self.assertEqual(d['model'],self.main['model'])
        self.assertEqual(d['files'],self.main['files'])
        self.assertEqual(d['shader'],self.shader)
        self.assertEqual(d['package'],self.main['package'])
        return d

    def test_visible_and_geometric(self):
        t=self.main
        self.assertEqual(t['counts']['missed'],0)
        self.assertEqual(t['counts']['toggles'],3)
        for r in t['rows']:
            if not r['active']:
                self.assertEqual(r['hashes']['X'],r['hashes']['Y'])
                continue
            self.assertTrue(c.visible(r) and c.geometry(r))
            d=r['geo']
            self.assertEqual(d['no_history'],r['play'] in (7,53))
            if d['no_history']:continue
            for dist in d['negative'].values():
                self.assertGreater(dist['p95'],.05)
            for key in ('sign','fixed','lag'):
                self.assertGreater(r['interventions'][key]['changes'],64)

    def test_interactive(self):
        e=self.linked('events')
        self.assertIsNone(e['failed'])
        self.assertEqual(e['counts']['resizes'],2)
        self.assertEqual(e['counts']['missed'],0)
        self.assertGreaterEqual(e['counts']['reentries'],3)
        self.assertEqual([r['w']for r in e['rows'][:3]],[320,400,320])
        self.assertTrue(all(c.visible(r) and not r['black'] for r in e['rows']))
        self.assertTrue(e['rows'][3]['geo']['no_history'])

    def test_real_objects(self):
        d=self.linked('objects')
        base=d['rows'][0]
        self.assertTrue(base['geometry_only'] and base['repeat'] and base['valid'])
        self.assertEqual(base['hashes']['X'],base['hashes']['Y'])
        for r in d['rows']:
            self.assertTrue(r['repeat'] and r['presented'] and r['valid'])
            self.assertTrue(c.geometry(r))
        rotating=d['rows'][2]
        ref=rotating['relative']
        for k in ('ball','rotating','platform','static'):
            self.assertGreaterEqual(sum(u['pixels'] for u in ref[k]),64)
            error=max(u['camera_only_error']['p95'] for u in ref[k])
            if k=='static':self.assertLess(error,.05)
            else:self.assertGreater(error,1)
        self.assertLess(rotating['geo']['endpoint_px']['max'],.05)
        self.assertEqual(d['rows'][-1]['geo']['objects']['ball']['D'],0)

    def test_natural(self):
        for size in (1080,1440):
            d=self.linked('x'+str(size))
            self.assertEqual([d['width'],d['height']],[16*size//9,size])
            self.assertTrue(d['ok'] and d['alpha'] and d['screen'] and not d['black'])
            self.assertGreaterEqual(d['visible_center'],64)
            self.assertEqual(d['cpu']['over1'],0)
            self.assertTrue(d['functional_only'])

    def test_clean_and_paired(self):
        clean=c.read(HERE/'D16clean.json.gz')
        self.assertEqual(c.bind(clean,self.weights.read_bytes()),self.shader)
        self.assertIsNone(clean['cache'])
        self.assertTrue(self.main['cache'])
        self.assertEqual(clean['files'],self.main['files'])
        self.assertEqual(clean['meta']['source'],self.main['meta']['source'])
        self.assertTrue(all(c.visible(r) and c.geometry(r) for r in clean['rows'] if r['active']))
        panel=c.read(HERE/'D16paired.json.gz')
        self.assertEqual(c.bind(panel,self.weights.read_bytes()),self.shader)
        self.assertEqual(panel['package'],self.main['package'])
        self.assertEqual(panel['files'],self.main['files'])
        self.assertEqual(panel['limits']['status'],'KALDI')
        self.assertEqual(len(panel['rows']),30)
        self.assertTrue(all(c.visible(r) and c.geometry(r) for r in panel['rows']))

    def test_extra_materials(self):
        d=self.linked('stone')
        self.assertEqual(len(d['rows']),9)
        self.assertTrue(all(c.visible(r) for r in d['rows']))
        stone=[r for r in d['rows'] if r['regions']['stone']['n']>=64 and c.geometry(r)]
        self.assertEqual(len(stone),3)
        self.assertEqual(sum(r['regions']['stone']['n'] for r in stone),52829)
        self.assertTrue(all(r['level']=='map-fwp/museum' for r in stone))
        self.assertFalse(any(c.geometry(r) for r in d['rows'] if r['level']=='map-tones/city'))

    def test_mirror_visibility(self):
        variants=[c.read(HERE/f'D16mirror{k}.json.gz')for k in ('','Scan','Effect')]
        for v in variants:
            c.bind(v,self.weights.read_bytes())
            self.assertEqual(v['package'],variants[0]['package'])
            self.assertNotEqual(v['package'],self.main['package'])
            self.assertEqual(v['files']['cpu'],self.main['files']['cpu'])
            self.assertEqual(v['meta']['source']['game/pin.h'],self.main['meta']['source']['game/pin.h'])
            for r in v['rows']:
                self.assertTrue(c.visible(r))
                self.assertEqual(r['before']['sources']['depth'],r['geo']['sources']['depth'])
                self.assertEqual(r['added']+r['unequal_kept'],0)
                self.assertEqual(r['geo']['mismatch_V']+r['geo']['mismatch_D'],0)
                self.assertEqual(r['before']['D']-r['geo']['D'],r['rejected'])
        effect=variants[-1]
        self.assertEqual(len(effect['rows']),9)
        m=[r for r in effect['rows'] if r['level']=='map-tones/bumperoo']
        self.assertEqual(sum(r['before']['mismatch_D']for r in m),207)
        self.assertEqual(sum(r['impact']['on_screen']for r in m),303)
        self.assertEqual(sum(r['impact']['decisive']for r in m),166)
        controls=[r for r in effect['rows'] if r['level']=='map-misc/centrifuge']
        self.assertEqual(len(controls),3)
        self.assertTrue(all(r['impact']['count']==0 and c.geometry(r) for r in controls))

    def test_timing_denominator(self):
        for size in ('','1080','1440'):
            d=self.linked('pilot'+size)
            self.assertFalse(d['accepted'] or d['physical'])
            for mode in d['modes']:
                rows=mode['rows'][d['warmup']:]
                progressing=sum(int(b[0]==a[0]+1 and b[1]>a[1]) for a,b in zip(rows,rows[1:]))
                self.assertEqual(progressing,mode['statistics']['progressing'])
                elapsed=sum(b[4] for b in rows[1:])*.001
                self.assertAlmostEqual(progressing/elapsed,mode['statistics']['all_elapsed_fps'])
                if size and mode['mode']=='full':self.assertEqual(progressing,1)

    def test_sources(self):
        d=json.loads((HERE/'D16-checked.json').read_text())
        p=HERE/'D16-win.zip'
        self.assertIsNone(d['hardware'])
        self.assertIsNone(d['windows_runtime'])
        self.assertTrue(d['source_checked'] and d['offline_restage'])
        self.assertEqual(d['cross']['compiled'],'x86_64-windows-gnu')
        self.assertEqual(d['archive'],c.digest(p.read_bytes()))
        with zipfile.ZipFile(p) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(z.read('selected.lnr'),self.weights.read_bytes())
            for file in ('game/filter.h','game/pin.h','runtime/model.h','runtime/cpu.cpp'):
                raw=z.read(file)
                if file=='runtime/cpu.cpp':
                    header=b'#include <cstdio>\n#include <io.h>\n#include <fcntl.h>\n'
                    io=b'    _setmode(_fileno(stdin),_O_BINARY); _setmode(_fileno(stdout),_O_BINARY);\n'
                    self.assertTrue(raw.startswith(header))
                    self.assertEqual(raw.count(io),1)
                    raw=raw[len(header):].replace(io,b'')
                self.assertEqual(c.digest(raw),self.main['meta']['source'][file])
            self.assertFalse(any(Path(f).suffix.lower() in {'.exe','.dll','.rgba','.sol'} for f in z.namelist()))
        parity=c.read(HERE/'D16parity.json.gz')
        self.assertEqual(parity['model'],self.main['model'])
        self.assertEqual(parity['shader'],self.shader)
        self.assertTrue(parity['alpha'])
        self.assertLessEqual(parity['fp32']['p99'],1e-5)
        self.assertLessEqual(parity['fp32']['peak'],5e-5)
        self.assertLessEqual(parity['rgb8']['peak'],1)

if __name__=='__main__':unittest.main()
