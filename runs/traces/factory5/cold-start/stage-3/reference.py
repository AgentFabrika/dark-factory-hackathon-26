def choose(day, slots, state, reference=False):
    def ordered_rows():
        return sorted(
            state["options"],
            key=lambda row: (
                -row["weight"],
                row["deployment_id"],
                row["advisory_id"],
            ),
        )

    select = state["select"]

    while True:
        changed = False

        for row in ordered_rows():
            if select(row, bundle=False, newest=False):
                changed = True

        if changed:
            continue

        bundled = False

        for row in ordered_rows():
            if select(row, bundle=True, newest=False):
                bundled = True
                break

        if not bundled:
            return state["result"]
