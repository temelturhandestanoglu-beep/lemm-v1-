"""Generate laboratory-only GLSL variants and the C++ fixture in a new temp directory."""
from pathlib import Path
import sys

def once(s, old, new):
    if s.count(old) != 1:
        raise RuntimeError('anchor count changed: '+old)
    return s.replace(old,new)

d = Path(sys.argv[1])
if d.resolve().is_relative_to(Path.cwd().resolve()):
    raise RuntimeError('temporary outputs must be outside the source checkout')
d.mkdir(exist_ok=True)
src = Path('third_party/mochizuki/windows/shaders/renodx-fast/il.comp').read_text()
# Step 1 display only. Neither stage inputs nor motion, trust and history stores change.
hook = '            more = g_new * mix(0.25 * shown[1], pc.slot == 0u ? its : own, known);'
for variant,body in {
    'A': """
            // Only reduce the untrusted, bright additional gain of a newly visible dark place.
            float night = 1.0 - smoothstep(0.08,0.30,dot(b.rgb,Y));
            float mismatch = smoothstep(0.5/255.0,5.0/255.0,abs(dot(wall.own+wall.its-wall.f-wall.o,Y)));
            float suspect = night * mismatch * (1.0-wall.one);
            more *= 1.0 - suspect * smoothstep(0.0,0.006,dot(more,Y));""",
    'B': """
            // Common-mode luminance only. Require a local estimate and a positive excursion.
            float night = 1.0 - smoothstep(0.08,0.30,dot(b.rgb,Y));
            float excess = dot(shown[0]+shown[1]-wall.f-wall.o,Y);
            float bound = min(min(o.r,o.g),o.b);
            float veto = night * g_new * wall.by * (1.0-wall.one) * smoothstep(-1.0,0.0,pc.strength_delta);
            float drop = min(bound,clamp(excess - 1.0/255.0,0.0,3.0/255.0)) * veto;
            if (pc.strength_delta > -1.0) {
                o -= vec3(drop);
                first = max(first-vec3(drop),vec3(0.0));
            }"""
}.items():
    if any(x in body for x in ['image','texel','texture','barrier','atomic','st_meta','return']): raise ValueError()
    (d/(variant+'.comp')).write_text(once(src,hook,hook+body))
# Only change the copy of the test fixture. All shader and stage source hashes are checked first.
s=Path('tests/fast217.cpp').read_text()
s=once(s,'W = 128, H = 72,','W = 384, H = 216,')
s=once(s,'W==128 && H==72','W==384 && H==216')
(d/'fast217_fixture.inc').write_text(once(s,'int main(', 'int fast217_main('))
s=Path('tests/sade217.cpp').read_text().split('\nint main(')[0]
s=once(s,'constexpr int Run = 7 * S, RunFrom = 22 * S;', '''int Run = 7 * S;
constexpr int RunFrom = 22 * S;
int kind = 0;
void paintLab(Frame&, Frame&, Frame&, unsigned, bool);''')
s=once(s,'drawRun(colour, motion, depth, i, setup.wall == 5);','paintLab(colour, motion, depth, i, setup.wall == 5);')
# Real 1 must have one real call every frame. Real 2 stays in the test as an independent comparator.
s=once(s,'s.passes = 2;', 's.passes = now.rule == Real && now.strength == 1.f ? 1u : 2u;')
s=once(s,'calls == (now.rule == Real ? 2u : 1u)', 'calls == (now.rule == Real && now.strength != 1.f ? 2u : 1u)')
# Retain compiled pipelines between clips. Every replay still starts with an explicit reset.
start = s.index('Played play(')
setup = s[s.index('    StageConfig cfg {};',start):s.index('    Mode scene { "sade217"',start)]
ctor = once(setup,'    StageConfig cfg {};','')
ctor = once(ctor,'    Frame colour { gpu }, motion { gpu }, depth { gpu };','')
ctor = once(ctor,'    Stage stage(gpu, cfg);','    host=std::make_unique<Stage>(gpu,cfg);')
s = once(s,setup,'''    auto& entry = states[shaders + (plan[first].rule==Real?"-real":"-pair")];
    if(!entry) entry=std::make_unique<Fixture>(gpu,shaders);
    auto& cfg=entry->cfg;
    auto& colour=entry->colour; auto& motion=entry->motion; auto& depth=entry->depth;
    auto& stage=*entry->host;
''')
s = s[:start]+'''struct Fixture {
    StageConfig cfg{};
    Frame colour, motion, depth;
    std::unique_ptr<Stage> host;
    Fixture(Gpu& gpu,const std::string& shaders):colour{gpu},motion{gpu},depth{gpu}{
'''+ctor+'''
    }
};
std::map<std::string,std::unique_ptr<Fixture>> states;
struct ClearFixtures { ~ClearFixtures(){ states.clear(); } };
'''+s[start:]
(d/'stage.inc').write_text(s)
