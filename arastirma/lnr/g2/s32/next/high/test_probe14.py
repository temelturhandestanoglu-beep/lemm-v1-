"""V14 keeps the same full-frame meter contract. A 96x96-only input is invalid."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np

if __package__:
    from . import high_probe14 as h
else:
    import high_probe14 as h


class Coverage(unittest.TestCase):
    def test_full_input(self):
        for version in (13,14):
            with self.assertRaisesRegex(ValueError,"cropped"):
                h.panel(None,None,None,version)
            with patch.object(h.global_panel,"measure",return_value=(0,.25)) as m:
                x=np.zeros((120,188,4),dtype="u1")
                y=x.copy()
                self.assertEqual(h.scene_check("root",x,y,version),(0,.25))
                m.assert_called_once_with("root",x,y)
        with self.assertRaises(ValueError):
            h.scene_check(None,None,None,15)

    def test_private_display_and_defaults(self):
        self.assertNotIn("XDefaultRootWindow",h.PRIVATE)
        self.assertIn("XGetImage(display,info.x11.window",h.PRIVATE)
        self.assertEqual(h.PLAN,[("skip",2560),("recover",2560),("late",1920),("safe",1920),("recover",1920),("safe",2560)])
        with self.assertRaisesRegex(ValueError,"Xvfb"):
            h.launch(Path("/private"),None,{"XAUTHORITY":"/other/file"},1920,"safe")

    def test_lock(self):
        import contextlib
        from types import SimpleNamespace
        attempts=[]
        @contextlib.contextmanager
        def acquire():
            attempts.append("try")
            if len(attempts)==1:
                raise BlockingIOError("busy")
            try:
                yield
            finally:
                attempts.append("done")
        with patch.object(h.time,"sleep") as sleep:
            with h.locked(SimpleNamespace(exclusive=acquire)):
                attempts.append("entered")
            sleep.assert_called_once_with(1)
        self.assertEqual(attempts,["try","try","entered","done"])

    def test_body_not_retried(self):
        import contextlib
        from types import SimpleNamespace
        attempts=[]
        with self.assertRaisesRegex(BlockingIOError,"inside"):
            with h.locked(SimpleNamespace(exclusive=contextlib.nullcontext)):
                attempts.append("started")
                raise BlockingIOError("inside")
        self.assertEqual(attempts,["started"])
