"""Small fixture-contract tests; no package/model copies or installer execution."""
import errno
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('mochi110_lifecycle',Path(__file__).with_name('test_mochi_lifecycle.py'))
lifecycle=importlib.util.module_from_spec(spec);spec.loader.exec_module(lifecycle)


class LifecycleInputs(unittest.TestCase):
    def test_first_normalization_preserves_all_unmanaged_bytes(self):
        before=(b'; comment\r\n[DlssNr]\r\nEnabled=false\r\nMochizukiRenoIntensity=1.125\r\n'
                b'[FrameGen]\r\nEnabled=true\r\n[Plugins]\r\nPath=auto\r\nLoadAsiPlugins=auto\r\n'
                b'[Mochi110User]\r\nKeep=exact bytes; protected\r\n')
        after=before.replace(b'Enabled=false',b'Enabled=true').replace(b'Enabled=true\r\n[Plugins]',b'Enabled=false\r\n[Plugins]')
        after=after.replace(b'Path=auto',b'Path=OptiScaler/plugins').replace(b'LoadAsiPlugins=auto',b'LoadAsiPlugins=true')
        after=after.replace(b'[FrameGen]',b'H024ProfileVersion=1\r\n[FrameGen]')
        self.assertEqual(lifecycle.profile_user_bytes(before),lifecycle.profile_user_bytes(after))
        for changed in (after.replace(b'1.125',b'1.0'),after.replace(b'exact bytes',b'changed'),after.replace(b'; comment',b'; lost')):
            self.assertNotEqual(lifecycle.profile_user_bytes(before),lifecycle.profile_user_bytes(changed))

    def test_model_pools_keep_the_original_multifamily_coverage(self):
        small={'dlssnr-amd/'+name for name in ('CC_SMALL_FP8.bin','CC_SMALL_FP8_OPTIMIZED.bin',
            'CC_SMALL_FP8_OPTIMIZED_INT4.bin','CC_SMALL_FP8_OPTIMIZED_INT4_SINK.bin',
            'legacy104/dlssnr-small.bin','legacy104/dlssnr-small-experimental.bin')}
        silver={'dlssnr-amd/'+name for name in ('CC_SILVER_AARDWOLD.bin','CC_SILVER_AARDWOLD_OPTIMIZED.bin',
            'CC_SILVER_AARDWOLD_OPTIMIZED_INT4.bin','legacy104/dlssnr.bin','legacy104/dlssnr-int4.bin')}
        pins={name:'pin' for name in small|silver}
        self.assertEqual(set(lifecycle.scenario_models('fresh-native-small',pins)),small)
        self.assertEqual(set(lifecycle.scenario_models('fresh-native-layers',pins)),small|silver)
        for name in ('upgrade-compatibility','upgrade-x86-compatibility'):
            self.assertEqual(set(lifecycle.scenario_models(name,pins)),silver)
            self.assertEqual(lifecycle.expected_selection(name),('compatibility',{'dlssnr-amd/CC_SILVER_AARDWOLD.bin'}))
        adapter,required=lifecycle.expected_selection('fresh-native-layers')
        self.assertEqual(adapter,'native');self.assertEqual(len(required),4)
        self.assertIn('dlssnr-amd/CC_SILVER_AARDWOLD_OPTIMIZED_INT4.bin',required)

    def test_budget_tracks_real_snapshot_sizes(self):
        margin=32*1024*1024
        self.assertEqual(lifecycle.transaction_budget(100,200,True),(400+margin,600+margin))
        self.assertEqual(lifecycle.transaction_budget(100,200,False),(200+margin,300+margin))
        self.assertEqual(lifecycle.transaction_budget(200,100,False),(200+margin,300+margin))

    def test_cross_filesystem_inputs_copy_only_on_exdev(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);source=root/'source';source.write_bytes(b'verified fixture bytes')
            with patch.object(lifecycle.os,'link',side_effect=OSError(errno.EXDEV,'different device')):
                lifecycle.link_or_copy(source,root/'nested/target')
            self.assertEqual(source.read_bytes(),(root/'nested/target').read_bytes())
            with patch.object(lifecycle.os,'link',side_effect=OSError(errno.EACCES,'denied')):
                with self.assertRaises(OSError):lifecycle.link_or_copy(source,root/'must-not-copy')
            self.assertFalse((root/'must-not-copy').exists())


if __name__=='__main__':unittest.main(verbosity=2)
