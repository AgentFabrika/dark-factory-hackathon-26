import sys, time
sys.path.insert(0, "/home/lab/work/starfield-buildathon-2026/challenges/exposure/test")
sys.path.insert(0, "/home/lab/work/band-work/checks/live/mltune")
import world_1 as world
from offline_service import LocalService
from policy_draft import reference_plan_upgrades, make_candidate

def play(selector, seed, **kw):
    q = world.make_quarter(seed, **kw)
    svc = LocalService(selector)
    w = world.World(q, svc, 1)
    r = w.play()
    world.audit(w)
    return r.loss

if __name__ == "__main__":
    seeds = [int(x) for x in sys.argv[1:]] or [1]
    policies = [("ref", reference_plan_upgrades),
                ("A_current", make_candidate(score_mode="current")),
                ("B_expected", make_candidate(score_mode="expected", horizon=60))]
    for seed in seeds:
        out = []
        for name, sel in policies:
            t0 = time.time()
            loss = play(sel, seed)
            out.append(f"{name}={loss}({time.time()-t0:.1f}s)")
        print(f"seed={seed} " + " ".join(out))
