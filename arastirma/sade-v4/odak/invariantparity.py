"""The existing grouped harness does not call the out-of-group edge helper."""
from pathlib import Path
D=Path(__file__).resolve().parent
src=(D/'parity.py').read_text()
assert src.count('float pair_detail(')==1
src=src.replace('float pair_detail(','float v4_edge(')
src=src.replace('shader=args.shader)',"""shader=args.shader,base=HERE/'parity.py',basis=HERE/'invarianttrain.py',
                   coefficients=HERE/'evidence/invariantweights.json',limit=HERE/'echomodel.py')""")
exec(compile(src,__file__,'exec'))
