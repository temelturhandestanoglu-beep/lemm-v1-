"""Compiler stdout, graph coverage and payload must agree before a cache is accepted."""
import unittest
import outcome


def result(split):
    keys = [(b'variant'+str(i).encode(),1) for i in range(7)]
    if split:
        keys[-1] = (b'shared',1)
    refs = [(k,1,bytes([i % 4])) for i,(k,_) in enumerate(keys)]
    blobs = [(bytes([i]),kind,b'compiled') for i in range(4) for kind in range(2)]
    return [f'Create State Object: {len(keys)} (0 failed)',keys,refs,blobs]


class Outcome(unittest.TestCase):
    def test_explicit_device_rejection_only(self):
        message=('Partial graphics programs are not supported on this device. '
                 'PartialGraphicsProgramsTier needs to be D3D12_PARTIAL_GRAPHICS_PROGRAMS_TIER_1_0.\n'
                 'Create State Object: 0 (13 failed)')
        self.assertTrue(outcome.unsupported(message,[],[],[]))
        self.assertFalse(outcome.complete(message,[],[],[],split=True))
        self.assertFalse(outcome.unsupported(message,[],[],[b'partial']))
        self.assertFalse(outcome.unsupported('Create State Object: 0 (13 failed)',[],[],[]))

    def test_seven_groups_four_keys(self):
        self.assertTrue(outcome.complete(*result(False),split=False))
        self.assertTrue(outcome.complete(*result(True),split=True))
        self.assertFalse(outcome.complete(*result(False),split=True))

    def test_zero_failures_not_enough(self):
        for index in (1,2,3):
            samples=result(False)
            samples[index].pop()
            self.assertFalse(outcome.complete(*samples,split=False))
        self.assertFalse(outcome.complete('Create State Object: 0 (13 failed)', [],[],[],split=True))

    def test_wrong_versions_keys_missing_values_duplicates(self):
        for index,first in [(1,(b'variant0',0)),(1,(b'variant1',1)),
                            (2,(b'variant0',1,b'unknown')),(3,(b'\0',0,b'')),
                            (3,(b'\0',1,b'copy'))]:
            samples=result(False)
            samples[index][0]=first
            self.assertFalse(outcome.complete(*samples,split=False))
        samples=result(False)
        samples[0]+='\nCreate State Object: 0 (1 failed)'
        self.assertFalse(outcome.complete(*samples,split=False))
