"""Rule 3/4 dependency reasoning and bundle search for Stage 3 plans."""
from __future__ import annotations

from .versions import parse_version


class _Rel:
    __slots__ = ("version_key", "version_text", "yanked", "requires")

    def __init__(self, version_key, version_text, yanked, requires):
        self.version_key = version_key
        self.version_text = version_text
        self.yanked = yanked
        self.requires = requires


class _State:
    __slots__ = ("version_key", "version_text", "upgraded", "requires",
                 "cost", "fixed")

    def __init__(self, version_key, version_text, upgraded, requires,
                 cost=0, fixed=False):
        self.version_key = version_key
        self.version_text = version_text
        self.upgraded = upgraded
        self.requires = requires
        self.cost = cost
        self.fixed = fixed


def _parse_requires(ecosystem, raw):
    result = []
    for req in raw or ():
        rng = req.get("range", {})
        introduced = rng.get("introduced")
        fixed = rng.get("fixed")
        result.append((
            req["package"],
            None if introduced is None else parse_version(introduced, ecosystem),
            None if fixed is None else parse_version(fixed, ecosystem),
        ))
    return tuple(result)


class ReleaseCatalog:
    def __init__(self, releases_snapshot):
        self.by_pkg = {}
        self.sorted_by_pkg = {}
        for ecosystem, packages in releases_snapshot.items():
            for package, rows in packages.items():
                by_key = {}
                for row in rows:
                    key = parse_version(row["version"], ecosystem)
                    by_key[key] = _Rel(
                        key, row["version"], bool(row.get("yanked")),
                        _parse_requires(ecosystem, row.get("requires", ())))
                self.by_pkg[(ecosystem, package)] = by_key
                self.sorted_by_pkg[(ecosystem, package)] = [
                    record for _key, record in sorted(by_key.items())]

    def release(self, ecosystem, package, version_key):
        return self.by_pkg.get((ecosystem, package), {}).get(version_key)

    def releases(self, ecosystem, package):
        return self.sorted_by_pkg.get((ecosystem, package), ())


def _in_key_range(key, introduced, fixed):
    if introduced is not None and key < introduced:
        return False
    if fixed is not None and not key < fixed:
        return False
    return True


def _outside_key_ranges(key, ranges_keys):
    for introduced, fixed in ranges_keys:
        if _in_key_range(key, introduced, fixed):
            return False
    return True


def ranges_keys(ranges, ecosystem):
    result = []
    for one in ranges:
        introduced = one["introduced"]
        fixed = one["fixed"]
        result.append((
            None if introduced is None else parse_version(introduced, ecosystem),
            None if fixed is None else parse_version(fixed, ecosystem),
        ))
    return tuple(result)


def _unary_ok(requires, running_names):
    for target, _introduced, _fixed in requires:
        if target not in running_names:
            return False
    return True


def group_upgrades(upgrades):
    grouped = {}
    for item in upgrades:
        ecosystem = item["ecosystem"]
        key = parse_version(item["version"], ecosystem)
        grouped.setdefault(item["deployment_id"], {})[
            (ecosystem, item["package"])] = (key, item["version"])
    return grouped


def slot_usage(upgrades):
    used = set()
    count = 0
    for item in upgrades:
        ecosystem = item["ecosystem"]
        key = parse_version(item["version"], ecosystem)
        if ecosystem == "plain":
            count += 1
        else:
            slot = (ecosystem, item["package"], key)
            if slot not in used:
                used.add(slot)
                count += 1
    return used, count


def _current_state(catalog, ecosystem, package, version_text):
    key = parse_version(version_text, ecosystem)
    rel = catalog.release(ecosystem, package, key)
    requires = rel.requires if rel is not None else ()
    return _State(key, version_text, False, requires, 0, False)


def _final_states(snapshot, catalog, dep_id, upgrade_map):
    running = snapshot["running"].get(dep_id) or {}
    final = {}
    for ecosystem, packages in running.items():
        for package, version_text in packages.items():
            entry = upgrade_map.get((ecosystem, package))
            if entry is not None:
                target_key, target_text = entry
                rel = catalog.release(ecosystem, package, target_key)
                requires = rel.requires if rel is not None else ()
                final[(ecosystem, package)] = _State(
                    target_key, target_text, True, requires, 0, True)
            else:
                key = parse_version(version_text, ecosystem)
                rel = catalog.release(ecosystem, package, key)
                requires = rel.requires if rel is not None else ()
                final[(ecosystem, package)] = _State(
                    key, version_text, False, requires, 0, False)
    return final


def check_rule3(snapshot, catalog, grouped):
    """Return None if rule-3 requirement compatibility holds for grouped."""
    for dep_id, upgrade_map in grouped.items():
        if not upgrade_map:
            continue
        final = _final_states(snapshot, catalog, dep_id, upgrade_map)
        for (ecosystem, package), owner in final.items():
            for target, introduced, fixed in owner.requires:
                target_state = final.get((ecosystem, target))
                if owner.upgraded or (target_state is not None and
                                      target_state.upgraded):
                    if target_state is None or not _in_key_range(
                            target_state.version_key, introduced, fixed):
                        return (dep_id, ecosystem, package, target)
    return None


