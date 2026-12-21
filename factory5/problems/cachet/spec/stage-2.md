# Cachet — Stage 2: expiry, pinning and the dashboard

The stage-1 requirements continue to apply, with the changes below. Numbered section
references such as §1 and §7 refer to `stage-1.md`. Every stage-1 endpoint, field and status
is unchanged; this stage only adds.

This stage has three parts. Objects can expire. Objects can be pinned. And operations gets a
dashboard in the browser.

## Expiry and pinning

An entry of `POST /objects` (§5) may carry two more fields:

- `expires_tick`: an integer 0 or more, or `null`. Without it, or `null`, the object never
  expires.
- `pinned`: a boolean. Without it the object is not pinned.

An absent `expires_tick` compares as `null` and an absent `pinned` as `false`, including in
the comparison of §5 for a repeated registration.

An object **has expired at tick `u`** when `expires_tick` is not null and at most `u`.
Registered values are compared as in §5, with these fields included. The stage-1 rules change
as follows.

1. A request in tick `u` for an object that has expired at `u` costs 0, hit or not (§9). It
   still counts in `requests` of `GET /stats` and in the counts of the reference policy.
2. The keep set of tick `t` is the cache of tick `t+1`. It must not hold an object that has
   expired at `t+1`. The service leaves such an object out.
3. The keep set of tick `t` must hold every pinned object that has not expired at `t+1`.
   Pinned objects count against the capacity like any other. During tick 0 nothing is cached,
   pinned or not, so a pinned object requested in tick 0 is a miss.
4. (Checks run in the order of §4, and the two `409` statuses of §7 take precedence over the
   one below.) If the pinned objects of rule 3 do not fit in `c`, the admit is `422 pinned_exceeds_capacity`
   and changes nothing; the tick stays open and may be admitted again with a larger capacity.
5. `409 already_admitted`, `409 tick_out_of_order` and the other §7 statuses are unchanged,
   and take precedence over `422 pinned_exceeds_capacity`.

## Stats

`GET /stats` (§8) is unchanged, and `last_cost` includes rule 1. It gains no new field
required by this stage.

## Dashboard

`GET /` serves a page for operations and needs no token. The service itself serves it and it
loads nothing from any other host. Server-side and client-side rendering are both permitted.

The page must expose the `data-testid` attributes below. Additional elements are permitted
and the visual design is the team's choice.

| `data-testid` | Element |
|---|---|
| `dashboard-reload` | Button. Reads the service again and updates the page without a full reload. It is at least 44 px tall |
| `dashboard-empty` | Visible, with the text `No requests yet`, while no tick has been admitted since the last reset. Absent or hidden otherwise |
| `capacity-used` | The total `size` of the last admitted keep set, as a plain decimal integer |
| `capacity-total` | The `capacity` of the last successful admit, as a plain decimal integer |
| `missed` | Container of the top missed objects: up to 10 rows, ranked by the total cost of their misses over all admitted ticks since the reset, highest first, ties by lower id. Objects with no miss cost are not listed |
| `missed-{id}` | One row of `missed`, for object `{id}` |
| `missed-{id}-cost` | The object's total miss cost, as a plain decimal integer |
| `missed-{id}-count` | The object's number of misses, as a plain decimal integer |
| `missed-none` | Visible, with the text `No misses`, when at least one tick has been admitted and `missed` has no row. Absent or hidden otherwise |

While `dashboard-empty` is visible, `capacity-used`, `capacity-total`, `missed` and
`missed-none` are not visible and no `missed-{id}` row exists. Misses count as in §9 and rule
1 above: an expired object's requests are not misses. Misses are known when the tick is
admitted, so requests of the open tick do not appear.

At a viewport 360 px wide and 640 px tall the page must show every element above without
horizontal scrolling (the document is not wider than the viewport), without overlap, and with
each row's id and numbers fully readable and not clipped. The rows stack below one another.
The page shows the same data after `dashboard-reload` as a fresh load would.

## A starting policy

The policy of §10 applies with these changes. Let `u = t+1`.

> Leave out every object that has expired at `u`. Put every pinned object (not expired at
> `u`) in the keep set first, and take their sizes from the capacity. Then run the §10 walk on
> the requested ids that are neither pinned nor expired at `u`, with what is left of the
> capacity. Answer the set in ascending id order.

Worked example. Objects `1` (size 4), `2` (size 3), `3` (size 5), `4` (size 2, `expires_tick`
7), `9` (size 2, pinned). Capacity 11. Tick 6 requests `3 3 3 1 1 2 2 4 4`. Object `4` has
expired at 7, so it is left out. The pinned object `9` leaves 9, object `3` leaves 4, object
`1` leaves 0 and object `2` is skipped. The keep set is `[1, 3, 9]`. A request for `4` in
tick 7 costs 0.
