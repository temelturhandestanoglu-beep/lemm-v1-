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
    guides=(root/'OptiScaler/dlssnr/amd/PresentExperimental.h').read_text()
    unit=unit.replace('@GUIDE_RESET@',method(guides,'bool ResetForNativeFg'))
    unit=unit.replace('@GUIDE_CONFIDENCE@',method(guides,'void ApplyF5Confidence'))
    # The GL child uses the registered local adapter, while Vulkan continues
    # through the existing exported game-facing accessors.
    xell = (root/'OptiScaler/low_latency/input/input_xell.cpp').read_text()
    begin = xell.index('xell_result_t InputXeLL::DestroyContext(')
    end = xell.index('xell_result_t InputXeLL::SetSleepMode(', begin)
    create_begin = xell.index('xell_result_t InputXeLL::D3D12CreateLocalContext(')
    create_end = xell.index('void InputXeLL::AttachXeFG(', create_begin)
    boundary = (root/'tests/gl_xell_adapter_fixture.cpp.in').read_text()
    registry = xell[xell.index('static std::shared_mutex contextsMutex;'):xell.index('template <typename Fn')]
    exported = xell[xell.index('#define FORWARD_FOREIGN'):xell.index('XELL_EXPORT xell_result_t xellSetSleepMode')]
    boundary = boundary.replace('@REGISTRY@', registry).replace('@PUBLIC_DESTROY@', exported)
    unit=unit.replace('@XELL_BOUNDARY@',boundary.replace('@LOCAL_CREATE@',xell[create_begin:create_end])
                      .replace('@REGISTERED_DESTROY@',xell[begin:end]))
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
            if '    bool Release(' in presenter:
                begin=presenter.index('    ComPtr<ID3D12Resource> copyBack')
                unit=unit.replace('@VK_FIELDS@',presenter[begin:presenter.index('    uint64_t serial',begin)])
                methods.extend([('END_GUIDE_READ','void EndGuideRead'),('REACHED','bool Reached'),
                                ('RELEASE','bool Release')])
            else:
                unit=unit.replace('@VK_FIELDS@','').replace('@VK_END_GUIDE_READ@','').replace('@VK_REACHED@','')
                methods.append(('RELEASE','void Release'))
        for token,name in methods:
            unit=unit.replace('@'+route+'_'+token+'@',method(presenter,name))
    return unit
