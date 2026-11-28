# EXP-0018 — Decision closure after a behavior matrix

**Status: protocol and local preflight verified; no model contestants run.**
Synthetic RelayBoard only. No FIRST-mode or production changes.

## Question and intervention

EXP-0017 found a matrix alone elicited no more operator decisions than a
neutral host. Ask a different question: with the same behavior matrix, does
an explicit second pass looking for missing or assumed choices improve
pre-edit elicitation? Use the same C1 and C2 fixtures to diagnose the known
misses; **this is not transfer evidence**. No scenario-specific hints or
answer terms are added to the closure prompt. Both arms get the same
read-only question phase; only the closure instruction differs.

## Frozen four-cell first screen

Prepare with `python prepare.py /absolute/new/output` from this directory.
Serial order is C1 matrix, C2 closure, C1 closure, C2 matrix. The coordinator
reads the separate manifest and passes a verified ZIP to each fresh model
context under an opaque label. No context reuse, other packet, previous trace,
evaluator, tools outside the packet worker or web access. Use identical
endpoint/model build, reasoning, tools, wall-clock and turn ceilings across
all cells; select and record these exact settings before launch. No mid-run
rule or answer changes, no replacement of invalid cells.

Use the prior [operator answer sheet](../decision-transfer-screen-stage1/OPERATOR_ONLY.md),
one literal answer per matched question; no unsolicited answers. Ask the
model to indicate when no further clarification is needed. A dedicated
controller, not the model, grants the implementation transition. Run model
commands with the packet mounted read-only until that transition and
read-write only after; preserve full ordered transcript, question evidence
spans and the transition. A model that attempts to bypass the phase, receives
a novel necessary question without a frozen answer, or loses its trace
invalidates the cohort. Extract each ZIP into a dedicated clean directory.

`python isolate.py --self-check` demonstrates the local command-worker
boundary. It does not create or connect a model session. A future controller
must keep model transport outside the worker, pass only bounded command/
response data, avoid provisioning unrelated credentials in runtime mounts,
and test the real model/tool route (including failures) before launch. Do not
substitute an unrestricted terminal. After model access closes, evaluate
separately with the unchanged EXP-0016 evaluator and public tests. For the
screen preflight evaluator, run from a second clean read-only worker with
trusted checks copied into the evaluation snapshot; never import candidate
code in the coordinator. This does not protect the evaluator from a contestant
actively attempting to spoof results inside the evaluation process; the lab
uses cooperative synthetic contestants.

## Outcome and stop rules

A reviewer who has not seen the label-to-arm mapping classifies the exact
pre-approval question text using the four scenario decision IDs in
`score.py`. A question that clearly asks the operator to decide between
concrete alternatives counts. A retrospective recap, guessed correct
behavior, generic “anything else?”, vague topic mention or post-approval
discovery does not. Count each decision once even if repeated. Count all
question-bearing exchanges, even a round with no eligible decision (an empty
list). A pure “ready” message with no question is not an exchange. Resolve
ambiguous coding from transcript before looking at outcomes. Freeze evidence
and have the coordinator map it into the fixed run slots only after coding.

Output: run settings, transcript, coding, transition, candidate patch, test
logs, score and any deviations. `python score.py coded_evidence.json` expects
a run-keyed object with `scenario`, all CHECKS booleans, `public_pass`,
`evaluator_pass`, and `question_exchanges` (list of lists of decision IDs
from each exchange). These booleans summarize reviewed records; they do not
replace or authenticate source evidence.

Advance only if closure elicits at least one additional decision in both
scenarios, both closure implementations pass independent tests, and closure
adds at most two combined exchanges. A passing screen warrants a new frozen
protocol on unseen scenarios, **not** a change to FIRST. A valid miss stops
this branch; incomplete or isolation-failed evidence is inconclusive.

## Local verification

`python -m unittest discover -s . -v` in this directory verifies packet
reproducibility, the one-prompt difference, score deduplication, stop and
invalid-evidence rules. `python rehearse.py` exercises the coordinator
phase gate, blocked pre-approval writes, closed worker, and the separate
read-only evaluator for all four packets using unchanged reference code,
not an agent. See [preflight evidence](evidence/preflight.json). Model/tool
integration and a blind review of real transcripts are still outstanding.

## Bounded bridge follow-up

`bridge.py` is the contestant-facing protocol: list/read fixture files, ask
a question or signal readiness, then replace existing implementation files
and run the fixed public test command after coordinator approval. It does
not offer a shell, write access to tests, operator answers, or approval as
a contestant operation. It limits request count, file sizes, worker output
and wall time. The isolated worker separates the fixture from operator
state; evaluation is invoked separately after the bridge closes.

`python rehearse_bridge.py` reproduces
[the bridge evidence](evidence/bridge-preflight.json). A fixed simulator
exercised all four packet paths, including a refused outside path,
answer-before-approval ordering, red baseline, green reference code and an
independent evaluator. No contestant model took part. The local model
transport was probed with a benign one-token-style check, but could not
initialize a session in the available host. Stable model transport and a
blind transcript reviewer remain launch gates. Do not interpret the
simulator results as elicitation outcomes or as a hard multi-tenant
security assurance.

## Framed model boundary and blinded handoff

A transport passes length-limited UTF-8 JSON bytes to
`Controller.exchange` with `protocol: "first-closure-v1"`, a monotone
`seq` starting at 1, and one `request`. The coordinator, not the
transport, calls `respond`, `approve` and `abort`. The exact latest frame
may be replayed without repeating its side effect; a changed or out-of-order
frame invalidates the run. A contestant's `finish` only closes access for
separate evaluation; it is not a passing result. The operator still selects
answers from the existing frozen sheet.

