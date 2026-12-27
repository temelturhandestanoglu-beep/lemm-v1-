"""Same raw and discrete checks as the residual group. Only the source and names differ."""
import runpy,sys,json,tempfile
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import residualparity as harness
import recoverymodel as model
NAMES=('reclaim','settle','hinge','balance')
def main():
    body=(D/'residualparity.py').read_text()
    for src,tgt in [('residualmodel','recoverymodel'),('residualshader','recoveryshader'),
        ('("flux", "orient", "split", "equal")',repr(NAMES)),('parity_residual.json','parity_recovery.json'),
        ('residualweights=HERE/', 'base_model=HERE/"residualmodel.py",base_shader=HERE/"residualshader.py",base_test=HERE/"residualparity.py",residualweights=HERE/')]:
        assert src in body
        body=body.replace(src,tgt)
    exec(compile(body,__file__,'exec'),dict(__file__=__file__,__name__='__main__'))
if __name__=='__main__':main()
