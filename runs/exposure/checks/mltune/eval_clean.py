import sys
sys.path.insert(0, "/home/lab/work/starfield-buildathon-2026/challenges/exposure/test")
sys.path.insert(0, "/home/lab/work/band-work/checks/live/mltune")
import world_1 as world
from offline_service import LocalService
from policy_clean import reference_plan_upgrades, select_upgrades

if __name__ == "__main__":
    mode = sys.argv[1]
    seeds = [int(x) for x in sys.argv[2:]]
    selector = reference_plan_upgrades if mode == "reference" else select_upgrades
    for seed in seeds:
        quarter = world.make_quarter(seed)
        service = LocalService(selector)
        played = world.World(quarter, service, 1)
        result = played.play()
        world.audit(played)
        print(f"mode={mode} seed={seed} loss={result.loss}")
