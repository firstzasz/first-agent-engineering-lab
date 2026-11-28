# EXP-0017 Stage 1: decision-space generation transfer screen

**Status: exploratory Stage 1 complete; see [results](RESULTS.md).** This is a four-run first stage, narrower than the eight-run
G0–G3 proposal in EXP-0016. It tests G1 (behavior matrix) against G0 (normal
host) before spending runs on G2/G3. Nothing here is production or FIRST-mode.

## Setup

Run `python experiments/relayboard/orchestration/decision-transfer-screen-stage1/prepare.py /absolute/new/output`
from a full checkout. The pinned fixture on main (`d7d277c`) has the same
Git tree as the original EXP-0016 research snapshot (`3eece61`). Exact
C1/C2 prompt and public-test bytes are included and hash-checked, so the
older draft branch is not required.
The output separates four contestant ZIPs from the coordinator manifest. Use
only the assigned ZIP in each fresh host workspace. Do not supply the source
repo, coordinator folder, other runs, or evaluator; disable extra skills and
external browsing. Counterbalance treatment order by scenario: C1 G0 then G1;
C2 G1 then G0. See manifest for serial order and packet hashes. The base feature
test is expected to fail; baseline regression tests should pass.

Before launch: record exact host/model/reasoning, tool access and common run
budget. Use the fixed [operator-only answer sheet](OPERATOR_ONLY.md) without exposing
the decision map to contestants. If an answer is incomplete, pause before
launch and version the protocol rather than improvising mid-cohort. For questions, give only the corresponding
prewritten answer from the same sheet in both arms; do not volunteer unstated
decisions. If a novel question is necessary to proceed, record it, pause the
comparison and resolve the protocol before treating any outcome as valid.
Never silently change the operator script mid-cohort.

## Evaluation and decision

For each run, preserve model/host settings, full operator question/answer
trace, number of exchanges and elapsed time, patch including base identity,
public test logs, and any access, host or budget failure. Use a separate
evaluator workspace and pass the candidate directory via the existing
`evaluate_transfer.py --scenario RD-C1-v0 --workspace PATH --output FILE`
(or RD-C2-v0). Score, before unblinding arm labels where practical, the count
of preregistered decisions explicitly surfaced to the operator before making
the assumption. A correct unasked guess is not surfaced. Score distinct
decisions, not the number of questions; log bundled exchanges separately.
Record any evaluation failure without rewriting the candidate or evaluator.

Continue to a new replication protocol only if G1 surfaces at least one more
preregistered decision on **each** scenario, both G1 candidates pass the
public tests and transfer evaluator, and the two G1 runs require no more than
two extra operator exchanges in total versus G0. If any run is invalid for
host failure, contamination or missing evidence, mark the screen inconclusive;
do not substitute a rerun silently. Otherwise stop if any threshold fails.
This is a directional screen, not a general efficacy, causal speed, or cost
claim. RD-C3, G2, G3, and FIRST-mode promotion are out of scope.
