def prior_select(objects, history, capacity):
    if capacity <= 0:
        return []
    current = history[-1] if history else []
    counts = {}
    for oid in current:
        if oid in objects:
            counts[oid] = counts.get(oid, 0) + 1
    items = []
    for oid, cnt in counts.items():
        obj = objects[oid]
        items.append((oid, obj["size"], cnt * obj["fetch_cost"], cnt))
    def pick(order):
        left, chosen, value = capacity, [], 0
        for oid, size, val, cnt in order:
            if size <= left:
                chosen.append(oid)
                left -= size
                value += val
        return chosen, value
    orders = [
        sorted(items, key=lambda x: (-x[3], x[0])),
        sorted(items, key=lambda x: (-x[2], -x[3], x[0])),
        sorted(items, key=lambda x: (-(x[2] / x[1]), -x[2], x[0])),
    ]
    best, best_value = pick(orders[0])
    for order in orders[1:]:
        chosen, value = pick(order)
        if value > best_value:
            best, best_value = chosen, value
    left = capacity - sum(objects[oid]["size"] for oid in best)
    if left > 0:
        chosen_set = set(best)
        prev = {}
        if len(history) >= 2:
            for oid in history[-2]:
                if oid in objects and oid not in chosen_set:
                    prev[oid] = prev.get(oid, 0) + 1
        rest = [oid for oid in objects if oid not in chosen_set]
        rest.sort(key=lambda oid: (-((prev.get(oid, 0) + 1) * objects[oid]["fetch_cost"] / objects[oid]["size"]), oid))
        for oid in rest:
            size = objects[oid]["size"]
            if size <= left:
                best.append(oid)
                left -= size
    return sorted(best)

def choose(objects, history, capacity):
    next_tick=len(history)
    active={k:o for k,o in objects.items() if o.get("expires_tick") is None or o["expires_tick"]>next_tick}
    forced={k for k,o in active.items() if o.get('pinned')}
    remaining=capacity-sum(active[k]['size'] for k in forced)
    eligible={k:o for k,o in active.items() if k not in forced}
    return sorted(forced | set(prior_select(eligible,history,remaining)))
