import unittest
import dc_start as start


class Startup(unittest.TestCase):
    def test_balanced_order(self):
        orders=start.orders()
        self.assertEqual(len(orders),12)
        for position in range(3):
            for option in start.MODES:
                self.assertEqual(sum(order[position]==option for order in orders),4)
        self.assertTrue(all(set(order)==set(start.MODES) for order in orders))

    def test_include_preparation_and_refuse_invalid_measurements(self):
        frames=[{'direct':(0,100),'bytecode':(15,50),'states':(90,2)}]*12
        stats=start.stats(frames,'states')
        self.assertEqual(stats['total'],92)
        self.assertEqual(stats['call'],2)
        self.assertAlmostEqual(stats['total_change'], -8)
        for invalid in [frames[:-1],frames+[frames[0]],frames[1:]+[{}],
                        frames[1:]+[dict(frames[0],states=(0,0))]]:
            with self.assertRaises(ValueError):
                start.stats(invalid,'states')
