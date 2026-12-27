"""Paired control, single candidate trial. Always label preliminary."""
from run import *
import stripe

def first(model):
    rec,taps=once(model,'a',False)
    tr=s.LAB/('batch/trace42_stream_'+model+'a')
    dt=g.load(s.D.parent/'one/control'/(model+'.json'))
    direct=s.LAB/'direct41'/(model+'-stripe-a')/'colour.rgba'
    db=s.LAB/'direct41'/(model+'-stripe-b')/'colour.rgba'
    check(s.sha(direct)==s.sha(db)==dt['identity']['direct']['rgba'],'different natural pass')
    target=stripe.read_rgba(direct)[0].astype('i4')
    cand=stripe.read_rgba(tr/'event.rgba')[0].astype('i4')
    per_frame=[]
    for i,(x,y) in enumerate(zip(cand,target,strict=True)):
        d=x-y
        per_frame.append(dict(t=i,changed=int((d!=0).any(-1).sum()),peak=int(np.abs(d).max()),
                              rms=matched.rms(d)))
    report=dict(status='one_candidate_trial_only',model=model,trial=rec,native_control=dt['identity']['direct'],
                trace={k:inspect(x,k) for k,x in taps.items()},frames=per_frame,
                rms=matched.rms(cand-target),script=s.sha(Path(__file__)))
    w.save(s.D/(model+'-first.json'),report)
    for row,stage in zip(per_frame,report['trace']['event'][1:],strict=True):
        print(row,stage['input_diff_rgb8'],stage.get('history_vs_previous_answer',stage.get('same_frame_response_gap')))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('model',choices=g.MODELS)
    first(p.parse_args().model)
