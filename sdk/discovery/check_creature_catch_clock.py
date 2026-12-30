"""Independently recover the input prefix and first possible action boundary."""

import numpy as np

from creature_batch import require


def clocks(rows, candidate, t):
    require(t is None or type(t) is int and 0 <= t <= 1439, "Response index")
    require(len(rows.states)==len(candidate.states)==7200 and len(rows.commands)==len(candidate.commands)==1440,
            "Missing timing comparison")
    require(rows.start and rows.start==candidate.start, "Reset drift")
    raw = np.array([v[1] != w[1] for v,w in zip(rows.commands,candidate.commands,strict=True)])
    readings = np.array([v[0]!=w[0] for v,w in zip(rows.commands,candidate.commands,strict=True)])
    def actual(z):
        return np.frombuffer(b''.join(c[1]for c in z.commands),dtype='<f4').reshape(1440,8)
    motor = np.any(actual(rows)!=actual(candidate),axis=1)
    state = np.array([p[0]!=q[0] for p,q in zip(rows.states,candidate.states,strict=True)])
    def channels(z):
        up = np.array([v[1]for v in z.states])
        center = np.array([v[3] if v[3] is not None else [np.nan,np.nan] for v in z.states])
        has_center = ~np.isnan(center[:,0])
        return up,center,has_center
    a,x,left = channels(rows)
    b,y,right = channels(candidate)
    level = np.abs(a-b)
    shift = np.abs(x-y)
    common = left & right
    absent = left != right
    support = np.array([v[2]!=w[2] for v,w in zip(rows.states,candidate.states,strict=True)])
    def when(mask, offset=0):
        indices = np.flatnonzero(mask)
        return int(indices[0])+offset if len(indices) else None
    edge = dict(word=when(raw),observation=when(readings),numeric=when(motor),state=when(state,1))
    limit = 1440 if t is None else t
    split = limit*5
    def region(i,j):
        valid = common[i:j]
        care = shift[i:j][valid]
        return dict(start=i+1 if i!=j else None,end=j if i!=j else None,count=j-i,
             peak_x=float(care[:,0].max()) if len(care) else None,peak_y=float(care[:,1].max()) if len(care) else None,
             peak_alignment=float(level[i:j].max()) if i!=j else 0.,comparable_centers=len(care),
             first_alignment=when(level[i:j]>1.e-5,i+1),first_support=when(support[i:j],i+1),
             first_undefined=when(absent[i:j],i+1),first_center=when(np.any(shift[i:j]>1.e-5,axis=1),i+1))
    before,after=region(0,split),region(split,7200)
    physical=(before["peak_alignment"]<=1.e-5 and not support[:split].any() and not absent[:split].any()
              and max(before["peak_x"]or 0.,before["peak_y"]or 0.)<=1.e-5)
    exact=physical and not raw[:limit].any() and not readings[:limit+1].any() and not state[:split].any()
    return dict(first=edge, effect_command=t,first_possible_step=None if t is None else split+1,
                before=before,after=after,within_envelope=physical,exact_inputs_and_states=exact,
                identified=exact and t is not None and bool(motor[t]))
