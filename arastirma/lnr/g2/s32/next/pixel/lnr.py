"""Run from g2."""
import os,sys,json
from pathlib import Path
base=Path(__file__).resolve().parent
sys.path[:0]=[str(base),str(base.parent),str(base.parents[1]),str(base.parents[2])]
for s in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS']:os.environ[s]='1'
if __name__=='__main__':
    import ptrain
    if sys.argv[1]=='continue':print(json.dumps(ptrain.advance('--one' in sys.argv),indent=2))
    else:raise ValueError('command')
