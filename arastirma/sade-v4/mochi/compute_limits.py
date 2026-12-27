"""Specialize a Wave32 source tree for the measured graph allocations."""
from pathlib import Path
import json
import sys
from mesa32 import ensure, replace, sha, L, SRC

SCREEN = L+'lp_screen.c'
ORIGINAL = 'a31224221b4eb4265f51daedd162bd832f882b03b16de319cd04f13c717bf9f8'

def extend(tree, pins):
    ensure(tree.name == 'mesa-25.2.8' and not tree.is_relative_to('/usr'), 'private source')
    ensure(set(pins) == set(SRC), 'missing wave32 sources')
    for name, digest in pins.items():
        ensure(sha((tree/name).read_bytes()) == digest, name)
    f = tree / SCREEN
    ensure(f.resolve() == f and sha(f.read_bytes()) == ORIGINAL, SCREEN)
    # lp_state_cs.c allocates per workgroup from req_local_mem. lvp_descriptor_set.c
    # passes buffer->bo->width0 through a pipe_shader_buffer to lp_jit_buffer_from_pipe.
    # Acceptance additionally requires range_probe and synchronization validation.
    code = replace(f.read_text(), 'caps->max_local_size = 32768;', 'caps->max_local_size = 65536;')
    code = replace(code, 'caps->max_shader_buffer_size = LP_MAX_TGSI_SHADER_BUFFER_SIZE;',
                   'caps->max_shader_buffer_size = 307555232;')
    f.write_text(code)
    return {**pins, SCREEN:sha(f.read_bytes())}

if __name__ == '__main__':
    tree = Path(sys.argv[1]).resolve(strict=True)
    print(json.dumps(extend(tree, json.loads(Path(sys.argv[2]).read_text())),indent=2))
