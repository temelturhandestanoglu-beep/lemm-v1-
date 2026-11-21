# Lemmylevni 2.2 W1 native Windows checkpoint

Four positive cases passed and two deliberate unsafe-delete variants produced the exact expected failure. This preserves the complete first-attempt Windows job log and source membership proof.

- CI: `6736a8bb277af516da354fbc0ab376f716341bdc`
- Product: `6746634143d6690866a6d5a352a854d1686fe65a`
- [Run 44952755117](https://github.com/temelturhandestanoglu-beep/lemm-v1-/actions/runs/44952755117), job136994076369, success.
- Full log1,073,360 bytes; SHA256 `7c77912a96704c999cefd1286a328dc5abf7c438f109a164c1e184641db31430`.
- Restored evidence:83 files,1,896,678 bytes, independently replayed. See `VALIDATION.json` and `NATIVE_REVIEW.md`.
- Pending-work proof used the unchanged2000ms production bound. Serious D3D12 counters and device-removal reason were0 in all6runs.
- Every native MSVC build emitted one C4458 shadowing warning; compilation was successful, not warning-free.

`job.log.gz.b64` is Base64 of deterministic gzip containing the original job log. Decode, verify its SHA256, then use `ci/nr-idle-22-w1/evidence.py restore` and `check_results.py --ci-head 6736a8bb277af516da354fbc0ab376f716341bdc --replay` from this checkout. Those scripts and all exact input snapshots are inherited from the CI parent.

```python
import base64, gzip, hashlib
from pathlib import Path
folder = Path('checkpoints/2026-11-21-native-idle-22-w1')
raw = gzip.decompress(base64.b64decode((folder / 'job.log.gz.b64').read_text().strip(), validate=True))
assert hashlib.sha256(raw).hexdigest() == '7c77912a96704c999cefd1286a328dc5abf7c438f109a164c1e184641db31430'
Path('w1-job.log').write_bytes(raw)
```

```sh
python -B ci/nr-idle-22-w1/evidence.py restore w1-job.log w1-restored
python -B ci/nr-idle-22-w1/check_results.py w1-restored --ci-head 6736a8bb277af516da354fbc0ab376f716341bdc --replay
```

Selected exact production bodies ran with actual Windows D3D12 WARP objects. Host/session shells, private neural/Vulkan completion, destructor and module token are controlled seams. Physical GPU/game output, full DLL unloading and physical VRAM reclamation remain unmeasured. Product candidate.1 remains unchanged.
