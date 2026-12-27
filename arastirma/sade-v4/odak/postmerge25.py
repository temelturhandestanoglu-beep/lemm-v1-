"""Bir pikselin son iki post çağrısını tek akışta üreten kaynak dönüşümü."""
from hashlib import sha256
from textwrap import dedent, indent

# Her iki bölüm de sabit. Salt işaretçilere bakarak yabancı bir yoldaki hesap
# veya yan etkiyi silmeyelim. Girdi, include açılmadan önceki v.comp metnidir.
BASE_SHA = 'e36c1de6a84c4cc46febf37563804ec1a6fc24d1f871ccf262aaf0c83723cf09'
LAWS = {
    'odds':   '55a0a9f613356c04b766dd09797ef49270ab6d2121dd6477a52b2bd23bcd0598',
    'curve':  'b8724b9c09109556c99b91e27ee28048e1dc68708a9a8c20a21f23409b46cb82',
    'bridge': '692af477aed55eb3dc141ce42f929c6720ec70320dfabfc57b0336f18e5039c4',
    'link':   '85bb1ee064706c07de146469580123f2d0bef82f1748bf0e4fa483bde5e93795',
    'chord':  'fe1c61c72837681498416ac05abbaeb6028fba978d5926eda25a41385354cd51',
    'relay':  'bc050e5dec1518a27dd5bac029812a7ebe3dae8a77600676ea79972cabcf6243',
    'shear':  '2fdc806c83fd58a4a834a082764eb6533f5aa01e8d45104eb23758ac8b8860b2',
    'gain':   '7330c4169f76260267e4b0f44dada2b619beb2cdddc21d6c7d009064746dddf2',
    'ridge':  '4a0bc745c11edcb940122830807a4bf347a3ddeaccb1823d2cffc6508a105ab6',
}
START = '        if (pc.n == 2u && g_new > 0.0) {   // (three frames'
WALL = '            const uint other = 1u - pc.slot;'
P0 = '            first = clamp(post(0u, b.rgb, b.rgb + shown[0]), 0.0, 1.0);'
P1 = '            o = clamp(post(1u, first, first + shown[1]), 0.0, 1.0);'
MORE = '            more = g_new * mix(0.25 * shown[1], pc.slot == 0u ? its : own, known);'
GATE = '            if(pc.strength_delta==1. && in_group() && v4_gap==0. && g_new>0. &&'
TAG = '            /* transport */\n'
MARK = '            // V4_ROUTE\n'


def _split(text, marker):
    if text.count(marker) != 1:
        raise ValueError('Tekil işaret bekleniyor ' + marker)
    return text.split(marker)


def _scope(flag, a, b):
    return 'if(' + flag + '){\n' + indent(a, '    ') + '}else{\n' + indent(b, '    ') + '}\n'


