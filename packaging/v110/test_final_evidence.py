"""Finalization must reject absent/aliased commands, even with passing labels."""
import copy
import importlib.util
from pathlib import Path
import unittest

spec=importlib.util.spec_from_file_location('v110_final_evidence',Path(__file__).with_name('finalize.py'))
finalize=importlib.util.module_from_spec(spec);spec.loader.exec_module(finalize)

def require(condition,message):
    if not condition:raise RuntimeError(message)

class ActualCommandEvidence(unittest.TestCase):
    def test_r2_requires_actual_retired_model_upgrade_and_both_rollbacks(self):
        pins={'dlssnr-int4.bin':'a'*64,'dlssnr-small-experimental.bin':'b'*64}
        phases=['upgrade','rollback-upgrade','reupgrade','repeat','rollback-after-repeat',
                'reupgrade-after-repeat','repair-missing-runtime','uninstall']
        proof=dict(requested=True,applicable=True,executed=True,passed=True,case='upgrade-32',
                   additional_installer_commands=0,
                   input_files={name:dict(sha256=digest,bytes=1) for name,digest in pins.items()},
                   seeded_files={'dlssnr-amd/legacy104/'+name:digest for name,digest in pins.items()},
                   phases=[dict(name=name,restored=name.startswith('rollback-'),installed=name!='uninstall',
                                known_weights_verified=True,user_changed_preserved=True) for name in phases])
        report={'retired_model_cleanup':proof};receipt=copy.deepcopy(report)
        finalize.require_retired_upgrade(report,receipt,pins,require)
        bad=[]
        for field in ('requested','applicable','executed','passed'):
            changed=copy.deepcopy(proof);changed[field]=False;bad.append(changed)
        for values in ([],proof['phases'][:-1],proof['phases'][1:]+proof['phases'][:1]):
            changed=copy.deepcopy(proof);changed['phases']=values;bad.append(changed)
        changed=copy.deepcopy(proof);changed['phases'][1]['restored']=False;bad.append(changed)
        changed=copy.deepcopy(proof);changed['phases'][2]['user_changed_preserved']=False;bad.append(changed)
        changed=copy.deepcopy(proof);changed['input_files']['dlssnr-int4.bin']['sha256']='c'*64;bad.append(changed)
        changed=copy.deepcopy(proof);changed['seeded_files']={};bad.append(changed)
        for changed in bad:
            with self.subTest(proof=changed),self.assertRaises(RuntimeError):
                finalize.require_retired_upgrade({'retired_model_cleanup':changed},{'retired_model_cleanup':changed},pins,require)
        with self.assertRaises(RuntimeError):finalize.require_retired_upgrade(report,{},pins,require)

    def test_lifecycle_requires_every_real_phase_and_distinct_logs(self):
        scenarios=('fresh-native-small','fresh-native-layers','upgrade-compatibility','upgrade-x86-compatibility')
        rows=[]
        for scenario in scenarios:
            phases=(('baseline','install','repeat','rollback','reupgrade','repair','uninstall')
                    if scenario.startswith('upgrade') else ('install','repeat','repair','uninstall'))
            for phase in phases:
                name=scenario+'-'+phase
                rows.append(dict(name=name,exit_code=0,log=name+'.log'))
        record=dict(powershell_executed=True,commands=rows)
        self.assertEqual(len(rows),22)
        finalize.require_lifecycle_commands(record,scenarios,require)
        bad=[]
        for commands in ([],rows[:-1],rows+rows[-1:],rows[1:]+rows[:1]):
            bad.append(dict(powershell_executed=True,commands=commands))
        bad.append(dict(powershell_executed=False,commands=rows))
        failed=copy.deepcopy(record);failed['commands'][3]['exit_code']=1;bad.append(failed)
        aliased=copy.deepcopy(record);aliased['commands'][1]['log']=aliased['commands'][0]['log'];bad.append(aliased)
        for index,value in enumerate(bad):
            with self.subTest(mutation=index),self.assertRaises(RuntimeError):
                finalize.require_lifecycle_commands(value,scenarios,require)

    def test_matrix_receipt_cannot_omit_or_alias_logs(self):
        report=dict(commands=[dict(log='install.log'),dict(log='reject.log')],cases=[dict(name='one')])
        receipt=dict(commands=2,cases=1,logs=[dict(path='install.log'),dict(path='reject.log')])
        finalize.require_matrix_log_coverage(report,receipt,require)
        for logs in ([],receipt['logs'][:1],receipt['logs'][::-1],receipt['logs'][:1]*2):
            with self.subTest(logs=logs),self.assertRaises(RuntimeError):
                finalize.require_matrix_log_coverage(report,dict(receipt,logs=logs),require)
        with self.assertRaises(RuntimeError):
            finalize.require_matrix_log_coverage(dict(report,commands=[]),dict(receipt,logs=[],commands=0),require)

if __name__=='__main__':unittest.main()
