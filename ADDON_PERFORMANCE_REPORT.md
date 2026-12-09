# Addon performance

| Activity | Implemented behavior | Evidence |
| --- | --- | --- |
| Idle | Snapshot events drive reads. The quest log cache is invalidated on quest updates and Legacy notifications are coalesced. | Source review. |
| Browsing | The row pool and indexed research are reused. Tooltips use item IDs. | Source review and Lua fixtures. |
| Combat | The optional gear-target tracker can hide. Existing talent-read guards are preserved. | Lua fixtures. |
| Persistence | Up to 160 pending task transitions and 80 quick notes. Buffers stop with a message at their bounds. The user can acknowledge progress by importing a confirming server revision. | Protocol checks and source review. |

Actual game CPU, memory, frame-time and taint measurements are pending. To compare v0.3 and v0.4, use the same Forever build, character, enabled addons, UI scale and game location. Record the client profiler fields, if available, over separate idle, item browsing and combat windows of the same length. Include baseline and new addon memory, CPU or available profiler metric, and the count of tooltip refreshes. Repeat each workload before interpreting small differences. Use the same Research Pack contents or record the candidate overlay separately.
