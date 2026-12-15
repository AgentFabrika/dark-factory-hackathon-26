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
    parser = argparse.ArgumentParser(description="Exposure Lab | Dusuk kayip daha iyi.")
    parser.add_argument("seeds", type=int, nargs="*", default=[11, 12, 13])
    parser.add_argument("--full", action="store_true", help="90 gun, 200 kurulum")
    parser.add_argument("--mine", action="store_true", help="deney.py stratejisini de karsilastir")
    parser.add_argument("--csv", type=Path, help="Gunluk verileri yeni bir CSV dosyasina kaydet")
    args = parser.parse_args()
    if args.csv and args.csv.exists():
        parser.error("Dosya zaten var. Yeni bir dosya adi sec.")
    if args.mine:
        from deney import Deney
    totals = {}
    records = []
    print("Exposure Lab | " + ("90 gun" if args.full else "20 gun") +
          " | Dusuk kayip daha iyi. Her satir audit kontrolunden gecti.", flush=True)
    for seed in args.seeds:
        policies = [("referans", plan_starting, None), ("bizim", plan_day, None)]
        if args.mine:
            trial = Deney()
            policies.append(("deney", trial.plan, trial.feedback))
        for name, plan, callback in policies:
            rows = play(seed, plan, full=args.full, feedback=callback)
            loss = rows[-1][-1]
            totals[name] = totals.get(name, 0) + loss
            records.extend((seed, name, *row) for row in rows)
            print(f"seed {seed:>5}   {name:<10} {loss:>12,}", flush=True)
    print("Toplam kayip ve referansa gore azalma")
    for name, loss in totals.items():
        pct = f"{1 - loss / totals['referans']:+.2%}" if totals["referans"] else "n/a"
        print(f"{name:<10} {loss:>12,}   {pct:>9}")
    if args.csv:
        with args.csv.open("x", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["seed", "policy", "day", "slots", "used", "loss", "reward", "total_loss"])
            writer.writerows(records)


if __name__ == "__main__":
    main()