def single_upgrade_allowed(snapshot, catalog, grouped, used_slots,
                           slot_count, dep_id, ecosystem, package, rel):
    day = snapshot["day"]
    deployment = snapshot["deployments"].get(dep_id)
    if deployment is None or deployment.get("frozen") or \
            day % 7 not in deployment["windows"]:
        return False
    dep_map = grouped.get(dep_id, {})
    if (ecosystem, package) in dep_map:
        return False
    slots = snapshot["slots"]
    if ecosystem == "plain":
        cost = 1
    else:
        slot = (ecosystem, package, rel.version_key)
        cost = 0 if slot in used_slots else 1
    if slot_count + cost > slots:
        return False
    new_map = dict(dep_map)
    new_map[(ecosystem, package)] = (rel.version_key, rel.version_text)
    return check_rule3(snapshot, catalog, {dep_id: new_map}) is None


def _pair_ok(v, sv, q, sq):
    if sv.upgraded or sq.upgraded:
        for target, introduced, fixed in sv.requires:
            if target == q and not _in_key_range(
                    sq.version_key, introduced, fixed):
                return False
        for target, introduced, fixed in sq.requires:
            if target == v and not _in_key_range(
                    sv.version_key, introduced, fixed):
                return False
    return True


def _solve_csp(variables, domains, neighbors, x, budget, max_upgrades):
    """Find one compatible assignment; returns {package: _State} or None."""
    variables = list(variables)
    doms = {var: list(domains[var]) for var in variables}

    def dfs(current, remaining, count_used, assignment):
        if not current:
            return assignment
        if x in current:
            xstates = current[x]
            if max_upgrades is not None and count_used + 1 > max_upgrades:
                return None
            if not any(state.cost <= remaining for state in xstates):
                return None
        chosen = None
        best_key = None
        for var in current:
            size = len(current[var])
            if size == 1:
                key = (0, 0, var)
            elif var == x:
                key = (1, 0, var)
            else:
                key = (2, size, var)
            if best_key is None or key < best_key:
                best_key = key
                chosen = var
        states = current[chosen]
        if chosen != x:
            states = sorted(states, key=lambda st: (
                1 if st.upgraded and not st.fixed else 0, st.version_key))
        else:
            states = sorted(states, key=lambda st: st.version_key)
        for state in states:
            if state.cost > remaining:
                continue
            add_count = 1 if (state.upgraded and not state.fixed) else 0
            if max_upgrades is not None and \
                    count_used + add_count > max_upgrades:
                continue
            new_remaining = remaining - state.cost
            new_count = count_used + add_count
            next_doms = dict(current)
            del next_doms[chosen]
            failed = False
            for neighbor in neighbors.get(chosen, ()):
                if neighbor not in next_doms:
                    continue
                filtered = [st for st in next_doms[neighbor]
                            if st.cost <= new_remaining and
                            _pair_ok(chosen, state, neighbor, st)]
                if not filtered:
                    failed = True
                    break
                next_doms[neighbor] = filtered
            if failed:
                continue
            for var in list(next_doms):
                filtered = [st for st in next_doms[var]
                            if st.cost <= new_remaining]
                if not filtered:
                    failed = True
                    break
                next_doms[var] = filtered
            if failed:
                continue
            result = dfs(next_doms, new_remaining, new_count,
                         {**assignment, chosen: state})
            if result is not None:
                return result
        return None

    return dfs(doms, budget, 0, {})


