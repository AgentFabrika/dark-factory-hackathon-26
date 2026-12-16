"""Exposure Lab. Compare daily patch policies on identical synthetic worlds."""
import argparse
import csv
from pathlib import Path

import world_1
from offline_service import LocalService
from planning import plan_starting, plan_day

SMALL = dict(deployments=24, teams=4, packages=24, advisories=70, days=20)


def play(seed, plan, *, full=False, feedback=None):
    """Return daily records after the simulator has audited the final state."""
    service = LocalService(plan)
    quarter = world_1.make_quarter(seed, **({} if full else SMALL))
    world = world_1.World(quarter, service, 1)
    rows = []
    while not world.finished():
        day, before = world.day, world.result.loss
        world.step()
        loss = world.result.loss - before
        rows.append((day, quarter["days"][day]["slots"], len(service.plans[day]),
                     loss, -loss, world.result.loss))
        if feedback is not None:
            feedback(-loss, world.finished())
    world_1.audit(world)
    return rows


def main():
    parser = argparse.ArgumentParser(description="Exposure Lab | Lower loss is better.")
    parser.add_argument("seeds", type=int, nargs="*", default=[11, 12, 13])
    parser.add_argument("--full", action="store_true", help="90 days, 200 deployments")
    parser.add_argument("--mine", action="store_true", help="also run the policy in custom_policy.py")
    parser.add_argument("--csv", type=Path, help="write daily results to a new CSV file")
    args = parser.parse_args()
    if args.csv and args.csv.exists():
        parser.error("File already exists. Choose a new filename.")
    if args.mine:
        from custom_policy import CustomPolicy
    totals = {}
    records = []
    print("Exposure Lab | " + ("90 days" if args.full else "20 days") +
          " | Lower loss is better. Each result is printed after the world audit passes.", flush=True)
    for seed in args.seeds:
        policies = [("baseline", plan_starting, None), ("planner", plan_day, None)]
        if args.mine:
            trial = CustomPolicy()
            policies.append(("custom", trial.plan, trial.feedback))
        for name, plan, callback in policies:
            rows = play(seed, plan, full=args.full, feedback=callback)
            loss = rows[-1][-1]
            totals[name] = totals.get(name, 0) + loss
            records.extend((seed, name, *row) for row in rows)
            print(f"seed {seed:>5}   {name:<10} {loss:>12,}", flush=True)
    print("Total loss and reduction from the baseline")
    for name, loss in totals.items():
        pct = f"{1 - loss / totals['baseline']:+.2%}" if totals["baseline"] else "n/a"
        print(f"{name:<10} {loss:>12,}   {pct:>9}")
    if args.csv:
        with args.csv.open("x", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["seed", "policy", "day", "slots", "used", "loss", "reward", "total_loss"])
            writer.writerows(records)


if __name__ == "__main__":
    main()
