"""Compile-time extraction of production child presenter bodies for the CPU fixtures."""
import re

def method(text,name):
    start=text.index('    '+name+'(')
    opening=text.index('{',start);depth=0
    for index in range(opening,len(text)):
        if text[index]=='{':depth+=1
        elif text[index]=='}':
            depth-=1
            if not depth:return text[start:index+1]
    raise RuntimeError('unterminated method '+name)


def render(root, sources):
    unit=(root/'tests/child_diagnostics_fixture.cpp.in').read_text()
    unit=unit.replace('@SETTINGS@',re.sub(r'^#(?:include|pragma)[^\n]*\n','',sources['SETTINGS'],flags=re.M))
    unit=unit.replace('@DIAGNOSTICS_FIELD@','AmdPresentExperimental::ChildFgDiagnostics diagnostics;' if 'struct ChildFgDiagnostics' in sources['SETTINGS'] else '')
    for route in ['GL','VK']:
        presenter=sources[route][sources[route].index('struct FgPresenter'):]
        methods = [('CREATE','bool Create'),('PRESENT','bool Present'),('PAUSE','void Pause')]
        if route == 'GL':
            begin=presenter.index('    ComPtr<ID3D12CommandQueue> workQueue;')
            unit=unit.replace('@GL_FIELDS@',presenter[begin:presenter.index('    uint64_t serial',begin)])
            methods.extend([('CAN_WRITE','bool CanWrite'),('STEP','void Step'),('RELEASE','bool Release')])
        else:
            methods.append(('RELEASE','void Release'))
        for token,name in methods:
            unit=unit.replace('@'+route+'_'+token+'@',method(presenter,name))
    return unit
