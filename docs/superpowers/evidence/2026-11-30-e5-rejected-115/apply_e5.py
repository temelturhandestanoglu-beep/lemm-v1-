#!/usr/bin/env python3
"""Apply the literal E5.1-E5.5 instruction blocks after E4 backup is verified.

Non-idempotent, strict preimages: every expected source hash and every exact
anchor must match before any repository write. No fallback anchors or alternate
implementations. This script does not commit, stage, push or edit D/Config files.
The Hello case braces are solely the C++ lexical scope for helloOk.
The specified packed-member std::min is deliberately preserved without a cast,
layout change or sanitizer suppression, for the mandatory actual-host test.
"""
import argparse
import hashlib
import json
from pathlib import Path

SPEC_SHA256 = '8920abd3fdc44d1aa233727363f8a042f5865769333fd894a546d4131d24b4f9'
EXPECTED_SOURCE_SHA256 = {'OptiScaler/menu/menu_common.cpp': 'b522b79e9d6867f91919dab0b359f6d785a1fbfe9acbcc007c76018419c75879', 'tools/dx9-x86/dx9_wire.h': '831b946da55458a6f8a214b5cfdaa333d73fd24687652be5c1fcd8c29520f21d', 'tools/dx9-x86/bridge.h': 'e67f6a14fa660fbb6eb4364541b6e19fa075b74c4d98de90bbe91bcdd59e7f64', 'tools/dx9-x86/proxy_dxgi.cpp': '6db314f92db6d4021c1b37c7ca2ff79fb270551c0f2a14b1663b8855896d2603', 'tools/dx9-x86/host.cpp': 'a17c6e4b29a20f716aeb97eb3b3b41662c619e70583c8f6458bdce68d5f2c19f'}
EXPECTED_FIXTURE_SHA256 = {'test_game_fence115.py': '62f62073598ffb39fc7350d6ea7a843f6971b4ba22fc7a4a94e9d64c7e152559', 'game_fence115_bridge.cpp.in': 'e26ccc9dad10468108fe04b900d928cb31b5004f4a1637814a29a26a1384e108', 'game_fence115_host.cpp.in': '6605e35b95fb80c72eaf6115e94a88e11dc5d24faa5ab072659c25ae590bfaf9', 'game_fence115/windows.h': 'be800bd9f08290f0d1613dbb33b5640bd02f498f0c588ea611833361b0c83621'}
CHANGES = [
    ('OptiScaler/menu/menu_common.cpp', 'E5.1 menu immediately after E3 slider text',
'''            ImGui::TextWrapped("Yalnız OpenGL oyunlarda, XeFG açıkken. 0 = kapalı (1.1.4 davranışı): önceki kare kopyası bitmemişse o kare NR'siz"
                               " gösterilir ve XeFG kısa süre durur. Açıkken en çok seçilen süre kadar beklenir; kopya yetişirse kare normal işlenir."
                               " Gecikme yalnız GPU geride kaldığında artar.");
''',
'''            ImGui::TextWrapped("Yalnız OpenGL oyunlarda, XeFG açıkken. 0 = kapalı (1.1.4 davranışı): önceki kare kopyası bitmemişse o kare NR'siz"
                               " gösterilir ve XeFG kısa süre durur. Açıkken en çok seçilen süre kadar beklenir; kopya yetişirse kare normal işlenir."
                               " Gecikme yalnız GPU geride kaldığında artar.");
            if(Util::IsDx9BridgeHost()){
                bool sharedFence=ctx.config->DxgiX86SharedFence.value_or_default();
                if(ImGui::Checkbox("32-bit DX11: GPU eşitlemesi paylaşılan fence ile (deneysel)##DxgiX86SharedFence115",&sharedFence)){
                    ctx.config->DxgiX86SharedFence=sharedFence;
                    ctx.config->SaveIni();
                }
                ImGui::TextWrapped("Yalnız 32-bit DirectX 11 oyunlarda. Oyunu yeniden başlatınca etkili olur. Kapalı (1.1.4 davranışı): oyun her karede kendi"
                                   " GPU kopyasının bitmesini bekler. Açık: bu bekleme yardımcı uygulamaya geçer, oyun sonraki kareye başlayabilir;"
                                   " FPS artabilir, gecikme en çok bir kare artabilir. DirectX 9 ve OpenGL'i etkilemez.");
            }
'''),
    ('tools/dx9-x86/dx9_wire.h', 'E5.2 Kind extension',
'''    LifecycleSession = 10
''',
'''    LifecycleSession = 10,
    GameFence = 11
'''),
    ('tools/dx9-x86/dx9_wire.h', 'E5.2 host capability',
'''constexpr uint32_t HostIdentity = 8, HostLifecycleFrame = 16;
''',
'''constexpr uint32_t HostIdentity = 8, HostLifecycleFrame = 16;
// 1.1.5 E5: the host waits for a game-side D3D11 shared fence before it reads a frame marked FrameGameFence.
constexpr uint32_t HostGameFence = 32;
'''),
    ('tools/dx9-x86/dx9_wire.h', 'E5.2 frame flag and packed payload comment',
'''constexpr uint32_t FrameIntervalMask = 0xFF, FrameDepth = 0x100, FrameDeferredAck = 0x200;
''',
'''constexpr uint32_t FrameIntervalMask = 0xFF, FrameDepth = 0x100, FrameDeferredAck = 0x200, FrameGameFence = 0x400;
// FrameGameFence taşıyan karede textCount <= 12 olur ve text[12..15] (8 bayt)
// oyunun sinyal verdiği 64 bit fence değeridir.
'''),
    ('tools/dx9-x86/dx9_wire.h', 'E5.2 packed GameFence structure after Depth',
'''struct Depth
{
    uint64_t generation = 0, handle = 0;
    uint32_t width = 0, height = 0, format = 0, flags = 0;
};
''',
'''struct Depth
{
    uint64_t generation = 0, handle = 0;
    uint32_t width = 0, height = 0, format = 0, flags = 0;
};
// handle: an NT handle of a D3D11 shared fence, duplicated into the host process; the host closes it.
struct GameFence
{
    uint64_t generation = 0, handle = 0;
};
'''),
    ('tools/dx9-x86/dx9_wire.h', 'E5.2 exact ABI assertions',
'''static_assert(sizeof(Depth) == 32 && std::is_trivially_copyable_v<Depth>);
''',
'''static_assert(sizeof(Depth) == 32 && std::is_trivially_copyable_v<Depth>);
static_assert(sizeof(GameFence) == 16 && std::is_trivially_copyable_v<GameFence>);
static_assert(sizeof(wchar_t) == 2 && sizeof(Frame::text) == 32);
'''),
    ('tools/dx9-x86/dx9_wire.h', 'E5.2 body size dispatch',
'''    case Kind::Depth:
        return sizeof(Depth);
''',
'''    case Kind::Depth:
        return sizeof(Depth);
    case Kind::GameFence: return sizeof(GameFence);
'''),
    ('tools/dx9-x86/bridge.h', 'E5.3 GameFenceStage concept after DepthStage',
'''template <class Stage>
concept DepthStage = requires(Stage& stage, dx9wire::Depth& depth) {
    { stage.DepthBuild(depth) } -> std::same_as<bool>;
    stage.DepthAnswered(true);
    { stage.DepthFrame() } -> std::same_as<bool>;
};
''',
'''template <class Stage>
concept DepthStage = requires(Stage& stage, dx9wire::Depth& depth) {
    { stage.DepthBuild(depth) } -> std::same_as<bool>;
    stage.DepthAnswered(true);
    { stage.DepthFrame() } -> std::same_as<bool>;
};

template <class Stage>
concept GameFenceStage = requires(Stage& stage, dx9wire::GameFence& fence, HANDLE process, uint64_t handle) {
    { stage.FenceBuild(fence, process) } -> std::same_as<bool>;
    stage.FenceReclaim(process, handle);
    stage.FenceAnswered(true);
    { stage.FenceFrame() } -> std::same_as<bool>;
    { stage.FenceValue() } -> std::same_as<uint64_t>;
};
'''),
    ('tools/dx9-x86/bridge.h', 'E5.3 pending member',
'''    bool localIpcSkipped = false, stageSetupPending = false;
''',
'''    bool localIpcSkipped = false, stageSetupPending = false, fenceSetupPending = false;
'''),
    ('tools/dx9-x86/bridge.h', 'E5.3 Drop receipt reset',
'''            built = stageSetupPending = dropRequested = false;
''',
'''            built = stageSetupPending = fenceSetupPending = dropRequested = false;
'''),
    ('tools/dx9-x86/bridge.h', 'E5.3 Build receipt sets both setup flags',
'''            built = stageSetupPending = true;
''',
'''            built = stageSetupPending = fenceSetupPending = true;
'''),
    ('tools/dx9-x86/bridge.h', 'E5.3 fence receipt after Depth receipt',
'''        case Kind::Depth:
            if constexpr (DepthStage<typename Api::Stage>) stage.DepthAnswered(ack.result == Result::Ready);
            stageSetupPending = false;
            break;
''',
'''        case Kind::Depth:
            if constexpr (DepthStage<typename Api::Stage>) stage.DepthAnswered(ack.result == Result::Ready);
            stageSetupPending = false;
            break;
        case Kind::GameFence:
            if constexpr (GameFenceStage<typename Api::Stage>) stage.FenceAnswered(ack.result == Result::Ready);
            Log("stage %llu: game-side shared fence %s by the host", generation,
                ack.result == Result::Ready ? "taken" : "refused");
            break;
'''),
    ('tools/dx9-x86/bridge.h', 'E5.3 local Drop reset',
'''        dropRequested = stageSetupPending = false;
''',
'''        dropRequested = stageSetupPending = fenceSetupPending = false;
'''),
    ('tools/dx9-x86/bridge.h', 'E5.3 one fence offer before Depth setup',
'''        if (!stageSetupPending) return built;
''',
'''        if (!stageSetupPending) return built;
        if constexpr (GameFenceStage<typename Api::Stage>)
        {
            if (fenceSetupPending)
            {
                fenceSetupPending = false; // offered once per stage; a deferred receipt is drained above
                dx9wire::GameFence fence;
                if ((host.capabilities & HostGameFence) && (host.capabilities & HostLifecycleFrame) &&
                    stage.FenceBuild(fence, host.process.value))
                {
                    fence.generation = generation;
                    bool fenceIssued = false;
                    if (!Control(Kind::GameFence, &fence, sizeof(fence), deadline, fenceIssued))
                    {
                        if (!fenceIssued) stage.FenceReclaim(host.process.value, fence.handle);
                        return false;
                    }
                }
            }
        }
'''),
    ('tools/dx9-x86/bridge.h', 'E5.3 frame flag and 64-bit payload after typed copy',
'''        {
            std::lock_guard guard(typedLock);
            request.textCount = static_cast<uint32_t>(std::min<size_t>(typed.size(), std::size(request.text)));
            std::copy_n(typed.begin(), request.textCount, request.text);
        }
''',
'''        {
            std::lock_guard guard(typedLock);
            request.textCount = static_cast<uint32_t>(std::min<size_t>(typed.size(), std::size(request.text)));
            std::copy_n(typed.begin(), request.textCount, request.text);
        }
        if constexpr (GameFenceStage<typename Api::Stage>)
            if (stage.FenceFrame())
            {
                request.syncInterval |= FrameGameFence;
                request.textCount = (std::min)(request.textCount, 12u);
                const uint64_t value = stage.FenceValue();
                std::memcpy(&request.text[12], &value, sizeof(value));
            }
'''),
    ('tools/dx9-x86/proxy_dxgi.cpp', 'E5.4 required D3D11.4 interface header',
'''#include <d3d11.h>
''',
'''#include <d3d11.h>
#include <d3d11_4.h>
'''),
    ('tools/dx9-x86/proxy_dxgi.cpp', 'E5.4 Stage fence members',
'''        HANDLE shared = nullptr;
''',
'''        HANDLE shared = nullptr;
        ComPtr<ID3D11Fence> gameFence;
        ComPtr<ID3D11DeviceContext4> context4;
        bool gameFenceTaken = false, gameFenceFrame = false;
        uint64_t gameFenceValue = 0;
'''),
    ('tools/dx9-x86/proxy_dxgi.cpp', 'E5.4 Stage fence methods',
'''        void Quarantine() { sceneDepth.QuarantineShared(); }
''',
'''        void ReleaseGameFence() { gameFence.Reset(); context4.Reset(); gameFenceTaken = gameFenceFrame = false; gameFenceValue = 0; }
        bool FenceBuild(dx9wire::GameFence& out, HANDLE process)
        {
            ReleaseGameFence();
            if (!Setting(L"SharedFence", false) || !d3d11 || !shared || !context) return false;
            ComPtr<ID3D11Device5> device5;
            HANDLE local = nullptr, remote = nullptr;
            if (FAILED(d3d11.As(&device5)) || FAILED(context.As(&context4)) ||
                FAILED(device5->CreateFence(0, D3D11_FENCE_FLAG_SHARED, IID_PPV_ARGS(&gameFence))) ||
                FAILED(gameFence->CreateSharedHandle(nullptr, GENERIC_ALL, nullptr, &local)))
            {
                Log("shared fence unavailable on this device; the CPU wait stays");
                ReleaseGameFence();
                return false;
            }
            const BOOL duplicated = DuplicateHandle(GetCurrentProcess(), local, process, &remote, 0, FALSE, DUPLICATE_SAME_ACCESS);
            CloseHandle(local);
            if (!duplicated) { ReleaseGameFence(); return false; }
            out.handle = static_cast<uint64_t>(reinterpret_cast<uintptr_t>(remote));
            return true;
        }
        void FenceReclaim(HANDLE process, uint64_t handle)
        {
            // The host never saw this handle. Take back and close its duplicate (as Build does for a section).
            Handle reclaimed;
            (void)DuplicateHandle(process, reinterpret_cast<HANDLE>(static_cast<uintptr_t>(handle)), GetCurrentProcess(),
                                  &reclaimed.value, 0, FALSE, DUPLICATE_CLOSE_SOURCE | DUPLICATE_SAME_ACCESS);
            ReleaseGameFence();
        }
        void FenceAnswered(bool taken) { if (taken) gameFenceTaken = true; else ReleaseGameFence(); }
        bool FenceFrame() const { return gameFenceFrame; }
        uint64_t FenceValue() const { return gameFenceValue; }

        void Quarantine() { sceneDepth.QuarantineShared(); }
'''),
    ('tools/dx9-x86/proxy_dxgi.cpp', 'E5.4 Stage releases fence',
'''        void Release()
        {
            sceneDepth.End();
''',
'''        void Release()
        {
            ReleaseGameFence();
            sceneDepth.End();
'''),
    ('tools/dx9-x86/proxy_dxgi.cpp', 'E5.4 Capture clears frame flag',
'''            const auto resolved = static_cast<DXGI_FORMAT>(wire);
            depthFrame = false;
''',
'''            const auto resolved = static_cast<DXGI_FORMAT>(wire);
            depthFrame = false; gameFenceFrame = false;
'''),
    ('tools/dx9-x86/proxy_dxgi.cpp', 'E5.4 exact D3D11 shared capture block',
'''                if (shared)
                {
                    context->End(done11.Get());
                    return Wait([&] { return context->GetData(done11.Get(), nullptr, 0, 0); });
                }
''',
'''                if (shared)
                {
                    if (gameFenceTaken)
                    {
                        const uint64_t value = gameFenceValue + 1;
                        if (SUCCEEDED(context4->Signal(gameFence.Get(), value)))
                        {
                            context->Flush();
                            gameFenceValue = value;
                            gameFenceFrame = true;
                            return true;
                        }
                        Log("shared fence signal failed; this stage returns to the CPU wait");
                        ReleaseGameFence();
                    }
                    context->End(done11.Get());
                    return Wait([&] { return context->GetData(done11.Get(), nullptr, 0, 0); });
                }
'''),
    ('tools/dx9-x86/host.cpp', 'E5.5 Host fence members',
'''    Handle copyEvent;
''',
'''    Handle copyEvent;
    ComPtr<ID3D11Fence> gameFence; Handle gameFenceEvent; uint64_t gameFenceMisses = 0;
'''),
    ('tools/dx9-x86/host.cpp', 'E5.5 host-lifetime game fence event',
'''            copyEvent.reset(CreateEventW(nullptr, FALSE, FALSE, nullptr));
''',
'''            copyEvent.reset(CreateEventW(nullptr, FALSE, FALSE, nullptr));
            gameFenceEvent.reset(CreateEventW(nullptr, FALSE, FALSE, nullptr));
'''),
    ('tools/dx9-x86/host.cpp', 'E5.5 Release resets fence only',
'''    void Release()
    {
        built = false;
''',
'''    void Release()
    {
        built = false;
        gameFence.Reset();
'''),
    ('tools/dx9-x86/host.cpp', 'E5.5 Hello setup before capability reply; lexical case scope',
'''            case Kind::Hello:
                // HostDepth: this host takes the game side's scene depth (dx9_wire.h).
                ok = Reply(Kind::Hello, Hello(body.hello) ? Result::Ready : Result::Failed, 0, 0, 0,
                           HostDepth | HostPackedDepth | HostDeferred | HostIdentity |
                           (beginFrame && endFrame ? HostLifecycleFrame : 0));
                break;
''',
'''            case Kind::Hello:
            {
                // HostDepth: this host takes the game side's scene depth (dx9_wire.h).
                const bool helloOk = Hello(body.hello);
                ok = Reply(Kind::Hello, helloOk ? Result::Ready : Result::Failed, 0, 0, 0, HostDepth | HostPackedDepth | HostDeferred | HostIdentity | (beginFrame && endFrame ? HostLifecycleFrame : 0) | (copyFence && gameFenceEvent ? HostGameFence : 0));
                break;
            }
'''),
    ('tools/dx9-x86/host.cpp', 'E5.5 receive union',
'''                dx9wire::Depth depth;
''',
'''                dx9wire::Depth depth;
                dx9wire::GameFence gameFence;
'''),
    ('tools/dx9-x86/host.cpp', 'E5.5 GameFence request dispatch',
'''            case Kind::Depth:
                ok = Reply(Kind::Depth, TakeDepth(body.depth));
                break;
''',
'''            case Kind::Depth:
                ok = Reply(Kind::Depth, TakeDepth(body.depth));
                break;
            case Kind::GameFence:
                ok = Reply(Kind::GameFence, TakeGameFence(body.gameFence));
                break;
'''),
    ('tools/dx9-x86/host.cpp', 'E5.5 exact TakeGameFence and WaitGameFence',
'''    // Shared inputs retain their original ACK until the next admission proves
''',
'''    Result TakeGameFence(const dx9wire::GameFence& request)
    {
        Handle handle(reinterpret_cast<HANDLE>(static_cast<uintptr_t>(request.handle))); // closed on return
        gameFence.Reset();
        ComPtr<ID3D11Device5> device5;
        if (!built || request.generation != build.generation || !handle || !gameFenceEvent ||
            FAILED(device.As(&device5)) || FAILED(device5->OpenSharedFence(handle.value, IID_PPV_ARGS(&gameFence))))
        {
            gameFence.Reset();
            Log("stage %llu: game-side shared fence refused", request.generation);
            return Result::Failed;
        }
        Log("stage %llu: game-side shared fence taken", request.generation);
        return Result::Ready;
    }

    // Bounded CPU wait on this host thread; never a GPU-side Wait on a peer fence.
    bool WaitGameFence(uint64_t value)
    {
        const uint64_t limit = (std::min)(lifecycle->softDeadline, GetTickCount64() + CopyWaitMs);
        for (;;)
        {
            const uint64_t completed = gameFence->GetCompletedValue();
            if (completed == UINT64_MAX) return false;
            if (completed >= value) return true;
            const DWORD left = Remaining(limit);
            if (!left) return false;
            if (!ResetEvent(gameFenceEvent.value) || FAILED(gameFence->SetEventOnCompletion(value, gameFenceEvent.value)))
                return false;
            const HANDLE handles[] { gameFenceEvent.value, game.value };
            const DWORD waited = WaitForMultipleObjects(2, handles, FALSE, left);
            if (waited != WAIT_OBJECT_0 && waited != WAIT_TIMEOUT) return false;
        }
    }

    // Shared inputs retain their original ACK until the next admission proves
'''),
    ('tools/dx9-x86/host.cpp', 'E5.5 fence admission before addText and all input reads',
'''        if (!built || frame.generation != build.generation)
            return Reply(Kind::Frame, Result::Failed, 0, frame.id);
''',
'''        if (!built || frame.generation != build.generation)
            return Reply(Kind::Frame, Result::Failed, 0, frame.id);
        if (frame.syncInterval & FrameGameFence)
        {
            uint64_t value = 0;
            if (!lifecycle || !gameFence || frame.textCount > 12)
                return Reply(Kind::Frame, Result::Failed, 0, frame.id);
            std::memcpy(&value, &frame.text[12], sizeof(value));
            if (!value || !WaitGameFence(value))
            {
                if (++gameFenceMisses == 1 || gameFenceMisses % 60 == 0)
                    Log("frame %llu: game-side copy not complete within the admission slice (%llu misses); native fallback",
                        frame.id, gameFenceMisses);
                // No GPU read of the shared colour or depth was issued for this frame.
                return CompleteFrame(PendingCopy{frame, DXGI_ERROR_WAS_STILL_DRAWING, true, false});
            }
        }
'''),
]

