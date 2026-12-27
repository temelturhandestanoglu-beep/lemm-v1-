"""Check the original Prism and Bough measurements in the Orchard extension."""
from pathlib import Path
import runpy
from types import SimpleNamespace

D = Path(__file__).resolve().parent
A = SimpleNamespace(**runpy.run_path(str(D/"test_orchardlattice.py")))
c = SimpleNamespace(**runpy.run_path(str(D/"orchardprism.py")))
prior = SimpleNamespace(**runpy.run_path(str(D/"test_prism.py")))
api = A.setup(c,prior,c.B,"ORCHARDPRISM.md")
globals().update(vars(api))

if __name__=="__main__":
    A.main(api)
