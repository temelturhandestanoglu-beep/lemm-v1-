#!/usr/bin/env python3
"""Build/check all three anchored NR colour stages with strict source provenance."""
import importlib.util
import sys
from pathlib import Path
path=Path(__file__).with_name('build-nr-source-detail-shader.py')
spec=importlib.util.spec_from_file_location('colour_guard_shader_build',path)
core=importlib.util.module_from_spec(spec);spec.loader.exec_module(core)
for entry in ('Tiles','Reduce','Apply'):
    core.NAMESPACE='NrColourGuard'+entry+'Shader'
    core.SOURCE_NAME='NrColourGuard.hlsl'
    core.HEADER_NAME=core.NAMESPACE+'.h'
    core.BYTECODE_NAME=core.NAMESPACE+'.cso'
    core.ENTRYPOINT=entry;core.FLAGS[3]=entry
    # Keep three independent reports/source closure evidence under --out.
    args=sys.argv[:];i=sys.argv.index('--out')+1
    sys.argv[i]=str(Path(args[i])/entry.lower())
    try:
        if core.main(): raise SystemExit(1)
    finally: sys.argv=args
