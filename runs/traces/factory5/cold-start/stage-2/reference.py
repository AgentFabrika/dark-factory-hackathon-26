def choose(day, slots, state, reference=False):
    options = sorted(
        state["options"],
        key=lambda o: (-o["weight"], o["deployment_id"], o["advisory_id"]),
    )

    used_slots = 0
    paid_capacity = set()
    upgraded = set()
    result = []

    for option in options:
        deployment_id = option["deployment_id"]
        ecosystem = option["ecosystem"]
        package = option["package"]

        upgrade_key = (deployment_id, ecosystem, package)
        if upgrade_key in upgraded:
            continue

        for version in option["targets"]:
            if ecosystem == "plain":
                capacity_key = (deployment_id, package)
            else:
                capacity_key = (ecosystem, package, version)

            if capacity_key in paid_capacity:
                result.append({
                    "deployment_id": deployment_id,
                    "ecosystem": ecosystem,
                    "package": package,
                    "version": version,
                })
                upgraded.add(upgrade_key)
                break

            if used_slots < slots:
                used_slots += 1
                paid_capacity.add(capacity_key)
                result.append({
                    "deployment_id": deployment_id,
                    "ecosystem": ecosystem,
                    "package": package,
                    "version": version,
                })
                upgraded.add(upgrade_key)
                break

    return result
