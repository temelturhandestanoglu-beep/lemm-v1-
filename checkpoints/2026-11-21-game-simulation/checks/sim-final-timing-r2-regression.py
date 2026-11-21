"""Exercise a rehashed copy of the real R2 early trace. Never modify evidence."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile

root = Path(__file__).resolve().parent
fixture = root / "simulation-native-r2"
smoke = fixture / "evidence/smoke"
raw_name = "early.jsonl"
manifest = json.loads((smoke / "evidence.json").read_bytes())

def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

current = load(root / "lemmylevni-sim-finalfix/tests/game_simulation/native/verify.py", "current")
old = load(fixture / "frozen-payload/ci/game-simulation/verify.py", "frozen_r2")
original = current.read_trace(smoke / raw_name, manifest["files"][raw_name]["sha256"])
pid = manifest["cases"][0]["pid"]
assert current.Oracle("early", original, smoke, pid).run()["images"] == 2
assert original[0]["pid"] == pid
changed = list(original)
i = next(i for i, row in enumerate(changed)
         if row["event"] == "present" and row["purpose"] == "image" and row["chain"] == "B" and row["one"])
assert (changed[i]["t"], changed[i]["wrapperUs"], changed[i]["nativeUs"]) == (420, 227, 226)
assert next(row["endUs"] for row in changed if row["event"] == "group") == 420381
changed[i] = dict(changed[i], wrapperUs=20000, nativeUs=19999)
raw = b''.join(json.dumps(row, separators=(',', ':')).encode() + b'\n' for row in changed)
with tempfile.TemporaryDirectory(prefix="r2-impossible-present-unit-") as tmp:
    path = Path(tmp) / raw_name
    path.write_bytes(raw)
    rehashed = current.read_trace(path, hashlib.sha256(raw).hexdigest())
    assert old.Oracle("early", rehashed, smoke, pid).run()["images"] == 2
    try:
        current.Oracle("early", rehashed, smoke, pid).run()
    except ValueError as error:
        assert "serial Present duration outside local event time" in str(error), error
        print("Real R2 original accepted; rehashed impossible duration rejected:", error)
    else:
        raise AssertionError("current oracle accepted the rehashed impossible R2 duration")
