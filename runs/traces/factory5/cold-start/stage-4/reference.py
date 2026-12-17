def choose(day, slots, state, reference=False):
    while True:
        order = sorted(
            state["options"],
            key=lambda row: (
                -row["weight"],
                row["deployment_id"],
                row["advisory_id"],
            ),
        )

        changed = False
        for row in order:
            if state["select"](row, bundle=False, newest=False):
                changed = True

        if changed:
            continue

        bundled = False
        for row in order:
            if state["select"](row, bundle=True, newest=False):
                bundled = True
                break

        if not bundled:
            return state["result"]
