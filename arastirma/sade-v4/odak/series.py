"""Run the pinned full Omuz fixture, changing only the names and shader generator."""
from pathlib import Path
import runpy, sys
D = Path(__file__).resolve().parent
groups = {'centre': ('shader', 'shield solo union secant')}
groups['fit'] = ('fitshader', 'plain level ratio localfit')
groups['grad'] = ('gradshader', 'grad track tangent firm')
groups['mix'] = ('mixshader', 'arc bow span impulse')
groups["echo"] = ("echoshader", "bridge chord slew lead")
groups["residual"] = ("residualshader", "flux orient split equal")
groups["recovery"] = ("recoveryshader", "reclaim settle hinge balance")
groups["opening"] = ("openingshader", "joint radial collar rebuild")
groups["invariant"] = ("invariantshader", "netgain potential bend combined")
groups["jointfit"] = ("jointshader", "plane facet rivet relief")
groups["tonal"] = ("tonalshader", "timbre ochre vellum agate")
groups["flow"] = ("flowshader", "drift traverse axial margin")
groups["band"] = ("bandshader", "sector canal ellipse quartz")
groups["nullspace"] = ("nullshader", "basalt lumen helium horizon")
groups["gap"] = ("gapshader", "zircon opal galena umber")
groups["spectrum"] = ("spectrumshader", "prizm amber iris topaz")
groups["support"] = ("supportshader", "cairn talus mica shale")
groups["lock"] = ("lockshader", "flint slate jasper chert")
groups["grove"] = ("groveshader", "reed willow larch alder")
groups["crown"] = ("crownshader", "elm cedar pine spruce")
groups["glade"] = ("gladeshader", "ash birch beech maple")
groups["bough"] = ("boughshader", "hazel holly aspen rowan")
groups["orchard"] = ("orchardshader", "olive cherry plum quince")
def script(phase):
    gen = runpy.run_path(str(D.parent/'izlek/series.py'))
    gen['groups'].update(groups)
    old = gen['script'](phase)
    assert old.count('gen=../izlek/') == 1
    return old.replace('gen=../izlek/','gen=../odak/')
if __name__=='__main__': print(script(sys.argv[1]))
