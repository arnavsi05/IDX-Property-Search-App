# Evaluation protocol

[Measured offline results](RESULTS.md) · [Labels](heldout.jsonl) · [Development set](dev.jsonl) · [Reference implementation](oracle.py)

## Interpretation

The offline provider is a deterministic parser. The first held-out run passed 191/200 scenarios, including 140/145 supported searches. A second run after a session guard change produced the same pass/fail IDs. Final p50/p95 were 20.95/415.36 ms in the first run and 22.78/457.63 ms in the repeat. These timings are local measurements on Windows, run sequentially with a warm Express process. No token usage or API charges occurred. All data is synthetic.

Both single-pass baselines also passed 191/200. The same offline provider emits the same proposals in all variants. There were no invalid calls in 216 proposals, so the relative reduction in unrecovered calls is undefined. **There is no measured LLM quality or recovery improvement here.** With ranking disabled the score was 165/200, a difference of 26 cases or 13.0 percentage points. Enabling ranking raised exact preference order from 1/28 to 27/28, with higher p95 latency. Removing independent predicate verification on clean responses did not change task outcomes.

Seven failures selected an incorrect outcome or clarification reason. These involved ZIP phrasing, price units, simultaneous positive and negative criteria, and appointment requests. Two extracted the wrong state, missing a year bound or swapping soft priorities. See the case IDs in the report. Treat contradictory categorical requests as a known risk. Review the displayed filters before relying on a match.

## Frozen data and independence

- Ten development scenarios are separate from 200 held-out scenarios. The counts are 40 simple, 40 multiple constraints, 25 ambiguous, 20 invalid, 25 preference, 20 zero, 20 two-turn, and 10 unsupported. The fixed labels were authored separately from parser output and committed before scoring. Do not edit a label to accommodate a failure.
- Each JSON line defines messages in order, a reason, a prior state for multi-turn cases and an expected state for searches. Clarifications expect no listings. `oracle.py` independently maps these labels to parameterized SQL against a read-only snapshot without importing the parser, verifier or Node query builder. It checks category counts, unique IDs and nonempty versus zero outcomes. The runner checks a SHA-256 digest of the ordered 53,000 records. The agent never sees the labels.
- The machine checks validate the snapshot and reference queries. **Independent human review of the natural-language labels is outstanding.** The author and implementer are the same. For an external claim, have a second reviewer label the messages blind, adjudicate disagreements before unblinding results, and use a fresh holdout for any changes informed by this report. Synthetic coverage and template-like phrasing limit generalization.
- Modes rotate order by case. All use the same scenario, state policy, inventory, transport retries, verification, ranking and model settings unless specifically ablated. The prior state is measured from the first turn, never copied from expected state. A requests one JSON extraction with the schema in the prompt. B uses native tools once. Final uses native tools with bounded feedback and observation steps. Even A crosses the same validation boundary before executing. `no_rank` removes both SQL soft ordering and Python soft ranking. `no_verify` skips hard comparisons while retaining the row schema and ID checks. Paid runs use A, B and final only.

## Metric definitions

Let N be the number of scenarios. For each supported search let M be all reference IDs, T the first five ordered reference IDs, and R the final returned list. Lists are compared in order for exact match and as sets for intersections. Nonempty references are the positive subset. The main benchmark has 125 positives, 20 genuine zero searches and 55 clarification cases.

