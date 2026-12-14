# Measured scope

The independent audit adds [500,000-row diagnostic evidence](../audit/MODULE_2_AUDIT.md), including index use, old export timeout, optimized full DataFrame timings and actual validated COPY. The six-row report below is historical evidence from before that audit, not the current scalability claim. The benchmark tool now samples the latest order per available split.

`local_fixture.json` contains actual EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) output on the six-row, manually specified backend fixture. Nine measured query executions per stage (three latest-order probes × three repetitions), after warm-up:

| Stage | Min ms | Median ms | Max ms |
| --- | ---: | ---: | ---: |
| Before candidate indexes | 0.028 | 0.035 | 0.059 |
| After candidate indexes | 0.028 | 0.031 | 0.044 |

PostgreSQL chose sequential scans at both stages. These tiny timings reflect a small cached fixture and noise; they establish **no index speedup** and do not satisfy the required full-history benchmark. Raw plans retain execution/planning time, buffers and node details. Candidate index usefulness remains unverified on real history.

When Member 1 provides history, rerun `python -m module_2_backend.database.benchmark docs/benchmarks/full_history.json`. Confirm the row count is at least 500,000 and record input source hashes/split provenance alongside the report before publishing an analysis.