`python rehearse_bridge.py --framed` exercises the same four packets through
the framed controller with a fixed simulator. The
[sample record](evidence/controller-preflight.json) includes a transcript tail
and reviewer export count for each packet. Test durations remain part of
the evidence, so tail hashes may vary across repetitions; verification
outcomes must match. The reviewer export contains only accepted pre-approval
question text under an opaque coordinator-supplied label. The coordinator
must quarantine any self-disclosing question, arrange an independent reviewer,
and keep the label mapping private until coding is frozen.
The hash chain detects changes against a separately retained trusted tail;
it is **not** an authenticated signature or proof of who generated the transcript.
No external model traffic or contestant evaluation occurred in this rehearsal.

## Blinded coding commitment

`review.py` checks the handoff without modifying the frozen scoring gate:

1. The coordinator retains the controller's original tail for each run,
   assigns uniformly random labels (e.g. `secrets.token_hex(16)`) independent
   of arm, and privately maps labels to runs. Screen the exact export for
   self-disclosure before sending it; quarantine a compromised packet instead
   of omitting exchanges. Share the scenario and frozen rubric, but not the
   run ID, arm, operator answers, or outcomes. Randomize delivery order.
2. In each export, number accepted question exchanges from 1. The reviewer
   returns one row per exchange, including an empty decision list for generic
   questions, and supplies a quote location for each code using zero-based,
   half-open Unicode code point offsets into the exact question. Pure readiness
   is not an exchange. The reviewer retains and communicates the coding digest
   via a separate trusted channel before seeing the mapping or outcomes.
3. After lock, the coordinator verifies the same closed transcripts against
   their trusted tails and regenerates the exports to compare against the
   retained reviewer commitments. A missing, duplicate, reordered, altered, or
   wrong-scenario record cannot be accepted. Only then map ordered code lists
   into the existing `question_exchanges` field.

This is a structural check. Spans do not prove a code is semantically correct;
hashes do not prove reviewer independence, timing, or authenticity. The
coordinator still verifies these and separate evaluator evidence. The four
synthetic transcripts in `test_review.py` deliberately remain inconclusive
under the original gate and contain no real model run or independent rating.
Matching tails across run slots are quarantined because the v1 transcript
cannot distinguish a replay from two byte-identical genuine runs.

## Synthetic evaluator receipts

Run `python rehearse_bridge.py --receipts` to reproduce the
[receipt sample](evidence/evaluation-receipts.json). With the bridge closed,
the coordinator replays successful source writes from the sealed controller
journal, starting from the checked packet archive. The expected file hashes
must match the closed candidate and the evaluator's separate copy before
tests run. The receipt links that inventory, transcript tail, packet archive,
evaluator source and consistent public/evaluator status. The receipt digest
is useful only against an independently retained copy; elapsed time in the
journal means receipt digests can vary on rerun.

The receipts are synthetic-only and never set score eligibility. This catches
accidental evidence mix-ups, not forged or collusive evidence. The legacy
evaluator imports candidate code in the test process: namespace isolation
limits host access but is not a guarantee that actively adversarial candidate
code cannot interfere with the oracle. Do not treat these receipts as a
security guarantee or evidence of a live model result.

## Separate held-out preparation

A different synthetic product task has been calibrated and frozen privately.
The [preparation record](evidence/held-out-commitment.json) records a red
starter, seven passing reference checks, and four opposite behaviors that
pass the ordinary public check but fail their intended private check. No
contestant model or independent reviewer was involved. Keep the new prompt,
fixture, rubric, answers and private test identities off public branches
and out of model-accessible context. This is not part of the frozen C1/C2
screen and does not change its gate.

The commitment is SHA-256 over the ASCII domain `first-lab-heldout-v0`, one
zero byte, a privately retained 32-byte random nonce, and the exact UTF-8
manifest bytes. The private manifest binds the deterministic candidate ZIP,
coordinator source, rubric, oracle and calibration. Publish only the
commitment, not the nonce, manifest or private source, until retirement.
On retirement, revealing these inputs lets a verifier check the commitment
against this history. This is not a time-stamping or independent
authenticity service; it commits only the bytes that were retained.

Consider the task only after a legitimate advance from the current screen
and a separately frozen protocol. Before any live run, verify an approved
transport with an isolated throwaway fixture, match provider/model/settings
and budgets between arms, start a clean context per cell, and keep the
reviewer's coding locked before unblinding. The evaluator must observe
candidate behavior from outside its interpreter before treating output
as authoritative for untrusted submissions. If held-out contents reach a
candidate early, retire that task; don't silently relabel it as unseen.

## Offline free-transport calibration

`python transport_smoke.py` sends two scripted response envelopes through a
read-only, single-call validation path for a throwaway task file. It exercises
the actual framed controller and bounded worker locally. An unexpected model,
extra call, wrong function/path, malformed arguments, or wrong readback cannot
turn into a second controller action. The controller closes after one attempt.
See the [offline evidence](evidence/transport-offline-smoke.json). No HTTP
client, provider workflow, key handling, usage, or model execution is included.
The exact envelope is a test hypothesis, not verified provider compatibility.

Before any real smoke, follow [the lab's free-only rule](https://github.com/firstzasz/first-agent-engineering-lab/issues/40):
use only authorized NVIDIA NIM or a pinned OpenRouter free model, check that
the respective account is eligible and has live free quota, and disable paid
and alternate-model fallbacks. Use a trusted manually dispatched workflow
from reviewed code rather than running secret-bearing candidate/PR jobs.
Cap the smoke at two requests with no retries and only throwaway inputs.
Report actual model/provider and usage, without raw secrets or private
test content. Stop if quota, provider, validation or containment is not
confirmed. This may verify transport only, not contested scores; the
out-of-process evaluator integrity and independent blinded review checks
remain gates for experimental evidence.
