# FIRST-mode v0.1 candidate: compatibility gate

Status: **proposed for evaluation, not adopted**. This document is a single additive delta to the unchanged [FIRST-mode v0](./FIRST_MODE_V0.md), not a replacement prompt. It records a research hypothesis, not an authorization to expand scopes or take external action.

## When to apply

- Keep L0 unchanged for clear, reversible work with a checkable finish line. Do not add a spec, a helper, or an approval checkpoint just to follow a format.
- Add the check below before an implementation changes an existing state transition, public interface, or observable workflow. It applies even to a small patch if it changes observable side effects.
- For irreversible actions or consequential product choices, keep v0 authority gates. Do not treat an evidence checkpoint as permission.

## The check: preserve old behavior before changing new behavior

1. **State × event → observable outcome.** Record the smallest useful matrix. For each relevant row list the old behavior, the intended behavior, and the evidence: code, a public-surface test, or an unanswered product decision. Use three to six rows when enough.
2. **Check the boundary, not just the happy path.** Consider unchanged states, no-op/repeat behavior, existing work, and side effects. Mark irrelevant rows out of scope. For an affected unchanged row, add an independent regression assertion at the actual surface. Tests for the new path alone are not sufficient.
3. **Ask once, only about unresolved product intent.** Resolve discoverable facts yourself. Do not assume a change to observable policy merely because tests permit it; put genuinely unresolved policy questions together when they can be answered together. Prefer existing contracts where evidence supports them. Use an explicit blocker for consequential choices that cannot be settled safely.
4. **Verify.** Report changed behavior and one preserved invariant with the result of its check. Preserve red-to-green evidence for a bug when possible. A successful public suite without that invariant is not evidence the old behavior was preserved.

### Example: pause/resume

| State | Event | Observed outcome | Decision |
| --- | --- | --- | --- |
| Active | Resume | No-op; no dispatch side effect | Preserve old behavior; regression check |
| Paused | Due manual item arrives | May dispatch subject to due time | New policy; investigate or ask |
| Paused | Resume | Expected backlog behavior and ordering | New policy; investigate or ask |
| Active after resume | Resume again | No duplicate dispatch | Preserve or verify idempotence |

## Evidence and uncertainty

A November 29 synthetic Dot-host comparison exercised four approaches on a dispatch task. FIRST v0 and compact adaptations of pstack and Matt got the main feature right but missed the active-state resume no-op (five of seven evaluator groups). Neutral checked that exact behavior and passed all seven. Adding the explicit no-op guard to separate copies fixed all three without changing the original results; it does not prove this process delta will cause agents to notice the omission. The previous [RelayBoard cross-round results](https://github.com/firstzasz/first-agent-engineering-lab/blob/b173d3ef7d6ecc1e799f4729d87fe312368e29e1/experiments/relayboard/orchestration/replication-round2-v0/cross-round-report.md) show why to retain lightweight L0 and measure discovery separately from correctness.

## Next evaluation gate

Compare exact v0 versus the identical v0 plus only this delta. Freeze fresh benign tasks, evaluator, product answers and outcomes rubric before any candidate sees a packet. Target three substantive tasks with two fresh runs per method per task and a separate simple L0 control. Balance order, match actual host/model and opportunity for questions; do not mix providers, ports, or host failures into method scores. Keep tests and answer keys outside contestant context. Blind scoring where practical, record any procedural isolation, and do not retry failed candidates after outcomes are known.

Gate: independently check new behavior and preserved invariants, count genuinely surfaced product decisions and unanswered assumptions, count operator exchanges and distinguish L0 overhead. Treat improvement as promising only if preserved-state regressions decrease without reducing new-behavior acceptance or increasing the total operator exchanges on matched work; L0 should not add a review or documentation step. Record exact denominators and incomplete cells; small samples are not a general superiority claim. Keep v0 unchanged even when the exploratory gate passes; production adoption is a separate decision.
