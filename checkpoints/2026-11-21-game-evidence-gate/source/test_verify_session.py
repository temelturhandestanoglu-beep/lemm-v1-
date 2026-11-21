import importlib.util
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

spec=importlib.util.spec_from_file_location('gate',Path(__file__).with_name('verify_session.py'))
gate=importlib.util.module_from_spec(spec);spec.loader.exec_module(gate)


def sample(provider=8):
    t={k:0 for k in gate.REQUIRED if k not in ('kilavuz_nedenleri','bitiste_eski')}
    t.update(kilavuz_nedenleri=[0]*13,bitiste_eski=False)
    t.update(kaydedilen_kare=500,kabul_edilen_present=500,fg_istendi=500,saglayici_maskesi=provider)
    if provider==8: t.update(daniel_istendi=500,daniel_degerlendirme_basarili=500)
    if provider==4: t.update(xefg_coklu=500)
    if provider==2: t.update(anr_benzersiz_hiz_gozlemi=10)
    return {'sema':gate.SCHEMA,'toplamlar':t,'durum':'Bitti','sure_ms':65000,'kapsam_eksikleri':[]}

class FailClosed(unittest.TestCase):
    def test_invalid(self):
        self.assertFalse(gate.check({})['input_schema_valid'])
        self.assertFalse(gate.check({'sema':gate.SCHEMA})['input_schema_valid'])
        a=sample();a['toplamlar'].pop('daniel_istendi');self.assertFalse(gate.check(a)['input_schema_valid'])
    def test_daniel_api_success_does_not_mean_gpu_success(self):
        r=gate.check(sample(8));self.assertTrue(r['session_telemetry_usable'])
        self.assertEqual(r['provider_evidence']['Daniel'],'ngx_evaluate_success_only')
        self.assertFalse(r['features_accepted'])
        self.assertFalse(r['actual_generated_and_displayed_frames_verified'])
        self.assertFalse(r['product_release_authorized'])
    def test_sdk_counters_still_no_physical_display(self):
        a=sample(8);a['toplamlar']['daniel_uretim_gozlemi']=4;a['toplamlar']['daniel_sunum_gozlemi']=4
        self.assertFalse(gate.check(a)['actual_generated_and_displayed_frames_verified'])
    def test_xefg_and_anr_not_misrepresented(self):
        for provider, name in ((4,'XeFG'),(2,'ANR')):
            r=gate.check(sample(provider));self.assertTrue(r['session_telemetry_usable'])
            self.assertNotEqual(r['provider_evidence'][name],'unknown')
            self.assertFalse(r['features_accepted']);self.assertFalse(r['product_release_authorized'])
    def test_partial_broken_and_mixed(self):
        for change in ('short','interrupted','missing','mixed','clock','counter'):
            a=sample()
            if change=='short':a['sure_ms']=500
            if change=='interrupted':a['durum']='Yarıda kesildi'
            if change=='missing':a['toplamlar'].pop('saat_hatasi')
            if change=='mixed':a['toplamlar']['saglayici_maskesi']=12
            if change=='clock':a['toplamlar']['saat_hatasi']=1
            if change=='counter':a['toplamlar']['kabul_edilen_present']=600
            self.assertFalse(gate.check(a)['session_telemetry_usable'],change)
    def test_boolean_counters_rejected(self):
        a=sample();a['toplamlar']['kaydedilen_kare']=True
        self.assertFalse(gate.check(a)['input_schema_valid'])
        b=sample();b['toplamlar']['bitiste_eski']=1
        self.assertFalse(gate.check(b)['input_schema_valid'])
    @unittest.skipUnless(shutil.which('c++'), 'C++ compiler unavailable')
    def test_actual_product_report_json_schema(self):
        # The program calls real GameTestJson() compiled from the untouched
        # tracked production headers, rather than hand-inventing JSON types.
        project_root=Path(__file__).resolve().parents[2]
        fixture=Path(__file__).with_name('real_report_fixture.cpp')
        with tempfile.TemporaryDirectory() as temp:
            binary=Path(temp)/'real-report'
            command=['c++','-std=c++20','-O1','-Wall','-Wextra','-Werror',
                     '-I'+str(project_root),'-I'+str(project_root/'OptiScaler'),
                     str(fixture),'-o',str(binary)]
            subprocess.run(command,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=40)
            for name in ('xefg','daniel'):
                with self.subTest(provider=name):
                    p=subprocess.run([str(binary),name],check=True,capture_output=True,text=True,timeout=5)
                    product_report=json.loads(p.stdout)
                    r=gate.check(product_report)
                    self.assertTrue(r['input_schema_valid'],r['errors'])
                    self.assertEqual(r['session_telemetry_usable'],name=='xefg')
                    self.assertFalse(r['actual_generated_and_displayed_frames_verified'])
                    self.assertFalse(r['product_release_authorized'])

    def test_f5_ready_does_not_claim_gpu(self):
        a=sample(4);a['toplamlar'].update(f5_istendi=500,kilavuz_bilinen=500)
        a['toplamlar']['kilavuz_nedenleri'][12]=500
        r=gate.check(a)
        self.assertTrue(any('F5 guide Ready' in s for s in r['observations']))
        self.assertFalse(r['features_accepted'])

if __name__=='__main__':unittest.main(verbosity=2)
