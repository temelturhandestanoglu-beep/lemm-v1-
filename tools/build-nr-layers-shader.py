#!/usr/bin/env python3
"""Aynı kareye ait doğrulanmış HUDless katman birleştirme shader'ını üretir."""
import importlib.util
from pathlib import Path
path=Path(__file__).with_name('build-nr-source-detail-shader.py')
spec=importlib.util.spec_from_file_location('layer_shader_build',path)
core=importlib.util.module_from_spec(spec);spec.loader.exec_module(core)
core.NAMESPACE='NrLayersShader';core.SOURCE_NAME='NrLayers.hlsl'
core.HEADER_NAME='NrLayersShader.h';core.BYTECODE_NAME='NrLayers.cso';core.ENTRYPOINT='CSMain'
core.FLAGS[3]='CSMain'
if __name__=='__main__':core.main()
