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
    else:  # up to 2.1.8: only the half-level correction, inside the block of the retired shadow step
        half = '''  if(flags&128){
   float excess=z-clamp(z,lo-3./255,hi+3./255);
   correction-=smoothstep(.08,.20,hi-lo)*clamp(excess*.5,-.5/255,.5/255);
  }
'''
        buffer = 'uint flags,frameIndex,blockSize,pad1;}\n'
        # The next step of that version, and its share of the HUD, which had no name yet.
        later = AFTER if AFTER in text else ' // Filter only unchanged neighborhoods. Never feed dither into the next frame.\n'
        hud, start = 'res=lerp(res,lf,hud*smoothstep(.5,1,wide));', ',la=S2L(a.rgb),res=la;\n'
        for old, new in ((half, ''), (later, call + later), (buffer, buffer + text_of_rule), (start, start + ' float hudMix=0;\n'),
                         (hud, 'hudMix=hud*smoothstep(.5,1,wide);' + 'res=lerp(res,lf,hudMix);')):
            assert text.count(old) == 1, (old, text.count(old))
            text = text.replace(old, new)
    assert text.count('ReduceHalo') == 0 and text.count('if(flags&128)') == 1
    return text
