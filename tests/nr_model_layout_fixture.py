"""Use the fixed runtime's network comparison and prepare-time geometry in the CPU ABI probe."""
from test_mochizuki_model_alias20 import function


def native_layout(read):
    runtime = read('OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp')
    reno = read('third_party/mochizuki/windows/src/core/nr_renodx.cpp')

    def section(start, end):
        a = runtime.index(start)
        return runtime[a:runtime.index(end, a)]

    # Test resources use the supported RGBA16F format. The platform accepts its
    # Vulkan blits. Resolve the actual native motion/DRS/working dimensions and
    # compare the immutable NetworkKey under the existing one-session policy.
    return '\n'.join([
        'namespace NativeLayout {',
        'using VkFormat=unsigned; using UINT64=std::uint64_t; using D3D12_RESOURCE_DESC=Desc;',
        'constexpr VkFormat VK_FORMAT_UNDEFINED=0;',
        'namespace nr { inline void logf(const char*,...){} namespace renodx {',
        'using namespace ::nr::renodx;', function(reno, 'void working_resolution('), '}}',
        function(runtime, 'struct NetworkKey') + ';',
        section('constexpr UINT kBucketAlign', 'constexpr ULONGLONG kBucketShrinkMs')
        + runtime[runtime.index('constexpr ULONGLONG kBucketShrinkMs'):].split(';',1)[0]+';',
        'struct Session {',
        section('    struct Bucket\n', '    // Colour and motion formats'),
        'bool drsRefusedLogged=false;', function(runtime, 'void DrsExtent('), '};',
        'NetworkKey Key(Session& session,const RuntimeSubset& settings,const LmxxfNrFrameInfo& frame){',
        'const auto* info=&frame; const auto& reno=settings.reno;',
        'const auto cd=static_cast<ID3D12Resource*>(info->color)->GetDesc();',
        'const UINT w=info->color_width,h=info->color_height; struct {UINT width,height;bool bucketed;} g{};',
        'session.DrsExtent(settings.drsMode,w,h,cd,true,g.width,g.height,g.bucketed);',
        section('            const bool hasMotion = info->struct_size', '            Format mf;'),
        'UINT motionW=0,motionH=0;',
        'if(temporal){const auto md=motion->GetDesc();Need(md.Format==ImageFormat,"test motion format");',
        section('                    motionW = std::min<UINT>', '                }'), '}',
        'NetworkKey key{};key.width=g.width;key.height=g.height;const bool lemmySingle=false;',
        section('                key.renodx = true;', '            }'),
        'return key;}', '}',
    ])
