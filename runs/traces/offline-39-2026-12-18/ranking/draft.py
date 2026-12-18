from operator import itemgetter

__all__ = ["choose_plan"]

_GET_WEIGHT = itemgetter("weight_today")
_GET_HOLD = itemgetter("hold_cost_to_next")
_GET_OPEN_WEIGHT = itemgetter("weight_if_opened_today")


def _version_key(version):
    parts = version.split(".")
    if len(parts) == 3:
        try:
            return (0, int(parts[0]), int(parts[1]), int(parts[2]), version)
        except (TypeError, ValueError):
            pass
    return (1, 0, 0, 0, str(version))


def choose_plan(payload):
    slots = payload.get("slots", 0)
    if not isinstance(slots, int) or isinstance(slots, bool) or slots <= 0:
        return {"upgrades": []}
    groups = payload.get("groups")
    if not groups:
        return {"upgrades": []}

    best_by_group = {}
    version_key = _version_key
    get_weight = _GET_WEIGHT
    get_hold = _GET_HOLD
    get_open_weight = _GET_OPEN_WEIGHT
    for group in groups:
        if not group["feasible_today"]:
            continue
        candidates = group["candidates"]
        if not candidates:
            continue
        deployment = group["deployment_id"]
        package = group["package"]

        best_version = None
        best_combined = 0
        best_immediate = 0
        best_deferral = 0
        best_vkey = None
        for candidate in candidates:
            closes = candidate["closes"]
            if not closes:
                continue
            if len(closes) == 1:
                exposure = closes[0]
                closed_today = exposure["weight_today"]
                closed_hold = exposure["hold_cost_to_next"]
            else:
                closed_today = sum(map(get_weight, closes))
                closed_hold = sum(map(get_hold, closes))
            opens = candidate["opens"]
            if not opens:
                immediate = closed_today
                deferral = closed_hold
            else:
                if len(opens) == 1:
                    exposure = opens[0]
                    opened_today = exposure["weight_if_opened_today"]
                    opened_hold = exposure["hold_cost_to_next"]
                else:
                    opened_today = sum(map(get_open_weight, opens))
                    opened_hold = sum(map(get_hold, opens))
                immediate = closed_today - opened_today
                deferral = closed_hold - opened_hold
            combined = immediate + deferral
            if best_version is None:
                best_version = candidate["version"]
                best_combined = combined
                best_immediate = immediate
                best_deferral = deferral
                best_vkey = None
                continue
            if combined > best_combined:
                better = True
            elif combined < best_combined:
                better = False
            elif immediate > best_immediate:
                better = True
            elif immediate < best_immediate:
                better = False
            elif deferral > best_deferral:
                better = True
            elif deferral < best_deferral:
                better = False
            else:
                version = candidate["version"]
                if best_vkey is None:
                    best_vkey = version_key(best_version)
                better = version_key(version) < best_vkey
            if better:
                best_version = candidate["version"]
                best_combined = combined
                best_immediate = immediate
                best_deferral = deferral
                best_vkey = None

        if best_version is None:
            continue
        group_key = (
            -best_combined,
            -best_immediate,
            -best_deferral,
            deployment,
            package,
        )
        record = (group_key, deployment, package, best_version)
        key = (deployment, package)
        existing = best_by_group.get(key)
        if existing is None or group_key < existing[0]:
            best_by_group[key] = record

    if not best_by_group:
        return {"upgrades": []}

    ranked = sorted(best_by_group.values(), key=lambda item: item[0])[:slots]
    ranked.sort(key=lambda item: (item[1], item[2]))
    return {
        "upgrades": [
            {
                "deployment_id": record[1],
                "package": record[2],
                "version": record[3],
            }
            for record in ranked
        ]
    }
