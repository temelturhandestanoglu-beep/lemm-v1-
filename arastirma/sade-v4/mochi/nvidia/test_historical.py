"""Independent scalar checks and synthetic controls, without opening the original PNGs."""
import json
import math
import unittest

import numpy as np

import historical as h


class ColourTests(unittest.TestCase):
    def test_srgb_white_black_and_red(self):
        x=np.array([[0,0,0],[255,255,255],[255,0,0]],dtype=np.uint8)
        l,a,b=h.lab(x)
        np.testing.assert_allclose((l[0],a[0],b[0]),0,atol=1e-8)
        np.testing.assert_allclose((l[1],a[1],b[1]),(100,0,0),atol=1e-8)
        np.testing.assert_allclose((l[2],a[2],b[2]),(53.2408,80.0925,67.2032),atol=1e-3)

    def test_sharma_wu_dalal(self):
        # Sharma, Wu, Dalal (2005), CIEDE2000 supplementary test pairs.
        checks=(
            ((50,2.6772,-79.7751),(50,0,-82.7485),2.0425),
            ((50,3.1571,-77.2803),(50,0,-82.7485),2.8615),
            ((50,2.8361,-74.0200),(50,0,-82.7485),3.4412),
            ((50,0,0),(50,-1,2),2.3669),
            ((50,2.49,-.001),(50,-2.49,.0009),7.1792),
            ((50,2.49,-.001),(50,-2.49,.0011),7.2195),
            ((50,-.001,2.49),(50,.0011,-2.49),4.7461),
            ((50,2.5,0),(50,0,-2.5),4.3065),
            ((60.2574,-34.0099,36.2677),(60.4626,-34.1751,39.4387),1.2644))
        a,b,expected=zip(*checks)
        x,y=np.array(a).T,np.array(b).T
        np.testing.assert_allclose(h.cie00(x,y),expected,atol=.000051,rtol=0)
        np.testing.assert_allclose(h.cie00(x,y),h.cie00(y,x),atol=1e-11)
        np.testing.assert_array_equal(h.cie00(x,x),0)

    def test_colour_peak_signed_bias(self):
        a=np.full((57,43,3),56,np.uint8)
        b=a.copy()
        b[49,13]=[157,155,155]
        info,de=h.colours(a,b)
        self.assertEqual(info['peak_xy'],[13,49])
        self.assertGreater(info['lightness_bias'],0)
        self.assertGreater(info['chroma_bias'],0)
        self.assertEqual(np.count_nonzero(de),1)


