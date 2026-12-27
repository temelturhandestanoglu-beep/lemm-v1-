"""Identical forward estimator to fitmodel, with spatial and temporal training."""
from pathlib import Path
import json, runpy
D=Path(__file__).resolve().parent
private=runpy.run_path(str(D/'fitmodel.py'))
pic,batch=private['pic'],private['batch']
# The dictionary belongs only to this specific runpy instance.
private['WEIGHTS'].clear()
private['WEIGHTS'].update(json.loads((D/'evidence/gradweights.json').read_text()))
