"""Configuration switch between the reference policy and the optimized policy module.

POLICY_SWITCH is a constant in code.  "reference" uses the stage-2 starting policy
implemented in the service; "optimized" calls stage-2/policy.py and falls back to the
reference policy if the module fails, is slow, or returns an illegal plan.
"""

POLICY_SWITCH = "optimized"
