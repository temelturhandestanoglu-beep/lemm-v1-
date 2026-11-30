"""Extract E2's real state/helper for pre-existing portable Context fixtures."""
import re


def fragments(present, requested=True):
    if '#include "F5AutoFfx.h"' not in present:
        return {'AUTO_INCLUDE': '', 'AUTO_MEMBERS': ''}
    state = re.search(r'^[ \t]*Lemmylevni::F5Auto::State f5Auto\{\};', present, re.M)
    if state is None:
        raise ValueError('E2 production state is missing')
    members = state.group()
    if requested:
        start = present.index('    bool F5Requested()')
        end = present.index('\n    }', start)+len('\n    }')
        members += '\n'+present[start:end]
    return {'AUTO_INCLUDE': '#include "dlssnr/amd/F5AutoFfx.h"', 'AUTO_MEMBERS': members}


def render(unit, present, requested=True):
    for name, value in fragments(present, requested).items():
        unit = unit.replace('// @'+name+'@', value)
    return unit
