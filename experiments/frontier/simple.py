"""Partial repair discount fixed at 65%. Only the daily service snapshot is used."""
from advanced import plan_day as _rank
from second import plan_starting
policy_name='simple-defer'
PARAMS=(.06,1.3,1.7,7,.35,0,.65,0,0,0,0,0,0,0)
def plan_day(snapshot):
    return _rank(snapshot,params=PARAMS)
