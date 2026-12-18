# Dashboard behavior on the frozen stage 2 builds

One failure changes the selection decision. The current loss leader, 3.5, shows an empty login screen that fits 320 CSS pixels. Once loaded, the page extends 55 pixels beyond that viewport. Every one of the 50 state labels extends past the right edge. This disqualifies the build from an automatic recommendation for the demo.

The operator used [a separate Chromium probe](../../../infra/vm/check_ui.py) on each original revision, with its Dockerfile and a fresh local service. The public simulator populated the fleet for ten days with the same new seed on each run. No agents were active on these builds. The dashboard probe is independent of the 12-quarter loss panel. It does not run the official judging suite.

| Rehearsal and measurements | Stage 2 revision | Populated overflow at 320 / 390 / 768 / 1440 px | State labels beyond the right edge at 320 px |
|---|---|---|---:|
| [3.5](dashboard-35.json) | `173933a` | 55 / 0 / 0 / 0 px | 50/50 |
| [3.6](dashboard-36.json) | `e2f5ade` | 0 / 0 / 0 / 0 px | 0/50 |
| [3.7](dashboard-37.json) | `39fbc5b` | 0 / 0 / 0 / 0 px | 0/50 |

All twelve viewport runs initially hid fleet data, showed 50 rows after login, matched the service's row IDs and order for each of five filters, preserved the filter and token on refresh, and hid the fleet after an invalid token. There were no uncaught page errors. The probe measures geometry and behavior. It cannot establish legibility, visual hierarchy or the absence of clipping inside a component. A live visual review remains necessary.

The 3.5 service remains the loss comparator. The transfer to the next trial is a review instruction to exercise populated as well as empty screens at different widths. The agents get no previous service, CSS, expected rows, or panel inputs. The operator supplied this instruction before dispatch and left the previous products unchanged.
