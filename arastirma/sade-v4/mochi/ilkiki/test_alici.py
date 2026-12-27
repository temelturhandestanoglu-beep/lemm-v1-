"""Small, standalone checks for alici.py using synthetic inputs only."""
import unittest

import numpy as np

from alici import repair


def scene(speed=5):
    raw = np.full((6, 40, 112, 3), (66, 62, 72), np.uint8)
    depth = np.full(raw.shape[:3], 0.75, np.float32)
    flow = np.zeros(raw.shape[:3] + (2,), np.float32)
    exposed = np.zeros(raw.shape[:3], np.uint8)
    left = 45
    width = 16
    for t in range(len(raw)):
        x = left + speed*t
        raw[t, 6:33, x:x+width] = (195, 202, 172)
        depth[t, 6:33, x:x+width] = 0.22
        if t:
            flow[t, 6:33, x:x+width, 0] = -speed
            for k in range(1, t+1):
                a = left + (t-k)*speed
                lo = a if speed > 0 else a+width+speed
                exposed[t, 6:33, lo:lo+abs(speed)] = k
    control = raw + np.array([5, 4, 6], np.uint8)
    v3 = control.copy()
    v3[exposed > 0] += 4  # known synthetic error retained past age two
    return raw, v3, flow, depth, exposed, control


class TestAlici(unittest.TestCase):
    def test_geometric_events_and_bounds(self):
        for speed in (3, -5, 7):
            raw, v3, flow, z, truth, control = scene(speed)
            initial = [a.copy() for a in (raw, v3, flow, z)]
            for depth in (None, z):
                out, changes = repair(raw, v3, flow, depth)
                d = out.astype(int)-v3
                use = changes != 0
                self.assertTrue(np.array_equal(use, (d != 0).any(axis=3)))
                self.assertTrue((changes[use] == truth[use]).all())
                self.assertTrue(set(np.unique(changes)) == {0, 1, 2})
                self.assertTrue(np.all(d[use] == -1))
                self.assertTrue((out[~use] == v3[~use]).all())
                for a, old in zip((raw, v3, flow, z), initial):
                    self.assertTrue(np.array_equal(a, old))

    def test_variable_wall_unchanged_without_error(self):
        raw, _, flow, z, truth, _ = scene()
        x = np.arange(raw.shape[2]) % 14
        raw = (raw + x[None, None, :, None]).astype(np.uint8)
        v3 = raw + np.array([3, 8, 5], np.uint8)
        out, age = repair(raw, v3, flow, z)
        self.assertFalse(age.any())
        self.assertTrue(np.array_equal(out, v3))

    def test_no_collision_and_invalid_guides(self):
        raw, v3, flow, z, _, _ = scene()
        for m, d in ((flow*0, None), (flow, z*0), (flow, 1-z),
                     (flow, z*np.nan), (flow*np.nan, z), (flow, z*2)):
            out, age = repair(raw, v3, m, d)
            self.assertFalse(age.any())
            self.assertTrue(np.array_equal(out, v3))

    def test_no_lookahead(self):
        raw, v3, flow, z, _, _ = scene()
        all_out, all_age = repair(raw, v3, flow, z)
        for t in range(1, len(raw)):
            out, age = repair(raw[:t], v3[:t], flow[:t], z[:t])
            self.assertTrue(np.array_equal(out, all_out[:t]))
            self.assertTrue(np.array_equal(age, all_age[:t]))

    def test_moving_object_protected_with_texture(self):
        raw, v3, flow, z, _, _ = scene()
        v3[z < 0.5] += 13
        out, age = repair(raw, v3, flow, z)
        self.assertFalse(age[z < 0.5].any())
        self.assertTrue(np.array_equal(out[z < 0.5], v3[z < 0.5]))

    def test_ridge_veto_and_clipping(self):
        raw, v3, flow, z, truth, _ = scene()
        bg = z[ :, 20] > 0.5
        raw[:, 20][bg] += 12
        v3[:, 20][bg] += 12
        solid = (truth > 0)
        solid[:, :25] = False
        v3[..., 2][solid] = 255
        v3[..., :2][solid] = 0
        out, age = repair(raw, v3, flow, z)
        self.assertFalse(age[:, 20].any())
        self.assertFalse(age[solid].any())

    def test_cut(self):
        raw, v3, flow, z, _, _ = scene()
        raw[1:] = 255 - raw[1:]
        _, age = repair(raw, v3, flow, z)
        self.assertFalse(age[1].any())





class TestDepthSwitch(unittest.TestCase):
    def test_select_only_newly_visible_two_frames(self):
        from select_depth import switch
        for n in (-5, 3, 8):
            raw, base, flow, z, truth, _ = scene(n)
            result, age = switch(raw, base, base-1, flow, z)
            np.testing.assert_array_equal(age,np.where(truth<=2,truth,0))
            np.testing.assert_array_equal(result, base - (age!=0)[...,None])
            for end in range(1,len(z)):
                short,a = switch(raw[:end], base[:end], (base-1)[:end],flow[:end],z[:end])
                np.testing.assert_array_equal(short,result[:end])
                np.testing.assert_array_equal(a,age[:end])

    def test_cut_depth_and_invalid(self):
        from select_depth import switch
        raw, v3, flow, z, _, _ = scene()
        for bad, bad_z in ((flow*np.nan,z), (flow,z*np.nan), (flow,z*0), (flow,1-z)):
            out, age = switch(raw, v3, v3+1, bad, bad_z)
            self.assertFalse(age.any())
            np.testing.assert_array_equal(out,v3)


if __name__ == '__main__':
    unittest.main()
