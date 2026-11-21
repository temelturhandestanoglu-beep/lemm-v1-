"""Negative only: reject a rehashed local R3 copy with impossible sub-group timing."""
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parent
r3 = root / 'simulation-native-r3'
script = root / 'lemmylevni-sim-finalfix/tests/game_simulation/report/build.py'
frozen = r3 / 'frozen-payload/ci/game-simulation/verify.py'
spec = importlib.util.spec_from_file_location('report_under_test', script)
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)
payload = json.loads((frozen.parent.parent / 'game-simulation-tools/payload-manifest.json').read_bytes())
verify = builder.load_verifier(frozen, builder.checked_bytes(frozen, payload['files']['verify.py']))['verify']

with TemporaryDirectory(prefix='r3-timing-rejection-only-') as tmp:
    tmp = Path(tmp)
    evidence = tmp/'evidence'
    shutil.copytree(r3/'evidence', evidence)
    smoke = evidence/'smoke'
    target = smoke/'early.jsonl'
    rows = [json.loads(line) for line in target.read_bytes().splitlines()]
    present = next(row for row in rows if row['event']=='present' and row['purpose']=='image' and row['one'])
    assert (present['t'], present['wrapperUs'], present['nativeUs']) == (384, 294, 293)
    present.update(wrapperUs=5000, nativeUs=4999)
    raw = b''.join(json.dumps(row,separators=(',',':')).encode()+b'\n' for row in rows)
    target.write_bytes(raw)
    manifest_path = smoke/'evidence.json'
    manifest = json.loads(manifest_path.read_bytes())
    manifest['files'][target.name] = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    manifest_path.write_text(json.dumps(manifest),encoding='utf-8')
    hosted_path = evidence/'smoke-verification.json'
    hosted = json.loads(hosted_path.read_bytes())
    hosted['evidenceSha256'] = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    hosted_path.write_text(json.dumps(hosted),encoding='utf-8')
    runner = json.loads((evidence/'runner.json').read_bytes())
    source_raw = (evidence/'native-source-manifest.json').read_bytes()
    assert builder.load_profile(evidence,'smoke',verify,runner,source_raw)[0]['localVerification']['cases'][0]['images']==2

    out = tmp/'must-not-publish'
    result = subprocess.run([
        sys.executable, '-B', str(script), '--evidence', str(evidence),
        '--native-verifier', str(frozen), '--out', str(out),
    ], capture_output=True, text=True)
    assert result.returncode == 1, result
    assert 'serial Present duration outside local event time: early chain B' in result.stderr, result
    assert not out.exists()
    print('Frozen exact receipt comparison accepted the test copy; the current offline audit rejected it:')
    print(result.stderr.strip())
    print('Report CLI exit 1; output directory absent.')
