"""Dönüşümün yapısal kontrolleri. Ağ, görüntü ve Vulkan aygıtı gerekmez."""
from hashlib import sha256
from itertools import product
from unittest import TestCase, main
from unittest.mock import patch

import postmerge25 as m
import relay25
import shear25
import transport25

LAWS = {name: module.expression(name) for module in (transport25, relay25, shear25)
        for name in module.NAMES[1:]}
RESET = '        if (pc.n == 2u && g_new > 0.0 && g_line == 0) g_new = 0.0;'
# Yalnız birim sınaması için şablon. Üretici, bağımsız tam kaynak özeti ister.
HEAD = '\n'.join(('post-and-setup', RESET, m.START, m.WALL, '            wall_here();',
                  m.P0, m.P1, m.MORE, '        }', m.GATE, '               variance){solve();}', ''))
END = m.MARK + 'picture-and-stores'
BASE = HEAD + END


class PostMerge(TestCase):
    def test_fixed_laws(self):
        self.assertEqual({k: sha256(v.encode()).hexdigest() for k, v in LAWS.items()}, m.LAWS)
        with self.assertRaises(ValueError):
            m.merge(HEAD + LAWS['bridge'] + END)

    @patch.object(m, 'BASE_SHA', sha256(BASE.encode()).hexdigest())
    def test_reject_unrecognized_input(self):
        source = HEAD + LAWS['bridge'] + END
        for s in (BASE, source + ' ', source.replace('wall_here()', 'impure()'),
                  source.replace('!v4_valid', 'v4_valid'), source.replace('dT=prevT', 'dT=first'),
                  source.replace(m.TAG, m.TAG * 2), source + m.MARK, m.merge(source)):
            with self.assertRaises(ValueError):
                m.merge(s)
        with self.assertRaises(TypeError):
            m.merge(source, compact='false')

    @patch.object(m, 'BASE_SHA', sha256(BASE.encode()).hexdigest())
    def test_paths_and_dependencies(self):
        for (name, law), compact in product(LAWS.items(), (False, True)):
            with self.subTest(name=name, compact=compact):
                s = m.merge(HEAD + law + END, compact=compact)
                self.assertTrue(s.startswith('post-and-setup\n' + RESET + '\n'))
                self.assertTrue(s.endswith(END))
                self.assertEqual(s.count('post('), 2 - int(compact) + int(name == 'relay'))
                self.assertEqual(s.count('colour_at('), 4)
                self.assertEqual(s.count(m.MORE.strip()), 1)
                self.assertEqual(s.count('{'), s.count('}'))
                for fn in ('seen_at(', 'now_at(', 'own_at(', 'colour_at(', 'line_at('):
                    self.assertEqual(s.count(fn), law.count(fn), fn)
                self.assertIn('if(!goT && pc.strength_delta==1. && in_group()', s)
                sequence = [RESET, m.GATE.strip() + ' !v4_valid){', 'goT=(all(equal',
                            m.START, 'if(goT){', 'inputT=pc.slot', 'shown[0]=dT;',
                            'wall_here();', m.MORE.strip()]
                if compact:
                    sequence += ['for(uint passT=0u;passT<2u;++passT)', 'if(goT && passT==1u)',
                                 'precise vec3 nextT=', 'shown[1]=nextT;', 'atT=passT==0u?b.rgb:first;',
                                 'clamp(post(passT,atT,atT+shown[passT]),0.,1.);',
                                 'if(passT==0u)first=valueT;else o=valueT;']
                else:
                    sequence += [m.P0, 'if(goT){', 'precise vec3 nextT=', 'shown[1]=nextT;', m.P1]
                sequence += ['if(!goT && ', 'solve();', END]
                pos = 0
                for part in sequence:
                    pos = s.index(part, pos) + len(part)
                for line in law.splitlines():
                    if 'nextT=' in line or 'deltaAK=' in line or 'deltaBK=' in line:
                        self.assertIn(line.strip(), s)
                if name in shear25.NAMES[1:]:
                    self.assertEqual(s.count('if(useK){'), 2)
                    self.assertIn('useK=pc.slot==1u && now_at(g_place[0]).a==0.;', s)
                    self.assertIn('shown[0]=valueAK;', s)
                    self.assertIn('shown[1]=valueBK;', s)
                    self.assertIn('offsetBK=first-inputT;', s)
                if name in relay25.NAMES[1:]:
                    start = law.index('                    if(!trustT')
                    loop = law[start:law.index('                        if(closestL<2.', start)]
                    self.assertIn(loop, s)
                    self.assertIn('uint posT=34u*locT.y+9u+locT.x;', s.split('if(goT){', 1)[1])

    def test_gate_partition(self):
        # Piksel değerlerinden bağımsız olarak hangi sonucun kullanıldığını sına.
        for pair, grouped, new, line, zero, invalid, flat, still in product((False, True), repeat=8):
            for strength in (-1., 0., .5, 1.):
                group = pair and grouped
                wall = pair and new and line
                variance = pair and strength == 1. and group and zero and wall and (invalid or still)
                transport = pair and strength != 0. and strength == 1. and group and zero and wall and invalid and flat
                old = 'wall' if wall else 'input'
                if variance:
                    old = 'variance'
                if transport:
                    old = 'transport'
                age = new and not (pair and not line)
                choose = strength == 1. and group and zero and age and invalid and flat
                result = 'input'
                if pair and age:
                    result = 'transport' if choose else 'wall'
                if not choose and variance:
                    result = 'variance'
                self.assertEqual(result, old)


if __name__ == '__main__':
    main()
