import sys
p=sys.argv[1]; s=open(p,encoding='utf-8').read()
def d(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a[:110]); s=s.replace(a,b)
d('''            // (its base pipeline is step 1; steps 0, 2, 4 and 6 are specialised)
            if (closed_grade) load(p, "il_sade_ga", 96, 0x55u, stop);
            else load(p, "il_sade", 96, 0x55u, stop);
''','''            // (its base pipeline is step 1; steps 0, 2, 4 and 6 are specialised; all of them for the size of step 2's blocks)
            const uint32_t side = cfg.nr_width >= 1440u ? 16u : 8u;
            if (closed_grade) load(p, "il_sade_ga", 96, 0x55u, stop, side);
            else load(p, "il_sade", 96, 0x55u, stop, side);
''')
d('''    void load(Program& p, const std::string& name, uint32_t push_bytes, uint32_t steps = 0,
              const std::atomic<bool>* stop = nullptr) try {
''','''    // (`second`: the specialization constant 1 of all of its pipelines; 0: it has none)
    void load(Program& p, const std::string& name, uint32_t push_bytes, uint32_t steps = 0,
              const std::atomic<bool>* stop = nullptr, uint32_t second = 0) try {
''')
d('''            cache.open(device, physical, name, code, push_bytes, steps, pipeline_robustness);
''','''            cache.open(device, physical, name, code, push_bytes, steps | second << 16, pipeline_robustness);
''')
d('''        check_stop();
        create(p.pipeline, -1);
        for (uint32_t k = 0; k < 8; ++k) {   // the steps `steps` names (bit k: step k), specialised
            if (!(steps >> k & 1u)) continue;
            check_stop();
            const VkSpecializationMapEntry me{0, 0, sizeof(uint32_t)};
            const VkSpecializationInfo sp{1, &me, sizeof(uint32_t), &k};
            ci.stage.pSpecializationInfo = &sp;
            create(p.steps[k], int(k));
        }
''','''        check_stop();
        uint32_t constants[2]{second, 0};   // (1, then 0)
        const VkSpecializationMapEntry entries[2]{{1, 0, sizeof(uint32_t)}, {0, sizeof(uint32_t), sizeof(uint32_t)}};
        const VkSpecializationInfo base{1, entries, sizeof(uint32_t), constants};
        if (second) ci.stage.pSpecializationInfo = &base;
        create(p.pipeline, -1);
        for (uint32_t k = 0; k < 8; ++k) {   // the steps `steps` names (bit k: step k), specialised
            if (!(steps >> k & 1u)) continue;
            check_stop();
            constants[1] = k;
            const VkSpecializationInfo sp{second ? 2u : 1u, second ? entries : entries + 1, sizeof constants, constants};
            ci.stage.pSpecializationInfo = &sp;
            create(p.steps[k], int(k));
        }
''')
open(p,'w',encoding='utf-8').write(s)
