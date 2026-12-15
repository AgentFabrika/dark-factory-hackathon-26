"""Optional classifier residual on the evolved, snapshot-only priority."""
import features,smallclass,linear
from frozen import PARAMS,plan_day as lean
from second import plan_starting
policy_name='evolved-priority-v4-plus'
def use_lean(s):
    # The feed limit permits 180,000 rows and 9,000 distinct pairs. Avoid
    # constructing the second feature table and walking 100 trees on large days.
    return len(s['open_exposures'])>6000 or any(len(a['ranges'])!=1 for a in s['advisories'])

def plan_day(s):
    if not s['slots']:return []
    if use_lean(s):return lean(s)
    keys,x=features.options(s)
    merit=linear.rank(s,PARAMS,detail=True)
    scores=[merit[k[:2]]+.12*smallclass.score(row) for k,row in zip(keys,x)]
    return features.pick(keys,scores,s['slots'])
