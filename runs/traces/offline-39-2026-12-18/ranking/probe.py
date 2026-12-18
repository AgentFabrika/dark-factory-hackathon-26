"""Distinguish two orderings on synthetic planner inputs, independent of any HTTP fixture."""

import hashlib
import json
import runpy
from pathlib import Path

draft = Path(__file__).with_name("draft.py")
digest = hashlib.sha256(draft.read_bytes()).hexdigest()
assert digest == "7ccb1b60fd1930f836e9c4461861479a38362330fbb0d8c57973a5abb0487d9b"
choose_plan = runpy.run_path(str(draft))["choose_plan"]


def group(name, weight, wait):
    return dict(
        deployment_id=name,
        package="widget",
        current_version="1.0.0",
        feasible_today=True,
        next_feasible_day=1 + wait,
        candidates=[
            dict(
                version="1.1.0",
                closes=[
                    dict(
                        advisory_id="example",
                        weight_today=weight,
                        hold_cost_to_next=weight * wait,
                    )
                ],
                opens=[],
            )
        ],
    )


observations = []
for wait in (1, 5):
    groups = [group("a", 10, 1), group("b", 9, wait)]
    picks = []
    for order in (groups, list(reversed(groups))):
        payload = dict(day=1, observed_day=1, slots=1, groups=order)
        chosen = choose_plan(payload)["upgrades"]
        assert len(chosen) == 1
        picks.append(chosen[0]["deployment_id"])
    assert picks == (["a", "a"] if wait == 1 else ["b", "b"])
    observations.append(
        dict(
            next_window_gap_b=wait,
            today_first="a",
            draft=picks[0],
            reversed_order=picks[1],
            group_a_sum=20,
            group_b_sum=9 + 9 * wait,
        )
    )
print(json.dumps(dict(draft_sha256=digest, observations=observations), indent=2))