def _steps(law):
    """Her tonda güncel girdiye ihtiyaç duyan hesabı kendi geçişinde bırak."""
    front, body = _split(law, '                    precise vec3 inputT=')
    # İlk if içindeki dört komşu okuması sadece in_group() yolunda kalır.
    gate = 'bool goT=false;\n' + dedent(front.removeprefix(TAG)).replace(
        'if(all(equal', 'goT=(all(equal').removesuffix('{\n') + ';\n}\n'
    body = '                    inputT=' + body
    body = body.removesuffix('                }\n            }\n')
    common = ('precise vec3 inputT=vec3(0.),normT=vec3(1.);\n'
              'precise vec3 obsT=g_fresh;\nconst float floorT=1./(255.*255.);\n')
    body = body.replace('                    precise vec3 obsT=g_fresh;\n', '').replace(
        '                    const float floorT=1./(255.*255.);\n', '').replace(
        'precise vec3 normT=', 'normT=')
    if 'bool trustT=' in body:
        common += 'bool trustT=false;\n'
        body = body.replace('bool trustT=', 'trustT=')
    if 'vec3 gainL=' in body:
        common += 'vec3 gainL=vec3(0.);\n'
        body = body.replace('vec3 gainL=', 'gainL=')

    before, after = _split(body, '                    first=clamp(post(0u,xT,xT+dT),0.,1.);\n')
    after, tail = _split(after, '                    o=clamp(post(1u,first,first+nextT),0.,1.);\n')
    before = dedent(before) + 'shown[0]=dT;\n'
    after = dedent(after) + 'shown[1]=nextT;\n'
    # Adres türeten bir ek döngü için locT/posT kararın içinde kalmalı.
    # İlk kapıdakiyle aynı tamsayılar, kendi başlarına bellek okuması yok.
    loc = 'uvec2 locT=gl_LocalInvocationID.xy;\nuint posT=34u*locT.y+9u+locT.x;\n'
    if not tail:
        if 'gainL=' in before:
            # Özgün komşu döngüsünü girintisiyle birlikte aynen koru.
            before = '{\n' + indent(loc + before, '    ') + '}\n'
        return gate, common, before, after

    # Shear/Gain/Ridge. Her iki noktada aynı yerel eğim kullanılıyor.
    if tail != '                    }\n':
        raise ValueError('Beklenmeyen iç yol')
    prefix, core = _split(before, 'if(pc.slot==1u && now_at(g_place[0]).a==0.){\n')
    shear, fallback = _split(core, '}else{\n')
    a, b = _split(shear, '    first=clamp(post(0u,xT,xT+valueAK),0.,1.);\n')
    b = b.removesuffix('    o=clamp(post(1u,first,first+valueBK),0.,1.);\n')
    common += ('bool useK=false;\nprecise vec3 vxK,vyK,axK,ayK;\n'
               'precise float safeK;\n')
    if 'precise vec3 spanK=' in a:
        common += 'precise vec3 spanK;\n'
    for v in ('vxK', 'axK', 'spanK'):
        a = a.replace('precise vec3 ' + v + '=', v + '=')
    a = a.replace('precise float safeK=', 'safeK=')
    a = loc + dedent(a) + 'shown[0]=valueAK;\n'
    b = dedent(b) + 'shown[1]=valueBK;\n'
    prefix += 'useK=pc.slot==1u && now_at(g_place[0]).a==0.;\n'
    return gate, common, prefix + _scope('useK', a, fallback), _scope('useK', b, after)


def _post(after, compact):
    if not compact:
        return P0 + '\n            if(goT){\n' + indent(after, ' ' * 16) + '            }\n' + P1
    return ('''            [[dont_unroll]] for(uint passT=0u;passT<2u;++passT){
                if(goT && passT==1u){
''' + indent(after, ' ' * 20) + '''                }
                vec3 atT=passT==0u?b.rgb:first;
                vec3 valueT=clamp(post(passT,atT,atT+shown[passT]),0.,1.);
                if(passT==0u)first=valueT;else o=valueT;
            }''')


def merge(src, compact=False):
    """Doğrulanmış 25. seri tam kaynağından ortak iki geçişi üret."""
    if type(compact) is not bool:
        raise TypeError('compact boole olmalı')
    old, route = _split(src, MARK)
    base, body = _split(old, TAG)
    law = TAG + body
    if sha256((base + MARK + route).encode()).hexdigest() != BASE_SHA:
        raise ValueError('Variance tabanı tanınmadı')
    if sha256(law.encode()).hexdigest() not in LAWS.values():
        raise ValueError('Aktarım ifadesi tanınmadı')
    gate, common, before, after = _steps(law)
    head, block = _split(base, START)
    opening, wall = _split(block, WALL)
    wall, tail = _split(wall, P0 + '\n' + P1 + '\n' + MORE)
    left, right = _split(tail, GATE)
    tail = left + GATE.replace('if(', 'if(!goT && ') + right
    wall = dedent(WALL + wall + MORE + '\n')
    select = _scope('goT', before, wall)
    return (head + indent(gate, ' ' * 8) + START + opening + indent(common + select, ' ' * 12)
            + _post(after, compact) + tail + MARK + route)
