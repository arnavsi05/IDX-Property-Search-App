# Engineering interview guide

## What to demonstrate

Open the local assistant, ask for a multi-constraint search, then change one requirement. Point out the inclusive cap, preserved state and grounded listing IDs. Ask for an impossible area and show that the budget and city remain unchanged. Use `uv run python -m idx.demo` to compare the deliberately injected validation failure with recovery. Finish with the [held-out comparison](../agent/evaluation/RESULTS.md) and the [measurement protocol](../agent/evaluation/README.md).

## Questions to be ready for

1. Which components existed before this implementation? Trace one request from React through FastAPI, Express, SQL, independent checks and back.
2. Why use strict Pydantic models and a separate Express validator? Which values become SQL parameters and which are allowlisted identifiers or bounded integers?
3. How is a buyer contradiction different from an invalid tool call, a transient backend failure and a valid zero? What is safe to retry in each case?
4. Why does a repeated proposal stop execution? How do HTTP retries, model budgets, page refinement and the wall-clock deadline interact?
5. How does an isolated session retain filters, and what changes would multiple workers, authenticated users and persistent state require?
6. Why rank globally in SQL before fetching a page? How do ties, missing values, unsupported preferences and unreliable descriptions affect the final order?
7. How can every returned property satisfy the extracted filters while still failing the buyer's task? What does a reference query detect that the verifier misses?
8. Why include missing rows in the constraint denominator? When do exact top-five agreement and hard satisfaction diverge?
9. What does disabling ranking establish? Why do identical offline baseline scores and five scripted recoveries fail to establish a real-model improvement?
10. How would you blind label review, extend geographic coverage, control cost and prevent leakage during a live model evaluation?
11. Why does a normalized expression index change the plan? Which parts of the latency comparison might differ under MySQL or concurrent load?
12. How would you test indirect housing discrimination, prompt injection, data access boundaries and sensitive logging before exposing the system to customers?

## Resume bullets grounded in the local implementation

- Integrated React, Express and FastAPI with typed LLM tool contracts, bounded retries and independent listing verification, tested against 53,000 seeded synthetic properties.
- Built a 200-scenario offline evaluation with two baselines and ablations, measuring 191/200 successful tasks and 614/625 satisfied hard-constraint slots with a rule-based provider.
- Profiled a five-city SQLite workload with EXPLAIN QUERY PLAN and reduced p95 count-plus-page latency from 136.91 ms to 2.23 ms over 100 measured searches per configuration.
