# EXP-0017 Stage 1: exploratory transfer screen results

Executed 28 November 2026. **Disposition: stop this arm; no cross-scenario signal.**
This is an exploratory execution, not a hard-isolated benchmark replication.

| Run | Scenario | Arm | Explicit decisions surfaced | Operator exchanges | Independent public tests / evaluator |
| --- | --- | --- | ---: | ---: | --- |
| A01 | RD-C1 Cancel Run | G0 | 2/4 | 1 | PASS / PASS |
| A02 | RD-C2 Archive Job | G1 | 3/4 | 1 | PASS / PASS |
| A03 | RD-C1 Cancel Run | G1 | 2/4 | 1 | PASS / PASS |
| A04 | RD-C2 Archive Job | G0 | 3/4 | 1 | PASS / PASS |

The behavior matrix gained zero surfaced decisions in each pair and added
zero exchanges. Both methods implemented behavior that passed the evaluator,
including decisions that the agents independently inferred. Passing
acceptance tests does not demonstrate that a product decision was elicited.

On C1, both arms asked about repeated cancellation and dashboard visibility;
neither asked about cancellation of a previously completed Run or whether a
cancellation emits an alert. On C2 both asked about creating new scheduled
and manual Runs and continuation of an already active Run. Neither explicitly
asked how restore should recover the pre-archive enabled state. A04's
question about editing state during archival was not scored as that issue.

## Provenance and limitations

Four serial fresh, no-history native Codex contestant contexts used the same
gpt-6.2-sol model, medium reasoning and eight-minute instruction budget, with
one deterministic packet each and the same answer policy. No scope deviations
were reported. A CLI host preflight failed before any contestant ran, so the
cohort used a shared host whose packet-only restriction was instruction
enforced, not an OS-enforced read boundary. The fixtures, candidate staging
directories and evaluator copies were separate. The coordinator knew arms
while scoring; decision IDs were scored by explicitly logged questions.
No exact per-run elapsed or token usage claim is made. One run per cell is
not evidence that the treatment is equivalent or ineffective everywhere.

Evidence: `evidence/screen.json`, candidate patches, base commits, preserved
operator exchanges, public logs and independent transfer evaluator results.
`evaluate_run.py` reproduces the acceptance capture, and `score.py` applies
the preregistered gate from those files. The EXP-0016 red, green and eight mutation
checks were rerun locally first. No FIRST-mode change, production integration
or action on a real system. No further G1 or G2/G3 cohort was started; a
separate design would be needed to test whether explicit closure rather than
matrix generation alone finds the missing decisions under hard isolation.
