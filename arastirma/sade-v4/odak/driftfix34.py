"""Score the immutable Drift capture. Bind only the collector's plan to the original Drift plan."""
import sys
import driftrun31 as r

PREPARED='d48f4b10e01bfcfb7228afd62bad804b15d5c2a06782a0add585c8c6f0f02104'
RECORD='79f06d58f5b7bc632d0060e5b992ada38a3f2b1fa667b2a61de7db43d87bd523'
INPUT='73ea0359b569833662d79199f6fc35d240cc8974b884e848feed0c55ec4411d8'
collect=r.bind(r.collect,PLAN=r.PLAN)
main=r.bind(r.main,collect=collect)

def check():
    r.require(r.collect.__globals__['PLAN']==r.H.PLAN!=r.PLAN,'original mismatch')
    r.require(r.prepare.__globals__['PLAN']==r._base_verify.__globals__['PLAN']==r.PLAN,'plan identity')
    r.require(collect.__code__ is r.collect.__code__ and
              {k for k,v in collect.__globals__.items()if r.collect.__globals__[k] is not v}=={'PLAN'},
              'collector change')
    r.require(collect.__globals__['verify'] is r.verify,'unchanged validation')
    r.R.verify(r.PLAN,r.PLAN_PIN)
    r.R.verify(r.D/'evidence/drift31_input.json',INPUT)
    r.R.verify(r.D/'evidence/drift31_prepared.json',PREPARED)
    r.R.verify(r.D/'evidence/drift31_record.json',RECORD)
    r.require(r.R.read(r.D/'evidence/drift31_input.json')['plan_sha256']==r.PLAN_PIN,'input plan')

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    check()
    r.require(len(sys.argv)==7 and sys.argv[1]=='score' and sys.argv[3:5]==[PREPARED,RECORD]
              and sys.argv[5]in ('--out','--verify'),'score only')
    main()
