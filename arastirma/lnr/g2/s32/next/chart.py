"""Change only the support estimator, then train a matched new pair on native data."""
import radiance as r
from train import digest,record,write
from projection import Projected

def lift(name='r42',parent='r39'):
    p=r.HERE/'models'/(parent+'.lnr')
    m=Projected()
    m.load_state_dict(r.load(p).state_dict())
    raw=r.encode(m)
    if raw[8:]!=p.read_bytes()[8:]:raise ValueError('weights changed')
    out=r.WORK/'projection'
    out.mkdir(exist_ok=True)
    path=out/(name+'.lnr')
    if path.exists():raise FileExistsError(path)
    write(path,raw)
    record(path.with_suffix('.json'),dict(name=name,version=14,parent=digest(p.read_bytes()),
        steps=0,sha256=digest(raw),coefficients_unchanged=True,constant=.12,
        source=digest((r.HERE/'projection.py').read_bytes())))
if __name__=='__main__':lift()
