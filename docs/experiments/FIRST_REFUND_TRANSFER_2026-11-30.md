# FIRST Lab: multi-line refund transfer trial

Study begun 29 November 2026 UTC / 30 November Bangkok · synthetic offline approval queue

| Treatment | Frozen checks, per run | Candidate-authored tests, per run | Product question exchanges |
|---|---|---|---|
| v0 | 6/6, 6/6 | 9 pass, 11 pass | 1, 1 |
| v0+eligibility | 6/6, 6/6 | 10 pass, 11 pass | 1, 1 |

## Interpretation

All four implementations passed all six frozen groups, including authorization/replay precedence, booked versus available capacity, and atomic queue writes. No measured advantage for the supplement in this task.

Every run asked the operator the same substantive product question in one exchange. The public task explicitly marked reason/amount rules as unresolved. All candidates therefore received the same frozen eligibility rules. This tests execution after ambiguity is surfaced, not whether the supplement independently discovers an unmarked ambiguity. This is not a matched contrast against Presale or a renewed Matt/pstack comparison.

A partial request can be eligible for service failure and ineligible for duplicate charge even for the same settled order, selected lines and amounts. Duplicate charge requires each selected line's current entire refundable remainder, after previous refunds and queued reservations. The preview never reserves capacity and an intervening queued request can invalidate a later submit. Blocked/replayed calls must not create queue, audit, notification, or ownership side effects.

Keep FIRST v0 and make governing ambiguities explicit in work requests when known. Do not promote the supplement from this small sample. The next discriminating design should separate ambiguous vs fully specified behavior without a task-level pointer to the particular missing rule, and measure missed policy vs needless questions. This study makes no claim about real refunds or actual operation performance.

Fresh independent Dot-host conversations, same requested GPT-6.2 Sol/High; no attested runtime identity, OS-enforced isolation, or measurements of latency/token economics. No actual users, orders, payments, network calls to a provider, production or company data. Separate from EXP-0018 and the issue #40 provider-scored program.

## Replay (from private evidence bundle)

- `sha256sum -c evidence/frozen.sha256` checks pre-outcome task, protocol, method/policy and oracle.
- `python -B evidence/replay.py | diff - evidence/results.json` checks candidate results.
- `python -B evidence/calibrate.py | diff - evidence/calibration.json` checks one reference implementation and nine injected faults.
- `sha256sum -c evidence/submissions.sha256` checks exact implementations and authored tests.

## Evidence identity

Private evidence bundle SHA-256: `a6646dfa64991c45fff284ac17c1196810ec735ac0ba00d2de306b28a9d06144`.