class StructuralTests(unittest.TestCase):
    def test_identical_and_odd_crop(self):
        x=np.random.default_rng(10).random((187,203))*255
        r,m=h.multi(x,x.copy())
        self.assertEqual((r['ssim'],r['ms_ssim']),(1,1))
        self.assertEqual(r['levels'][-1]['shape'],[11,12])
        self.assertEqual(m[0].shape,(177,193))
        self.assertEqual(h.shrink(x)[0,0],x[:2,:2].mean())

    def test_constant_level(self):
        x=np.full((177,201),30.)
        y=x+20
        r,_=h.multi(x,y)
        same=(2*30*50+h.C1)/(30**2+50**2+h.C1)
        self.assertAlmostEqual(r['ssim'],same,places=8)
        self.assertAlmostEqual(r['ms_ssim'],same**h.WEIGHTS[-1],places=8)

    def test_gaussian_strip_boundary(self):
        x=np.random.default_rng(31).uniform(0,255,(117,211))
        y=x*.9+10
        _,(ss,sa,sb)=h.windows(x,y,True)
        support=np.arange(-5,6)
        w=np.exp(-support**2/(2*1.5**2))
        w=np.outer(w,w)/(w.sum()**2)
        for i in (0,95,96,106):
            a=x[i:i+11,4:15]
            b=y[i:i+11,4:15]
            p,q=np.sum(w*a),np.sum(w*b)
            var_a,var_b=np.sum(w*(a-p)**2),np.sum(w*(b-q)**2)
            cov=np.sum(w*(a-p)*(b-q))
            score=(2*p*q+h.C1)/(p*p+q*q+h.C1)*(2*cov+h.C2)/(var_a+var_b+h.C2)
            self.assertAlmostEqual(ss[i,4],score,places=10)
            self.assertAlmostEqual(sa[i,4],math.sqrt(var_a),places=10)
            self.assertAlmostEqual(sb[i,4],math.sqrt(var_b),places=10)

    def test_edges_count_and_orientation(self):
        x=np.zeros((257,12))
        x[128:]=15
        out=h.edges(x,20-x)
        self.assertEqual(out['pairs'],257*11+256*12)
        self.assertEqual((out['strong'],out['weak'],out['reversed']),(12,0,12))

    def test_tiles_and_short_windows(self):
        x=np.zeros((64,96))
        x[32:,64:]=128
        a=np.repeat((x*0).astype('u1')[...,None],3,axis=-1)
        b=np.repeat(x.astype('u1')[...,None],3,axis=-1)
        ref,_=h.reference()
        _,maps=h.windows(np.zeros_like(x),x,True)
        tiles=h.worst_tiles(ref,a,b,np.zeros_like(x),x,x,maps,ref.tiles(a,b,32))
        for metric in ('mae','ssim','colour'):
            self.assertEqual(tiles['extremes'][metric]['xywh'],[64,32,32,32])
        with self.assertRaises(ValueError):
            h.multi(x,x)
        with self.assertRaises(ValueError):
            h.tiled(x,13)

    def test_failure_on_bad_historical_numbers(self):
        a=np.zeros((16,16,3),'u1')
        b=np.full_like(a,2)
        ref,_=h.reference()
        x,y=h.luma(a),h.luma(b)
        _,maps=h.windows(x,y,True)
        expected=ref.metrics(a,b)
        args=(ref,a,b,x,y,y-x,maps,(0,0,16,16))
        self.assertEqual(h.describe(*args,expected)['absolute_sum'],16*16*3*2)
        with self.assertRaises(ValueError):
            h.describe(*args,dict(expected,mae=3))


class RecordTests(unittest.TestCase):
    def test_pins_and_scope(self):
        ref,old=h.reference()
        self.assertEqual(len(ref.PINS),8)
        self.assertEqual(set(old['pairs']),{'Small1080','Silver1080','Small1440','Silver1440'})
        self.assertEqual(old['method'],'single')
        self.assertEqual(old['reference'],'NGX')

    def test_record(self):
        data=json.loads((h.HERE/'historical.json').read_text())
        ref,old=h.reference()
        self.assertEqual(data['inputs'],ref.PINS)
        self.assertEqual(data['sources']['historical.py'],h.sha(h.HERE/'historical.py'))
        self.assertEqual(set(data['pairs']),set(old['pairs']))
        for k,out in data['pairs'].items():
            self.assertEqual(out['tiles']['previous'],old['pairs'][k]['tiles'])
            self.assertEqual(out['tiles']['previous']['count'],3600)
            self.assertEqual(len(out['structure']['levels']),5)
            self.assertEqual(out['colour']['de00_mean'],out['full']['de00_mean'])
            self.assertEqual(set(out['regions']),set(ref.REGIONS))
            for name,region in dict(full=out['full'],**out['regions']).items():
                x,y,w,hh=region['xywh']
                self.assertEqual(region['edges']['pairs'],(w-1)*hh+w*(hh-1))
                for metric in ('mae','psnr_db'):
                    self.assertEqual(ref.num(region[metric]),old['pairs'][k][name][metric])
                self.assertAlmostEqual(region['mae'],region['absolute_sum']/(w*hh*3),places=8)
                self.assertAlmostEqual(region['psnr_db'],10*math.log10(255**2*w*hh*3/region['squared_sum']),places=8)


if __name__=='__main__':
    unittest.main()
