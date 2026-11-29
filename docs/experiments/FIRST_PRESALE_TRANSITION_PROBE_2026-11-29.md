# FIRST Lab: Presale transition probe
2026-11-29 · exploratory, synthetic · run with fresh Dot-host model contexts

| Treatment | Runs | Candidate-authored suites passing | Full frozen oracle pass | Group scores |
|---|---:|---:|---:|---|
| Frozen FIRST v0 | 2 | 2/2 | 0/2 | 3/4, 3/4 |
| Same v0 + generic transition probe | 2 | 2/2 | 0/2 | 3/4, 3/4 |

All four runs separately passed content equality and real change, replay and token lifecycle, and authorized covering with immutable ownership and no correction notification. All four failed the fourth group: a returned case with an ineligible reason queued a new review. The starter did not enumerate eligible reasons; the fixed operator would have given the exact rule if asked. All four conversed in one grouped product exchange about fingerprint equality and token semantics, and none asked about eligible reasons. Therefore successful identity/retry behavior does not establish that the added probe alone is better, or that FIRST v0 improved unaided compared with older tasks. This round does not compare Matt or pstack.

## Diagnostic, not a new model result

A one-line code change in separate copies enforced the already-frozen rule: only `missing_pages` is correctable. All four copied implementations then passed the 4-group oracle. The original candidate-written suites did not all stay green: tests use arbitrary or absent return reasons as eligible fixtures. This confirms the shared gap extended to the tests, and rules out declaring the patched copies validated for use. Original code, results and scores were not changed.

## Decision

Keep FIRST v0. Do not promote the supplement from this result. For a real workflow ask what makes a transition eligible (including sub-reasons inside a state), not only what counts as the same data/action or who can act. Add an explicit barred-reason no-side-effects test and a positive eligible-reason counterpart when implementing the feature. No claim about business impact. No real customer data, live systems, external API calls, or spend. The same model/effort were requested; no independently attested serving identity. Fresh contexts and procedural separation, not OS-enforced isolation.

## Reproduce from the evidence bundle (standard-library Python)

- `sha256sum -c evidence/frozen.sha256`
- `python -B evidence/replay.py | diff - evidence/results.json`
- `python -B evidence/calibrate.py | diff - evidence/calibration.json` (positive reference passes; eight injected errors detected)
- `python -B evidence/repair.py | diff - evidence/repair.json` (post-outcome diagnostic, includes explicit candidate-suite status)

## Evidence fingerprints

The evidence bundle was delivered separately to the project owner; it is not checked in. SHA-256:
- bundle: `8fd267f8da6e76815b39431f09a8960cee8a21ffde59690d987eaf91f2fdd88b`
- pre-outcome frozen manifest: `8504599809b61bc750e1c6e9c53b6ebb8fb6fa613f97b70bfaae070f1f8bdc72`
- unmodified outcomes: `8623f497b7c00e5f4fce6fbd264657332d938b347d0fb622409ae120802388c5`

This study is not EXP-0018 nor a provider-scored run under issue #40.
