from pathlib import Path
from unittest.mock import patch
import tempfile,unittest,json
import installer as i
class Safety(unittest.TestCase):
    def test_unowned(self):
        i.WORK.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=i.WORK) as tmp:
            live=Path(tmp)
            for f in i.NAMES:(live/f).write_bytes(b'packaged')
            record=dict(owner='LNR-G2-local-v1',source=i.source_id(),directory_inode=live.stat().st_ino,
                        files={n:i.sha(live/n) for n in i.NAMES})
            (live/'owner.json').write_text(json.dumps(record))
            i.audit(live,False)
            (live/'foreign').write_bytes(b'user')
            with self.assertRaises(ValueError):i.audit(live,False)
            (live/'foreign').unlink()
            (live/'fast.g2').write_bytes(b'late edit')
            with self.assertRaises(ValueError):i.audit(live,False)
            self.assertEqual((live/'fast.g2').read_bytes(),b'late edit')
    def test_private(self):
        for p in [Path('/'),i.WORK/'../outside']:
            with self.assertRaises(ValueError):i.deps.private(p)
    def test_diagnostic_waits_for_final_toggle(self):
        with patch('trials.run') as run:
            i.diagnose('binary','model',Path('folder'),'display','F2','map-easy/fence')
        self.assertGreaterEqual(run.call_args.kwargs['minimum'],65)
        self.assertEqual(run.call_args.kwargs['key'],'F2')
        self.assertEqual(run.call_args.kwargs['level'],'map-easy/fence')
    def test_ready_package_allows_independent_readers_only(self):
        with i.locked(False),patch.object(i,'LIVE') as path,patch.object(i,'audit',return_value={'read':True}):
            path.exists.return_value=True
            self.assertEqual(i.prepare(offline=True),{'read':True})
            with self.assertRaises(BlockingIOError):i.rollback()
