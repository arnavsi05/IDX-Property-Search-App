# Offline rules, no LLM · heldout

Model `offline-rules-v1`, prompt `idx-v1`, snapshot `8c554ee98ff6`.

Metric | A | B | final | no_rank | no_verify
---|---|---|---|---|---|
Task success | 191/200 (95.5%) | 191/200 (95.5%) | 191/200 (95.5%) | 165/200 (82.5%) | 191/200 (95.5%)
Supported search success | 140/145 (96.6%) | 140/145 (96.6%) | 140/145 (96.6%) | 114/145 (78.6%) | 140/145 (96.6%)
Hard constraints (slots) | 614/625 (98.2%) | 614/625 (98.2%) | 614/625 (98.2%) | 614/625 (98.2%) | 614/625 (98.2%)
Top-five completeness | 609/625 (97.4%) | 609/625 (97.4%) | 609/625 (97.4%) | 487/625 (77.9%) | 609/625 (97.4%)
Exact extraction | 140/145 (96.6%) | 140/145 (96.6%) | 140/145 (96.6%) | 140/145 (96.6%) | 140/145 (96.6%)
Invalid calls | 0/216 (0.0%) | 0/216 (0.0%) | 0/216 (0.0%) | 0/216 (0.0%) | 0/216 (0.0%)
Unrecovered invalid calls (cases) | 0/200 (0.0%) | 0/200 (0.0%) | 0/200 (0.0%) | 0/200 (0.0%) | 0/200 (0.0%)
Recovery to success | N/A (0 eligible) | N/A (0 eligible) | N/A (0 eligible) | N/A (0 eligible) | N/A (0 eligible)
Clarification (exact reason) | 51/55 (92.7%) | 51/55 (92.7%) | 51/55 (92.7%) | 51/55 (92.7%) | 51/55 (92.7%)
Zero results | 19/20 (95.0%) | 19/20 (95.0%) | 19/20 (95.0%) | 19/20 (95.0%) | 19/20 (95.0%)
Exact ranking | 27/28 (96.4%) | 27/28 (96.4%) | 27/28 (96.4%) | 1/28 (3.6%) | 27/28 (96.4%)
Mean model / HTTP calls | 1.080 / 0.830 | 1.080 / 0.830 | 1.080 / 0.830 | 1.080 / 0.830 | 1.080 / 0.830
p50 / p95 ms | 19.54 / 424.37 | 20.72 / 406.69 | 20.95 / 415.36 | 13.04 / 291.39 | 20.47 / 409.36
Mean tokens / estimated USD | 0.000 / 0.0000000 | 0.000 / 0.0000000 | 0.000 / 0.0000000 | 0.000 / 0.0000000 | 0.000 / 0.0000000
IDs outside snapshot | 0 | 0 | 0 | 0 | 0

Final success Wilson 95% interval 91.7% to 97.6%.
This interval describes a sample of this size under independent sampling. The authored scenarios are not a random sample of users.

- From A to final, success changed from 191 to 191 of 200, +0.0 pp, relative change +0.0%.
- From A to final, unrecovered changed from 0 to 0 of 200, +0.0 pp, relative change undefined (zero baseline).
- From B to final, success changed from 191 to 191 of 200, +0.0 pp, relative change +0.0%.
- From B to final, unrecovered changed from 0 to 0 of 200, +0.0 pp, relative change undefined (zero baseline).
- From no_rank to final, success changed from 165 to 191 of 200, +13.0 pp, relative change +15.8%.
- From no_rank to final, unrecovered changed from 0 to 0 of 200, +0.0 pp, relative change undefined (zero baseline).
- From no_verify to final, success changed from 191 to 191 of 200, +0.0 pp, relative change +0.0%.
- From no_verify to final, unrecovered changed from 0 to 0 of 200, +0.0 pp, relative change undefined (zero baseline).

## Final failures

- action (7) — simple-11, simple-16, invalid-08, invalid-09, invalid-12, zero-12, unsupported-02
- extraction (2) — multiple-32, preference-23

Recovered invalid-call cases — none.
