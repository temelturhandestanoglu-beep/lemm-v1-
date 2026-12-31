"""Open calibration charts with +Z in front. GL clip range is [-1,1]."""
import numpy as np


def projection(near,far,reverse=False,parallel=False):
    if not 0<near<far or parallel and not np.isfinite(far):raise ValueError('clip range')
    if parallel:
        a,b=2/(far-near),-(far+near)/(far-near)
    elif np.isinf(far):
        a,b=1.,-2*near
    else:
        a,b=(far+near)/(far-near),-2*near*far/(far-near)
    if reverse:a,b=-a,-b
    return np.array([[.88,0,0,0],[0,1.32,0,0],[0,0,a,b],
                    [0,0,0,1] if parallel else [0,0,1,0]],'d')


def recover(matrix,ndc,stored,clear):
    if not np.isfinite([*ndc,stored]).all() or stored==clear or not 0<=stored<=1:return None
    point=np.linalg.solve(matrix,[*ndc,2*stored-1,1.])
    if not np.isfinite(point).all() or abs(point[3])<1.e-10:return None
    z=point[2]/point[3]
    return float(z) if z>0 else None


def resized(pixel,flow,source,target):
    if not np.isfinite([*pixel,*flow,*source,*target]).all() or min(*source,*target)<=0:
        raise ValueError('unregistered scale')
    # Sample location and displacement are different transformations.
    scale=np.asarray(target)/np.asarray(source)
    return (np.asarray(pixel)+.5)*scale-.5,np.asarray(flow)*scale


def pose(x=0.,y=0.,z=0.,angle=0.):
    c,s=np.cos(angle),np.sin(angle)
    return np.array([[c,-s,0,x],[s,c,0,y],[0,0,1,z],[0,0,0,1]],'d')


def triangle():
    from gmnet import raster
    viewport=(17,31,1920,1080)
    local=np.array([[-.96,-.58,-1.8,1.],[.87,-.48,.7,1.],[.12,.86,1.6,1.]])
    p=projection(.1,250.)
    weights=np.array([.2,.3,.5])
    initial=pose(z=5)
    result={}
    for name,view,obj in (
            ('static',pose(),initial),('actor',pose(),pose(.3,-.2,5.)),
            ('camera',pose(-.3,.2),initial),('together',pose(-.3,.2),pose(.3,-.2,5.)),
            ('opposed',pose(.3,-.2),pose(.3,-.2,5.)),('spin',pose(),pose(z=5.,angle=.7)),
            ('dolly',pose(z=.75),pose(z=5.7,angle=.15))):
        now=p@view@obj
        old=p@initial
        a,b=local@now.T,local@old.T
        screen_a=np.array([raster(q,viewport) for q in a])
        screen_b=np.array([raster(q,viewport) for q in b])
        # GPU perspective-correct varying of undivided previous clip position.
        alpha=weights/a[:,3]
        alpha/=alpha.sum()
        current=weights@screen_a
        predicted=raster(alpha@b,viewport)-current
        naive=weights@(screen_b-screen_a)
        # Independent ray/plane intersection for this screen position.
        ray=np.linalg.solve(now,[2*(current[0]+.5-viewport[0])/viewport[2]-1,
                                 1-2*(current[1]+.5-viewport[1])/viewport[3],0.,1.])
        camera=np.linalg.solve(view@obj,[0.,0.,0.,1.])[:3]
        direction=ray[:3]/ray[3]-camera
        n=np.cross(local[1,:3]-local[0,:3],local[2,:3]-local[0,:3])
        point=camera+direction*((local[0,:3]-camera)@n)/(direction@n)
        exact=raster(old@np.r_[point,1.],viewport)-current
        result[name]=dict(flow=exact.tolist(),error=float(np.linalg.norm(predicted-exact)),
                          naive_error=float(np.linalg.norm(naive-exact)))
    return result