def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=Path('/workspace/lemmylevni-src'))
    parser.add_argument('--fixtures', type=Path, default=Path(__file__).resolve().parent / 'e5-prep/tests')
    args = parser.parse_args()
    repo, fixture_root = args.repo.resolve(), args.fixtures.resolve()

    # E4 owns Config. Read the prerequisite, never duplicate or modify it.
    config_h = (repo / 'OptiScaler/Config.h').read_bytes().decode()
    config_cpp = (repo / 'OptiScaler/Config.cpp').read_bytes().decode()
    for path, text, required in (
        ('OptiScaler/Config.h', config_h, 'CustomOptional<bool> DxgiX86SharedFence { false };'),
        ('OptiScaler/Config.cpp', config_cpp, 'DxgiX86SharedFence.set_from_config(readBool("DxgiX86", "SharedFence"));'),
        ('OptiScaler/Config.cpp', config_cpp, 'ini.SetValue("DxgiX86", "SharedFence", GetBoolValue(Instance()->DxgiX86SharedFence.value_for_config()).c_str());'),
    ):
        require(text.count(required) == 1, path + ': exact E4 prerequisite missing or duplicated: ' + required)

    originals = {path: (repo / path).read_bytes() for path in EXPECTED_SOURCE_SHA256}
    for path, data in originals.items():
        require(sha256(data) == EXPECTED_SOURCE_SHA256[path], path + ': source preimage SHA-256 differs; stop and inspect')
    texts = {path: data.decode() for path, data in originals.items()}
    for path, label, old, new in CHANGES:
        count = texts[path].count(old)
        require(count == 1, f'{path}: {label}: expected one exact anchor, found {count}; no replacement attempted')
        texts[path] = texts[path].replace(old, new, 1)

    fixture_bytes = {}
    for path, expected in EXPECTED_FIXTURE_SHA256.items():
        fixture_bytes[path] = (fixture_root / path).read_bytes()
        require(sha256(fixture_bytes[path]) == expected, path + ': prepared test fixture SHA-256 differs')
        require(not (repo / 'tests' / path).exists(), str(repo / 'tests' / path) + ': already exists; this script is non-idempotent')

    require(len(texts) == 5, 'E5 production scope must be exactly five files')
    require(all(texts[path].encode() != originals[path] for path in texts), 'an expected E5 production file has no change')
    require('const uint64_t limit = (std::min)(lifecycle->softDeadline, GetTickCount64() + CopyWaitMs);' in
            texts['tools/dx9-x86/host.cpp'], 'the literal E5 WaitGameFence expression must remain unchanged')
    for path, original in originals.items():
        require((repo / path).read_bytes() == original, path + ': source changed during preflight')

    # All source and fixture assertions succeeded. Only these nine files are written.
    for path, text in texts.items():
        (repo / path).write_bytes(text.encode())
    for path, data in fixture_bytes.items():
        target = repo / 'tests' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    print(json.dumps({
        'item': 'E5', 'production_files': 5, 'test_files': len(fixture_bytes),
        'exact_replacements': len(CHANGES), 'spec_sha256': SPEC_SHA256,
        'production_before_sha256': EXPECTED_SOURCE_SHA256,
        'production_after_sha256': {path: sha256(text.encode()) for path, text in texts.items()},
        'test_sha256': EXPECTED_FIXTURE_SHA256,
    }, indent=2))


if __name__ == '__main__':
    main()
