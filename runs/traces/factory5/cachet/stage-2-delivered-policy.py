def choose(objects, history, capacity):
    t = len(history) - 1
    u = t + 1
    current = history[-1] if history else []
    expired = set()
    pinned = []
    for oid, obj in objects.items():
        exp = obj.get("expires_tick")
        if exp is not None and exp <= u:
            expired.add(oid)
        elif obj.get("pinned", False):
            pinned.append(oid)
    chosen = set(pinned)
    left = capacity - sum(objects[oid]["size"] for oid in pinned)
    counts = {}
    for oid in current:
        if oid in objects and oid not in chosen and oid not in expired:
            counts[oid] = counts.get(oid, 0) + 1
    for oid in sorted(counts, key=lambda x: (-counts[x], x)):
        size = objects[oid]["size"]
        if size <= left:
            chosen.add(oid)
            left -= size
    return sorted(chosen)
