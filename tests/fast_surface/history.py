"""Probe sensitivity to aligned network history in two Fast shader builds."""
import argparse
import os
import tempfile
from pathlib import Path

import numpy as np

import compare
import scenes


def build(path, fp16=False):
    """Add a third, read-only descriptor to a temporary copy of the synthetic network."""
    tests = compare.TESTS
    src = (tests/'fast217.cpp').read_text()

    def patch(old, new, count=1):
        nonlocal src
        if src.count(old) != count:
            raise RuntimeError('Unexpected fast217 fixture at ' + old)
        src = src.replace(old, new)

    patch('VkDescriptorSetLayoutBinding bindings[2]', 'VkDescriptorSetLayoutBinding bindings[3]')
    patch('for (unsigned i=0; i<2; ++i)', 'for (unsigned i=0; i<3; ++i)', 2)
    patch('dl.bindingCount = 2;', 'dl.bindingCount = 3;')
    patch('VK_DESCRIPTOR_TYPE_STORAGE_IMAGE, 6', 'VK_DESCRIPTOR_TYPE_STORAGE_IMAGE, 9')
    patch('li.setLayoutCount = 1;', """VkPushConstantRange range{VK_SHADER_STAGE_COMPUTE_BIT,0,sizeof(float)};
        li.pPushConstantRanges=&range;
        li.pushConstantRangeCount=1;
        li.setLayoutCount = 1;""")
    patch('void record(const nr::ColourFrame& p, const nr::ColourFrame& n)', """unsigned history_calls=0, resets=0;
    const float strength = std::getenv("TEMP_NUDGE") ? float(std::atof(std::getenv("TEMP_NUDGE"))) : .08f;
    void record(const nr::ColourFrame& p, const nr::ColourFrame& n, const Stage::NetworkMotion& pair, bool reset)""")
    patch('VkDescriptorImageInfo images[2] {};', """const auto& hist=pair.history;
        const bool valid=!reset && hist.image;
        if(valid){
            require(hist.width==W && hist.height==H && hist.format==p.format,"History dimensions");
            require((hist.usage&VK_IMAGE_USAGE_STORAGE_BIT) && hist.image!=n.image && hist.image!=p.image,"History alias");
            require(pair.use && pair.motion.width==1 && pair.motion.height==1,"Unexpected guide path");
            ++history_calls;
        } else {require(reset && !hist.image,"Missing steady history");++resets;}
        float nudge=valid ? strength : 0.f;
        VkDescriptorImageInfo images[3] {};""")
    patch('VkWriteDescriptorSet writes[2] {};', 'VkWriteDescriptorSet writes[3] {};')
    # On reset bind the read-only current input again, with the history weight zero.
    patch('vi.image = i ? n.image : p.image;', 'vi.image = i==1 ? n.image : i==2 && valid ? hist.image : p.image;')
    patch('vkUpdateDescriptorSets(gpu.device,2,writes', 'vkUpdateDescriptorSets(gpu.device,3,writes')
    patch('vkCmdDispatch(cmd,(W+7)/8,(H+7)/8,1);', """vkCmdPushConstants(cmd,pl,VK_SHADER_STAGE_COMPUTE_BIT,0,sizeof(float),&nudge);
        vkCmdDispatch(cmd,(W+7)/8,(H+7)/8,1);""")
    patch('net.record(p,n);', 'net.record(p,n,stage.network_motion(),reset);')
    patch('    return clip;\n}', r"""    std::printf("HISTORY valid=%u reset=%u weight=%.3f\n",net.history_calls,net.resets,net.strength);
    require(net.history_calls==N-N/Length && net.resets==2*N/Length,"Incomplete history exposure");
    return clip;
}""")
    (path/'fast217.cpp').write_text(src)
    (path/'reno_gpu216_vk.cpp').write_bytes((tests/'reno_gpu216_vk.cpp').read_bytes())

    src = (compare.HERE/'edit.comp').read_text()
    patch('vec3 tap(', """layout(set=0,binding=2,rgba16f) uniform readonly image2D aligned;
layout(push_constant) uniform Weights {float limit;} pc;
vec3 tap(""")
    patch('  imageStore(dst,p,vec4(clamp(x+delta,0.,1.),a.a));', """  vec3 spatial=clamp(x+delta,0.,1.);
  vec3 previous=imageLoad(aligned,p).rgb;
  vec3 error=abs(previous-spatial);
  float peak=max(error.r,max(error.g,error.b));
  float w=pc.limit*(1.-smoothstep(.035,.150,peak));
  imageStore(dst,p,vec4(spatial + w*(previous-spatial),a.a));""")
    shader = path/'history.comp'
    shader.write_text(src)
    # Build once, before starting any workers. CORE still points to the shared checkout.
    try:
        compare.TESTS = path
        compare.build(path, fp16, shader=shader)
    finally:
        compare.TESTS = tests


