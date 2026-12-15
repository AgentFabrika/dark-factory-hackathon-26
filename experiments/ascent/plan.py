"""Frozen before evaluating 93501..93512. Public stage-1 simulator only."""
from advanced import plan_day as _rank
from second import plan_starting
policy_name='defer-partial-v3'
PARAMS=(.06,1.3,1.7,7,.35,0,.65,0,0,-.35,0,0,0,0)

def plan_day(snapshot):
    return _rank(snapshot,params=PARAMS,aging=.6,delay=10)