class DeploymentEcoContext:
    def __init__(self, snapshot, catalog, dep_id, ecosystem, grouped,
                 used_slots, budget):
        self.snapshot = snapshot
        self.catalog = catalog
        self.dep_id = dep_id
        self.ecosystem = ecosystem
        self.budget = budget
        running = (snapshot["running"].get(dep_id) or {}).get(
            ecosystem) or {}
        self.running = dict(running)
        self.packages = sorted(running)
        self.running_names = set(running)
        dep_map = grouped.get(dep_id, {})
        self.fixed = {}
        for package in self.packages:
            entry = dep_map.get((ecosystem, package))
            if entry is None:
                continue
            target_key, target_text = entry
            rel = catalog.release(ecosystem, package, target_key)
            requires = rel.requires if rel is not None else ()
            self.fixed[package] = _State(
                target_key, target_text, True, requires, 0, True)
        self.current = {}
        self.upgrades = {}
        self.full = {}
        any_requirements = False
        for package in self.packages:
            version_text = running[package]
            current = _current_state(catalog, ecosystem, package,
                                     version_text)
            self.current[package] = current
            if package in self.fixed:
                states = [self.fixed[package]]
                self.upgrades[package] = []
                self.full[package] = states
                if self.fixed[package].requires:
                    any_requirements = True
                continue
            current_key = current.version_key
            upgrades = []
            for rel in catalog.releases(ecosystem, package):
                if rel.yanked or rel.version_key <= current_key:
                    continue
                if not _unary_ok(rel.requires, self.running_names):
                    continue
                if ecosystem == "plain":
                    cost = 1
                else:
                    slot = (ecosystem, package, rel.version_key)
                    cost = 0 if slot in used_slots else 1
                if cost > budget:
                    continue
                upgrades.append(_State(
                    rel.version_key, rel.version_text, True, rel.requires,
                    cost, False))
            self.upgrades[package] = upgrades
            self.full[package] = [current] + upgrades
            if current.requires or any(state.requires for state in upgrades):
                any_requirements = True
        self.any_requirements = any_requirements

    def _potential_adjacency(self, x, closing):
        adj = {package: set() for package in self.packages}
        for package in self.packages:
            if package == x:
                states = closing
            elif package in self.fixed:
                states = [self.fixed[package]]
            else:
                states = self.full[package]
            for state in states:
                for target, _introduced, _fixed in state.requires:
                    if target in self.running and target != package:
                        adj[package].add(target)
                        adj[target].add(package)
        return adj

    def closing_states(self, x, ranges_k):
        if x not in self.running or x in self.fixed:
            return []
        return [state for state in self.upgrades.get(x, ())
                if _outside_key_ranges(state.version_key, ranges_k)]

    def find_bundle(self, x, ranges_k, minimize=False, max_count=None):
        closing = self.closing_states(x, ranges_k)
        if not closing:
            return None
        closing.sort(key=lambda st: st.version_key)
        if not self.any_requirements:
            state = closing[0]
            return [{"deployment_id": self.dep_id,
                     "ecosystem": self.ecosystem, "package": x,
                     "version": state.version_text}]
        adj = self._potential_adjacency(x, closing)
        component = set()
        stack = [x]
        while stack:
            node = stack.pop()
            if node in component:
                continue
            component.add(node)
            stack.extend(adj.get(node, ()))
        variables = sorted(component)
        domains = {}
        neighbors = {}
        for package in variables:
            if package == x:
                domains[package] = closing
            elif package in self.fixed:
                domains[package] = [self.fixed[package]]
            else:
                domains[package] = self.full[package]
            neighbors[package] = adj.get(package, set()) & component

        def convert(solution):
            result = []
            for package, state in solution.items():
                if not state.fixed and state.upgraded:
                    result.append({"deployment_id": self.dep_id,
                                   "ecosystem": self.ecosystem,
                                   "package": package,
                                   "version": state.version_text})
            result.sort(key=lambda row: row["package"])
            return result

        if minimize:
            free_count = sum(1 for package in variables
                             if package not in self.fixed)
            for cap in range(1, free_count + 1):
                solution = _solve_csp(variables, domains, neighbors, x,
                                      self.budget, cap)
                if solution is not None:
                    return convert(solution)
            return None
        solution = _solve_csp(variables, domains, neighbors, x,
                              self.budget, max_count)
        if solution is None:
            return None
        return convert(solution)


def rule4_violation(snapshot, catalog, upgrades, used_slots, slot_count,
                    grouped=None):
    slots = snapshot["slots"]
    budget = slots - slot_count
    if budget <= 0:
        return False
    if grouped is None:
        grouped = group_upgrades(upgrades)
    day = snapshot["day"]
    deployments = snapshot["deployments"]
    running_all = snapshot["running"]
    advisories = snapshot["advisories"]
    contexts = {}
    range_cache = {}
    result_cache = {}
    for exposure in snapshot["exposures"]:
        if exposure.get("accepted"):
            continue
        dep_id = exposure["deployment_id"]
        advisory_id = exposure["advisory_id"]
        ecosystem = exposure["ecosystem"]
        package = exposure["package"]
        deployment = deployments.get(dep_id)
        if deployment is None or deployment.get("frozen") or \
                day % 7 not in deployment["windows"]:
            continue
        running = (running_all.get(dep_id) or {}).get(ecosystem) or {}
        if package not in running:
            continue
        dep_map = grouped.get(dep_id, {})
        if (ecosystem, package) in dep_map:
            continue
        advisory = advisories.get(advisory_id)
        if advisory is None:
            continue
        ranges_k = range_cache.get(advisory_id)
        if ranges_k is None:
            ranges_k = ranges_keys(advisory["ranges"], ecosystem)
            range_cache[advisory_id] = ranges_k
        cache_key = (dep_id, ecosystem, package, ranges_k)
        cached = result_cache.get(cache_key)
        if cached is not None:
            if cached:
                return True
            continue
        ctx_key = (dep_id, ecosystem)
        context = contexts.get(ctx_key)
        if context is None:
            context = DeploymentEcoContext(
                snapshot, catalog, dep_id, ecosystem, grouped, used_slots,
                budget)
            contexts[ctx_key] = context
        found = context.find_bundle(package, ranges_k) is not None
        result_cache[cache_key] = found
        if found:
            return True
    return False
