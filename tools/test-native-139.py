#!/usr/bin/env python3
"""Compile and run the historical portable native CPU fixtures."""
import os, subprocess, tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
names=['log_nonblocking','nr_continuity','nr_local_confidence','nr_resource_lifetime','nr_transient_guard','kane_chain_routing','frame_provenance_tests','frame_pacing_tests','vram_pressure_tests','nr_exposure_tests','nr_layers_tests','nr_capture_contract_tests','nr_optimized_baseline136']
failed=[]
with tempfile.TemporaryDirectory() as tmp:
 for name in names:
  exe=Path(tmp)/name
  cmd=[os.environ.get('CXX','g++'),'-std=c++20','-O2','-pthread','-Iexternal/spdlog/include',f'tests/{name}.cpp','-o',str(exe)]
  result=subprocess.run(cmd,cwd=root)
  if result.returncode==0: result=subprocess.run([str(exe)],cwd=root)
  print(name, result.returncode,flush=True)
  if result.returncode: failed.append(name)
if failed: raise SystemExit('Failed: '+', '.join(failed))
