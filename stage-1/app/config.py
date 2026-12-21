"""Configuration switch between the reference policy and the optimized policy module.

POLICY_SWITCH is a constant in code.  "reference" uses the starting policy of spec §14
implemented in the service; "optimized" calls stage-1/policy.py::build_plan and falls back
to the reference policy if the module fails, is slow or returns an illegal plan.
"""

POLICY_SWITCH = "reference"
