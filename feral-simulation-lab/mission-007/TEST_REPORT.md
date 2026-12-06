# Mission 007 validation

## Reproduce the study

Run the following from the lab root with Python 3.10+ and the local Go/protoc toolchain. Mission 006 supplies the historical binary and request templates. Scripts never change the pinned Mission 006 worktree.

```bash
./mission-006/build-engine.sh
./mission-007/build-engine.sh upstream
./mission-007/build-engine.sh isolation
python3 mission-007/mission007.py golden
python3 mission-007/mission007.py isolation
python3 mission-007/mission007.py benchmark
python3 mission-007/mission007.py optimize
python3 mission-007/mission007.py additional
python3 mission-007/mission007.py tier
python3 mission-007/mission007.py diagnostics
python3 mission-007/mission007.py tier-check
python3 mission-007/aggregate007.py
python3 mission-007/publication.py
python3 mission-007/validate.py
```

The runner uses two workers and sets `GOMAXPROCS=1` for each process. Run IDs hash normalized request JSON, source revision, isolation patch digest and active reversions. Each gzip file stores the original RaidSimRequest, full CLI JSON with per-iteration samples, engine state and binary digest. Existing run IDs are reused. Exact byte reproduction of Go binaries can depend on the build environment. The authoritative identities of the archived binaries are in the engine lock.

## Checks

- Historical goldens replayed within numerical tolerance. Current Cat and Bear golden sample arrays matched an uncached deterministic rerun.
- Default isolation mode matched unmodified upstream. Single threat-only reversions left both DPS and DTPS sample arrays identical.
- The upstream focused Bear tests cover first hit, critical hits and complete five-stack Lacerate behavior, DoT timing and threat, the Natural Reaction rage trigger, Thick Hide and armor scaling, Maul rage and queue behavior, Barkskin and Swipe. The actual Go test output is retained.
- Python checks cover selected archive hashes and seed samples, 51-point legality, conservative FCC pack state, ignored lower-level fields and documented output provenance.
- Challenging Roar’s change in cast count was validated with a controlled cooldown probe. No external competing threat, forced target selection, raid instance or live client was included.
- The optimization uses independent finalist seeds, nominal paired continuous-metric intervals and Wilson death bounds. No zero-death result is interpreted as guaranteed survival. Per-ability threat and resource aggregates use point estimates because the CLI does not expose per-iteration values for those fields.
- Death and TMI are conditional on the explicit encounter and scripted healing. Data rows on zero-incoming-damage profiles can validate resource or threat comparisons only.

[Engine gate](ENGINE_VALIDATION.json) · [Go test output](upstream-mechanics-tests.txt) · [Artifact test output](artifact-tests.txt) · [Run index](RUN_INDEX.json)