| Metric | Formula |
|---|---|
| Task success | Scenarios passing every condition divided by N. Require no execution errors, correct first-turn state if applicable, exact reason, exact extracted state, correct total and R equal to T for searches. Clarifications require no rows. A development detail lookup requires the expected ID. |
| Supported success | Same numerator restricted to the 145 searches, divided by 145. |
| Hard satisfaction | Sum of distinct IDs in R intersect M divided by the sum of max(length of T, length of R), across positives. Missing rows and duplicate IDs lose credit. |
| Top-five completeness | Sum of distinct IDs in R intersect T divided by sum of lengths of T for positives. Genuine zero searches are scored separately. |
| Filter extraction | Searches matching the entire hard dictionary, ordered soft priorities, preferred city, unverified list and any prior state divided by all searches. A wrong or missing field fails the case. |
| Invalid call rate | Invalid, malformed, duplicate or ungrounded proposals divided by all provider proposals. Blocked requests can use zero proposals. |
| Unrecovered invalid calls | Scenarios with an invalid call and a terminal error in that turn divided by N. A later syntactically valid but incorrect answer still fails task success. |
| Recovery to success | Successful scenarios with any invalid call divided by scenarios with any invalid call. Zero eligible returns N/A. |
| Clarification | Exact expected clarification reason with no listings and no errors divided by all expected clarifications, including refusals. |
| Zero handling | Fully successful zero searches divided by expected zero searches. |
| Ranking | Positive scenarios with soft preferences and R exactly equal to T divided by all such scenarios. Includes follow-ups. This measures rule agreement, not buyer satisfaction. |
| Calls, tokens, cost | Sums across all turns divided by N. Tool calls count backend HTTP attempts including retries. The initial catalog load is outside timing. Estimated cost sums reported prompt and completion tokens times configured USD rates per million divided by one million. Missing provider usage can undercount actual billing. |
| Latency | Monotonic elapsed time per complete scenario from entry into the agent through final results, including all turns, HTTP to Express, ranking and recovery. Excludes the reference query, FastAPI ingress and browser rendering. Nearest-rank percentile uses sorted sample number ceil(p × N). |
| Unknown IDs | Absolute count of returned IDs absent from the snapshot across every turn. No independent production DB audit was performed. The demo DB handle is read-only. |
| Comparisons | Difference in successes or unrecovered failures divided by N times 100 gives percentage points. Relative change is difference divided by baseline count. A zero baseline is undefined. Wilson 95% interval uses z = 1.96. |

## Fault injection is separate

Run `uv run python -m pytest tests/test_faults.py -q` and `uv run python -m idx.demo` from `agent`. In the scripted suite five malformed first calls were followed by a deliberately valid model response after feedback. A and B stopped on all five. Final executed exactly one search in each of five. These test the control flow with a cooperative mock. A string bedroom count, an unknown tool, malformed arguments, a non-schema filter and an ungrounded ID were injected. Four transient errors (timeout, 429, 500, 503) recovered on the next response. Permanent failures, duplicate calls, rejected rows, session protection and budget exhaustion have separate tests. None affect the held-out numbers.

## Reproduce and compare

Run these commands from `agent` after starting the synthetic Express server.

```sh
uv run python -m evaluation.oracle
uv run python -m evaluation.run --split dev --out runs/dev.json
uv run python -m evaluation.run
uv run python -m evaluation.check
uv run python -m evaluation.report runs/offline.json --markdown runs/report.md
uv run python -m evaluation.run --out runs/repeat.json
uv run python -m evaluation.report runs/repeat.json --compare runs/offline.json
```

The ignored JSON artifacts contain per-case outcomes, version, model configuration, timing, usage and sanitized traces. The tracked reference lists known failures solely for CI regression checks, outside inference and scoring. CI rejects newly failed scenarios, unexpected snapshot changes, unknown IDs, execution failures and nonzero cost. It does not gate on wall-clock speed.

## Explicit paid opt-in

The evaluation command alone can invoke a remote provider. Use only the supplied synthetic scenarios, an approved HTTPS Chat Completions endpoint, and model support for JSON mode, function calls, temperature zero, no parallel calls and `max_completion_tokens`. Configure the environment from [the example](../.env.example) using a credential manager for `IDX_API_KEY`. Set `IDX_MODEL`, the full `IDX_COMPLETIONS_URL`, the true maximum context `IDX_CONTEXT_TOKENS`, and conservative maximum USD per million input and output tokens in `IDX_INPUT_PER_M` and `IDX_OUTPUT_PER_M`. No automatic .env loading occurs.

Only after approval, the following example authorizes a **USD 5** ceiling for one run. Choose an explicitly approved amount. A provider-side hard cap is also recommended.

```sh
uv run python -m evaluation.run --paid --approve-charges --limit 5 --out runs/paid.json
uv run python -m evaluation.report runs/paid.json --markdown runs/paid.md
```

Each call reserves the entire configured context input cost plus 512 output tokens before transmission. Reported usage releases unused funds. Failed or unmetered calls retain the reservation. Insufficient budget stops the run without a complete report. This is an estimated per-process ceiling conditional on correct rates and model limits. It cannot account for unknown fees or other processes. Only synthetic messages, structured state, locations, tool schemas and bounded feedback are needed. No returned listing rows are sent. No paid evaluation was performed.
