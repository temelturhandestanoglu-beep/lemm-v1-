"""Synchronous 256x256 software Vulkan test of two-slot, ungraded Interleaved."""
import os
from pathlib import Path
import ctypes as ct
import numpy as np
HERE=Path(__file__).resolve().parent
if not os.getenv('VK_ICD_FILENAMES') and not os.getenv('VK_DRIVER_FILES'):
    os.environ['VK_ICD_FILENAMES']='/tmp/vktools/vk_swiftshader_icd.json'
lib=ct.CDLL(str(HERE/'libinterleaved.so'))
P=ct.c_void_p
lib.lastError.restype=ct.c_char_p
lib.createCtx.argtypes=[ct.POINTER(P),ct.c_char_p,ct.c_char_p]
lib.preCall.argtypes=[P,ct.c_uint32]+[P]*6
lib.postCall.argtypes=[P]*3
lib.resetCtx.argtypes=[P]*5
lib.releaseCtx.argtypes=[P]
lib.releaseCtx.restype=None
def check(e):
    if e:raise RuntimeError(lib.lastError().decode())
def rgba(x,c=3):
    x=np.asarray(x)
    if x.shape!=(256,256,c) or not np.isfinite(x).all():raise ValueError('256x256x%d finite array needed'%c)
    a=np.ones((256,256,4),dtype='f2')
    a[:,:,:c]=x
    return a
def invoke(f,pre,*args):
    check(f(*pre,*(x.ctypes.data for x in args)))
def rgb(a):return a[...,:3].astype('f')
class Vulkan:
    def __init__(self,arm):
        if arm not in ('ortak','sade','bolgesel'):raise ValueError(arm)
        self.arm=arm
        self.ctx=P()
        check(lib.createCtx(ct.byref(self.ctx),os.fsencode(HERE),arm.encode()))
        self._g,self._h,self._i,self._o=np.zeros((4,256,256,4),'f2')
        self._t=np.zeros((256,256),'f2')
        self.state='new'
    def close(self):
        if getattr(self,'ctx',None):
            lib.releaseCtx(self.ctx)
            self.ctx=P()
            self.state='closed'
    def __del__(self):self.close()
    def reset(self,x,first,second):
        assert self.ctx
        invoke(lib.resetCtx,[self.ctx],rgba(x),rgba(first),rgba(second),self._o)
        self._i.fill(0)
        self._t.fill(1)
        self.state='ready'
        return rgb(self._o)
    def pre(self,x,mv,slot):
        if self.state!='ready' or slot not in (0,1):raise ValueError('reset or post, then pre with slot 0 or 1')
        invoke(lib.preCall,[self.ctx,int(slot)],rgba(x),rgba(mv,2),self._g,self._h,self._i,self._t)
        self.state='posting'
        return rgb(self._g),rgb(self._h)
    def age(self):
        a=self._i[...,3].astype('f')
        return np.where(a<-1.5,np.clip(np.floor(-a-.5),1,12),np.float32(12))
    def trust(self):return self._t.astype('f')
    def other(self):return rgb(self._i)
    def post(self,answer):
        if self.state!='posting':raise ValueError('call pre first')
        invoke(lib.postCall,[self.ctx],rgba(answer),self._o)
        self.state='ready'
        return rgb(self._o)
