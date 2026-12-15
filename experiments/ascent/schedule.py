"""Development comparisons. Re-plan the next seven days after each observation."""
import json,features,linear
from math import exp
from functools import partial
params=json.load(open('history.json'))[-1]['params']
def blend(coef,extended=False):
    import smallclass
    weights=json.load(open('expanded.json'))[-1]['params'] if extended else params
    def day(s):
        keys,x=features.options(s)
        merit=linear.rank(s,weights,detail=True)
        scores=[merit[k[:2]]+coef*smallclass.score(row) for k,row in zip(keys,x)]
        return features.pick(keys,scores,s['slots'])
    return day

def auction(reserve):
    import numpy as np
    from scipy.optimize import linear_sum_assignment
    def day(s):
        if not s['slots']:return []
        wd=s['day']%7
        eligible={d['deployment_id']:d['windows'] for d in s['deployments']}
        # Include currently ineligible pairs to estimate competition for future slots.
        all_day=dict(s,deployments=[dict(d,windows=[*d['windows'],wd]) if wd not in d['windows'] else d for d in s['deployments']])
        keys,x=features.options(all_day)
        if not x:return []
        merit=linear.rank(all_day,params,detail=True)
        priority=np.array([exp(min(11,merit[k[:2]]*.57)) for k in keys])
        days=[0]*s['slots']
        for t in range(1,8):
            days.extend([t]*round((36 if (wd+t)%7<5 else 12)*(1-reserve)))
        rewards=np.zeros((len(keys),8))
        for j,(i,p,v,target) in enumerate(keys):
            for t in range(8):
                if (wd+t)%7 in eligible[i]:
                    rewards[j,t]=priority[j]*(9-t)
        # A constant larger than all future earnings forces full use of day 0.
        rewards[:,0]+=np.where(rewards[:,0]>0,1e9,-1e9)
        m=rewards[:,days].T
        slots,items=linear_sum_assignment(m,maximize=True)
        chosen=[i for slot,i in zip(slots,items) if slot<s['slots'] and m[slot,i]>0]
        return [dict(deployment_id=keys[j][0],package=keys[j][1],version=keys[j][3]) for j in sorted(chosen)]
    return day
