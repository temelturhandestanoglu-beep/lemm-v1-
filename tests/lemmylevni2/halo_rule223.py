"""An earlier image guard with today's halo rule in the place of its own.

2.1.23 has one halo rule (EdgeLine in GoruntuKoruma.h) where 2.1.22 had two and a half-level correction. The bit-for-bit tests against
frozen guards compare everything else, with the halo option on as well: they read the frozen header through with_rule()."""
from pathlib import Path

HEADER = Path(__file__).resolve().parents[2] / 'OptiScaler/dlssnr/amd/GoruntuKoruma.h'
CALL = 'EdgeLine(int2(id.xy),f,a.rgb,(flags&1)!=0)'
AFTER = '#ifdef LEMMY_SCENE_SDR\n // Require a coherent low-frequency shift in the current pair.'


def plain(text):
    return text.lstrip('\ufeff').replace('\r\n', '\n')


def cut(text, start, end):
    assert text.count(start) == 1, (start, text.count(start))
    a = text.index(start)
    return a, text.index(end, a)


def rule():
    """Today's shader text of the rule and its call in Apply."""
    now = plain(HEADER.read_text(encoding='utf-8'))
    a, b = cut(now, '// EDGELINE_BEGIN\n', '// EDGELINE_END\n')
    c, d = cut(now, ' // The halo rule is judged on NR', AFTER)
    assert now.count('EdgeLine(') == 3 and now[c:d].count(' [branch]if(flags&128)e*=') == 1
    return now[a:b] + '// EDGELINE_END\n', now[c:d]


def with_rule(prior):
    text = plain(prior)
    text_of_rule, call = rule()
    if '// HALO_BEGIN\n' in text:
        a, b = cut(text, '// HALO_BEGIN\n', '// HALO_END\n')
        text = text[:a] + text_of_rule + text[b + len('// HALO_END\n'):]
        old = 'ReduceHalo(int2(id.xy),f,a.rgb,(flags&1)!=0)'
        assert text.count(old) == 1
        text = text.replace(old, CALL)
        a, b = cut(text, ' // SDR edge halos only. Shadow correction uses the scene-aware path below.\n if(flags&128){\n', AFTER)
        text = text[:a] + call + text[b:]
    else:  # 2.1.8: only the half-level correction, inside the block of the retired shadow step
        old = '''  if(flags&128){
   float excess=z-clamp(z,lo-3./255,hi+3./255);
   correction-=smoothstep(.08,.20,hi-lo)*clamp(excess*.5,-.5/255,.5/255);
  }
'''
        buffer = 'uint flags,frameIndex,blockSize,pad1;}\n'
        assert text.count(old) == 1 and text.count(AFTER) == 1 and text.count(buffer) == 1
        assert call.count('hudMix') == 1  # that version keeps its HUD share under no name; its tests leave the HUD guard off
        text = text.replace(old, '').replace(AFTER, call.replace('hudMix', '0.') + AFTER).replace(buffer, buffer + text_of_rule)
    assert text.count('ReduceHalo') == 0 and text.count('if(flags&128)') == 1
    return text
