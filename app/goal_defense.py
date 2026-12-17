"""Features shared by the lab trainer and optional offline runner.
The supplemental policy sees relative car motion and the incoming shot.
"""
import numpy as np

def features(obs):
    v=np.atleast_2d(obs).astype(np.float32,copy=False)
    xyz=np.array([4096.,6000.,2044.],dtype=np.float32)
    me=v[:,52:55]*xyz
    them=v[:,72:75]*xyz
    ball=v[:,:3]*xyz
    delta=them-me
    my_v=v[:,61:64]*2300
    their_v=v[:,81:84]*2300
    dv=their_v-my_v
    gap=np.linalg.norm(delta[:,:2],axis=1)
    speed=np.linalg.norm(their_v[:,:2],axis=1)
    closing=-(delta[:,:2]*dv[:,:2]).sum(axis=1)
    t=closing/np.maximum((dv[:,:2]**2).sum(axis=1),10000.)
    miss=delta+dv*np.clip(t,0,1)[:,None]
    cross=(delta[:,0]*dv[:,1]-delta[:,1]*dv[:,0])/np.maximum(np.linalg.norm(dv[:,:2],axis=1),100.)
    shot=(ball-me)
    # Restrict the secondary network to a low shot towards our goal with a
    # fast approaching attacker. No changes elsewhere or after leaving the wheels.
    mask=((me[:,1]<-2350)&(np.abs(me[:,0])<2200)&(v[:,69]>.5)&(v[:,68]<=0)&(me[:,2]<80)
          &(ball[:,1]<500)&(ball[:,2]<500)&(v[:,4]<-.10)&(shot[:,1]>-300)
          &(speed>1300)&(their_v[:,1]<-480)&(them[:,2]<220)&(v[:,88]<=0)
          &(gap<1560)&(t>0)&(t<.82)&(np.linalg.norm(miss[:,:2],axis=1)<690))
    x=np.column_stack((delta/1200, dv/2300, v[:,55:57], v[:,61:63], v[:,75:77], v[:,81:83],
                       shot/3500,v[:,3:6],v[:,67],me[:,0]/1000,(me[:,1]+4800)/1000,
                       gap/1200,speed/2300,t*2,miss[:,:2]/300,cross/300,
                       np.abs(cross)/300,np.abs(cross)/120,t*4-1))
    return np.clip(x,-3.,3.).astype(np.float32,copy=False),mask

def scores(net,x):
    for k in ("0","2","4"):
        x=x@net[k+".weight"].T+net[k+".bias"]
        if k!="4":
            np.tanh(x,out=x)
    return x

def collision_view(obs,x):
    v=np.atleast_2d(obs)
    u=v[:,75:77]
    velocity=v[:,81:83]
    toward=x[:,:2]
    # A car that has just started turning can look like a straight-line hit
    # until its velocity catches up with the steering.
    cross=(u[:,0]*velocity[:,1]-u[:,1]*velocity[:,0])
    pointing=u[:,1]*toward[:,0]-u[:,0]*toward[:,1]
    return np.clip(np.column_stack((x,v[:,64:67],v[:,84:87],v[:,89:92],
                        cross*10,pointing*6,v[:,86]*2,v[:,69])), -3,3).astype(np.float32)


def decide(net,obs,normal):
    x,mask=features(obs)
    if "limits" in net:
        seconds, distance = net["limits"]
        # The last three features are |cross-track miss|/300, /120 and 4*t-1.
        mask &= (x[:,-1] < 4.*seconds - 1.) & (x[:,-3] < distance/300.)
    if "threshold" in net and mask.any():
        r=collision_view(obs,x)[mask]
        for k in ("risk0","risk2","risk4"):
            r=r@net[k+".weight"].T+net[k+".bias"]
            if k!="risk4":
                np.tanh(r,out=r)
        mask[mask]=r[:,0]>float(net["threshold"])
    if not mask.any():
        return normal
    out=normal.copy()
    proposed=net["ids"][scores(net,x[mask]).argmax(1)]
    out[mask]=np.where(proposed<0,out[mask],proposed)
    return out