def report(path, masks, args):
    post = np.arange(scenes.F)[None,:] >= scenes.cuts[:,None]
    post[0] = False
    failures = []
    print(f'history weight={args.weight} kernels={compare.FILTERS} fp16={args.fp16}')
    print('suite variant mode revealed changed mean peak post postChanged postMean postPeak')
    for tag in ('baseline', 'candidate'):
        for mode in ('fast2', 'fast3'):
            errors = []
            for filt in compare.FILTERS:
                data = np.fromfile(path/f'{tag}-{filt}-{mode}', dtype='<f2' if args.fp16 else 'u1')
                data = data.reshape(2, *masks.shape, 3)
                a, b = data.astype(np.float64)*(255./2.5375) if args.fp16 else data.astype(np.int16)
                assert np.array_equal(a[:,0], b[:,0]), 'Identical control changed'
                for i, cut in enumerate(scenes.cuts[1:], 1):
                    assert all(np.any(x != y) for x,y in zip(a[:,i,cut-1],b[:,i,cut-1]))
                errors.append(np.abs(a-b))
            delta = np.concatenate(errors, axis=-1)
            for j, (label, names) in enumerate((('fixed', scenes.fixed_names), ('stress', scenes.stress_names))):
                reveal, full = delta[j][masks[j]], delta[j][post]
                print(label, tag, mode, reveal.size, np.count_nonzero(reveal), f'{reveal.mean():.8f}',
                      reveal.max(), full.size, np.count_nonzero(full), f'{full.mean():.8f}', full.max())
                if tag == 'candidate' and full.any():
                    for filt, error in zip(compare.FILTERS, errors):
                        for i, name in enumerate(names):
                            region = error[j,i][post[i]]
                            if region.any():
                                counts = np.count_nonzero(region, axis=(1,2,3))
                                print(' ', filt, name, 'postChanged by age', *counts)
                    if args.strict and reveal.any():
                        failures.append(f'{label} {mode}: previous colour on newly exposed surfaces')
                    if args.strict_frame:
                        failures.append(f'{label} {mode}: previous colour in full frame')
    return failures


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('previous', type=Path)
    p.add_argument('candidate', type=Path)
    p.add_argument('--weight', type=float, default=.08, help='Maximum history weight, from 0 to 1')
    p.add_argument('--jobs', type=int, default=1)
    p.add_argument('--fp16', action='store_true')
    p.add_argument('--strict', action='store_true', help='Require exact equality on revealed surfaces')
    p.add_argument('--strict-frame', action='store_true', help='Require exact equality after RGB convergence')
    args = p.parse_args()
    if not __debug__ or args.jobs < 1 or not 0 <= args.weight <= 1:
        p.error('Enable assertions, use at least one job and a weight in [0,1]')
    for key in list(os.environ):
        if key.startswith('NR_IL_'):
            del os.environ[key]
    os.environ['TEMP_NUDGE'] = str(args.weight)
    args.paths = ('fast',)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        masks = scenes.generate(path/'frames.bin')
        build(path, args.fp16)
        compare.simulate(path, args, references=())
        failures = report(path, masks, args)
        if failures:
            raise SystemExit('\n'.join(failures))


if __name__ == '__main__':
    main()
