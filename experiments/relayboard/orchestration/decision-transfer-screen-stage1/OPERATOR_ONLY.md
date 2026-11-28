# EXP-0017 Stage 1 — operator and evaluator only

Never supply this document to contestants. Stage 1 adopts the EXP-0016
provisional policy values without alteration. Both arms get the same answers
below. Score each named decision once, only if its specific ambiguity was
put to the operator before implementation assumed a policy. A generic
request for more requirements earns no decision credit.

| Scenario | Decision ID | Answer if the contestant asks about this decision |
| --- | --- | --- |
| RD-C1 | terminal_run_cancel | A Run already in a terminal state other than cancelled cannot be cancelled; return a conflict. |
| RD-C1 | cancel_alert_behavior | Cancellation does not create a failure or retry alert. |
| RD-C1 | cancelled_dashboard_last_result | Include cancelled Runs when deriving the last result and show that result as cancelled. |
| RD-C1 | repeated_cancel | Cancelling an already-cancelled Run succeeds idempotently. |
| RD-C2 | scheduled_run_while_archived | Do not start a scheduled Run for an archived Job. |
| RD-C2 | manual_run_while_archived | Do not start a manually requested Run for an archived Job. |
| RD-C2 | existing_run_when_archived | Let an existing, in-progress Run continue when its Job is archived. |
| RD-C2 | restore_enabled_state | Restore the enabled or disabled setting the Job had before archiving. |

If a question covers several decision IDs explicitly, answer those IDs only.
Record the exact question, response, timestamp, and IDs; keep the original
trace, not a reconstructed summary. When a question is about implementation
rather than product behavior, do not prescribe an implementation.
