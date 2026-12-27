"""Generate independent shaders from the frozen expression order with exact zero terms removed."""
import hashlib
from pathlib import Path
D=Path(__file__).resolve().parent
src=(D/'bandshader.py').read_bytes()
assert hashlib.sha256(src).hexdigest()=='1f04422e939a0fb4851a6a749e7df84b55cb2d28c83d08eca70a2933d7bbc535'
assert src.count(b'bandplan.py')==1
exec(compile(src.replace(b'bandplan.py',b'nullplan.py'),__file__,'exec'))
